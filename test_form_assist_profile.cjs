// Integration: local profile file -> popup review -> browser session API -> worker -> employer form.
// Uses jsdom with synthetic details. Optionally read a local HTML copy of the public form.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require('jsdom');
const read=path=>fs.readFileSync(__dirname+'/browser-assist/'+path,'utf8');
const url='https://job-boards.greenhouse.io/superapp/jobs/8829824002';
const destination={board:'superapp',id:'8829824002'};
const inputs={first_name:'Ada',last_name:'Example',email:'test@example.test',
 linkedin_url:'https://www.linkedin.com/in/example',github_url:'https://github.com/example'};
const pageFixture=`<main><h1>Full-Stack (Early Careers)</h1><div class="job__description">Python and React</div>
<form id="application-form" action="/superapp/jobs/8829824002">
<label for="first_name">First name</label><input id="first_name" required>
<label for="last_name">Last name</label><input id="last_name" required>
<label for="email">Email</label><input id="email" required>
<label for="country">Country</label><input id="country" required>
<label for="phone">Phone</label><input id="phone" required>
<label for="linked">LinkedIn profile</label><input id="linked" required>
<label for="git">GitHub profile</label><input id="git" required>
<label for="resume">Resume</label><input id="resume" type="file" required>
<label for="consent">Consent</label><input id="consent" type="checkbox" required>
<button type="submit">Submit</button></form></main>`;
const tick=()=>new Promise(resolve=>setTimeout(resolve,0));
const popup=new JSDOM(read('popup.html'),{url:'https://extension.test/',runScripts:'outside-only'}).window;
const page=new JSDOM(process.env.APPLICATION_HTML?fs.readFileSync(process.env.APPLICATION_HTML,'utf8'):pageFixture,
 {url,runScripts:'outside-only'}).window;
const store={};
const session={get:async k=>typeof k==='string'?{[k]:store[k]}:store,set:async v=>Object.assign(store,v)};
const tabs={query:async()=>[{url,id:1}]};
const permissions={contains:async()=>true};
popup.chrome={tabs,permissions,storage:{session}};
popup.eval(read('form.js'));popup.eval(read('popup.js'));
page.HTMLElement.prototype.getClientRects=()=>[{}]; // jsdom has no layout engine.
page.eval(read('form.js'));
let onMessage;
page.importScripts=()=>{};
page.chrome={permissions,storage:{session},runtime:{id:'demo',onMessage:{addListener(fn){onMessage=fn;}}}};
page.eval(read('worker.js'));
const d=popup.document,crm=page.JobPilotCRM,fd=page.document;
const request=()=>new Promise(resolve=>{
 assert(onMessage({type:'jobpilot-approved-fields',destination},
 {id:'demo',frameId:0,url,tab:{id:1,url}},resolve));
});
const statuses=r=>Object.fromEntries(r.rows.map(x=>[x.field,x.status]));
async function select(data){
 const input=d.querySelector('#profile-file');
 Object.defineProperty(input,'files',{value:[{size:200,text:async()=>JSON.stringify(data)}],configurable:true});
 input.dispatchEvent(new popup.Event('change'));
 await tick();
}
(async()=>{
 await tick();
 await select({kind:'jobpilot-contact-profile-v1',answers:inputs});
 const editor=d.querySelector('#profile');
 assert.equal(editor.elements.github_url.value,inputs.github_url);
 assert.equal(editor.elements.email.value,inputs.email);
 assert.equal(store.crmContact,undefined,'Import must not store or fill before approval');
 assert.match(d.querySelector('#save-status').textContent,/Imported 5 fields/);
 assert.equal(fd.querySelector('#first_name').value,'');
 d.querySelector('#save').click();
 await tick();
 assert.deepEqual(JSON.parse(JSON.stringify(store.crmContact)),inputs);
 assert.match(d.querySelector('#save-status').textContent,/Saved for this session/);
 const reopened=new JSDOM(read('popup.html'),{url:'https://extension.test/',runScripts:'outside-only'}).window;
 reopened.chrome={tabs,permissions,storage:{session}};
 reopened.eval(read('form.js'));reopened.eval(read('popup.js'));
 await tick();
 for(const [k,v] of Object.entries(inputs))assert.equal(reopened.document.querySelector('#profile').elements[k].value,v);
 reopened.close();
 let submitted=0;
 fd.querySelector('#application-form').addEventListener('submit',e=>{e.preventDefault();submitted++;});
 const scope=crm.context(destination);
 assert.match(scope.title,/Full-Stack/);
 const {answers}=await request();
 const result=await crm.fillApproved(destination,answers,scope,async()=>{});
 assert.deepEqual(statuses(result),{first_name:'filled',last_name:'filled',email:'filled',
  phone:'country_and_phone_manual',linkedin_url:'filled',github_url:'filled'});
 assert.equal(fd.querySelector('#email').value,inputs.email);
 assert.equal(fd.querySelector('#last_name').value,inputs.last_name);
 for(const v of ['#phone','#country'])assert.equal(fd.querySelector(v).value,'');
 assert.equal(submitted,0);
 assert.equal(result.submitted,false);
 const form=fd.querySelector('#application-form');
 for(const input of form.querySelectorAll('input')){
  if([inputs.last_name,inputs.email,inputs.linkedin_url,inputs.github_url].includes(input.value))input.value='';
 }
 const again=await crm.fillApproved(destination,answers,scope,async()=>{});
 assert.equal(statuses(again).first_name,'left_existing_value');
 assert.equal(again.rows.filter(r=>r.status==='filled').length,4);
 fd.querySelector('#email').value='';
 const next=await crm.fillApproved(destination,{first_name:'Different'},scope,async()=>{});
 assert.equal(statuses(next).first_name,'left_existing_value');
 assert.equal(statuses(next).email,'not_saved');
 assert.equal(fd.querySelector('#first_name').value,inputs.first_name);
 const ambiguous=crm.contactProfile({facts:[{text:'intruder@example.test'}],
  resume:{name:'Ada Example',summary:'secret@example.test',contact:['one@example.test','two@example.test',inputs.github_url]}});
 assert(!ambiguous.email);
 assert.equal(ambiguous.github_url,inputs.github_url);
 assert.deepEqual(Object.keys(ambiguous),['first_name','last_name','github_url']);
 assert.equal(crm.contactProfile({facts:[],resume:{name:'Ada Example',contact:['all@example.test']}}).email,'all@example.test');
 assert.throws(()=>crm.contactProfile({kind:'jobpilot-contact-profile-v1',answers:{salary:'1'}}));
 assert.equal(submitted,0);
 popup.close();page.close();
 console.log('Profile import to '+(process.env.APPLICATION_HTML?'offline SuperApp form':'synthetic form')+
  ': five matched fields, no personal-data upload or submit, missing approval distinguished.');
})().catch(e=>{console.error(e);process.exitCode=1;});
