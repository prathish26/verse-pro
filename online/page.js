// The control page online. It stands in for the PC server: speech from the browser, rules from worker.js, screens through a channel.
const LANG={ta:'ta-IN',en:'en-IN',ml:'ml-IN',te:'te-IN',hi:'hi-IN',kn:'kn-IN'},Speech=window.SpeechRecognition||window.webkitSpeechRecognition,MOBILE=/Android|iPhone|iPad/.test(navigator.userAgent)||navigator.maxTouchPoints>1&&/Mac/.test(navigator.userAgent),$q=i=>document.getElementById(i);
const W=new Worker('worker.js',{type:'module'}),ch=new BroadcastChannel('versepro');let sock,cfg={},screen0={};
const db=()=>new Promise((y,n)=>{const r=indexedDB.open('versepro',1);r.onupgradeneeded=()=>r.result.createObjectStore('own');r.onsuccess=()=>y(r.result);r.onerror=()=>n(r.error)});
const store=async(mode,f)=>{const d=await db();return new Promise((y,n)=>{const r=f(d.transaction('own',mode).objectStore('own'));r.onsuccess=()=>y(r.result);r.onerror=()=>n(r.error)})};
// the user's own background pictures and videos stay in this browser
const big=f=>store('readwrite',s=>s.put(f[1],f[0])),urls={};window.OWN={list:async()=>(await store('readonly',s=>s.get('bgs')))||[],url:async id=>urls[id]||=URL.createObjectURL(await store('readonly',s=>s.get('bg:'+id))),
  add:async f=>{const id=(f.type[0]==='v'?'v':'i')+Date.now();await big(['bg:'+id,f]);await big(['bgs',[...await window.OWN.list(),{id,name:f.name.replace(/\.\w+$/,'').slice(0,60)}]]);navigator.storage?.persist?.();return id},
  del:async id=>{await store('readwrite',s=>s.delete('bg:'+id));await big(['bgs',(await window.OWN.list()).filter(x=>x.id!==id)])}};
ch.onmessage=e=>{if(e.data.hello&&screen0.look)ch.postMessage({msg:JSON.stringify(screen0)})};
W.onmessage=async e=>{const d=e.data;if(d.owned){try{await store('readwrite',s=>s.put(d.owned,'bible'))}catch{sock.onmessage({data:JSON.stringify({error:'This browser did not keep the file. Choose it again next time.'})})}return}
  const m=JSON.parse(d.text);if(m.save){localStorage.versepro=JSON.stringify(m.save);cfg=m.save;return}if('listen'in m)return m.listen?listen(m.listen):hush();
  if(m.settings){cfg={...m.settings,obs:{...m.settings.obs,password:JSON.parse(localStorage.versepro||'{}').obs?.password||cfg.obs?.password||''}};speakers(m.settings)}
  if(m.status)$q('mic').disabled=!Speech||/^Loading/.test(m.status.text);
  if(d.all){const s={};for(const k of['slide','visible','look'])if(k in m)s[k]=m[k];Object.assign(screen0,s);ch.postMessage({msg:JSON.stringify(s)});obs.tell();vmix.show()}
  sock.onmessage({data:d.text})};
class Sock{readyState=1;constructor(){sock=this;store('readonly',s=>s.get('bible')).catch(()=>null).then(own=>W.postMessage({start:{saved:localStorage.versepro,own}}))}
  send(t){const m=JSON.parse(t);if(m.do==='test'||m.do==='add')return link(m);W.postMessage({cmd:t})}}
window.WebSocket0=window.WebSocket;window.WebSocket=Sock;
// ---- speech
const PICK=!MOBILE&&+(navigator.userAgentData?.brands.find(b=>b.brand==='Google Chrome')?.version||0)>=135; // Chrome can listen to a chosen microphone
let ctx=null,tap=null,track=null,rec=null,want=null,awake=null,fails=0,quick=0;const state=(t,ok=true)=>W.postMessage({status:[t,ok,!!want]});
function hush(){want=null;track?.stop();track=null;tap?.disconnect();tap=null;const r=rec;rec=null;r?.abort();awake?.release?.().catch(()=>{});awake=null}
function listen(lang){const again=want;want=lang;fails=0;if(rec){const r=rec;rec=null;r.abort()}setTimeout(run,again?250:0);navigator.wakeLock?.request('screen').then(l=>awake=l).catch(()=>{})}
async function source(){if(!PICK)return null;if(tap&&track?.readyState==='live')return tap.out;const id=localStorage.versepromic,o={echoCancellation:false,noiseSuppression:false,autoGainControl:true};
  try{const st=await navigator.mediaDevices.getUserMedia({audio:{...o,...(id?{deviceId:{exact:id}}:{})}}).catch(e=>{if(id&&e.name!=='NotAllowedError')return navigator.mediaDevices.getUserMedia({audio:o});throw e});
    track=st.getAudioTracks()[0];const c=ctx||=new AudioContext();await c.resume();if(!ctx.tap){await c.audioWorklet.addModule('tap.js');ctx.tap=1}tap?.disconnect();tap=new AudioWorkletNode(c,'tap',{outputChannelCount:[1]});const d=c.createMediaStreamDestination();c.createMediaStreamSource(st).connect(tap).connect(d);tap.out=d.stream.getAudioTracks()[0];return tap.out}catch(e){tap=null;return null}}
