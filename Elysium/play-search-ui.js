(()=>{
'use strict';
const $=s=>document.querySelector(s),games=$('#games');
const core=ElysiumRomSearch,form=document.createElement('form');
form.id='playSearch27';form.hidden=true;
const scope=document.createElement('select'),field=document.createElement('input'),submit=document.createElement('button');
scope.setAttribute('aria-label','Play search scope');
for(const [key,m] of Object.entries(core.modes))scope.add(new Option(m.label,key));
try{scope.value=localStorage.getItem('elysiumPlayScope27')||'hacks'}catch{}
if(!core.modes[scope.value])scope.value='hacks';
field.type='search';field.id='playTerm27';field.required=true;field.maxLength=150;
submit.type='submit';submit.setAttribute('aria-label','Search Play');submit.title='Search Play';
submit.innerHTML='<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10" cy="10" r="6"/><path d="m15 15 5 5" stroke-linecap="round"/></svg>';
form.setAttribute('role','search');form.setAttribute('aria-label','Play search');form.append(scope,field,submit);games.before(form);
function hint(){const m=core.modes[scope.value];field.placeholder=m.hint;field.setAttribute('aria-label',m.hint)}
scope.onchange=()=>{hint();try{localStorage.setItem('elysiumPlayScope27',scope.value)}catch{}};
form.onsubmit=e=>{
 e.preventDefault();
 const css=getComputedStyle(document.body),colors=new URLSearchParams({skin:document.body.dataset.theme||'aero'});
 for(const key of ['base','left','right','ice']){
  const value=css.getPropertyValue('--'+key).trim();
  if(/^#[a-f0-9]{6}$/i.test(value))colors.set(key,value);
 }
 const to=core.url(field.value,scope.value,'#'+colors);
 if(to)window.open(to,'_blank','noopener,noreferrer');
};
const sync=()=>form.hidden=$('#play').getAttribute('aria-pressed')!=='true';
document.addEventListener('elysium:view',sync);hint();sync();
})();
