// Cloudflare Worker. Notification credentials belong only in Worker secrets.
const clean = (v, n = 200) => typeof v === 'string' || typeof v === 'number'
  ? String(v).trim().replace(/[\x00-\x1f]/g, ' ').slice(0,n) : '';
const post = async (url,body,headers={},timeout=6500) => {
  const r = await fetch(url,{method:'POST',headers:{'Content-Type':'application/json',...headers},
    body:JSON.stringify(body),signal:AbortSignal.timeout(timeout),redirect:'manual'});
  if(!r.ok) throw Error('Delivery rejected');
  return r.json();
};

const origins = ['https://31duuv.com','https://www.31duuv.com'];
const bytes = new TextEncoder();
const count = v => typeof v==='number' || (typeof v==='string' && /^[0-9]{1,8}$/.test(v)) ? Number(v) : NaN;
function safePage(raw, origin) {
  if (!raw) return origin+'/';
  try {
    const u=new URL(raw);
    if(!origins.includes(u.origin)||u.username||u.password||u.pathname.length>240)return '';
    return u.origin+u.pathname+(/^#[\w-]{1,100}$/.test(u.hash)?u.hash:'');
  } catch {return ''}
}
function webhook(raw,host) {
  try {
    const u=new URL(raw);
    return u.origin==='https://'+host && !u.username && !u.password && !u.hash;
  }catch{return false}
}
async function sendCRM(env, lead) {
  const ts=String(Math.floor(Date.now()/1000));
  const key=await crypto.subtle.importKey('raw',bytes.encode(env.CRM_WEBHOOK_SECRET),
    {name:'HMAC',hash:'SHA-256'},false,['sign']);
  const sig=await crypto.subtle.sign('HMAC',key,bytes.encode(ts+'.'+JSON.stringify(lead)));
  const hex=Array.from(new Uint8Array(sig),v=>v.toString(16).padStart(2,'0')).join('');
  const ack=await post(env.CRM_WEBHOOK_URL,lead,{'X-Quote-Timestamp':ts,
    'X-Quote-Signature':'sha256='+hex,'Idempotency-Key':lead.leadId},3000);
  return ack?.ok===true && ack.leadId===lead.leadId;
}
export default {
 async fetch(request,env) {
  const origin=request.headers.get('Origin');
  const headers={'Vary':'Origin','Cache-Control':'no-store','Access-Control-Allow-Methods':'POST, OPTIONS',
    'Access-Control-Allow-Headers':'Content-Type','Access-Control-Max-Age':'86400'};
  const fail=(status,error)=>Response.json({ok:false,error},{status,headers});
  if(new URL(request.url).pathname!='/api/quote') return fail(404,'Not found');
  if(!origins.includes(origin)) return fail(403,'Origin denied');
  headers['Access-Control-Allow-Origin']=origin;
  if(request.method==='OPTIONS') return new Response(null,{status:204,headers});
  if(request.method!=='POST') return fail(405,'POST only');
  if(!/^application\/json\s*(?:;|$)/i.test(request.headers.get('Content-Type')||'')) return fail(415,'JSON required');
  let b;
  try {
    let size=0,raw='';
    const decoder=new TextDecoder();
    for await (const chunk of request.body) {
      if((size+=chunk.byteLength)>32768) return fail(413,'Request too large');
      raw+=decoder.decode(chunk,{stream:true});
    }
    b=JSON.parse(raw+decoder.decode());
  } catch {return fail(400,'Invalid JSON')}
  if(!b || typeof b!=='object'||Array.isArray(b)||b.website) return fail(400,'Invalid submission');
  const name=clean(b.name,100), email=clean(b.email,150), whatsapp=clean(b.whatsapp,80);
  const country=clean(b.country,80)||request.cf?.country||'', lang=clean(b.lang,20)||'en';
  const cart=b.intentType==='Cart'||b.entryPoint==='Cart';
  const intent=b.intentType==='Cart'?'Quote':b.intentType??'Quote';
  const qty=count(b.quantity??(intent==='Distributor'?b.annualQuantity:1));
  const list=b.items??[], pageUrl=safePage(b.pageUrl,origin);
  const partner=intent==='Distributor';
  const channelType=clean(b.channelType,70), annualQuantity=count(b.annualQuantity);
  if(!name||!pageUrl||(!email&&!whatsapp)||(email&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))||
    (whatsapp&&!/^\+?[0-9]{6,15}$/.test(whatsapp.replace(/[ ().-]/g,'')))||
    !['Quote','Free Sample','Distributor'].includes(intent)||!Number.isSafeInteger(qty)||qty<1||qty>99999999||
    (partner&&(!clean(b.country,80)||!['Distributor','Retail','E-commerce','OEM / ODM','Other'].includes(channelType)||
      !Number.isSafeInteger(annualQuantity)||annualQuantity<1||annualQuantity>99999999||qty!==annualQuantity))||
    (cart&&intent!=='Quote')||!Array.isArray(list)||list.length>100||(!list.length&&(cart||intent==='Free Sample'))||
    list.some(i=>!clean(i?.name)||!Number.isSafeInteger(count(i.qty))||+i.qty<1)||
    (list.length&&list.reduce((n,i)=>n+Number(i.qty),0)!==qty)) return fail(422,'Check details');
  const items=list.map(i=>({name:clean(i.name,200),model:clean(i.model,160),qty:Number(i.qty),
    ...(/^https:\/\/www\.31du\.com\/\?list_\d+\/[\w-]+\.html$/.test(i.sourceUrl||'')?{sourceUrl:i.sourceUrl}:{})}));
  if(env.TURNSTILE_SECRET) {
    try {
      const token=clean(b.turnstileToken,2048);
      if(!token)return fail(403,'Verification failed');
      const check=await post('https://challenges.cloudflare.com/turnstile/v0/siteverify',{
       secret:env.TURNSTILE_SECRET,response:token,remoteip:request.headers.get('CF-Connecting-IP')||undefined
      });
      if(check?.success!==true||!origins.includes('https://'+check.hostname)) return fail(403,'Verification failed');
    } catch {return fail(503,'Verification unavailable')}
  }
  const leadId='RFQ-'+crypto.randomUUID().replaceAll('-','').toUpperCase();
  const lead={leadId,createdAt:new Date().toISOString(),intentType:intent,entryPoint:cart?'Cart':intent,
    lang,country,name,email,whatsapp,items,quantity:qty,material:clean(b.material),message:clean(b.message,1500),pageUrl,
    ...(partner?{channelType,annualQuantity}:{})};
  const text=['31duuv.com · '+lead.entryPoint+' · '+leadId,lead.createdAt,'Language: '+lang,'Country: '+country,
   'Name: '+name,email&&'Email: '+email,whatsapp&&'WhatsApp: '+whatsapp,
   partner&&'Channel: '+channelType,partner&&'Annual quantity: '+annualQuantity,
   lead.material&&'Material: '+lead.material,!partner&&'Quantity: '+qty,
   ...items.map(i=>[(i.model&&i.model!==i.name)?i.name+' / '+i.model:i.name,'× '+i.qty,i.sourceUrl].filter(Boolean).join(' ')),
   'Message: '+lead.message,'Page: '+pageUrl].filter(Boolean).join('\n');
  const jobs=[];
  if(webhook(env.WECOM_WEBHOOK_URL,'qyapi.weixin.qq.com')) {
    const content='**'+lead.entryPoint+' · '+leadId+'**\n'+text.slice(text.indexOf('\n')+1).replace(/[<>\[\]\x60*]/g,'');
    if(bytes.encode(content).length<=4096)
      jobs.push(post(env.WECOM_WEBHOOK_URL,{msgtype:'markdown',markdown:{content}}).then(d=>d.errcode===0));
  }
  const crmIndex=jobs.length;
  const configured=webhook(env.CRM_WEBHOOK_URL,'ai.31du.com') && env.CRM_WEBHOOK_SECRET;
  if(configured) jobs.push(sendCRM(env,lead).catch(()=>sendCRM(env,lead)));
  if(env.RESEND_API_KEY && env.NOTIFY_TO_EMAIL) jobs.push(post('https://api.resend.com/emails',{
    from:env.NOTIFY_FROM_EMAIL||'31duuv Leads <leads@31duuv.com>',to:[env.NOTIFY_TO_EMAIL],
    subject:'['+leadId+'] '+intent+' · '+country,text
  },{Authorization:'Bearer '+env.RESEND_API_KEY}).then(d=>!!d.id&&!d.error));
  if(!jobs.length) return fail(503,'No available delivery channel');
  const results=await Promise.allSettled(jobs);
  if(env.CRM_REQUIRED==='true' && (!configured||results[crmIndex]?.value!==true))
    return fail(502,'CRM receipt unavailable');
  if(!results.some(r=>r.status==='fulfilled'&&r.value===true)) return fail(502,'No delivery confirmation');
  const h=Number(env.REPLY_HOURS);
  return Response.json({ok:true,leadId,id:leadId,replyHours:Number.isSafeInteger(h)&&h>0?h:null},{headers});
 }
};
