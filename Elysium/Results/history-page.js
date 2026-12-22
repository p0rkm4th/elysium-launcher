'use strict';
const root=document.querySelector('#history');
HistoryView.mount(root,'watch',{switchKinds:true}).refresh();

// A user-initiated action in an installed extension can use the browser's
// supported tabs API; external native launchers cannot open protected WebUI.
const manage=document.createElement('button');manage.type='button';manage.textContent='Manage Elysium Helper';manage.style.cssText='width:100%;margin-top:10px';
manage.addEventListener('click',async()=>{try{await chrome.tabs.create({url:'chrome://extensions/?id='+encodeURIComponent(chrome.runtime.id)});}catch{manage.textContent='Open brave://extensions/ in the address bar';}});
root.after(manage);
