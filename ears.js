// Listening. Three ways: two Chrome listeners that take turns, one listener (phones, Edge), or Gemini.
const LIFE=8000,TURN=4000; // every listener starts fresh after 8 seconds; the next one begins 4 seconds earlier, so no word falls between them
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition,PICK=!MOBILE&&!!Speech&&+(navigator.userAgentData?.brands.find(b=>b.brand==='Google Chrome')?.version||0)>=135; // Chrome can listen to a chosen microphone
let want=null,ctx=null,mic=null,src=null,ear=null,awake=null,round=0,solo=false;const state=(t,ok=true)=>W.postMessage({status:[t,ok,!!want]}),show=t=>sock.onmessage({data:JSON.stringify({heard:{live:t}})});
// ---- says why nothing is recognised: no sound at all, or sound without words
const why={t:0,still:0,words:0,loud:0,hint:'',
  start(){this.still=this.words=Date.now();this.loud=0;this.hint='';clearInterval(this.t);this.t=setInterval(()=>this.look(),1000)},stop(){clearInterval(this.t);this.hint='';sock.onmessage({data:'{"level":0}'})},
  sound(v,loud){const t=Date.now();if(v>.0015)this.still=t;if(loud)this.loud++;sock.onmessage({data:JSON.stringify({level:Math.min(1,Math.sqrt(v)*2.2)})})},
  word(){this.words=Date.now();this.loud=0;this.say('')},say(t){if(t===this.hint)return;this.hint=t;if(want)state(t||'Listening',!t)},
  look(){if(!want||fails)return;const t=Date.now(),name=mic?.getAudioTracks()[0]?.label||'the microphone',lang=LN[want];
    if(mic&&t-this.still>6000)return this.say(`No sound comes from “${name}”. Choose another microphone in Settings, or switch this one on.`);
    if(mic?this.loud>120&&t-this.words>20000:t-this.words>20000)return this.say(mic?`Sound comes in, but no ${lang} words are found. Is “Preacher speaks” right? Is the microphone near enough?`:`No ${lang} words yet. Check the microphone, and that “Preacher speaks” is right.`);
    if(this.hint&&/^No sound/.test(this.hint)){this.words=t;this.say('')}}};
const byGemini=()=>localStorage.verseears==='gemini',canHear=()=>byGemini()?!!AI.key:!!Speech;
function hush(){want=null;why.stop();round++;lanes.splice(0).forEach(l=>{l.gone=true;l.r.abort();l.unplug()});const r=rec;rec=null;r?.abort();gem.stop();if(ear){ear.port.onmessage=null;ear.disconnect()}src?.disconnect();ear=src=null;mic?.getTracks().forEach(t=>t.stop());mic=null;awake?.release?.().catch(()=>{});awake=null}
async function listen(lang){hush();want=lang;why.start();const me=++round;navigator.wakeLock?.request('screen').then(l=>me===round?awake=l:l.release()).catch(()=>{});const g=byGemini();
  if(!g&&!Speech){want=null;return state('This browser cannot listen with Chrome speech. Choose Gemini in Settings, or open this page in Chrome.',false)}
  if(g||PICK){try{await openMic(me)}catch(e){if(me!==round)return;want=null;return state(e.name==='NotAllowedError'?'The microphone is blocked. Allow it with the icon beside the web address, then press Start listening.':'No microphone was found.',false)}if(me!==round)return}
  if(g)return gem.start(me);if(PICK){solo=false;quiet=0;fails=0;lane()}else run()}
async function openMic(me){const id=localStorage.versepromic,o={echoCancellation:false,noiseSuppression:localStorage.versepronoise!=='0',autoGainControl:true};
  const st=await navigator.mediaDevices.getUserMedia({audio:{...o,...(id?{deviceId:{exact:id}}:{})}}).catch(e=>{if(id&&e.name!=='NotAllowedError')return navigator.mediaDevices.getUserMedia({audio:o});throw e});
  if(me!==round)return st.getTracks().forEach(t=>t.stop());mic=st;const c=ctx||=new AudioContext();await c.resume();if(!c.ear){await c.audioWorklet.addModule('ear.js');c.ear=1}if(me!==round)return st.getTracks().forEach(t=>t.stop());
  src=c.createMediaStreamSource(st);ear=new AudioWorkletNode(c,'ear',{numberOfOutputs:0});src.connect(ear);ear.port.onmessage=e=>{const a=new Int16Array(e.data);let s=0;for(const x of a)s+=x*x;const v=Math.sqrt(s/a.length)/32768;byGemini()?(why.sound(v,v>.01),gem.feed(a,v)):beat(v)};
  st.getAudioTracks()[0].onended=()=>{if(me===round){hush();state('The microphone was unplugged. Press Start listening again.',false)}}}
