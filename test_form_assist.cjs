const assert=require('node:assert/strict');
const {postingIdentity,validatedPacket,fillApproved}=require('./browser-assist/form.js');
const url='https://job-boards.greenhouse.io/example/jobs/42';
const input={kind:'jobpilot-form-assist-v1',board:'example',id:42,url,answers:{first_name:'Example',email:'test@example.com'}};
assert.deepEqual(postingIdentity(url),{board:'example',id:'42'});
assert.equal(postingIdentity('https://example.com/jobs/42'),null);
assert.equal(postingIdentity('https://fake.greenhouse.io/example/jobs/42'),null);
assert.throws(()=>validatedPacket({...input,id:43}));
assert.throws(()=>validatedPacket({...input,answers:{consent:'yes'}}));
const plan=validatedPacket(input);
class Input{
 constructor(v){this._value=v;this.tagName='INPUT';this.type='text';this.events=[];}
 get value(){return this._value;} set value(v){this._value=v;}
 getClientRects(){return [{}];} closest(){return {};}
 dispatchEvent(e){this.events.push(e.type);}
}
const first=new Input(''),email=new Input('existing@example.com');
global.HTMLInputElement=Input;
global.document={querySelectorAll:s=>s.includes('#first_name')?[first]:[email]};
global.location={href:url.replace('/42','/43')};
assert.match(fillApproved(plan.destination,plan.answers).error,/exact employer posting/);
global.location={href:url};const result=fillApproved(plan.destination,plan.answers);
assert.equal(first.value,'Example');
assert.deepEqual(first.events,['input','change']);
assert.equal(email.value,'existing@example.com');
assert.deepEqual(result.rows.map(r=>r.status),['filled','left_existing_value']);
assert.equal(result.submitted,false);
console.log('Form Assist tests passed: precise origin and posting checks, safe fields only, no overwrite or submit.');
