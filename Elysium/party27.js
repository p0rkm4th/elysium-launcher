(()=>{
'use strict';
const games=document.querySelector('#games');
if(!games)return;
const FLASH='https://flashpointarchive.org/downloads',PARTY='https://joto.games/';
const node=(tag,text)=>{const el=document.createElement(tag);if(text)el.textContent=text;return el};
const dialog=node('dialog');dialog.id='elyFlashpoint27';dialog.setAttribute('aria-label','Flashpoint');
const windows=/^win/i.test(navigator.userAgentData?.platform||navigator.platform);
const setup=windows?'Install the free Windows player. Configure its launcher executable with windows_clients.py before using Launch Flashpoint.':'Install the free Linux player first. Register your extracted player once with setup-flashpoint.py before using Launch Flashpoint.';
const title=node('h2','Flashpoint Infinity'),info=node('p',setup);
const box=node('div');box.className='flashActions27';
const link=(text,href,external=true)=>{const a=node('a',text);a.href=href;if(external){a.target='_blank';a.rel='noopener noreferrer'}return a};
const done=node('button','Done');done.type='button';done.onclick=()=>dialog.close();
box.append(link('Launch Flashpoint','elysium-flashpoint://play',false),link(windows?'Official Windows download':'Official Linux download',FLASH),done);dialog.append(title,info,box);document.body.append(dialog);
function wire(e){
 if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
 const a=e.target.closest('a[href]');if(!a||a.href!==FLASH||dialog.open)return;
 e.preventDefault();dialog.showModal();document.dispatchEvent(new Event('elysium:history-visibility'));
}
games.addEventListener('click',wire);
dialog.addEventListener('close',()=>document.dispatchEvent(new Event('elysium:history-visibility')));
if(document.querySelector('#playSearch27')&&document.querySelector('#adminConfig')){
 for(const [name,url,mark,color] of [['Flashpoint',FLASH,'FP','#685529'],['JoTo Party',PARTY,'JT','#683d78']]){
  if([...games.querySelectorAll('a[href]')].some(a=>a.href===url))continue;
  const a=link('',url),glyph=node('span');glyph.dataset.mark27=mark;a.dataset.named23='1';a.setAttribute('aria-label',name);a.title=name;
  a.style.setProperty('--bg',color);glyph.className='symbol';glyph.setAttribute('aria-hidden','true');
  a.append(glyph,document.createTextNode(name));games.append(a);
 }
}
})();
