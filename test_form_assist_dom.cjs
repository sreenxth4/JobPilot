// Test with a real DOM implementation and synthetic data. npm install --no-save jsdom@26
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require('jsdom');
const source=fs.readFileSync(__dirname+'/browser-assist/form.js','utf8');
const worker=fs.readFileSync(__dirname+'/browser-assist/worker.js','utf8');
const url='https://job-boards.greenhouse.io/example/jobs/42';
const destination={board:'example',id:'42'};
const approved={first_name:'Ada',last_name:'Lovelace',email:'ada@example.test',
 phone:'+919876543210',linkedin_url:'https://www.linkedin.com/in/example/',github_url:'https://github.com/example'};
function page({action='/example/jobs/42',country=true,visible=true}={}){
 const doc=new JSDOM(`<main><h1>Junior Python Engineer</h1><div class="job__description">Python and REST APIs</div>
 <form id="application-form" action="${action}">
 <label for="first_name">First Name<span>*</span></label><input id="first_name" required>
 <label for="last_name">Last Name</label><input id="last_name" value="Preserve">
 <label for="email">Email</label><input id="email" required type="email">
 ${country?'<label for="country">Country</label><select id="country" required><option value="">Select</option></select>':''}
 <label for="phone">Phone</label><input id="phone" type="tel" required>
 <label for="q1">LinkedIn Profile *</label><input id="q1" required>
 <label for="q2">Github Profile *</label><input id="q2" required>
 <label for="salary">Expected CTC</label><input id="salary" type="number" required>
 <label for="resume">Résumé</label><input type="file" id="resume" required>
 <label for="consent">Consent</label><input type="checkbox" id="consent" required>
 <button type="submit">Submit</button></form></main>`,{url,runScripts:'outside-only'});
 const w=doc.window;
 // jsdom implements DOM, events and validity, not layout.
 w.HTMLElement.prototype.getClientRects=function(){return visible?[{}]:[];};
 w.eval(source);
 return w;
}
function pairs(rows){return Object.fromEntries(rows.map(r=>[r.field,r.status]));}
(async()=>{
 const w=page(),d=w.document,c=w.JobPilotCRM,scope=c.context(destination);
 let submitted=0;
 scope.form.addEventListener('submit',()=>{submitted++;});
 d.getElementById('email').addEventListener('change',e=>setTimeout(()=>{e.target.value='';},10));
 d.getElementById('q1').addEventListener('change',e=>setTimeout(()=>e.target.replaceWith(e.target.cloneNode()),20));
 d.getElementById('q2').addEventListener('change',e=>setTimeout(()=>{
  const clone=e.target.cloneNode();clone.value='';e.target.replaceWith(clone);
 },20));
 const outcome=await c.fillApproved(destination,approved,scope);
 assert.deepEqual(pairs(outcome.rows),{first_name:'filled',last_name:'left_existing_value',email:'value_rejected',
  phone:'country_and_phone_manual',linkedin_url:'filled',github_url:'value_rejected'});
 assert(outcome.manual.includes('Expected CTC'));
 assert(outcome.manual.includes('Country'));
 assert(outcome.manual.includes('Résumé'));
 assert.equal(d.getElementById('salary').value,'');
 assert.equal(d.getElementById('consent').checked,false);
 assert.equal(submitted,0);
 assert.equal(outcome.submitted,false);
 const p=page({country:false}),pc=p.JobPilotCRM,ps=pc.context(destination);
 p.document.querySelector('.job__description').textContent='Different requirements';
 assert.match((await pc.fillApproved(destination,approved,ps)).error,/changed/);
 assert.equal(p.document.getElementById('first_name').value,'');
 const alternate={board:'example',id:'43'};
 assert.equal(p.JobPilotCRM.context(alternate),null);
 assert.equal(page({action:'/example/jobs/43'}).JobPilotCRM.context(destination),null);
 const dup=page();
 const dupInput=dup.document.getElementById('first_name');
 dupInput.after(dupInput.cloneNode());
 const duplicated=await dup.JobPilotCRM.fillApproved(destination,approved,dup.JobPilotCRM.context(destination),async()=>{});
 assert.equal(pairs(duplicated.rows).first_name,'control_not_found');
 assert([...dup.document.querySelectorAll('#first_name')].every(el=>el.value===''));
 assert.equal(page({visible:false}).JobPilotCRM.context(destination),null);
 // Check extension message routing, rejecting unrelated/frame/stale senders,
 // and keeping an exact-post packet from crossing to a newly opened posting.
 let listener, allow=true;
 w.importScripts=()=>{};
 w.chrome={runtime:{id:'preview-extension',onMessage:{addListener(fn){listener=fn;}}},
  permissions:{contains:async()=>allow},storage:{session:{get:async()=>({crmContact:{first_name:'Ada'},
   crmJobPacket:{destination,answers:{first_name:'Only 42'}}})}}};
 w.eval(worker);
 const sender={id:'preview-extension',frameId:0,url,tab:{id:1,url}};
 const reply=(dest,from)=>new Promise(resolve=>{
  if(!listener({type:'jobpilot-approved-fields',destination:dest},from,resolve))resolve(null);
 });
 assert.equal((await reply(destination,sender)).answers.first_name,'Only 42');
 const newUrl=url.replace(/42$/,'43');
 assert.equal((await reply(alternate,{...sender,url:newUrl,tab:{id:2,url:newUrl}})).answers.first_name,'Ada');
 assert.equal(await reply(destination,{...sender,frameId:1}),null);
 assert.equal(await reply(destination,{...sender,url:'https://example.org',tab:{id:1,url:'https://example.org'}}),null);
 assert.equal(await reply(destination,{...sender,tab:{id:1,url:newUrl}}),null);
 allow=false;
 assert.match((await reply(destination,sender)).error,/Enable JobPilot/);
 for(const win of [w,p,dup])win.close();
 console.log('Form Assist DOM and session-routing tests passed: retained/rejected values, manual fields, navigation, permissions, no Submit.');
})().catch(e=>{console.error(e);process.exitCode=1;});
