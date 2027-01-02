/* Synthetic offline regression: no personal saves and no real game requests. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const {Worker:NodeWorker}=require('node:worker_threads');
const root=path.resolve(process.argv[2]||path.join(__dirname,'..'));
const source=fs.readFileSync(path.join(root,'mega_query.user.js'),'utf8'),meta=fs.readFileSync(path.join(root,'mega_query.meta.js'),'utf8');
const engine=/const ENGINE_BUILD='(app\.[a-f0-9]+\.js)'/.exec(source)?.[1];assert.ok(engine);const version=/^\/\/ @version\s+(\S+)/m.exec(source)[1];assert.equal(/^\/\/ @version\s+(\S+)/m.exec(meta)[1],version);assert.match(source,/\/\/ @grant\s+none\b/);
const origin='https://pokecatch-online.app',now=Date.UTC(2026,11,28,10);
const entry=`return {runUGJob,ENGINE_BUILD,BUILD,undergroundWorker,UG_ENV_NAMES,bundledEngine,mqUpdateButton};\n`;
function scope({worker='none',build=engine,probe=false,targetCase=null}={}){
  const store={getItem:()=>null,setItem(){},removeItem(){}};const blobs=new Map;let i=0;
  class U extends URL {static createObjectURL(blob){const url='blob:mock'+(++i);blobs.set(url,blob);return url;}static revokeObjectURL(url){blobs.delete(url);}}
  class LiveWorker{constructor(url){const blob=blobs.get(url);this.q=[];blob.text().then(code=>{if(this.terminated)return;this.w=new NodeWorker(`const {parentPort}=require('worker_threads');globalThis.self=globalThis;self.addEventListener=()=>{};self.postMessage=m=>parentPort.postMessage(m);parentPort.on('message',data=>self.onmessage({data}));\n`+code,{eval:true});this.w.on('message',d=>this.onmessage?.({data:d}));this.w.on('error',e=>this.onerror?.(e));for(const d of this.q)this.w.postMessage(d);});}postMessage(d){if(this.w)this.w.postMessage(d);else this.q.push(d);}terminate(){this.terminated=true;this.w?.terminate();}}
  class ErrorWorker{constructor(){setTimeout(()=>this.onerror?.({preventDefault(){}}),0);}postMessage(){}terminate(){}}
  const ctx={console,location:{origin,href:origin+'/',pathname:'/'},localStorage:store,sessionStorage:store,document:{querySelector:()=>null,querySelectorAll:()=>[],scripts:[{src:origin+'/bundle/'+build}],body:{classList:{contains:()=>false}},hidden:false},performance:{now:()=>performance.now(),getEntriesByType:()=>[]},URL:U,Blob,TextEncoder,TextDecoder,crypto:globalThis.crypto,AbortController,structuredClone,queueMicrotask,atob,btoa,setTimeout,clearTimeout,setInterval,clearInterval,Worker:worker==='none'?undefined:worker==='error'?ErrorWorker:LiveWorker};ctx.window=ctx;ctx.self=ctx;
  let text=source.replace(/\/\/ MQ-TEST-ENTRY[\s\S]*?(?=\/\/ PokeCatch \d)/,entry);
  if(probe){const marker="emit({kind:'ready'});";assert.ok(text.includes(marker));text=text.replace(marker,`return emit({kind:'result',value:await (async()=>{load({},now);const v=G.S;v.trainer={since:1700000000000,id:2,name:'Test'};v.mons=[150,249,384,483,484,487].map((id,i)=>({...G.makeMon(id,100,{shiny:false}),rank:5,uid:'m'+i,reg:'sinnoh'}));v.team=['m0','m1','m2'];v.wildN=1234;v.lastTick=now;A.ensure();v.adv.badges=ns.STORY.CHAPTERS.flatMap(d=>d.steps).map(x=>x.badge).filter(Boolean);v.adv.unlocked=ns.STORY.CHAPTERS.length-1;v.under={extra:2,n:18,day:UG.dayKey(now),sent:8,slots:[],used:{},next:['crystal','dark','ancient']};if(typeof UG.mqLoot!=='function'||typeof UG.mqPools!=='function')throw Error('No exact underground serial support');if(typeof ns.FriendLend?.keep!=='function')throw Error('Friend lending adapter missing');const original=JSON.parse(JSON.stringify(v));let converted=false;for(let i=0;i<12&&!converted;i++){const c={...G.makeMon(181,100,{shiny:true}),uid:'ampharos-'+i,reg:'johto',rank:5};converted=!!G.receive(c,{home:'johto',room:true,caught:true}).dup;}if(!converted)throw Error('Shiny Ampharos duplicate conversion contract changed');return original;})()});`);}
  if(targetCase){
    // Feed the game's yielded summary shape into the real offlineRun collector,
    // exercising a shiny Ampharos raid. Completion alone is not capture proof.
    const start="  const z=G.S.adv?.zone,r=G.S.adv?.event,raid=r?.raid?r:null;";
    assert.ok(text.includes(start));
    text=text.replace(start,"  G.S.adv.zone=null;G.S.adv.event={raid:true,id:181};\n"+start);
    const marker="const sim=A.offline(span),s=sim?.sum;";
    assert.ok(text.includes(marker));
    text=text.replace(marker,`const sim=(()=>{let n=0;return {done:false,progress:0,sum:{captures:[],battles:0,steps:0},run(){n++;this.progress=n===1?.25:1;this.done=n>1;if(n===1){this.sum.raid=${JSON.stringify(targetCase.summary)};if(${!!targetCase.capture})this.sum.captures.push({id:181,shiny:true,where:'raid'});this.sum.battles++;this.sum.steps++;G.S.adv.event=null;}}};})(),s=sim.sum;`);
  }
  return vm.runInNewContext(text,ctx);
}
function job(api,kind,save,opts){return new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('timeout '+kind)),60000);const port={postMessage(d){if(d.kind==='error'||d.kind==='result'){clearTimeout(timer);resolve(d)}}};api.undergroundWorker(api.bundledEngine,api.UG_ENV_NAMES,port);port.onmessage({data:{kind,save,now,opts,build:engine,friends:[],friendsKnown:false}});});}
function route(api,save,kind='offline',mode='full'){return new Promise((resolve,reject)=>{const notes=[];const t=setTimeout(()=>reject(Error('timeout '+kind)),60000);api.runUGJob(kind,save,kind==='offline'?{minutes:15,mode,rawSave:JSON.stringify(save),dayfileRaw:'',friends:[]}: {},m=>{if(m.kind==='note')notes.push(m.text);if(m.kind==='result'||m.kind==='error'){clearTimeout(t);resolve({m,notes})}});});}
(async()=>{
  const fixture=await job(scope({probe:true}),'fixture',{},{});assert.equal(fixture.kind,'result',fixture.message);const save=JSON.parse(JSON.stringify(fixture.value));assert.equal(save.team.length,3);
  const base=await route(scope(),save);assert.equal(base.m.kind,'result',base.m.message);assert.equal(base.m.value.span,900000);assert.ok(base.m.value.battles>=0);assert.match(base.m.label,/兼容模式/);
  const blocked=await route(scope({worker:'error'}),save);assert.equal(blocked.m.kind,'result',blocked.m.message);assert.match(blocked.m.label,/兼容模式/);assert.equal(blocked.m.value.span,900000);
  const worker=await route(scope({worker:'normal'}),save);assert.equal(worker.m.kind,'result',worker.m.message);assert.doesNotMatch(worker.m.label,/兼容模式/);assert.equal(worker.m.value.span,900000);
  const unknown=await route(scope({build:'app.0123456789.js'}),save);assert.equal(unknown.m.kind,'error');assert.match(unknown.m.message,/不匹配/);
  const dup=await route(scope({targetCase:{summary:{id:181,caught:true,dup:true,shiny:true,level:100}}}),save);
  assert.equal(dup.m.kind,'result',dup.m.message);assert.equal(dup.m.value.captures,0);
  assert.equal(dup.m.value.events.length,1);assert.equal(dup.m.value.events[0].at,225000);assert.equal(dup.m.value.events[0].duplicate,true);assert.equal(dup.m.value.events[0].match,true);assert.equal(dup.m.value.events[0].shiny,true);
  const early=await route(scope({targetCase:{summary:{id:181,caught:true,dup:true,shiny:true,level:100}}}),save,'offline','legend');
  assert.equal(early.m.value.early,true);assert.equal(early.m.value.at,225000);assert.equal(early.m.value.events[0].at,225000);
  const closed=await route(scope({targetCase:{summary:{id:181,caught:true}}}),save);
  assert.equal(closed.m.kind,'result',closed.m.message);assert.equal(closed.m.value.zoneDone,true);assert.equal(closed.m.value.events.length,0);
  const ordinary=await route(scope({targetCase:{summary:{id:181,caught:true,dup:false,shiny:true,level:100},capture:true}}),save);
  assert.equal(ordinary.m.value.events.length,1);assert.equal(ordinary.m.value.captures,1);assert.equal(ordinary.m.value.events[0].at,225000);assert.ok(!ordinary.m.value.events[0].duplicate);
  const under=await route(scope(),save,'inspect');assert.equal(under.m.kind,'result',under.m.message);assert.ok(under.m.value.perDay>0);assert.ok(Array.isArray(under.m.value.starts));
  const api=scope(),nodes=[];const el=(tag,txt)=>({tag,textContent:txt,style:{},append(...x){this.children=x},addEventListener(){}});const sync=api.mqUpdateButton({insertBefore:r=>nodes.push(r)},null,el);const link=nodes[0].children[1];sync(engine);assert.equal(link.textContent,'检查更新');sync('app.0123456789.js');assert.equal(link.textContent,'引擎待更新');sync(engine);assert.equal(link.textContent,'检查更新');
  console.log('PASS target completion / duplicate capture timestamp / synthetic fixture / worker / worker blocked / no Worker / unknown build rejection / underground / updater UI',engine,version);
})().catch(e=>{console.error(e);process.exitCode=1});
