// Holds the microphone sound while Chrome starts a new listening session, so no word falls into the gap.
// Chrome stops listening a little before it says so: the words after the last short pause are played again.
// It catches up by leaving out silence.
const S=sampleRate/128;
registerProcessor('tap',class extends AudioWorkletProcessor{
  constructor(){super();this.q=[];this.old=[];this.open=false;this.floor=.01;this.still=0;this.port.onmessage=e=>{const o=e.data.open;if(this.open&&!o)this.back();this.open=o}}
  back(){const h=this.old;this.old=[];let run=0;for(let i=h.length-1;i>=0;i--){run=h[i].quiet?run+1:0;if(run>=S*.07){const l=h.slice(i);if(l.some(c=>!c.quiet))this.q=l.concat(this.q);return}}}
  process(i,o){const x=i[0],y=o[0][0];if(x.length){const m=new Float32Array(128);let s=0;for(const c of x)for(let n=0;n<128;n++)m[n]+=c[n]/x.length;for(const v of m)s+=v*v;s=Math.sqrt(s/128);this.floor=s<this.floor?this.floor*.9+s*.1:Math.min(this.floor*1.0005+1e-7,.02);this.q.push({m,quiet:s<Math.max(.003,this.floor*2.5)});if(this.q.length>S*12)this.q.shift()}
    if(!this.open)return true;
    while(this.q.length>12&&this.q[0].quiet&&this.still>S*.25)this.q.shift();
    const c=this.q.shift();if(c){y.set(c.m);this.still=c.quiet?this.still+1:0;this.old.push(c);if(this.old.length>S*1.1)this.old.shift()}return true}});
