// Runs only inside Playwright's isolated fake game origin. No game API, network or real save.
const mq = window.mqTest;
const now = Date.UTC(2026,11,28,10);
const saveKey = 'gachamon-save-v1';
const putSave = s => localStorage.setItem(saveKey,JSON.stringify(s));
function runJob(kind,save,opts={},probe='',source=null){
  // Inject probes only into this disposable worker to compare with the actual game rules.
  let code=mq.compileUGWorker(source);
  if(probe){
    const marker="emit({kind:'ready'});";
    if(!code.includes(marker)) throw Error('Worker probe location changed');
    code=code.replace(marker,()=>`return emit({kind:'result',value:await (async()=>{${probe}})()});`);
  }
  const url=URL.createObjectURL(new Blob([code],{type:'text/javascript'}));
  const worker=new Worker(url);
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>finish(reject,Error('Worker timeout')),90000);
    function finish(fn,value){
      clearTimeout(timer);worker.terminate();URL.revokeObjectURL(url);fn(value);
    }
    worker.onerror=e=>finish(reject,Error(e.message));
    worker.onmessage=({data:d})=>{
      if(d.kind==='result')finish(resolve,d.value);
      if(d.kind==='error')finish(reject,Error(d.message));
    };
    worker.postMessage({kind,save,now,opts,build:mq.ENGINE_BUILD,friends:opts.friends||[]});
  });
}
async function fixture(){
  return runJob('fixture',{}, {},`
    load({},now);
    const v=G.S;
    v.trainer={since:1700000000000,id:2,name:'Test'};
    v.mons=[150,249,384,483,484,487].map((id,i)=>({
      ...G.makeMon(id,100,{shiny:false}),rank:5,uid:'m'+i,reg:'sinnoh'
    }));
    v.team=['m0','m1','m2'];v.wildN=1234;v.lastTick=now;A.ensure();
    v.adv.badges=ns.STORY.CHAPTERS.flatMap(d=>d.steps).map(x=>x.badge).filter(Boolean);
    v.adv.unlocked=ns.STORY.CHAPTERS.length-1;
    v.under={extra:2,n:18,day:UG.dayKey(now),sent:8,slots:[],used:{},next:['crystal','dark','ancient']};
    return v;
  `);
}
function trip(n,theme='crystal'){
  return {id:'trip'+n,start:now-100000+n,end:now+90000+n,bay:0,theme,from:1,
    team:['a'+n,'b'+n,'c'+n],mons:[],res:{floors:1,at:[15],loot:[[{k:'geode',t:3}]]}};
}
