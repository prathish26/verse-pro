// The output page online: gets the verse from the control page in the same browser, or through OBS.
class WebSocket{constructor(){const c=new BroadcastChannel('versepro');c.onmessage=e=>e.data.msg&&this.onmessage({data:e.data.msg});addEventListener('versepro',e=>this.onmessage({data:JSON.stringify(e.detail)}));setTimeout(()=>c.postMessage({hello:1}))}}
if(top===self&&!window.obsstudio)addEventListener('click',()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.());