// ---- two listeners in Chrome
const lanes=[];let n=0,quiet=0,floor=.004,spoke=false,fails=0,hold=0;
function lane(){const d=ctx.createMediaStreamDestination(),r=new Speech(),l={id:++n,clean:quiet>2,r,t0:Date.now(),text:'',unplug(){try{src?.disconnect(d)}catch{}}};src.connect(d);spoke=false;lanes.push(l);r.lang=LANG[want];r.continuous=r.interimResults=true;r.maxAlternatives=5;
  const lang=want,me=round,tell=(final,others=[])=>{if(l.text)W.postMessage({lane:[l.id,l.text,lang,final,others.join('\n'),l.clean]})},view=()=>{const o=lanes.find(x=>x.text&&!x.end);if(o)show(o.text)};
  r.onstart=()=>{if(me===round&&!fails&&!why.hint)state('Listening')};
  r.onresult=e=>{if(l.gone||me!==round)return;if(fails){fails=0;state('Listening')}let t='',last;for(const x of e.results){t+=' '+x[0].transcript.trim();last=x}t=t.trim();const R=[...e.results];l.alts=last.isFinal?R.flatMap((x,i)=>[...x].slice(1).map(a=>R.map((y,k)=>k===i?a.transcript:y[0].transcript).join(' ').trim())).slice(0,14):[];if(t!==l.text){why.word();l.text=t;tell(false);view()}};
  r.onerror=e=>{if(l.gone||me!==round)return;const stop={'not-allowed':'The microphone is blocked. Allow it with the icon beside the web address, then press Start listening.','service-not-allowed':'This browser does not allow speech to text here. Choose Gemini in Settings.','language-not-supported':'This browser does not know this language. Choose Gemini in Settings.'}[e.error];
    if(stop){hush();state(stop,false)}else if(e.error==='aborted'&&!l.end)solo=true;else if(e.error==='network'&&++fails>2){hold=Date.now()+3000;state('The speech service does not answer. Trying again… Check the internet.',false)}};
  r.onend=()=>{if(l.gone)return;l.gone=true;l.unplug();const i=lanes.indexOf(l);if(i>=0)lanes.splice(i,1);if(me!==round)return;tell(true,l.alts);view()};
  try{r.start(d.stream.getAudioTracks()[0])}catch{l.gone=true;l.unplug();lanes.pop();hold=Date.now()+1000}}
const finish=l=>{if(!l.end){l.end=Date.now();l.r.stop()}};let ticks=0;
function beat(v){floor=v<floor?floor*.7+v*.3:Math.min(floor*1.01+1e-6,.03);const loud=v>Math.max(.005,floor*2.5);quiet=loud?0:quiet+1;why.sound(v,loud);if(loud)spoke=true;if(++ticks%4===0)W.postMessage({tick:1});
  const t=Date.now(),on=lanes.filter(l=>!l.end),last=on.at(-1),age=last?t-last.t0:1e9;if(t<hold)return;
  for(const l of on)if(t-l.t0>=LIFE&&(on.length>1||solo||!l.text))finish(l); // 8 seconds: stop it, its words are complete in the next one
  for(const l of lanes)if(l.end&&t-l.end>3000){l.gone=true;l.r.abort();l.unplug();lanes.splice(lanes.indexOf(l),1)}
  if(solo?!on.length:age>=LIFE||spoke&&(age>=TURN||quiet===3&&age>=1500)){if(on.length>3){if(t-on[0].t0<5000)return;finish(on[0])}lane()}} // at most four, and none is cut before 5 seconds: a slow speaker pauses between the book and the verse. Also fresh in each short pause: Chrome easily misses the first word after one
// ---- one listener, for phones and Edge: one sentence, or 8 seconds, then start again
let rec=null,quick=0;
function run(){if(!want||rec)return;const r=rec=new Speech(),lang=want,t0=Date.now();r.lang=LANG[lang];r.interimResults=true;r.continuous=false;r.maxAlternatives=5;
  let sent='',got=false,done=0,from0=0,timer,cut; // done: words already passed on as a finished sentence
  const words=t=>t.trim().split(/\s+/).filter(Boolean),end=()=>{clearTimeout(timer);if(sent)W.postMessage({heard:[sent,lang,true]});sent=''},fresh=ms=>{clearTimeout(cut);cut=setTimeout(()=>{if(r===rec)r.stop()},ms)};
  r.onstart=()=>{if(r===rec&&!why.hint)state('Listening')};
  r.onresult=e=>{if(r!==rec)return;fails=0;got=true;why.word();let part='';for(let i=from0;i<e.results.length;i++){const x=e.results[i],t=x[0].transcript;if(!t.trim())continue;
      if(x.isFinal&&!(MOBILE&&x[0].confidence===0)){const w=words(t).slice(done).join(' ');clearTimeout(timer);if(w||sent)W.postMessage({heard:[w||sent,lang,true,done?'':[...x].slice(1).map(a=>a.transcript).join('\n')]});sent=part='';done=0;from0=i+1}else part+=t}const all=words(part);part=all.slice(done).join(' ');
    if(part&&part!==sent){W.postMessage({heard:[sent=part,lang,false]});clearTimeout(timer);timer=setTimeout(()=>{end();done=all.length},all.length-done>40?0:1600);const age=Date.now()-t0;if(age>LIFE-500)fresh(age>LIFE+3000?0:450)}};
  r.onerror=e=>{if(r!==rec)return;const stop={'not-allowed':'The microphone is blocked. Allow it with the icon beside the web address, then press Start listening.','service-not-allowed':'This browser does not allow speech to text here. Choose Gemini in Settings, or open this page in Chrome.','audio-capture':'No microphone was found.','language-not-supported':'This browser does not know this language. Try Chrome.'}[e.error];
    if(stop){want=null;rec=null;state(stop,false)}else if(e.error==='network'&&++fails>2){want=null;rec=null;state('The speech service did not answer. Check the internet, or open this page in Chrome.',false)}};
  r.onend=()=>{clearTimeout(cut);if(r!==rec)return;rec=null;end();if(want){quick=Date.now()-t0<900&&!got?quick+1:0;quick?setTimeout(run,Math.min(150*2**quick,3000)):run()}};
  try{r.start()}catch{rec=null;setTimeout(run,600)}}
