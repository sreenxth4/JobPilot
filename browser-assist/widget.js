(() => {
 if(globalThis.__jobPilotWidget)return;
 const crm=globalThis.JobPilotCRM,destination=crm.postingIdentity(location.href);
 if(!destination||window!==window.top)return;
 globalThis.__jobPilotWidget=true;
 const host=document.createElement('div');
 host.style.cssText='all:initial!important;position:fixed!important;right:20px!important;bottom:20px!important;z-index:2147483647!important;';
 const ui=host.attachShadow({mode:'closed'});
 const style=document.createElement('style');
 style.textContent=`
 :host{color-scheme:light}*{box-sizing:border-box}section{font:14px/1.45 system-ui;color:#12333b}
 button{font:inherit;cursor:pointer;background:#006859;border:0;color:white;border-radius:10px;padding:10px 14px;font-weight:700}
 button:disabled{opacity:.6;cursor:wait}button:focus-visible,input:focus-visible{outline:3px solid #4badd2;outline-offset:2px}
 .launch{display:block;margin-left:auto;box-shadow:0 6px 24px #142f3840}.panel{width:min(340px,calc(100vw - 40px));max-height:min(500px,calc(100vh - 94px));overflow:auto;border:1px solid #bdd2ca;border-radius:16px;background:#fff;padding:16px;margin-bottom:10px;box-shadow:0 12px 38px #142f3833}
 h2{font-size:18px;margin:0 0 8px}p{margin:8px 0}label{display:block;font-weight:600}
 input{display:block;width:100%;font:inherit;border:1px solid #78978e;border-radius:8px;margin:5px 0 8px;padding:8px}
 ul{padding-left:19px;margin:8px 0}li{margin:3px 0}small{color:#40595d}[hidden]{display:none!important}
 `;
 ui.append(style);
 function add(parent,tag,text){const el=document.createElement(tag);if(text)el.textContent=text;parent.append(el);return el;}
 const section=add(ui,'section');section.setAttribute('aria-label','JobPilot AI CRM');
 const panel=add(section,'div');panel.className='panel';panel.hidden=true;panel.id='jobpilot-panel';
 add(panel,'h2','Fill this application');
 const job=add(panel,'p');
 const help=add(panel,'p','Uses only your approved browser-session details. Other answers and Submit stay with you.');
 const form=add(panel,'form');
 form.addEventListener('submit',event=>event.preventDefault());
 const label=add(form,'label','Type a command (optional)');
 const command=add(label,'input');command.placeholder='Fill this application';command.autocomplete='off';
 const fill=add(form,'button','Fill this application');fill.type='button';
 const status=add(panel,'p');status.setAttribute('role','status');status.setAttribute('aria-live','polite');
 const resultList=add(panel,'ul');resultList.hidden=true;
 add(panel,'small','Résumé upload, consent and final submission are always manual.');
 const launch=add(section,'button','JobPilot AI CRM');launch.className='launch';launch.type='button';
 launch.setAttribute('aria-expanded','false');launch.setAttribute('aria-controls',panel.id);
 let scope=null,working=false,active=true;
 addEventListener('pagehide',()=>{active=false;scope=null;});
 addEventListener('pageshow',()=>{active=true;panel.hidden=true;launch.setAttribute('aria-expanded','false');});
 function reset(){
  scope=crm.context(destination);
  job.textContent=scope?.title??'Open the full Greenhouse posting and its application form.';
  help.textContent=scope?'This job description is loaded. Only verified contact and profile fields are eligible for autofill.':
   'The employer form or job description is not visible on this page.';
  resultList.replaceChildren();resultList.hidden=true;status.textContent='';
  fill.disabled=!scope||working;
 }
 launch.addEventListener('click',event=>{
  if(!event.isTrusted)return;
  panel.hidden=!panel.hidden;launch.setAttribute('aria-expanded',String(!panel.hidden));
  if(!panel.hidden){reset();command.focus();}
 });
 async function run(event){
  if(!event.isTrusted||working||!active||panel.hidden||!scope)return;
  event.preventDefault();
  if(command.value.trim()&&!/^fill (?:this|the) application[.!]?$/i.test(command.value.trim())){
   status.textContent='Use “Fill this application” or leave the command blank.';return;
  }
  working=true;fill.disabled=true;resultList.replaceChildren();resultList.hidden=true;status.textContent='Checking this employer form…';
  const expected=scope;
  try{
   const response=await chrome.runtime.sendMessage({type:'jobpilot-approved-fields',destination});
   if(!active||panel.hidden||scope!==expected||document.visibilityState!=='visible')throw new Error('Return to this posting and reopen the widget before filling.');
   if(!response?.answers)throw new Error(response?.error??'Open the JobPilot toolbar to enable this site.');
   const outcome=await crm.fillApproved(destination,response.answers,expected);
   if(outcome.error)throw new Error(outcome.error);
   const wording={filled:'Filled and confirmed',left_existing_value:'Left existing value',
    not_saved:'Not saved in your approved profile',control_not_found:'No single supported field found on this form',
    value_rejected:'The form didn’t retain this value. Enter it manually.',
    country_and_phone_manual:'Select country and enter phone manually'};
   for(const row of outcome.rows)add(resultList,'li',crm.labels[row.field]+': '+wording[row.status]);
   for(const name of outcome.manual)add(resultList,'li',name+': review on the employer form');
   resultList.hidden=!resultList.childElementCount;
   const count=outcome.rows.filter(r=>r.status==='filled').length;
   status.textContent=`${count} field${count===1?'':'s'} confirmed. Review the form; nothing was submitted.`;
  }catch(error){status.textContent=error.message;}
  finally{working=false;fill.disabled=!scope;}
 }
 fill.addEventListener('click',run);
 command.addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.isComposing)run(event);});
 document.documentElement.append(host);
})();
