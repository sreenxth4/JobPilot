const assert=require('node:assert/strict');
const fs=require('node:fs');
const {JSDOM}=require('jsdom');
const read=path=>fs.readFileSync(__dirname+'/browser-assist/'+path,'utf8');
const url='https://job-boards.greenhouse.io/example/jobs/42';
const {window:w}=new JSDOM(read('popup.html'),{url:'https://extension.test/',runScripts:'outside-only'});
const d=w.document,profile=d.querySelector('#profile'),save=d.querySelector('#save'),status=d.querySelector('#save-status');
let state={},failure=false,failReadback=false;
w.chrome={storage:{session:{
 get:async keys=>typeof keys==='string'?(failReadback?{}:{[keys]:state[keys]}):state,
 set:async value=>{if(failure)throw new Error('Unavailable'); if(!failReadback)state={...state,...value};}
}},tabs:{query:async()=>[{url,id:1}]},permissions:{contains:async()=>true}};
w.eval(read('form.js'));w.eval(read('popup.js'));
const tick=()=>new Promise(resolve=>setTimeout(resolve,0));
const put=(key,value)=>{profile.elements[key].value=value;profile.elements[key].dispatchEvent(new w.Event('input',{bubbles:true}));};
const submit=async()=>{save.click();await tick();};
(async()=>{
 await tick();
 await submit();
 assert.match(status.textContent,/at least one/);assert.equal(status.hidden,false);
 assert.equal(status.parentElement,save.parentElement);
 put('first_name','Ada');await submit();assert.equal(save.textContent,'Saved');
 assert.match(status.textContent,/Saved for this session/);assert.equal(state.crmContact.first_name,'Ada');
 put('linkedin_url','linkedin.com/in/sample/?trk=contact#share');put('github_url','www.github.com/sample');
 await submit();
 assert.deepEqual(JSON.parse(JSON.stringify(state.crmContact)),{first_name:'Ada',
  linkedin_url:'https://linkedin.com/in/sample/',github_url:'https://github.com/sample'});
 assert.equal(save.disabled,false);
 put('github_url','https://github.com.evil.example/sample');await submit();
 assert.match(status.textContent,/valid GitHub profile/);assert.equal(state.crmContact.github_url,'https://github.com/sample');
 put('github_url','');put('email','ada-at-example');await submit();assert.match(status.textContent,/valid email/);
 put('email','ada@example.test');failure=true;await submit();
 assert.match(status.textContent,/Couldn’t save/);assert.equal(save.disabled,false);assert.equal(state.crmContact.email,undefined);
 failure=false;failReadback=true;await submit();assert.match(status.textContent,/Couldn’t save/);
 failReadback=false;await submit();assert.equal(state.crmContact.email,'ada@example.test');
 assert.equal(save.textContent,'Saved');
 w.close();console.log('Popup Save passed: one field, copied profile links, validation, write failure, readback and retry.');
})().catch(e=>{console.error(e);process.exitCode=1;});
