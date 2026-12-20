const crm=globalThis.JobPilotCRM;
const by=id=>document.getElementById(id);
const profile=by('profile'), status=by('status'), enable=by('enable'), disable=by('disable');
let active=null;
const say=message=>{status.textContent=message;};
function siteFor(url){
 if(!crm.postingIdentity(url))return null;
 const u=new URL(url);
 return {id:'jobpilot-'+u.hostname.split('.')[0],origin:u.origin+'/*',match:u.origin+'/*/jobs/*'};
}
async function setup(){
 const [{crmContact,crmJobPacket},tabs]=await Promise.all([chrome.storage.session.get(['crmContact','crmJobPacket']),
  chrome.tabs.query({active:true,currentWindow:true})]);
 for(const [k,v] of Object.entries(crmContact??{})){if(profile.elements[k])profile.elements[k].value=v;}
 if(crmJobPacket)say('A private file is loaded for '+crmJobPacket.destination.board+' posting '+crmJobPacket.destination.id+'.');
 active=tabs[0];
 const site=siteFor(active?.url);
 enable.disabled=!site;
 if(site&&await chrome.permissions.contains({origins:[site.origin]}))disable.hidden=false;
 if(!site)say('Open a Greenhouse job tab to enable the widget. You can still save details here.');
}
enable.addEventListener('click',async()=>{
 const site=siteFor(active?.url);
 if(!site)return;
 try{
  if(!await chrome.permissions.request({origins:[site.origin]})){say('Site access was not enabled.');return;}
  const registered=await chrome.scripting.getRegisteredContentScripts({ids:[site.id]});
  if(!registered.length)await chrome.scripting.registerContentScripts([{id:site.id,matches:[site.match],
   js:['form.js','widget.js'],allFrames:false,persistAcrossSessions:true,runAt:'document_idle'}]);
  disable.hidden=false;
  try{
   const current=await chrome.tabs.get(active.id);
   if(siteFor(current.url)?.id===site.id)
    await chrome.scripting.executeScript({target:{tabId:active.id},files:['form.js','widget.js']});
  }catch{say('Widget enabled. Refresh an open Greenhouse job tab to see it.');return;}
  say('Widget enabled. Open the bottom-right JobPilot button on the posting.');
 }catch{say('Could not enable the widget. Check the browser’s extension permissions.');}
});
disable.addEventListener('click',async()=>{
 const site=siteFor(active?.url);if(!site)return;
 try{
  const scripts=await chrome.scripting.getRegisteredContentScripts({ids:[site.id]});
  if(scripts.length)await chrome.scripting.unregisterContentScripts({ids:[site.id]});
  await chrome.permissions.remove({origins:[site.origin]});
  disable.hidden=true;say('Widget disabled for this site. Refresh open tabs to remove the button.');
 }catch{say('Open browser extension settings to check site access.');}
});
const save=by('save'),saveStatus=by('save-status');
let saving=false;
function showSave(message,error=false){
 saveStatus.hidden=!message;saveStatus.textContent=message;saveStatus.dataset.error=String(error);
}
function normalizeProfileLink(raw,field){
 const value=raw.trim();
 if(!value)return '';
 const u=new URL(/^[a-z][a-z0-9+.-]*:/i.test(value)?value:'https://'+value);
 const linkedin=field==='linkedin_url';
 const hosts=linkedin?['linkedin.com','www.linkedin.com']:['github.com','www.github.com'];
 if(u.protocol!=='https:'||u.username||u.password||u.port||!hosts.includes(u.hostname))
  throw new Error('Enter a valid '+crm.labels[field]+' link.');
 u.search='';u.hash='';
 if(!linkedin)u.hostname='github.com';
 return u.href;
}
profile.addEventListener('input',()=>{if(!saving){save.textContent='Save approved details';showSave('');}});
profile.addEventListener('submit',async event=>{
 event.preventDefault();
 if(saving)return;
 let answers;
 try{
  const entered=Object.fromEntries(new FormData(profile));
  for(const key of ['linkedin_url','github_url']){
   try{entered[key]=normalizeProfileLink(entered[key],key);}
   catch{throw new Error('Enter a valid '+crm.labels[key]+' link, or leave it blank.');}
  }
  answers=crm.approvedAnswers(entered);
 }catch(error){showSave(error.message,true);return;}
 saving=true;save.disabled=true;save.textContent='Saving…';showSave('');
 try{
  const session=chrome.storage?.session;
  if(!session)throw new Error('Browser session storage unavailable.');
  await session.set({crmContact:answers});
  const {crmContact}=await session.get('crmContact');
  if(!crmContact||Object.keys(crmContact).length!==Object.keys(answers).length||
     Object.entries(answers).some(([k,v])=>crmContact[k]!==v))throw new Error('Could not verify save.');
  for(const [k,v] of Object.entries(answers))profile.elements[k].value=v;
  save.textContent='Saved';
  showSave('Saved for this session. Close this panel to use the widget.');
 }catch{
  save.textContent='Save approved details';
  showSave('Couldn’t save in this browser session. Reload JobPilot in Extensions, then try again.',true);
 }finally{saving=false;save.disabled=false;}
});
let profileVersion=0;
by('profile-file').addEventListener('change',async event=>{
 const selected=++profileVersion,input=event.target;
 const file=input.files?.[0];
 if(!file)return;
 try{
  if(file.size>262144)throw new Error('This profile JSON exceeds 256 KB.');
  const fields=crm.contactProfile(JSON.parse((await file.text()).replace(/^\uFEFF/,'')));
  if(selected!==profileVersion)return;
  for(const key of Object.keys(crm.labels)){
   if(Object.hasOwn(fields,key))profile.elements[key].value=fields[key];
  }
  save.textContent='Save approved details';
  const total=Object.keys(fields).length;
  showSave('Imported '+total+' field'+(total===1?'':'s')+'. Review them below, then click Save. Nothing has been saved yet.');
 }catch(error){if(selected===profileVersion)showSave(error.message,true);}
 finally{if(selected===profileVersion)input.value='';}
});
let version=0,pending=null;
const preview=by('packet-preview'),approve=by('save-packet');
function discardPreview(){
 pending=null;preview.replaceChildren();preview.hidden=true;approve.hidden=true;
}
by('packet').addEventListener('change',async event=>{
 const versionAtStart=++version;
 discardPreview();
 const file=event.target.files[0];if(!file)return;
 try{
  if(file.size>12000)throw new Error('This file is too large.');
  const packet=crm.validatedPacket(JSON.parse(await file.text()));
  if(version!==versionAtStart)return;
  pending=packet;
  for(const [key,value] of Object.entries(packet.answers)){
   const entry=document.createElement('li');entry.textContent=crm.labels[key]+': '+value;preview.append(entry);
  }
  preview.hidden=false;approve.hidden=false;
  say('Review details for '+packet.destination.board+' posting '+packet.destination.id+'.');
 }catch(error){if(version===versionAtStart)say('File not loaded: '+error.message);}
 finally{if(version===versionAtStart)event.target.value='';}
});
approve.addEventListener('click',async()=>{
 if(!pending)return;
 const packet=pending;
 discardPreview();
 try{
  await chrome.storage.session.set({crmJobPacket:packet});
  say('Approved for '+packet.destination.board+' posting '+packet.destination.id+'. No fields have been filled.');
 }catch{say('Could not save the posting file.');}
});
by('clear').addEventListener('click',async()=>{
 version++;profileVersion++;discardPreview();
 try{
  await chrome.storage.session.remove(['crmContact','crmJobPacket']);
  profile.reset();by('packet').value='';save.textContent='Save approved details';showSave('');say('Saved details and posting file cleared.');
 }catch{say('Could not clear stored details. Restart the browser to clear this session.');
 }
});
setup().catch(()=>{say('Could not open JobPilot settings. Try reopening the toolbar.');showSave('Couldn’t load browser session storage. Reload JobPilot in Extensions.',true);});
