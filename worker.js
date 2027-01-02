// Runs the Python rules of Verse Pro in the background of the page.
const PY='https://cdn.jsdelivr.net/pyodide/v0.28.3/full/';let py,info,ready=false,wait=[];
const say=m=>postMessage({text:JSON.stringify(m),all:false}),step=t=>say({status:{text:t,ok:true}});
const get=async u=>{for(let i=0;;i++)try{const r=await fetch(u);if(!r.ok)throw Error(r.status);return r}catch(e){if(i>2)throw Error('This could not be loaded. Check the internet connection and open the page again.');await new Promise(r=>setTimeout(r,800*2**i))}};
async function need(v){if(!v||py.has(v)||!info.versions.some(x=>x.id===v&&x.file))return;step('Loading the Bible text…');try{py.load(v,new Uint8Array(await file(v)))}finally{delete files[v]}}
// everything is asked for at the same time, before the page even says what it needs
const eng=import(PY+'pyodide.mjs').then(m=>m.loadPyodide({indexURL:PY})),zip=get('python.zip').then(r=>r.arrayBuffer()),list=get('bible/index.json').then(r=>r.json());for(const x of[eng,zip,list])x.catch(()=>{});
const files={},file=v=>files[v]||=get(info.versions.find(x=>x.id===v).file).then(r=>r.arrayBuffer());
async function start(saved,own){
  step('Loading Verse Pro. The first time takes up to a minute…');info=await list;const s0=JSON.parse(saved||'{}');for(const v of[s0.primary||'tam2017',s0.secondary??'eng-kjv2006'])if(info.versions.some(x=>x.id===v))file(v).catch(()=>{});
  const P=await eng;P.unpackArchive(await zip,'zip');
  py=P.pyimport('online');py.post=(text,all)=>postMessage({text,all});const use=JSON.parse(py.start(JSON.stringify(info),saved||''));
  if(own)try{py.own(own.text,own.name)}catch{}
  // the own Bible is known only now, so its choice is put back here
  const s=JSON.parse(saved||'{}');for(const k of['primary','secondary'])if(own&&s[k]==='own'&&py.has('own'))py.app.s.set(k,'own');
  for(const v of[py.app.s.get('primary'),py.app.s.get('secondary')])await need(v);
  ready=true;py.status('Ready',true,false);py.first();P.loadPackage('numpy',{messageCallback(){}}).then(()=>py.quotes()).catch(()=>{});for(const m of wait.splice(0))await on(m)}
async function on(m){
  if(m.start)return start(m.start.saved,m.start.own).catch(e=>say({status:{text:String(e.message||e).trim().split('\n').pop().slice(0,160),ok:false}}));
  if(!ready)return wait.push(m);
  if(m.heard)py.heard(...m.heard);else if(m.lane)py.lane(...m.lane);else if(m.tick)py.tick();else if(m.places)py.places(m.places);else if(m.status)py.status(...m.status);
  else if(m.own){try{py.own(m.own.text,m.own.name);postMessage({owned:m.own});await py.command(JSON.stringify({do:'set',values:{primary:'own'}}));py.first()}catch(e){say({error:String(e.message).trim().split('\n').pop().replace(/^\w+Error: /,'')})}}
  else if(m.cmd){const c=JSON.parse(m.cmd);if(c.do==='set'&&(c.values.primary||c.values.secondary)){try{await need(c.values.primary);await need(c.values.secondary)}catch(e){return say({error:e.message})}py.status(py.app.listener.run?'Listening':'Ready',true,py.app.listener.run)}await py.command(m.cmd)}}
let q=Promise.resolve();onmessage=e=>{q=q.then(()=>on(e.data)).catch(x=>say({error:String(x.message||x).slice(-160)}))};
