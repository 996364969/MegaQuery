/* Offline flow regression, Node only; no network, actual save, or browser APIs. */
const fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'..','mega_query.user.js'),'utf8');
(async()=>{

const checks=[];function check(name,condition){if(!condition)throw Error(name);checks.push(name);}
const i=source.indexOf('    function switchPage(key)'),j=source.indexOf("\n    const heading=",i);
const tabFns=source.slice(i,j),tabInit=source.match(/let current=pendingForecast\?'offline':'mega',gameTab='mega',lastMode='',[^\n]+/)[0];
const makeTabs=(initial,pendingForecast=false)=>new Function("initial","pendingForecast",
 "let state=initial,farmEpoch=0,landing=!!pendingForecast;const farmMessage={hidden:false},offlineUI={isLanding:()=>landing},underUI={refresh(){}},mqGameState=()=>state,renderTabs=()=>{},refresh=()=>{};"+tabInit+"\n"+tabFns+"\nreturn {sync:()=>syncPageMode(),switch:key=>switchPage(key),set:v=>{state=v;syncPageMode()},landing:v=>landing=v,current:()=>current};")(initial,pendingForecast);
let t=makeTabs('running');t.sync();t.switch('offline');t.set('title');t.set('unknown');t.set('running');check('游戏内离线页不会成为登录后的默认页',t.current()==='mega');
t=makeTabs('running');t.sync();t.switch('under');t.switch('offline');t.set('title');t.set('running');check('返回游戏恢复此前普通地下通道 Tab',t.current()==='under');
t=makeTabs('title');t.sync();check('登录首页默认离线预测',t.current()==='offline');t.set('running');check('进入游戏切回 Mega',t.current()==='mega');t.switch('offline');t.sync();check('游戏中主动切离线预测不被强制切走',t.current()==='offline');t.set('unknown');t.set('running');check('游戏中短暂状态变化不干扰选页',t.current()==='offline');
t=makeTabs('running',true);t.sync();check('退出交接加载中仍显示离线页',t.current()==='offline');t.set('unknown');t.set('title');t.landing(false);t.set('running');check('交接后的首页进游戏恢复 Mega',t.current()==='mega');
t=makeTabs('title');t.sync();t.switch('under');t.set('running');check('在首页主动选择普通 Tab 后保留选择',t.current()==='under');
const start=source.indexOf('// Offline forecast controller'),end=source.indexOf('// 取自本版游戏图鉴',start),controller=source.slice(start,end);
const pre=[
"let fakeNow=1700000000000,state='title',gameSource=['app.a1d85fb417.js','https://pokecatch-online.app/bundle/app.a1d85fb417.js'],other=false,friendRoster=null,keptRoster=null,friendReads=0;",
"const localStorage=makeStore(),sessionStorage=makeStore(),events={},intervals=[],timeouts=[],jobs=[],notifications=[];",
"function makeStore(){const m=new Map();return {getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,String(v)),removeItem:k=>m.delete(k),m}}",
"class FakeDate extends globalThis.Date{static now(){return fakeNow}} const Date=FakeDate;",
"class URL{constructor(s,b){const all=s.startsWith('https://')?s:(b||'https://pokecatch-online.app').replace(/\\/$/,'')+'/'+s.replace(/^\\//,'');const m=all.match(/^(https:\\/\\/[^/]+)(\\/[^?#]*)?/);if(!m)throw Error('url');this.origin=m[1];this.pathname=m[2]||'/';this.href=all;}}",
"const title={style:{pointerEvents:'auto'},hidden:false,querySelector(){return {disabled:false,hidden:false}}};",
"class Elem{constructor(tag){this.tagName=tag;this.children=[];this.style={};this.hidden=false;this.value='';this.textContent='';this.attributes={};}append(...x){this.children.push(...x)}replaceChildren(...x){this.children=x}setAttribute(k,v){this.attributes[k]=v}addEventListener(k,f){this['on'+k]=f}click(){this.onclick?.()}}",
"const body={classList:{contains:k=>k==='titled'?state==='title':k==='launching'?state==='unknown':false}};",
"const document={body,querySelector(sel){if(sel==='.title-fx')return state==='title'?title:null;if(sel.includes('screen-'))return state==='running'?{}:null;return null},createElement:t=>new Elem(t),addEventListener:(k,f)=>events[k]=f,removeEventListener(){}};",
"const locations=[];const location={origin:'https://pokecatch-online.app',pathname:'/',search:'',hash:'',reload:()=>locations.push('reload'),replace:x=>locations.push(x),assign:x=>locations.push(x)};",
"const window={addEventListener:(k,f)=>events[k]=f,removeEventListener(){}};",
"const navigator={locks:{query:async()=>({held:other?[{name:'mq:active-game:316'}]:[]})}};",
"const mqSync={pending:0,revision:0},MQ_VERSION='3.26.1',ID='panel',DATA={catalog:[]};",
"const wildSpeciesName=id=>'精灵'+id,ugName=m=>'精灵'+m.id,list=v=>Array.isArray(v)?v:[],mqFriends=()=>friendRoster,mqReadKept=()=>{friendReads++;if(keptRoster!==null)friendRoster=keptRoster},mqFriendStorage='pokecatch-cloud-friends',worldSnapshot=()=>null,hash=x=>{let h=2166136261;for(const c of x)h=Math.imul(h^c.charCodeAt(0),16777619);return h>>>0};",
"function readSave(raw){const s=JSON.parse(raw);if(!s||!s.mons)throw Error('invalid');return s}",
"const mqTrainerKey=s=>JSON.stringify([s.trainer.id,s.trainer.since]),mqCloudOwner=()=>localStorage.getItem('account')||'';",
"function gameSources(){return gameSource?[gameSource]:[]}",
"function setInterval(f){intervals.push(f);return intervals.length} function clearInterval(){} function setTimeout(f){timeouts.push(f);return timeouts.length} function queueMicrotask(f){notifications.push(f)}",
"function runUGJob(kind,save,opts,callback){const job={kind,save,opts,callback,source:mqGameSource(),stopped:false};jobs.push(job);return ()=>job.stopped=true;}",
"function returnClock(ms){return String(ms)}",
"function returnPlan(tick,span,r){if(r.at>span)return null;return {at:tick+r.at+180000,deadline:r.until||Infinity,time:String(tick+r.at+180000)}}",
"function returnLeft(plan,now){return now>=plan.deadline?'捕获窗口已结束':now>=plan.at?'已到建议上线时间':'还剩 '+Math.ceil((plan.at-now)/1000)}"
].join('\n');
const post=[
"function newSave(tick=fakeNow,id=1){localStorage.setItem(MQ_SAVE,JSON.stringify({trainer:{id,since:2},mons:[{id:1,uid:'a'}],team:['a'],lastTick:tick,adv:{chapter:1}}));}",
"function mount(pending=null){const host=new Elem('root'),ui=createAwayPage(host,pending,()=>{});const root=host.children[0],form=root.children[2],button=form.children[1].children[0];return {host,ui,button};}",
"function result(j,events=[{id:150,special:true,shiny:true,at:60000,match:true}]){return {kind:'result',label:'内置 0.6.354',value:{tick:j.save.lastTick,events,ordinary:[],captures:events.length,at:60000,battles:123,steps:123,items:0,money:0,until:0}};}",
"async function advance(ms=1000){fakeNow+=ms;for(const x of intervals)await x();await Promise.resolve();await Promise.resolve();while(notifications.length)notifications.shift()();}",
"async function finish(j,ev){j.callback(result(j,ev));await Promise.resolve();await Promise.resolve();while(notifications.length)notifications.shift()();}",
"async function drain(){while(timeouts.length)timeouts.shift()();await Promise.resolve();await Promise.resolve()}",
"return {mount,newSave,advance,finish,drain,locations,jobs,localStorage,sessionStorage,mqSync,setState:v=>state=v,setOther:v=>other=v,setSource:v=>gameSource=v,setFriends:v=>friendRoster=v,setKept:v=>keptRoster=v,friendReads:()=>friendReads,now:()=>fakeNow,pending:mqPendingForecast};"
].join('\n');
const make=()=>new Function(pre+'\n'+controller+'\n'+post)();
const step=async(t,n=4)=>{for(let i=0;i<n;i++)await t.advance()};
const KEY='mq:away:pending:3255';
function exitGame(){const x=make();x.newSave();x.localStorage.setItem('account','user');x.setState('running');const p=x.mount();p.button.click();check('游戏内开始预测仅重载一次',x.locations.join()==='reload');return x}
function after(x,initial='running'){const n=make();n.newSave();n.setState(initial);for(const[k,v] of x.sessionStorage.m)n.sessionStorage.setItem(k,v);n.localStorage.setItem('account','user');const pending=n.pending();check('跨页面保留预测意图',!!pending);const p=n.mount(pending);return {n,p}}
let x=exitGame(),{n,p}=after(x);await n.drain();await step(n,5);p.ui.refresh();check('首页尚未显示时不误判为重新进游戏',n.jobs.length===0&&p.ui.isLanding()&&!!n.sessionStorage.getItem(KEY));
n.setState('unknown');await step(n,2);n.setState('title');n.mqSync.pending=1;await step(n,4);check('存档同步中不开始',n.jobs.length===0);n.mqSync.pending=0;n.mqSync.revision++;n.newSave(n.now());await step(n,4);check('稳定以后自动开始且只执行一次',n.jobs.length===1&&n.jobs[0].save.lastTick===n.now()-4000);await n.finish(n.jobs[0]);check('公布有效结果并清除交接意图',p.ui.sidebar().includes('精灵150')&&!n.sessionStorage.getItem(KEY));
x=exitGame();({n,p}=after(x));await n.drain();await step(n,2);p.ui.stop();const next=after(n,'title');await next.n.drain();await step(next.n,4);check('首页二次刷新仍可接续',next.n.jobs.length===1);await next.n.finish(next.n.jobs[0]);
x=exitGame();({n,p}=after(x,'title'));n.localStorage.removeItem('account');await n.drain();await step(n,6);check('账号暂未同步不误取消',n.jobs.length===0&&!!n.sessionStorage.getItem(KEY));n.localStorage.setItem('account','user');await step(n,4);check('账号恢复后自动启动',n.jobs.length===1);n.newSave(n.now());await n.finish(n.jobs[0]);check('旧存档的回调不展示收益',!p.ui.sidebar().includes('精灵150'));await step(n,4);check('新存档继续预测',n.jobs.length===2);await n.finish(n.jobs[1]);
x=exitGame();({n,p}=after(x,'title'));await n.drain();n.newSave(n.now(),99);await step(n,4);check('稳定后实际换号取消交接',n.jobs.length===0&&!n.sessionStorage.getItem(KEY));
x=exitGame();({n,p}=after(x));await n.drain();p.button.click();n.setState('title');await step(n,5);check('用户取消后不自动算',n.jobs.length===0&&!n.sessionStorage.getItem(KEY));
x=make();x.newSave();p=x.mount();await step(x,4);check('首页不点击不自动运行',x.jobs.length===0);p.button.click();await step(x,4);check('手动首页预测不跳转',x.jobs.length===1&&x.locations.length===0);

await x.finish(x.jobs[0]);const ck='mq:away:result:3261',record=x.localStorage.getItem(ck);check('新版本生成带输入指纹的结果缓存',!!record);
let same=make();same.newSave();same.localStorage.setItem(ck,record);let samePanel=same.mount();check('完全相同的存档及输入复用缓存',samePanel.ui.sidebar().includes('精灵150'));
let changed=make();changed.newSave();let different=JSON.parse(changed.localStorage.getItem('gachamon-save-v1'));different.mons.push({id:2,uid:'b'});different.team=['b'];changed.localStorage.setItem('gachamon-save-v1',JSON.stringify(different));changed.localStorage.setItem(ck,record);const changedPanel=changed.mount();check('时间戳相同但队伍变更不复用旧收益',!changedPanel.ui.sidebar().includes('精灵150'));changedPanel.button.click();await step(changed,4);check('同时间戳不同真实存档重新计算',changed.jobs.length===1);
let daily=make();daily.newSave();daily.localStorage.setItem(ck,record);daily.localStorage.setItem('pokecatch.dayfile',JSON.stringify({v:1,day:'2026-12-29',mega:{week:'w',boss:150}}));const dp=daily.mount();check('dayfile改变使旧缓存无效',!dp.ui.sidebar().includes('精灵150'));dp.button.click();await step(daily,4);check('活动数据变更触发新预测',daily.jobs.length===1);
daily.localStorage.setItem('pokecatch.dayfile',JSON.stringify({v:1,day:'2026-12-29',mega:{week:'w',boss:249}}));await daily.finish(daily.jobs[0]);check('活动变化后的旧回调不显示收益',!dp.ui.sidebar().includes('精灵150'));await step(daily,4);check('活动数据变化后自动重新计算',daily.jobs.length===2);


// FriendLend is used by both offline and underground simulations. It must update
// the isolated save even when the game UI and real animation scheduler are absent.
{
  const adapter=source.slice(source.indexOf('function installLending(t)'),source.indexOf('let friendRows=[],loanPool='));
  const init=new Function('friendRows','ns',adapter+';installLending(ns);return ns.FriendLend;');
  const uid='f:friend:loan',since=1700000000000,time=Date.parse('2026-12-29T12:00:00Z');
  const loan={uid,id:637,level:100,rank:5,lent:{from:'friend',u:'loan'}};
  const S={fl:{day:'2026-12-29',fp:{friend:[0,since]},used:{},copies:{[uid]:loan},steps:{},under:{}},eventTeams:{zone:[uid]},road:[]};
  let saves=0;
  const ns={Game:{S,time:()=>time,save:()=>{saves++},getMon:u=>S.fl.copies[u],DEX:{637:{name:'Test'}}},CONFIG:{FRIENDS:{LEVELS:[1,15,40,80],LOOT:[.03,.06,.1,.15]}}};
  const F=init([{uid:'friend',since,status:'accepted',pts:0,lend:[]}],ns);
  check('无 UI 好友积分结算成功',F.point('friend','test')===true&&F.total(F.friendOf('friend'))===1&&saves===1);
  check('助战获胜记录积分及借用消耗',F.step('stage',[uid])===true&&S.fl.steps.stage===1&&S.fl.used[uid]===1&&F.total(F.friendOf('friend'))===2&&S.eventTeams.zone.length===0);
  check('助战同一关卡不会重复结算',F.step('stage',[uid])===false&&F.total(F.friendOf('friend'))===2);
  check('助战地下通道结算保留积分',F.under(loan)===true&&S.fl.under.friend===1&&F.total(F.friendOf('friend'))===3);
  check('助战团战结算保留积分',F.raid(['friend'])===true&&S.fl.raid===1&&F.total(F.friendOf('friend'))===4);
  check('不存在好友不会虚增积分',F.point('unknown')===false&&saves===4);
}


/* A collapsed login screen hydrates the loan roster and renders the cached
   result on its first mount, with no click or additional simulation. */
const friend=[{uid:'friend',status:'accepted',since:1,lend:[{u:'loan',id:637,level:100}]}];
const loanSave=make();loanSave.newSave();let loanRaw=JSON.parse(loanSave.localStorage.getItem('gachamon-save-v1'));loanRaw.eventTeams={zone:['a','f:friend:loan']};loanRaw=JSON.stringify(loanRaw);
loanSave.localStorage.setItem('gachamon-save-v1',loanRaw);loanSave.localStorage.setItem('account','same');loanSave.setFriends(friend);
let loanPanel=loanSave.mount();loanPanel.button.click();await step(loanSave,4);check('助战预测成功启动',loanSave.jobs.length===1);await loanSave.finish(loanSave.jobs[0]);
const loanRecord=loanSave.localStorage.getItem(ck);check('助战预测结果已缓存',!!loanRecord);
function reopenLoan(){const r=make();r.localStorage.setItem('account','same');r.localStorage.setItem('gachamon-save-v1',loanRaw);r.localStorage.setItem(ck,loanRecord);return r;}
let fresh=reopenLoan();fresh.setKept(friend);let fp=fresh.mount();check('折叠首页首帧先读取好友快照并显示倒计时',fresh.friendReads()>0&&fp.ui.sidebar().includes('精灵150')&&fp.ui.sidebar().includes('还剩')&&fresh.jobs.length===0);
const first=fp.ui.sidebar();await step(fresh,5);check('无需展开面板，倒计时持续递减',fp.ui.sidebar()!==first&&fp.ui.sidebar().includes('精灵150')&&fresh.jobs.length===0);
fresh=reopenLoan();fp=fresh.mount();check('好友快照暂未加载时恢复同一存档已算结果',fp.ui.sidebar().includes('精灵150')&&fresh.jobs.length===0);
fresh.setFriends([{...friend[0],pts:10}]);fp.ui.refresh();check('已确认的好友数据发生变更不显示旧结果',!fp.ui.sidebar().includes('精灵150'));
fresh=reopenLoan();fp=fresh.mount();fp.button.click();await step(fresh,4);check('显示回退不允许新计算复用不完整输入的旧缓存',fresh.jobs.length===1);
fresh=reopenLoan();fresh.mqSync.pending=1;fp=fresh.mount();check('同一存档同步等待期间仍显示已算倒计时',fp.ui.sidebar().includes('精灵150')&&fresh.jobs.length===0);
fresh.newSave(fresh.now()+10);fp.ui.refresh();check('同步产生新存档立即撤下旧倒计时',!fp.ui.sidebar().includes('精灵150'));
fresh=reopenLoan();fresh.localStorage.setItem('account','another');fp=fresh.mount();check('不同账号不显示旧预测',!fp.ui.sidebar().includes('精灵150'));
fresh=reopenLoan();fresh.setSource(['app.deadbeef.js','https://pokecatch-online.app/bundle/app.deadbeef.js']);fp=fresh.mount();check('游戏引擎改变不显示旧预测',!fp.ui.sidebar().includes('精灵150'));
fresh=reopenLoan();fresh.localStorage.setItem('pokecatch.dayfile',JSON.stringify({day:'new'}));fp=fresh.mount();check('活动快照改变不显示旧预测',!fp.ui.sidebar().includes('精灵150'));


/* The actual folded-tab renderer keeps the reward and green vertical countdown
   in separate spans, including freshly restored results. */
{
  const start=source.indexOf('    function updateTab(){'),end=source.indexOf('    function refresh(force=false){',start);
  const clockStart=source.indexOf('function returnLeft(plan,now)'),clockEnd=source.indexOf('// Offline forecast controller',clockStart);
  const left=new Function(source.slice(clockStart,clockEnd)+';return returnLeft;')();
  const tab={style:{},dataset:{},children:[],setAttribute(k,v){this[k]=v},replaceChildren(...x){this.children=x}};
  const offlineUI={sidebar:()=> '★ 灵兽雷电云 · '+left({at:60000,deadline:Infinity},34000)};
  new Function('tab','offlineUI','result','el','panel','drag',source.slice(start,end)+';updateTab();')(tab,offlineUI,{shiny:{}},(tag,text,css)=>({tag,text,css}),{dataset:{megaCollapsed:'false'}},false);
  check('首页折叠条竖版主题绿倒计时格式',tab.style.writingMode==='vertical-rl'&&tab.children[0].text==='★ 灵兽雷电云 · '&&tab.children[1].text==='00:00:26后可上线'&&tab.children[1].css.includes('#126d67'));
}

for(const name of checks)console.log('PASS',name);
console.log(checks.length+' checks passed');
})().catch(e=>{console.error(e);process.exitCode=1});
