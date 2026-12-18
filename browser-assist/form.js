/* JobPilot: applicant-controlled, narrow form filling. */
function postingIdentity(raw){
 const url=new URL(raw);
 if(url.protocol!=='https:'||!['job-boards.greenhouse.io','boards.greenhouse.io'].includes(url.hostname)
    ||url.username||url.password||url.port)return null;
 const match=url.pathname.match(/^\/([a-z0-9_-]+)\/jobs\/(\d+)\/?$/i);
 return match?{board:match[1].toLowerCase(),id:match[2]}:null;
}
function validatedPacket(packet){
 if(!packet||packet.kind!=='jobpilot-form-assist-v1'||typeof packet.url!=='string')throw new Error('Select a JobPilot form-fill JSON file.');
 const destination=postingIdentity(packet.url);
 if(!destination||packet.board!==destination.board||String(packet.id)!==destination.id)throw new Error('The file does not identify an exact Greenhouse posting.');
 if(!packet.answers||typeof packet.answers!=='object'||Array.isArray(packet.answers))throw new Error('No contact fields found.');
 const allowed=new Set(['first_name','last_name','email','phone']);
 const answers={};
 for(const [field,value] of Object.entries(packet.answers)){
  if(!allowed.has(field)||typeof value!=='string'||!value.trim()||value.length>250||/[\r\n]/.test(value))throw new Error('The file contains unsupported contact fields.');
  answers[field]=value.trim();
 }
 if(!Object.keys(answers).length)throw new Error('No contact fields found.');
 return {destination,answers};
}
// Self-contained: Chrome injects this function into only the active tab.
function fillApproved(destination,answers){
 const url=new URL(location.href);
 const match=url.pathname.match(/^\/([a-z0-9_-]+)\/jobs\/(\d+)\/?$/i);
 if(url.protocol!=='https:'||!['job-boards.greenhouse.io','boards.greenhouse.io'].includes(url.hostname)
     ||url.username||url.password||url.port||!match||match[1].toLowerCase()!==destination.board||match[2]!==destination.id)
  return {error:'The active tab is not the exact employer posting.'};
 const inputs={
  first_name:{selector:'#first_name, input[name="first_name"]',types:['text']},
  last_name:{selector:'#last_name, input[name="last_name"]',types:['text']},
  email:{selector:'#email, input[name="email"]',types:['email','text']},
  phone:{selector:'#phone, input[name="phone"]',types:['tel','text']}
 };
 const rows=[];
 for(const [field,value] of Object.entries(answers)){
  const rule=inputs[field];
  if(!rule||typeof value!=='string'||!value.trim()||value.length>250||/[\r\n]/.test(value)){
   rows.push({field,status:'unsupported'});continue;
  }
  const matches=[...document.querySelectorAll(rule.selector)].filter(el=>
    el.tagName==='INPUT'&&rule.types.includes(el.type)&&!el.disabled&&!el.readOnly&&el.getClientRects().length
    &&el.closest('form'));
  if(matches.length!==1){rows.push({field,status:'check_manually'});continue;}
  const input=matches[0];
  if(input.value.trim()){rows.push({field,status:'left_existing_value'});continue;}
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,value);
  input.dispatchEvent(new Event('input',{bubbles:true}));
  input.dispatchEvent(new Event('change',{bubbles:true}));
  rows.push({field,status:'filled'});
 }
 return {rows,submitted:false};
}
if(typeof module!=='undefined')module.exports={postingIdentity,validatedPacket,fillApproved};
