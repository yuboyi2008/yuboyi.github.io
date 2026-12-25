// One controller for general quotes, product proofs and grouped cart requests.
const directWhatsApp = (window.QUOTE_MODE || document.currentScript?.dataset.quoteMode) === 'whatsapp';
function connectInquiries({ t, language, cart, names, fillMaterials }) {
  const el = id => document.getElementById(id);
  const value = id => el(id).value.trim();
  const dialog = el('quoteDialog'), quote = el('quoteForm'), checkout = el('coForm');
  const material = el('fMaterial');
  const requestMaterial=document.createElement('input');
  requestMaterial.id='proofMaterial';
  requestMaterial.maxLength=200;
  requestMaterial.hidden=true;
  material.after(requestMaterial);
  let source='';
  const widgets = new Map();
  let product = '', turnstileReady;
  const API = window.QUOTE_API_URL || '/api/quote';
  function verify(form) {
    if (directWhatsApp || !window.TURNSTILE_SITE_KEY || widgets.has(form)) return;
    turnstileReady ||= new Promise(resolve => {
      const script = document.createElement('script');
      script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
      script.onload = resolve;
      document.head.append(script);
    });
    turnstileReady.then(() => {
      if (!widgets.has(form) && window.turnstile)
        widgets.set(form, window.turnstile.render(form.querySelector('.verify'), {
          sitekey: window.TURNSTILE_SITE_KEY, size: 'flexible'
        }));
    });
  }
  function payload(form) {
    const group = form === checkout;
    const prefix = group ? 'co' : 'f';
    const qty = value('fQty') || '1';
    const items = (group ? Object.keys(cart) : product ? [product] : []).map(key => ({
      name: t(key), model: names[key], qty: group ? cart[key] : Number(qty)
    }));
    const info = group ? [value('coMessage'),!directWhatsApp && value('coAddr') && t('cart.addr')+' '+value('coAddr'),
      !directWhatsApp && document.querySelector('[name=payMethod]:checked')?.value] :
      [el('fCraft').selectedOptions[0].textContent, el('fType').selectedOptions[0].textContent, value('fDesign')];
    return {
      name:value(prefix+'Name'),email:directWhatsApp?'':value(prefix+'Email'),whatsapp:directWhatsApp?'':value(prefix+'Whats'),
      country:value(prefix+'Country'),material:value(group?'coMaterial':source?'proofMaterial':'fMaterial'),
      quantity:group ? String(items.reduce((sum,i)=>sum+i.qty,0)) : qty,
      message:info.filter(Boolean).join(' · '),lang:language(),
      pageUrl:location.origin+location.pathname+(group?'#shop':source?'#catalog':product?'#'+el('proofModel').dataset.anchor:'#quote'),
      intentType:group?'Cart':product?'Free Sample':'Quote',items,
      website:form.elements.website.value,
      turnstileToken:form.elements['cf-turnstile-response']?.value||''
    };
  }
  function draft(form) {
    const b=payload(form);
    return ['31° · '+b.intentType,...b.items.map(i=>i.model+' × '+i.qty),
      b.material && t('q.lMaterial')+': '+b.material,t('q.lQty')+': '+b.quantity,b.message,
      b.name,b.country,b.email,b.whatsapp,!b.items.length||form===checkout?'':source,b.pageUrl].filter(Boolean).join('\n');
  }
  function reset(form) {
    if (form.matches('[aria-busy=true]')) return;
    const receipt=form.querySelector('.receipt');
    receipt.hidden=true;
    receipt.querySelector('a').removeAttribute('href');
    form.querySelector('[type=submit]').disabled=false;
  }
  function open(key='',type='',anchor='',detail='') {
    if (!quote.matches('[aria-busy=true]')) {
      if(key!==product || type && type!==value('fType') || source!==detail) reset(quote);
      if(source!==detail)requestMaterial.value='';
      source=detail;
      requestMaterial.hidden=!source;
      material.hidden=!!source;
      quote.querySelector('label[for="proofMaterial"],label[for="fMaterial"]').htmlFor=source?'proofMaterial':'fMaterial';
      product=key;
      el('proofModel').dataset.anchor=anchor;
      el('proofModel').textContent=key?t(key):'';
      el('proofModel').hidden=!key;
      el('quoteTitle').textContent=t(key?'sample':'n.quote');
      if(type && type!==value('fType')) {el('fType').value=type; fillMaterials()}
      if(key) el('fCraft').value='machine';
      el('fType').disabled=el('fCraft').disabled=Boolean(key);
      el('quoteOut').classList.remove('show');
    }
    dialog.showModal();
    verify(quote);
    dialog.scrollTop=0;
  }
  document.addEventListener('click', event=>{
    const trigger=event.target.closest('[href="#quote"],[data-goto="#quote"],[data-proof]');
    if(!trigger) return;
    event.preventDefault();
    const card=trigger.closest('.shop-card');
    const context=trigger.closest('section')?.id;
    const type=trigger.dataset.line || (card?card.dataset.line:trigger.closest('#panelLaser')?'laser':trigger.closest('#panelUV')?'uv':
      ['laser','printing','uv','foil','die'].includes(context)?context:'');
    open(trigger.dataset.proof,type,card?.id||'machines',trigger.dataset.source);
  });
  el('quoteClose').onclick=()=>dialog.close();
  dialog.onclick=e=>{if(e.target===dialog && (e.clientX<dialog.getBoundingClientRect().left ||
    e.clientX>dialog.getBoundingClientRect().right || e.clientY<dialog.getBoundingClientRect().top ||
    e.clientY>dialog.getBoundingClientRect().bottom))dialog.close()};
  if(location.hash==='#quote') open();
  window.addEventListener('hashchange',()=>{if(location.hash==='#quote'&&!dialog.open)open()});
  el('cartOpen').addEventListener('click',()=>verify(checkout));
  document.querySelectorAll('[data-add]').forEach(b=>b.addEventListener('click',()=>verify(checkout)));
  document.querySelectorAll('[name=payMethod]').forEach(r=>r.onchange=()=>reset(checkout));
  for(const form of [quote,checkout]) {
    const submit=form.querySelector('[type=submit]'), box=form.querySelector('.receipt');
    const status=box.querySelector('p'), wa=box.querySelector('a');
    const phone=el(form===quote?'fWhats':'coWhats');
    const email=el(form===quote?'fEmail':'coEmail');
    const name=el(form===quote?'fName':'coName');
    if(directWhatsApp){
      const use=(node,key)=>{node.dataset.i18n=key;node.textContent=t(key)};
      use(submit,'wa.open');
      use(form.querySelector('small'),'wa.draft');
      use(name.labels[0],'wa.name');
      name.required=false;
      // WhatsApp provides a reply channel. Do not ask for a duplicate number or street address.
      for(const field of [phone,email,...(form===checkout?[el('coAddr')]:[])]){
        field.closest('.field').hidden=true;
        field.disabled=true;
        field.autocomplete='off';
      }
      form.querySelectorAll('.pay-opts,.cart-sec-t').forEach(node=>node.hidden=true);
    }
    const edited=()=>{reset(form);phone.setCustomValidity('');name.setCustomValidity('');
      if(form===quote) el('quoteOut').textContent=draft(quote)};
    form.addEventListener('input',edited);
    form.addEventListener('change',edited);
    form.addEventListener('submit',async e=>{
      e.preventDefault();
      if(submit.disabled||form===checkout&&!Object.keys(cart).length) return;
      if(directWhatsApp){
        if(form.elements.website.value)return;
        const text=draft(form);
        wa.href='https://wa.me/8613585759870?text='+encodeURIComponent(text);
        status.textContent=t('wa.draft');
        box.dataset.state='draft';
        box.hidden=false;
        wa.hidden=false;
        wa.click();
        box.scrollIntoView({block:'nearest'});
        return;
      }
      if(!name.value.trim()) name.setCustomValidity(t('q.lName'));
      if(!email.value.trim()&&!phone.value.trim() || phone.value.trim()&&!/^\+?[0-9]{6,15}$/.test(phone.value.trim().replace(/[ ().-]/g,'')))
        phone.setCustomValidity(t('contactRule'));
      if(!form.reportValidity())return;
      const data=payload(form), text=draft(form);
      const ctrl=new AbortController(), timer=setTimeout(()=>ctrl.abort(),window.QUOTE_TIMEOUT_MS||15000);
      form.setAttribute('aria-busy','true');
      submit.disabled=true;
      box.hidden=false;wa.hidden=true;status.textContent='…';
      const lock=[...form.querySelectorAll('input:not([type=hidden]),select,textarea')];
      if(form===checkout)lock.push(...document.querySelectorAll('#cartItems button,[data-add],[name=payMethod]'));
      const enabled=lock.filter(n=>!n.disabled);
      enabled.forEach(n=>n.disabled=true);
      try {
        const res=await fetch(API,{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify(data),signal:ctrl.signal,credentials:'omit',redirect:'error'});
        if(!res.ok)throw Error('Unconfirmed');
        const result=await res.json();
        const id=result.leadId||result.id;
        if(result.ok!==true||typeof id!=='string'||!id.trim()||id==='filtered')throw Error('No receipt');
        status.textContent=t('received')+' · '+id+'\n'+(Number.isSafeInteger(result.replyHours)&&result.replyHours>0?
          t('eta').replace('{h}',result.replyHours):t('noEta'));
        box.dataset.state='sent';
      }catch{
        box.dataset.state='fallback';
        status.textContent=t('failed');
        wa.href='https://wa.me/8613585759870?text='+encodeURIComponent(text);
        wa.hidden=false;submit.disabled=false;
      }finally{
        clearTimeout(timer);
        enabled.forEach(n=>n.disabled=false);
        form.removeAttribute('aria-busy');
        box.scrollIntoView({block:'nearest'});
        if(widgets.has(form))window.turnstile.reset(widgets.get(form));
      }
    });
  }
  function localize() {
    el('quoteTitle').textContent=t(product?'sample':'n.quote');
    if(product) el('proofModel').textContent=t(product);
    for(const form of [checkout,quote]){
      const box=form.querySelector('.receipt');
      if(!box.hidden && ['fallback','draft'].includes(box.dataset.state) && !form.matches('[aria-busy=true]')){
        box.querySelector('p').textContent=t(directWhatsApp?'wa.draft':'failed');
        box.querySelector('a').href='https://wa.me/8613585759870?text='+encodeURIComponent(draft(form));
      }
    }
  }
  return {draft:()=>draft(quote),cartEdited:()=>reset(checkout),localize};
}