async function run(){if(!want||rec)return;const from=await source();if(!want||rec)return;const r=rec=new Speech(),lang=want,t0=Date.now();r.lang=LANG[lang];r.interimResults=true;r.continuous=false; // one sentence, then start again: in one long session Chrome loses the first word after a pause
  r.maxAlternatives=1;let sent='',got=false,done=0,from0=0,timer; // done: words already passed on as a finished sentence
  const words=t=>t.trim().split(/\s+/).filter(Boolean),finish=()=>{clearTimeout(timer);if(sent)W.postMessage({heard:[sent,lang,true]});sent=''};
  r.onstart=()=>{if(r===rec)state('Listening')};
  const gate=open=>{if(from&&r===rec)tap?.port.postMessage({open})};r.onaudiostart=()=>gate(true);r.onaudioend=()=>gate(false);
  r.onresult=e=>{if(r!==rec)return;fails=0;got=true;let part='';for(let i=from0;i<e.results.length;i++){const x=e.results[i],t=x[0].transcript;if(!t.trim())continue;
      if(x.isFinal&&!(MOBILE&&x[0].confidence===0)){const w=words(t).slice(done).join(' ');clearTimeout(timer);if(w||sent)W.postMessage({heard:[w||sent,lang,true]});sent=part='';done=0;from0=i+1}else part+=t}const all=words(part);part=all.slice(done).join(' ');
    if(part&&part!==sent){W.postMessage({heard:[sent=part,lang,false]});clearTimeout(timer);timer=setTimeout(()=>{finish();done=all.length},all.length-done>40?0:1600)}};
  r.onerror=e=>{if(r!==rec)return;const stop={'not-allowed':'The microphone is blocked. Allow it with the icon beside the web address, then press Start listening.','service-not-allowed':'This browser does not allow speech to text here. Open this page in Chrome or Edge.','audio-capture':'No microphone was found.','language-not-supported':'This browser does not know this language. Try Chrome.'}[e.error];
    if(stop){want=null;rec=null;state(stop,false)}else if(e.error==='network'&&++fails>2){want=null;rec=null;state('The speech service did not answer. Check the internet, or open this page in Chrome.',false)}};
  r.onend=()=>{if(r!==rec)return;gate(false);rec=null;finish();if(want){quick=Date.now()-t0<900&&!got?quick+1:0;quick?setTimeout(run,Math.min(150*2**quick,3000)):run()}};
  try{from?r.start(from):r.start()}catch(x){rec=null;setTimeout(run,600)}}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&want)navigator.wakeLock?.request('screen').then(l=>awake=l).catch(()=>{})});
function speakers(s){$q('speaks').value=s.langs[0]}
// ---- OBS, straight from this page to the program on the same computer
const b64=async t=>btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(t)))));
const obs={ws:null,n:0,wait:{},
  open(){if(this.ws?.ok)return Promise.resolve(this.hello);return new Promise((y,n)=>{let w;const c=cfg.obs,fail=t=>{clearTimeout(tm);try{w.close()}catch{}n(Error(t))},no=`No answer from OBS at ${c.host}:${c.port}. Is it open, and is its WebSocket server switched on? If the browser asks about devices on your network, press Allow.`,tm=setTimeout(()=>fail(no),15000);
    try{w=new WebSocket0(`ws://${c.host}:${c.port}`,'obswebsocket.json')}catch{return fail(no)}
    w.onmessage=async e=>{const m=JSON.parse(e.data);if(m.op===0){const a=m.d.authentication,d={rpcVersion:1,eventSubscriptions:0};if(a)d.authentication=await b64(await b64(c.password+a.salt)+a.challenge);w.send(JSON.stringify({op:1,d}))}
      else if(m.op===2){clearTimeout(tm);w.ok=true;this.ws=w;y()}else if(m.op===7){const f=this.wait[m.d.requestId];delete this.wait[m.d.requestId];f?.(m.d)}};
    w.onclose=e=>{if(this.ws===w)this.ws=null;fail(e.code===4009?'OBS refused the password':no)}})},
  ask(requestType,requestData={}){return new Promise((y,n)=>{const requestId='v'+ ++this.n,tm=setTimeout(()=>n(Error('OBS did not answer')),4000);this.wait[requestId]=d=>{clearTimeout(tm);d.requestStatus.result?y(d.responseData||{}):n(Error('OBS: '+(d.requestStatus.comment||requestType)))};this.ws.send(JSON.stringify({op:6,d:{requestType,requestId,requestData}}))})},
  tell(){if(this.ws?.ok&&screen0.look)this.ask('CallVendorRequest',{vendorName:'obs-browser',requestType:'emit_event',requestData:{event_name:'versepro',event_data:screen0}}).catch(()=>{})},
  async test(){await this.open();const v=await this.ask('GetVersion');this.tell();return'Connected to OBS '+(v.obsVersion||'')+'. Keep this page open.'},
  async add(){await this.open();const url=new URL('output.html',location.href).href,inputSettings={url,width:1920,height:1080,shutdown:false,restart_when_active:false},inputName='Verse Pro online',have=await this.ask('GetInputList',{inputKind:'browser_source'});
    if(have.inputs.some(i=>i.inputName===inputName))await this.ask('SetInputSettings',{inputName,inputSettings});else{const s=await this.ask('GetCurrentProgramScene');await this.ask('CreateInput',{sceneName:s.sceneName||s.currentProgramSceneName,inputName,inputKind:'browser_source',inputSettings,sceneItemEnabled:true})}
    setTimeout(()=>this.tell(),2500);return'Verse Pro is in your current OBS scene. Keep this page open.'}};
