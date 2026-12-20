const assert=require('node:assert/strict');
const {postingIdentity,same,validatedPacket,approvedAnswers}=require('./browser-assist/form.js');
const url='https://job-boards.greenhouse.io/example/jobs/42';
const packet={kind:'jobpilot-form-assist-v1',board:'example',id:42,url,answers:{first_name:'Example',email:'test@example.com'}};
assert.deepEqual(postingIdentity(url),{board:'example',id:'42'});
for(const bad of ['https://example.com/jobs/42','https://fake.greenhouse.io/example/jobs/42',
 'https://job-boards.greenhouse.io.evil.example/example/jobs/42','https://user@job-boards.greenhouse.io/example/jobs/42',
 'https://job-boards.greenhouse.io:8080/example/jobs/42','invalid'])assert.equal(postingIdentity(bad),null);
assert.equal(same(postingIdentity(url),postingIdentity(url.replace('42','43'))),false);
assert.throws(()=>validatedPacket({...packet,id:43}));
for(const field of ['consent','eligibility','ctc','notice_period','__proto__'])assert.throws(()=>approvedAnswers(JSON.parse('{"'+field+'":"yes"}')));
assert.throws(()=>approvedAnswers({github_url:'javascript:alert(1)'}));
assert.throws(()=>approvedAnswers({linkedin_url:'https://linkedin.com.evil.example/in/test'}));
assert.throws(()=>approvedAnswers({github_url:'https://user@github.com/test'}));
assert.deepEqual(approvedAnswers({github_url:'https://github.com/test',linkedin_url:'https://www.linkedin.com/in/test/',email:'',first_name:' Example '}),
 {github_url:'https://github.com/test',linkedin_url:'https://www.linkedin.com/in/test/',first_name:'Example'});
assert.deepEqual(validatedPacket(packet).answers,packet.answers);
const manifest=require('./browser-assist/manifest.json');
assert(!Object.hasOwn(manifest,'host_permissions'));
assert.deepEqual(manifest.optional_host_permissions.sort(),['https://boards.greenhouse.io/*','https://job-boards.greenhouse.io/*']);
assert(!manifest.permissions.includes('tabs'));
console.log('Form Assist schema, identity and permission tests passed.');
