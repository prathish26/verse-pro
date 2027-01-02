// Listening with Chrome, or passing the sound on to Gemini (ears.cloud). Sentence by sentence, restarted each time, so a sermon can last for hours.
const LANG={ta:'ta-IN',en:'en-IN',auto:'ta-IN'},Speech=window.SpeechRecognition||window.webkitSpeechRecognition; // one language at a time: Tamil also catches English references, written in Tamil letters
const PICK=+(navigator.userAgentData?.brands.find(b=>b.brand==='Google Chrome')?.version||0)>=135; // Chrome can listen to a chosen microphone
export const ears={can:!!Speech,pick:PICK,analyser:null,on:false,paused:false,
  start(lang,mic){this.lang=lang;this.mic=mic;this.on=true;this.paused=false;fails=0;drop();close();setTimeout(run,60);wake()},
  stop(){this.on=false;drop();close();awake?.release?.().catch(()=>{});awake=null},
  pause(p){this.paused=p;if(p)drop();else if(!rec)run()},hears(){},says(){},cloud:false,sound(){},gemini(){}};
let ctx,tap,track,stream,rec,awake,fails=0,quick=0,retry;
const wake=()=>navigator.wakeLock?.request('screen').then(l=>awake=l).catch(()=>{});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&ears.on)wake()});
function drop(){if(rec?.cloud)ears.gemini(false);const r=rec;rec=null;r?.abort()}
function close(){clearTimeout(retry);if(track)track.onended=null;stream?.getTracks().forEach(t=>t.stop());stream=track=null;tap?.disconnect();tap=null;ears.analyser=null}
async function open(){if(track?.readyState==='live')return tap?.out||null;close();const o={echoCancellation:false,noiseSuppression:false,autoGainControl:true},id=ears.mic;
  stream=await navigator.mediaDevices.getUserMedia({audio:{...o,...(id?{deviceId:{exact:id}}:{})}});track=stream.getAudioTracks()[0];
  track.onended=()=>{if(!ears.on)return;drop();close();lost()};
  if(ctx&&ctx.cloud!==ears.cloud){ctx.close();ctx=null}if(!ctx){ctx=new AudioContext(ears.cloud?{sampleRate:16000}:{});ctx.cloud=ears.cloud}await ctx.resume();const src=ctx.createMediaStreamSource(stream);ears.analyser=ctx.createAnalyser();ears.analyser.fftSize=2048;src.connect(ears.analyser);
  if(ears.cloud){if(!ctx.pcm){await ctx.audioWorklet.addModule('pcm.js');ctx.pcm=1}tap=new AudioWorkletNode(ctx,'pcm',{outputChannelCount:[1]});tap.port.onmessage=e=>{if(rec?.cloud)ears.sound(e.data)};src.connect(tap).connect(ctx.destination);return null}
  if(!PICK)return null;if(!ctx.tap){await ctx.audioWorklet.addModule('tap.js');ctx.tap=1}
  tap=new AudioWorkletNode(ctx,'tap',{outputChannelCount:[1]});const d=ctx.createMediaStreamDestination();src.connect(tap).connect(d);tap.out=d.stream.getAudioTracks()[0];return tap.out}
function lost(){ears.says('The microphone is gone. Plug it in again; listening continues by itself.',false,true);clearTimeout(retry);retry=setTimeout(run,3000)}
async function run(){if(!ears.on||ears.paused||rec)return;let from;
  try{from=await open()}catch(e){if(!ears.on)return;if(e.name==='NotAllowedError'){ears.on=false;return ears.says('The microphone is blocked. Allow it with the icon beside the address, then press Start listening.',false)}return lost()}
  if(!ears.on||ears.paused||rec)return;if(ears.cloud){rec={cloud:true,abort(){}};return ears.gemini(true)}const r=rec=new Speech(),lang=ears.lang==='en'?'en':'ta',t0=Date.now();r.lang=LANG[ears.lang];r.interimResults=true;r.continuous=false;r.maxAlternatives=1;
  let sent='',got=false,done=0,from0=0,timer; // done: words already passed on as a finished sentence
  const words=t=>t.trim().split(/\s+/).filter(Boolean),finish=()=>{clearTimeout(timer);if(sent)ears.hears(sent,lang,true,null);sent=''};
  const gate=open=>{if(from&&r===rec)tap?.port.postMessage({open})};r.onaudiostart=()=>gate(true);r.onaudioend=()=>gate(false);
  r.onstart=()=>{if(r===rec)ears.says('Listening',true)};
  r.onresult=e=>{if(r!==rec)return;fails=0;got=true;let part='';
    for(let i=from0;i<e.results.length;i++){const x=e.results[i],t=x[0].transcript;if(!t.trim())continue;
      if(x.isFinal){const w=words(t).slice(done).join(' ');clearTimeout(timer);if(w||sent)ears.hears(w||sent,lang,true,x[0].confidence||null);sent=part='';done=0;from0=i+1}else part+=t}
    const all=words(part);part=all.slice(done).join(' ');
    if(part&&part!==sent){ears.hears(sent=part,lang,false,null);clearTimeout(timer);timer=setTimeout(()=>{finish();done=all.length},all.length-done>40?0:1600)}};
  r.onerror=e=>{if(r!==rec)return;const stop={'not-allowed':'The microphone is blocked. Allow it with the icon beside the address, then press Start listening.','service-not-allowed':'This browser does not turn speech into words. Open the dashboard in Google Chrome.'}[e.error];
    if(stop){ears.on=false;rec=null;ears.says(stop,false)}else if(e.error==='audio-capture'){rec=null;close();lost()}
    else if(e.error==='network'&&++fails>2){rec=null;finish();ears.says('No answer from the speech service. Is the internet working? Trying again…',false,true);clearTimeout(retry);retry=setTimeout(run,4000)}};
  r.onend=()=>{if(r!==rec)return;gate(false);rec=null;finish();if(ears.on&&!ears.paused){quick=Date.now()-t0<900&&!got?quick+1:0;quick?setTimeout(run,Math.min(150*2**quick,3000)):run()}};
  try{from?r.start(from):r.start()}catch{rec=null;setTimeout(run,600)}}
