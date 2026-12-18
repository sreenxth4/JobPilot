const file=document.getElementById('file'),button=document.getElementById('fill');
const preview=document.getElementById('preview'),status=document.getElementById('status');
let activePlan=null,selectedVersion=0,inFlight=false;
file.onchange=async()=>{
 const current=++selectedVersion;
 activePlan=null;inFlight=false;button.disabled=true;preview.replaceChildren();status.textContent='';
 if(!file.files.length)return;
 try{
  if(file.files[0].size>12000)throw new Error('This file is too large.');
  const draft=validatedPacket(JSON.parse(await file.files[0].text()));
  if(current!==selectedVersion)return;
  for(const [field,value] of Object.entries(draft.answers)){
   const li=document.createElement('li');li.textContent=field.replace('_',' ')+': '+value;preview.append(li);
  }
  activePlan=draft;button.disabled=false;status.textContent=draft.destination.board+' posting '+draft.destination.id;
 }catch(error){if(current===selectedVersion)status.textContent=error.message;}
};
button.onclick=async()=>{
 if(!activePlan||inFlight)return;
 inFlight=true;button.disabled=true;const draft=activePlan,current=selectedVersion;
 try{
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  const live=tab?.url?postingIdentity(tab.url):null;
  if(!Number.isInteger(tab?.id)||!live||live.board!==draft.destination.board||live.id!==draft.destination.id)
    throw new Error('Open the exact job posting for this file in the active tab.');
  const output=await chrome.scripting.executeScript({target:{tabId:tab.id},func:fillApproved,args:[draft.destination,draft.answers]});
  if(current!==selectedVersion)return;
  const result=output[0]?.result;
  if(!result||result.error)throw new Error(result?.error||'The page did not return a form result.');
  const filled=result.rows.filter(row=>row.status==='filled').length;
  status.textContent='Filled '+filled+' field(s). '+(result.rows.length-filled)+' left unchanged. Check the form yourself; nothing was submitted.';
 }catch(error){if(current===selectedVersion)status.textContent=error.message;}
 finally{if(current===selectedVersion){inFlight=false;button.disabled=!activePlan;}}
};
