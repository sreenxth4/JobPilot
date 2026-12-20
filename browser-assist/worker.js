importScripts('form.js');
const crm=globalThis.JobPilotCRM;
chrome.runtime.onMessage.addListener((message,sender,respond)=>{
 if(message?.type!=='jobpilot-approved-fields'||sender.id!==chrome.runtime.id||
    !Number.isInteger(sender.tab?.id)||sender.frameId!==0)return false;
 const destination=crm.postingIdentity(sender.url);
 if(!destination||!crm.same(destination,crm.postingIdentity(sender.tab.url))||
    !crm.same(destination,message.destination))return false;
 (async()=>{
  const origin=new URL(sender.url).origin+'/*';
  if(!await chrome.permissions.contains({origins:[origin]}))return {error:'Enable JobPilot on this Greenhouse site in the toolbar.'};
  const {crmContact,crmJobPacket}=await chrome.storage.session.get(['crmContact','crmJobPacket']);
  const selected={...(crmContact??{}),...(crm.same(crmJobPacket?.destination,destination)?crmJobPacket.answers:{})};
  try{return {answers:crm.approvedAnswers(selected)};}
  catch{return {error:'Save approved details in the JobPilot toolbar, or import this posting’s form-fill file.'};}
 })().then(respond,()=>respond({error:'Could not load your session profile. Open the JobPilot toolbar.'}));
 return true;
});
