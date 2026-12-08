const CACHE='lemberg-info-shell-v22';
const SHELL=['./','./index.html','./manifest.webmanifest','./icon.svg'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET'||new URL(event.request.url).origin!==self.location.origin)return;
 if(event.request.mode==='navigate'||new URL(event.request.url).pathname.endsWith('/index.html')){
  event.respondWith(fetch(event.request,{cache:'no-store'}).then(response=>{
   if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put('./index.html',copy));}
   return response;
  }).catch(()=>caches.match('./index.html')));
  return;
 }
 event.respondWith(fetch(event.request).then(response=>{
  if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(event.request,copy));}
  return response;
 }).catch(()=>caches.match(event.request).then(cached=>cached||caches.match('./index.html'))));
});
self.addEventListener('push',event=>{
 let data={title:'LEMBERG-INFO',body:'Нове сповіщення',url:'./',tag:'lemberg-push'};
 try{if(event.data){const incoming=event.data.json();data={...data,...incoming};}}catch(_){if(event.data)data.body=event.data.text();}
 event.waitUntil(self.registration.showNotification(data.title||'LEMBERG-INFO',{
  body:data.body||'',
  icon:'./icon.svg',
  badge:'./icon.svg',
  tag:data.tag||'lemberg-push',
  renotify:true,
  data:{url:data.url||'./'}
 }));
});
self.addEventListener('notificationclick',event=>{
 event.notification.close();
 const target=new URL(event.notification.data?.url||'./',self.location.origin).href;
 event.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(clients=>{
  for(const client of clients){if(client.url.startsWith(self.location.origin)&&'focus' in client)return client.focus();}
  return self.clients.openWindow?self.clients.openWindow(target):undefined;
 }));
});
