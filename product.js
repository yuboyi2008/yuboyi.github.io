(async()=>{
 const $=s=>document.querySelector(s);
 const data=JSON.parse($('#machine').textContent), locale=$('select');
 const zoom=$('.zoom'),view=$('#view'),dialog=$('dialog'),strip=[...document.querySelectorAll('.strip button')];
 function choose(button){
  for(const other of strip)other.setAttribute('aria-pressed',String(other===button));
  const caption=$('figcaption');
  if(caption)caption.hidden=!button.hasAttribute('data-packing');
  zoom.href=button.dataset.full;
  view.removeAttribute('srcset');
  view.src=zoom.href;view.alt=button.firstElementChild.alt;
 }
 strip.forEach((button,i)=>{
  button.onclick=()=>choose(button);
  button.onkeydown=e=>{
   if(!['ArrowRight','ArrowLeft'].includes(e.key))return;
   const step=(e.key==='ArrowRight'?1:-1)*(document.dir==='rtl'?-1:1);
   const next=strip[(i+step+strip.length)%strip.length];next.focus();choose(next);
  };
 });
 zoom.onclick=e=>{
  if(e.ctrlKey||e.metaKey||!dialog.showModal)return;
  e.preventDefault();
  const photo=new Image();
  photo.src=zoom.href;photo.alt=view.alt;
  photo.onclick=()=>photo.classList.toggle('actual');
  $('dialog div').replaceChildren(photo);dialog.showModal();
 };
 dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
 dialog.onclose=()=>{$('dialog div').replaceChildren();zoom.focus({preventScroll:true})};
 const lang=new URLSearchParams(location.search).get('lang')||'en';
 locale.onchange=()=>location.assign(location.pathname+(locale.value==='en'?'':'?lang='+locale.value));
 if(lang==='en'||![...locale.options].some(o=>o.value===lang))return;
 try{
  const r=await fetch('/i18n/'+lang+'.json?v='+data.version);
  if(!r.ok)throw Error();
  const d=await r.json(),zh=lang==='zh';
  const href=location.origin+location.pathname+'?lang='+lang;
  document.documentElement.dir=['ar','fa','ur'].includes(lang)?'rtl':'ltr';
  document.documentElement.lang=lang;locale.value=lang;
  document.querySelector('[rel="canonical"]').href=href;
  $('meta[property="og:url"]').content=href;
  document.querySelectorAll('[data-key]').forEach(n=>n.textContent=d[n.dataset.key]);
  document.querySelectorAll('a[data-home]').forEach(n=>{const u=new URL(n.href);u.searchParams.set('lang',lang);n.href=u});
  if(zh)$('h1').textContent=data.zh;
  const chat=new URL($('#chat').href);
  chat.searchParams.set('text',d['shop.wamsg'].replace('{name}',$('h1').textContent)+'\n'+href);
  $('#chat').href=chat;
  document.title=$('h1').textContent+' | 31°';
  document.querySelectorAll('table:not(.ref-config) tbody tr').forEach((row,i)=>[...row.cells].forEach((c,j)=>{
   const term=data.fields[i][j];
   if(zh||d.specTerms[term])c.textContent=zh?term:d.specTerms[term];
   else c.lang='en';
  }));
 }catch{locale.value='en';$('#notice').hidden=false}
})();
