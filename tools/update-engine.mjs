#!/usr/bin/env node
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
const ORIGIN='https://pokecatch-online.app';
const fail=m=>{throw new Error(m)};
export function identify(boot){
  const paths=[...new Set([...boot.matchAll(/(?:https?:\/\/[^"'\s)]+)?\/(?:bundle\/)?app\.[a-f0-9]{10,64}\.js/gi)].map(m=>new URL(m[0],ORIGIN).href))];
  if(paths.length!==1)fail('boot.js must identify exactly one game bundle');
  const u=new URL(paths[0]);if(u.origin!==ORIGIN||u.search||u.hash||!/^\/(?:bundle\/)?app\.[a-f0-9]{10,64}\.js$/.test(u.pathname))fail('Unexpected game asset location');
  return {url:u.href,build:u.pathname.split('/').at(-1)};
}
export function extractEngine(bytes,build){
  const digest=createHash('sha256').update(bytes).digest('hex');if(!digest.startsWith(build.split('.')[1]))fail('SHA-256/build mismatch');
  if(bytes.length<300000||bytes.length>12000000)fail('Unexpected game asset length');
  const g=bytes.toString('utf8'),ns=/([\w$]+)\.Underground=function\(\)/.exec(g)?.[1];
  if(!ns||!g.startsWith('(function(){'))fail('Game module wrapper changed');
  const cut=g.indexOf(','+ns+'.SPRITE_BOUNDS='),start=g.indexOf(ns+'.Underground=function()'),end=g.indexOf('}}(),'+ns+'.',start);
  if(!(start>0&&end>start&&cut>end))fail('Cannot isolate simulation core');
  let core=g.slice(0,cut),module=core.slice(start,end);
  const loot=/return\{floors:([\w$]+),guards:[\w$]+,loot:([\w$]+)\(\1,[\w$]+,[\w$]+,[\w$]+\),foes:/.exec(module)?.[2];
  const pool=/guardsOf:([\w$]+)=>([\w$]+)\([\w$]+\(\1\)\)\.guard,busy:/.exec(module)?.[2];
  if(!loot||!pool||![loot,pool].every(n=>module.includes('function '+n+'('))||!/,simulate:[\w$]+$/.test(module))fail('Underground module export contract changed');
  for(const name of ['Game','Adventure','CONFIG','STORY','MegaRaid','LegendZones'])if(!core.includes(ns+'.'+name+'='))fail('Missing core module: '+name);
  const gameVersion=/title:["'][^"']*\bv(\d+\.\d+\.\d+)/.exec(g)?.[1];if(!gameVersion)fail('Version unavailable in changelog');
  core=core.slice(0,end)+',mqLoot:'+loot+',mqPools:'+pool+core.slice(end);
  return {core:core+';__pccEnv.ns='+ns+';})();',gameVersion,ns,digest};
}
export function adapt(script,meta,asset,build){
  const old=/const ENGINE_BUILD='(app\.[a-f0-9]+\.js)'/.exec(script)?.[1];if(!old)fail('ENGINE_BUILD marker missing');
  const ver=/^\/\/ @version\s+(\d+)\.(\d+)\.(\d+)\s*$/m.exec(script);if(!ver)fail('Unexpected version format');
  const version=ver[0].trim().split(/\s+/).at(-1);if(!meta.includes('// @version      '+version)||!script.includes("const MQ_VERSION='"+version+"'"))fail('Version fields disagree');
  if(old===build)return null;
  const next=[ver[1],ver[2],String(Number(ver[3])+1)].join('.');
  const header=script.indexOf('function bundledEngine('),start=script.indexOf('\n(function(){',header),end=script.indexOf('\n}',start);
  if(!(header>0&&start>header&&end>start))fail('Embedded function marker missing');
  let out=script.slice(0,start)+'\n'+asset.core+script.slice(end);
  out=out.replace("const ENGINE_BUILD='"+old+"'","const ENGINE_BUILD='"+build+"'")
    .replace(/^\/\/ @version\s+\d+\.\d+\.\d+\s*$/m,'// @version      '+next)
    .replace("const MQ_VERSION='"+version+"'","const MQ_VERSION='"+next+"'")
    .replace(/内置 \d+\.\d+\.\d+/g,'内置 '+asset.gameVersion)
    .replace(/^\/\/ PokeCatch \d+\.\d+\.\d+ \(app\.[a-f0-9]+\.js\), cut before \w+\.SPRITE_BOUNDS\. Shared by offline and underground\.$/m,'// PokeCatch '+asset.gameVersion+' ('+build+'), cut before '+asset.ns+'.SPRITE_BOUNDS. Shared by offline and underground.');
  if(!out.includes('// @grant        none')||!out.includes("const ENGINE_BUILD='"+build+"'"))fail('Permission or build marker changed');
  // Do not advance BUILD (static Mega rules / queue semantics) without review.
  return {script:out,meta:meta.replace('// @version      '+version,'// @version      '+next),version:next,build};
}
async function fetchBounded(url,limit){const r=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(30000)});if(!r.ok)fail('HTTP '+r.status);const b=Buffer.from(await r.arrayBuffer());if(b.length>limit)fail('Response too large');return b;}
async function main(){
  const root=resolve(process.argv[2]||'.');const read=p=>readFile(resolve(root,p),'utf8');const script=await read('mega_query.user.js'),meta=await read('mega_query.meta.js');
  const boot=process.env.MQ_BOOT_FIXTURE?await readFile(process.env.MQ_BOOT_FIXTURE):await fetchBounded(ORIGIN+'/boot.js',1000000);
  const {url,build}=identify(boot.toString('utf8'));
  if(script.includes("const ENGINE_BUILD='"+build+"'")){console.log('Already current: '+build);return;}
  const bytes=process.env.MQ_GAME_FIXTURE?await readFile(process.env.MQ_GAME_FIXTURE):await fetchBounded(url,12000000);
  const asset=extractEngine(bytes,build),candidate=adapt(script,meta,asset,build);if(!candidate)return;
  await writeFile(resolve(root,'mega_query.user.js'),candidate.script);await writeFile(resolve(root,'mega_query.meta.js'),candidate.meta);
  console.log('Candidate '+candidate.version+' '+build+' sha256='+asset.digest+' (regression tests required before publish)');
}
if(import.meta.url===pathToFileURL(resolve(process.argv[1])).href)main().catch(e=>{console.error(e);process.exitCode=1;});
