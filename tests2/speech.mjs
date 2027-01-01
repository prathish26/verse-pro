// REAL speech recognition in Chrome with computer-made voices; VerseView is SIMULATED. PW=path node tests2/speech.mjs ta|en
import{createRequire}from'node:module';import a from'node:assert/strict';import{spawn,execFileSync}from'node:child_process';import fs from'node:fs';import os from'node:os';import path from'node:path';
const{chromium}=createRequire(import.meta.url)(process.env.PW),L=process.argv[2],ids=(L==='ta'?'ta16,ta02,ta09,ta12,ta13,ta08,ta17':'en01,en02,en03,en04,en05').split(','),py='.venv/Scripts/python.exe',dir=fs.mkdtempSync(path.join(os.tmpdir(),'asc-')),wav=path.join(dir,'all.wav'),MP=L==='ta'?50740:50741,P=MP-46190;
const ends=JSON.parse(execFileSync(py,['-c',`import sys,json,numpy as n,soundfile as s
from versepro.listen import read_audio as r
o=[n.zeros(16000*4,'f4')];e={}
for i in sys.argv[2:]:
    o.append(r(f'tests/audio/{i}.wav'));e[i]=sum(map(len,o))/16000;o.append(n.zeros(int(16000*3.5),'f4'))
s.write(sys.argv[1],n.concatenate(o),16000);print(json.dumps(e))`,wav,...ids],{env:{...process.env,PYTHONUTF8:'1'}}));
const want=Object.fromEntries(JSON.parse(fs.readFileSync('tests/clips.json')).map(c=>[c[0],c[3]])),total=Math.max(...Object.values(ends))+6,env={...process.env,PYTHONUTF8:'1',CONNECT_PORT:String(P),CONNECT_SETTINGS:path.join(dir,'s.json')};
fs.writeFileSync(env.CONNECT_SETTINGS,JSON.stringify({mode:'auto',port:MP,lang:L==='ta'?'auto':'en'}));const kids=[spawn(py,['-m','tests2.mock_verseview','classic',String(MP)],{env}),spawn(py,['-m','scriptureconnect.server','--no-browser'],{env})];
const b=await chromium.launch({channel:'chrome',headless:false,ignoreDefaultArgs:['--mute-audio'],args:['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',`--use-file-for-fake-audio-capture=${wav}%noloop`,'--window-position=-2400,0']});
try{const p=await b.newPage();for(let i=0;;i++)try{await p.goto(`http://localhost:${P}/`);break}catch(e){if(i>40)throw e;await new Promise(r=>setTimeout(r,250))}
await p.waitForFunction(()=>document.querySelector('#l-link em').textContent==='Connected');await p.evaluate(()=>{const g=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=async o=>{const s=await g(o);window.T0||=Date.now()/1000;return s}});
await p.click('#b-listen');await p.waitForTimeout(total*1000);const T0=await p.evaluate(()=>T0),log=await p.evaluate(()=>new Promise(r=>{const w=new WebSocket(`ws://${location.host}/ws`);w.onmessage=e=>{const m=JSON.parse(e.data);if(m.version)r(m.log)}}));
for(const id of ids){const s=id===ids[0]?0:ends[ids[ids.indexOf(id)-1]],x=log.filter(e=>e.kind==='ref'&&e.at-T0>s+.5&&e.at-T0<=ends[id]+3.6);console.log(id,'wanted',want[id]||'nothing','|',x.map(e=>`${e.text} ${e.state}${e.ms.wall?` ${(e.at+e.ms.wall/1000-T0-ends[id]).toFixed(1)} s after the clip ends`:''} ${e.note}`).join(' ; ')||'nothing')}
console.log('heard:',await p.$$eval('#words p',x=>x.map(y=>y.textContent)));console.log('level meter',await p.getAttribute('.level','aria-valuenow'),'| status',await p.textContent('#micinfo'),'| clock',await p.textContent('#clock'));await p.screenshot({path:`shots/v2-speech-${L}.png`});console.log(log.filter(e=>e.ok===false).map(e=>e.text))
}finally{await b.close();kids.forEach(k=>k.kill())}
