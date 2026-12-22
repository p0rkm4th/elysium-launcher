'use strict';
const root=document.querySelector('#history');
HistoryView.mount(root,'watch',{switchKinds:true}).refresh();

// A user-initiated action in an installed extension can use the browser's
// supported tabs API; external native launchers cannot open protected WebUI.
const manage=document.createElement('button');manage.type='button';manage.textContent='Manage Elysium Helper';manage.style.cssText='width:100%;margin-top:10px';
manage.addEventListener('click',async()=>{try{await chrome.tabs.create({url:'chrome://extensions/?id='+encodeURIComponent(chrome.runtime.id)});}catch{manage.textContent='Open brave://extensions/ in the address bar';}});
root.after(manage);

// Optional overlay authorization is independent from playback history.
const homePanel=document.createElement('section');homePanel.className='ehSettings';homePanel.style.cssText='display:block;padding:10px;margin:10px 0;border:1px solid #718a9a;border-radius:10px';
const title=document.createElement('h3');title.textContent='Streaming Home overlay';title.style.margin='0 0 6px';
const help=document.createElement('p');help.textContent='Adds Elysium Home only to streaming tabs launched from the launcher. It hides on player/title screens. It does not record viewing activity.';
const homeButton=document.createElement('button');homeButton.type='button';homeButton.textContent='Enable Home overlay';
const homeStatus=document.createElement('p');homeStatus.setAttribute('role','status');
let homeOn=false,requestOrigins=[];const extend=document.createElement('button');extend.type='button';extend.textContent='Grant access to enabled apps';extend.hidden=true;async function paintHome(){try{const r=await chrome.runtime.sendMessage({type:'home:state'});homeOn=r?.enabled===true;requestOrigins=r?.requestOrigins||[];extend.hidden=!homeOn;homeButton.textContent=homeOn?'Disable Home overlay':'Enable Home overlay';homeStatus.textContent=homeOn?'Enabled for '+r.hosts.length+' permitted service hosts.':'Off · no streaming overlays are injected.'}catch{homeStatus.textContent='Reload the extension to access this feature.'}}
homeButton.onclick=async()=>{try{
 if(!homeOn){
  const origins=requestOrigins;
  if(origins.length&&!await chrome.permissions.request({origins})){homeStatus.textContent='Access was declined. Normal launches still work.';return}
 }
 const r=await chrome.runtime.sendMessage({type:'home:settings',enabled:!homeOn});
 if(!r?.ok)throw Error('Unavailable');
 await paintHome();
}catch{homeStatus.textContent='Could not change the overlay. Reload the existing Helper and retry.'}};
extend.onclick=async()=>{try{if(requestOrigins.length&&!await chrome.permissions.request({origins:requestOrigins})){homeStatus.textContent='Access declined; existing services unchanged.';return}await paintHome()}catch{homeStatus.textContent='Could not grant access. Try again.'}};
homePanel.append(title,help,homeButton,extend,homeStatus);root.before(homePanel);paintHome();
