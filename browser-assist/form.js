/* JobPilot: only known fields in the exact Greenhouse application form. */
(() => {
 const hosts=['job-boards.greenhouse.io','boards.greenhouse.io'];
 const labels={first_name:'First name',last_name:'Last name',email:'Email',phone:'Phone',
  linkedin_url:'LinkedIn profile',github_url:'GitHub profile'};
 function postingIdentity(raw){
  try{
   const url=new URL(raw);
   if(url.protocol!=='https:'||!hosts.includes(url.hostname)||url.username||url.password||url.port)return null;
   const match=url.pathname.match(/^\/([a-z0-9_-]+)\/jobs\/(\d+)\/?$/i);
   return match?{board:match[1].toLowerCase(),id:match[2]}:null;
  }catch{return null;}
 }
 const same=(a,b)=>!!a&&!!b&&a.board===b.board&&a.id===b.id;
 function profileURL(value,field){
  try{
   const u=new URL(value);
   const linkedin=field==='linkedin_url';
   return u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&!u.search&&!u.hash&&
    (linkedin?['www.linkedin.com','linkedin.com'].includes(u.hostname)&&/^\/in\/[a-z0-9_%.-]+\/?$/i.test(u.pathname)
     :u.hostname==='github.com'&&/^\/[a-z0-9-]+\/?$/i.test(u.pathname));
  }catch{return false;}
 }
 function approvedAnswers(raw){
  if(!raw||typeof raw!=='object'||Array.isArray(raw))throw new Error('No contact fields found.');
  const answers={};
  for(const [field,original] of Object.entries(raw)){
   if(!Object.hasOwn(labels,field)||typeof original!=='string'||original.length>250||/[\r\n\x00]/.test(original))
    throw new Error('The profile contains an unsupported field or value.');
   const value=original.trim();
   if(!value)continue;
   if(field==='email'&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value))throw new Error('Enter a valid email.');
   if(field==='phone'&&(!/^\+?[0-9(). -]+$/.test(value)||value.replace(/\D/g,'').length<7||value.replace(/\D/g,'').length>15))
    throw new Error('Enter a valid phone number.');
   if(field.endsWith('_url')&&!profileURL(value,field))throw new Error('Enter the full HTTPS '+labels[field]+' URL.');
   answers[field]=value;
  }
  if(!Object.keys(answers).length)throw new Error('Enter at least one approved field.');
  return answers;
 }
 function contactProfile(data){
  if(data?.kind==='jobpilot-contact-profile-v1')return approvedAnswers(data.answers);
  if(!Array.isArray(data?.facts)||!data.resume||typeof data.resume!=='object'||Array.isArray(data.resume))
   throw new Error('Choose a JobPilot profile JSON, not a résumé or an application file.');
  const answers={},name=typeof data.resume.name==='string'?data.resume.name.trim().split(/\s+/):[];
  if(name.length>=1)answers.first_name=name[0];
  if(name.length>=2)answers.last_name=name.slice(1).join(' ');
  const grouped={email:new Set(),phone:new Set(),linkedin_url:new Set(),github_url:new Set()};
  for(const item of (Array.isArray(data.resume.contact)?data.resume.contact:[]).slice(0,16)){
   if(typeof item!=='string'||item.length>250)continue;
   const value=item.trim().replace(/^mailto:/i,'');
   if(profileURL(value,'linkedin_url'))grouped.linkedin_url.add(value);
   else if(profileURL(value,'github_url'))grouped.github_url.add(value);
   else if(/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value))grouped.email.add(value);
   else if(/^\+[0-9(). -]+$/.test(value)&&value.replace(/\D/g,'').length>=7&&value.replace(/\D/g,'').length<=15)grouped.phone.add(value);
  }
  for(const [key,options] of Object.entries(grouped))if(options.size===1)answers[key]=[...options][0];
  return approvedAnswers(answers);
 }
 function validatedPacket(packet){
  if(!packet||packet.kind!=='jobpilot-form-assist-v1'||typeof packet.url!=='string')throw new Error('Choose a JobPilot form-fill JSON file.');
  const destination=postingIdentity(packet.url);
  if(!destination||packet.board!==destination.board||String(packet.id)!==destination.id)throw new Error('The file does not identify an exact Greenhouse posting.');
  return {destination,answers:approvedAnswers(packet.answers)};
 }
 const normalized=s=>s.replace(/\*/g,'').replace(/\s+/g,' ').trim().toLowerCase();
 const visible=el=>!!el?.isConnected&&el.getClientRects().length>0&&
  !el.closest('[hidden],[inert],[aria-hidden="true"]')&&getComputedStyle(el).visibility==='visible';
 function currentForm(destination){
  if(!same(postingIdentity(location.href),destination))return null;
  const forms=[...document.querySelectorAll('form#application-form')].filter(visible);
  if(forms.length!==1)return null;
  const form=forms[0];
  try{
   const target=new URL(form.getAttribute('action')||location.href,location.href);
   return target.origin===location.origin&&same(postingIdentity(target.href),destination)?form:null;
  }catch{return null;}
 }
 const rules={
  first_name:['first_name',['first name'],['text']],last_name:['last_name',['last name'],['text']],
  email:['email',['email','email address'],['email','text']],phone:['phone',['phone','phone number'],['tel','text']],
  linkedin_url:[null,['linkedin profile','linkedin profile url','linkedin url'],['url','text']],
  github_url:[null,['github profile','github profile url','github url'],['url','text']]
 };
 function findField(form,field){
  const [id,names,types]=rules[field];
  const candidates=[...form.querySelectorAll('input')].filter(el=>el.form===form&&visible(el)&&(!id||el.id===id));
  if(id&&candidates.length!==1)return null;
  const inputs=candidates.filter(el=>!el.matches(':disabled')&&!el.readOnly&&types.includes(el.type)&&
    [...(el.labels??[])].some(l=>l.closest('form')===form&&names.includes(normalized(l.textContent))));
  return inputs.length===1?inputs[0]:null;
 }
 function hasSeparateCountry(form){
  return !!form.querySelector('#country')||[...form.querySelectorAll('label')].some(l=>/^(phone )?country( code)?$/.test(normalized(l.textContent)));
 }
 function context(destination){
  const form=currentForm(destination);
  const title=document.querySelector('main h1, h1');
  const jd=document.querySelector('.job__description');
  if(!form||!visible(title)||!visible(jd)||!title.textContent.trim()||!jd.textContent.trim())return null;
  return {form,title:title.textContent.trim().slice(0,180),jd:jd.textContent.trim().replace(/\s+/g,' ').slice(0,50000)};
 }
 function manualRequired(form,canonical){
  const manual=[];
  for(const control of form.querySelectorAll('[required],[aria-required="true"]')){
   if(!visible(control)&&control.type!=='file')continue;
   if(control.type!=='file'&&canonical.has(control))continue;
   let label=[...(control.labels??[])].map(l=>l.textContent.trim().replace(/\*+$/,'').trim()).find(Boolean);
   if(!label)label=control.type==='file'?'Résumé or attachment':control.getAttribute('aria-label')||'An employer question';
   if(!manual.includes(label))manual.push(label.slice(0,140));
   if(manual.length>=24)break;
  }
  return manual;
 }
 function equivalent(actual,expected,field){
  const a=actual.trim();
  if(field==='phone')return a===expected; // Never guess whether a prefix or normalization is equivalent.
  if(field==='linkedin_url'||field==='github_url')return a.replace(/\/$/,'')===expected.replace(/\/$/,'');
  return a===expected;
 }
 const settle=()=>new Promise(resolve=>setTimeout(resolve,220));
 async function fillApproved(destination,raw,scope,wait=settle){
  const before=context(destination);
  if(!before||!scope||scope.title!==before.title||scope.jd!==before.jd)
   return {error:'The posting or form changed. Reopen the widget on the exact job.'};
  let answers;
  try{answers=approvedAnswers(raw);}catch(error){return {error:error.message};}
  const rows=[];
  for(const field of Object.keys(labels)){
   const next=context(destination);
   if(!next||next.title!==scope.title||next.jd!==scope.jd)break;
   const input=findField(next.form,field);
   if(!input){
    if(Object.hasOwn(answers,field))rows.push({field,status:'control_not_found'});
    continue;
   }
   if(input.value.trim()){rows.push({field,status:'left_existing_value'});continue;}
   if(field==='phone'&&hasSeparateCountry(next.form)){rows.push({field,status:'country_and_phone_manual'});continue;}
   if(!Object.hasOwn(answers,field)){rows.push({field,status:'not_saved'});continue;}
   if(input.maxLength>=0&&answers[field].length>input.maxLength){rows.push({field,status:'value_rejected'});continue;}
   const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
   set.call(input,answers[field]);
   input.dispatchEvent(new Event('input',{bubbles:true}));
   const afterInput=context(destination);
   if(afterInput&&afterInput.title===scope.title&&afterInput.jd===scope.jd&&input.isConnected)
    input.dispatchEvent(new Event('change',{bubbles:true}));
   rows.push({field,status:'attempted'});
  }
  await wait();
  const after=context(destination);
  if(!after||after.title!==scope.title||after.jd!==scope.jd)
   return {error:'The posting or form changed. Check the form manually; nothing was submitted.'};
  const known=new Set();
  for(const row of rows){
   const el=findField(after.form,row.field);
   if(el)known.add(el);
   if(row.status==='attempted')row.status=el&&equivalent(el.value,answers[row.field],row.field)&&
    el.validity?.valid!==false&&el.getAttribute('aria-invalid')!=='true'?'filled':'value_rejected';
  }
  const manual=manualRequired(after.form,known);
  return {rows,manual,submitted:false};
 }
 const api={postingIdentity,same,approvedAnswers,contactProfile,validatedPacket,context,fillApproved,labels,hosts};
 if(typeof module!=='undefined')module.exports=api;
 else globalThis.JobPilotCRM=api;
})();
