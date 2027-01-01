// The output page online: gets the verse from the control page in the same browser, or through OBS.
class WebSocket{constructor(){const c=new BroadcastChannel('versepro');c.onmessage=e=>e.data.msg&&this.onmessage({data:e.data.msg});addEventListener('versepro',e=>this.onmessage({data:JSON.stringify(e.detail)}));setTimeout(()=>c.postMessage({hello:1}))}}
if(top===self&&!window.obsstudio)addEventListener('click',()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.());
// the user's own backgrounds, kept in this browser by the control page (OBS has its own browser and cannot see them)
window.OWN={url:id=>new Promise((y,n)=>{const r=indexedDB.open('versepro',1);r.onupgradeneeded=()=>r.result.createObjectStore('own');r.onerror=n;r.onsuccess=()=>{const g=r.result.transaction('own').objectStore('own').get('bg:'+id);g.onsuccess=()=>y(g.result&&URL.createObjectURL(g.result));g.onerror=n}})};
