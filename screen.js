// The output page online: gets the verse from the control page in the same browser, or through OBS.
class WebSocket{constructor(){const c=new BroadcastChannel('versepro');c.onmessage=e=>e.data.msg&&this.onmessage({data:e.data.msg});addEventListener('versepro',e=>this.onmessage({data:JSON.stringify(e.detail)}));setTimeout(()=>c.postMessage({hello:1}))}}
if(top===self&&!window.obsstudio&&new URLSearchParams(location.search).has('solid')){const c=new BroadcastChannel('versepro'),R=document.documentElement,is=()=>!!document.fullscreenElement,tell=(o={})=>c.postMessage({out:{full:is(),at:[screenX+outerWidth/2,screenY+outerHeight/2],...o}});let was=false,idle,all=null;
  // the displays, so that full screen goes to the chosen one and not to the one where the window happens to be
  if('getScreenDetails'in window)navigator.permissions.query({name:'window-management'}).then(p=>p.state==='granted'&&getScreenDetails()).then(d=>all=d||null).catch(()=>{});
  const go=o=>{const s=o&&all?.screens.find(s=>s.left===o.left&&s.top===o.top&&s.width===o.width);R.requestFullscreen?.({navigationUI:'hide',...(s?{screen:s}:{})}).then(()=>setTimeout(tell,250)).catch(()=>{})};
  addEventListener('click',()=>is()?document.exitFullscreen():go());addEventListener('message',e=>{if(e.origin===location.origin&&e.data&&'full'in e.data)go(e.data.full)});
  document.addEventListener('fullscreenchange',()=>{tell({left:was&&!is()});was=is()});const hello=()=>{try{opener?.postMessage('screen ready',location.origin)}catch{}tell()};
  c.onmessage=e=>{if(e.data.who)hello();if(e.data.shut)close()};setInterval(tell,1000);addEventListener('pagehide',()=>tell({gone:1}));setTimeout(hello);
  addEventListener('keydown',e=>{const d={ArrowRight:1,PageDown:1,ArrowLeft:-1,PageUp:-1}[e.key];if(d){e.preventDefault();c.postMessage({key:d})}}); // arrows and a presenter remote also work when this window has the focus
  addEventListener('mousemove',()=>{R.style.cursor='';clearTimeout(idle);idle=setTimeout(()=>R.style.cursor='none',1500)})}
// the user's own backgrounds, kept in this browser by the control page (OBS has its own browser and cannot see them)
window.OWN={url:id=>new Promise((y,n)=>{const r=indexedDB.open('versepro',1);r.onupgradeneeded=()=>r.result.createObjectStore('own');r.onerror=n;r.onsuccess=()=>{const g=r.result.transaction('own').objectStore('own').get('bg:'+id);g.onsuccess=()=>y(g.result&&URL.createObjectURL(g.result));g.onerror=n}})};