setInterval(()=>obs.tell(),4000); // so a source that OBS has just loaded gets the verse too
// ---- vMix: the browser may send, but not read the answer
const vmix={last:'',call(f,o){const c=cfg.vmix;return fetch(`http://${c.host}:${c.port}/api/?`+new URLSearchParams({Function:f,...o}),{mode:'no-cors'})},
  async show(force){const c=cfg.vmix;if(!c?.on&&!force||!screen0.look)return;const p=screen0.slide?.parts||[],on=screen0.visible&&p.length,id=JSON.stringify([on,p.map(x=>x.ref+x.text)]);if(id===this.last&&!force)return;this.last=id;const Input=c.input;
    try{if(on)for(const[f,Value]of[[c.ref_field,p.map(x=>x.ref).join(' / ')],[c.text_field,p[0].text],[c.text2_field,p[1]?.text||'']])if(f)await this.call('SetText',{Input,SelectedName:f,Value});if(c.overlay)await this.call('OverlayInput'+c.overlay+(on?'In':'Out'),on?{Input}:{});return true}catch{if(force)throw Error(`No answer from vMix at ${c.host}:${c.port}. Is it open, and is its web controller switched on?`);tell('vmix',false,'vMix did not answer')}},
  async test(){await this.show(true);return'Sent to vMix. Look there to see if the title changed; this page cannot read the answer.'}};
const tell=(k,ok,text)=>sock.onmessage({data:JSON.stringify({link:{[k]:{ok,text}}})});
async function link(m){try{tell(m.what,true,await(m.what==='obs'?m.do==='add'?obs.add():obs.test():vmix.test()))}catch(e){tell(m.what,false,e.message)}}
// ---- the parts of the page that exist only online
addEventListener('DOMContentLoaded',()=>{document.body.classList.add('online');const s=$q('speaks');for(const l in LANG){const o=document.createElement('option');o.value=l;o.textContent=LN[l];s.append(o)}s.onchange=()=>W.postMessage({cmd:JSON.stringify({do:'set',values:{langs:[s.value]}})});
  const mic=$q('webmic'),fill=async ask=>{if(ask)try{(await navigator.mediaDevices.getUserMedia({audio:true})).getTracks().forEach(t=>t.stop())}catch{return}const d=(await navigator.mediaDevices.enumerateDevices()).filter(x=>x.kind==='audioinput'&&x.label&&!/^(default|communications)$/.test(x.deviceId)),v=localStorage.versepromic||'';mic.replaceChildren(...[['','Default microphone'],...d.map(x=>[x.deviceId,x.label])].map(([a,b])=>{const o=document.createElement('option');o.value=a;o.textContent=b;return o}));mic.value=v;if(mic.value!==v)mic.value=''};
  if(PICK){$q('pickmic').hidden=false;fill();$q('micask').onclick=()=>fill(true);mic.onchange=()=>{localStorage.versepromic=mic.value;track?.stop();track=null;tap?.disconnect();tap=null;if(want)listen(want)}}
  if(!Speech)$q('nospeech').hidden=false;
  $q('screen').onclick=()=>open('output.html?solid'+($q('projfull').checked?'&fill':''),'verseproscreen','popup,width=1280,height=720');
  $q('ownf').onchange=async e=>{const f=e.target.files[0];if(!f)return;W.postMessage({own:{text:await f.text(),name:$q('ownn').value}});e.target.value=''}});
if('serviceWorker'in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
