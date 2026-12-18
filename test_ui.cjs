// Dependency-free UI workflow test; exercises the shipped script, not a copy.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync('index.html','utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.events={};this.attributes={};this.style={};this.files=[];this.hidden=false;this.checked=false;this.value='';this.textContent='';}
  addEventListener(type,fn){this.events[type]=fn}
  dispatchEvent(event){return this.events[event.type]?.(event)}
  append(child){this.children.push(child)}
  prepend(child){this.children.unshift(child)}
  replaceChildren(){this.children=[];this.textContent=''}
  hasChildNodes(){return this.children.length>0}
  setAttribute(k,v){this.attributes[k]=v}
  focus(){}
  scrollIntoView(){}
  remove(){}
}
const nodes=new Map([...html.matchAll(/\bid="([^"]+)"/g)].map(x=>[x[1],new Element(x[1])]));
const document={getElementById:id=>nodes.get(id),createElement:tag=>new Element(tag)};
const responses={
 '/api/review':{note:'This demo uses a synthetic profile.',coverage:[{skill:'Python',required:true,evidence_ids:['sample']}],required_coverage:{checked:1,supported:1},resume_points:[{text:'Built a test API.'}],submitted:false},
 '/api/tracker':{postings:[]}
};
const calls=[];
const runtime={document,fetch:async (url,opts)=>{calls.push([url,opts]);return {ok:true,json:async()=>responses[url]};},Event:class{constructor(type){this.type=type}},setTimeout};
vm.runInNewContext(script,runtime);
const el=id=>nodes.get(id);
function text(node){return [node.textContent,...node.children.map(text)].join(' ');}
(async()=>{
 assert.match(text(el('outreach-panel')),/Recruiter outreach/);
 el('profile').value='private.json';
 for(const id of ['recruiter-lookup','ai-tailor','integrate','eligibility'])el(id).checked=true;
 await el('demo-button').dispatchEvent({type:'click'});
 assert.equal(el('profile').value,'');
 for(const id of ['recruiter-lookup','ai-tailor','integrate','eligibility'])assert.equal(el(id).checked,false);
 assert.equal(el('company').value,'Example Company');
 assert.match(el('jd').value,/Required: Python/);
 await el('review').dispatchEvent({type:'submit',preventDefault(){}});
 assert.equal(calls[0][0],'/api/review');
 const body=JSON.parse(calls[0][1].body);
 assert.equal(body.ai_tailor,false);
 assert.equal(body.lookup_recruiters,false);
 assert.match(text(el('result')),/Nothing submitted/);
 await el('tracker-tab').onclick();
 assert.equal(el('tracker-tab').attributes['aria-pressed'],'true');
 assert.match(text(el('tracker-panel')),/No tracked postings yet/);
 await el('outreach-tab').onclick();
 assert.equal(el('tracker-panel').hidden,true);
 console.log('JobPilot UI smoke test passed: sample, review, tracker and outreach navigation.');
})().catch(error=>{console.error(error);process.exitCode=1;});