// ---- Gemini: whole sentences of at most 8 seconds go out, the words come back in order
const gem={parts:[],on:false,
  reset(){this.parts=[];this.floor=.004;this.still=this.voiced=0;this.talking=false},stop(){this.on=false;this.row=[];this.rest=0;this.bad='';this.reset()},
  async start(me){this.stop();state('Starting…');for(;;)try{await AI.check();break}catch(e){if(me!==round)return;if(e.stop){hush();return state(e.message,false)}state(e.message+' Trying again…',false);await new Promise(r=>setTimeout(r,Math.max(3000,e.rest||0)));if(me!==round)return}if(me===round){this.on=true;state('Listening')}},
  cut(a,v){this.floor=v<this.floor?this.floor*.7+v*.3:Math.min(this.floor*1.01+1e-6,.03);this.parts.push([v,a]);if(v>Math.max(.005,this.floor*2.5)){this.talking=true;this.still=0;this.voiced++}else this.still++;
    if(!this.talking){this.parts=this.parts.slice(-3);return}if(this.still>=6)return this.take(this.parts.length);const n=this.parts.length;if(n>=LIFE/100){let b=n>>1;for(let i=b;i<n;i++)if(this.parts[i][0]<this.parts[b][0])b=i;return this.take(b+1,true)}},
  take(n,more=false){const out=this.parts.slice(0,n),rest=this.parts.slice(n),ok=this.voiced>=3;this.parts=rest;this.talking=more;this.voiced=more?rest.length:0;this.still=0;return ok?out.map(x=>x[1]):null},
  wav(l){const b=new Uint8Array(44+l.length*3200),d=new DataView(b.buffer),s=(o,t)=>[...t].forEach((c,i)=>b[o+i]=c.charCodeAt(0));s(0,'RIFF');d.setUint32(4,b.length-8,true);s(8,'WAVEfmt ');d.setUint32(16,16,true);d.setUint16(20,1,true);d.setUint16(22,1,true);d.setUint32(24,16000,true);d.setUint32(28,32000,true);d.setUint16(32,2,true);d.setUint16(34,16,true);s(36,'data');d.setUint32(40,b.length-44,true);l.forEach((a,i)=>b.set(new Uint8Array(a.buffer),44+i*3200));let t='';for(let i=0;i<b.length;i+=8192)t+=String.fromCharCode(...b.subarray(i,i+8192));return btoa(t)},
  clean(t,sec){t=t.replace(/[\[(<*][^\])>*]{0,60}[\])>*]/g,' ').split(/\s+/).join(' ').trim();return/[\p{L}\p{N}]/u.test(t)&&t.length<=40+32*sec?t:''},
  trouble(e){if(e.rest)this.rest=Date.now()+e.rest;if(e.stop){hush();return state(e.message,false)}this.bad=e.message;state(e.message+' Trying again…',false)},
  feed(a,v){if(!this.on)return;const p=this.cut(a,v);if(!p||Date.now()<this.rest)return;if(this.row.length>=5)return this.trouble(Error('The internet is too slow for Gemini. Some words were skipped.'));
    const me=round,lang=want,ask=AI.words(this.wav(p),LN[lang]).then(t=>this.clean(t,p.length/10),e=>e),before=this.row.at(-1),job=(async()=>{await before;const t=await ask;if(me!==round)return;this.row.shift();if(t instanceof Error)return this.trouble(t);if(this.bad){this.bad='';state('Listening')}if(t)why.word();if(t)W.postMessage({heard:[t,'auto',true]})})();this.row.push(job)}};
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&want)navigator.wakeLock?.request('screen').then(l=>awake=l).catch(()=>{})});
