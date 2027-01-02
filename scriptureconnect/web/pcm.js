// The microphone as 16-bit sound in pieces of 0.1 seconds, for Gemini. The page opens its audio at 16000 Hz.
registerProcessor('pcm',class extends AudioWorkletProcessor{constructor(){super();this.b=new Int16Array(1600);this.n=0}
  process(i){const x=i[0];if(x.length)for(let k=0;k<x[0].length;k++){let v=0;for(const c of x)v+=c[k]/x.length;this.b[this.n++]=Math.max(-1,Math.min(1,v))*32767;if(this.n===1600){this.port.postMessage(this.b.buffer,[this.b.buffer]);this.b=new Int16Array(1600);this.n=0}}return true}});
