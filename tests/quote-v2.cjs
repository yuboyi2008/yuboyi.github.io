// No real network delivery. All Worker subrequests are intercepted by workerd's outbound service.
const {Miniflare,Response,convertV4MiniflareOptions:convert}=require(require.resolve('miniflare',{paths:['./qa/cf',process.cwd()]}));
const assert=require('node:assert/strict');
const {createHmac}=require('node:crypto');
const origin='https://31duuv.com',www='https://www.31duuv.com';
const env={WECOM_WEBHOOK_URL:'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=fixture',
 RESEND_API_KEY:'test-only',NOTIFY_TO_EMAIL:'team@example.invalid',CRM_WEBHOOK_URL:'https://ai.31du.com/api/commerce/webhooks/quote',
 CRM_WEBHOOK_SECRET:'local-qa-secret',REPLY_HOURS:'18',TURNSTILE_SECRET:'local-only'};
const base={name:'QA',email:'qa@example.invalid',country:'DE',lang:'de',intentType:'Quote',pageUrl:www+'/#quote',turnstileToken:'valid'};
const items=[{name:'UV',model:'X21M',qty:2},{name:'Z5X',model:'Z5X',qty:1}];
const partner={intentType:'Distributor',channelType:'OEM / ODM',annualQuantity:120};
let transport='all',seen=[],inFlight=0,peak=0,checked=0;
async function intercept(req){
 const raw=await req.text(),body=JSON.parse(raw);
 if(req.url==='https://challenges.cloudflare.com/turnstile/v0/siteverify')
  return Response.json({success:body.response!=='bad',hostname:body.response==='foreign'?'bad.invalid':'31duuv.com'});
 seen.push({url:req.url,body,raw,headers:req.headers});
 peak=Math.max(++inFlight,peak);
 await new Promise(r=>setTimeout(r,25));
 inFlight--;
 if(req.url===env.WECOM_WEBHOOK_URL)return Response.json({errcode:transport==='all'?0:93000});
 if(req.url===env.CRM_WEBHOOK_URL)return Response.json({ok:true,leadId:['all','crm'].includes(transport)?body.leadId:'wrong-id'});
 if(req.url==='https://api.resend.com/emails')return Response.json(['all','mail'].includes(transport)?{id:'mock-mail'}:{error:'refused'});
 return new Response('unexpected',{status:400});
}
async function run(){
 const mf=new Miniflare(convert({workers:[{name:'quotes',modules:true,scriptPath:'workers/quote-api/worker.js',
   compatibilityDate:'2025-09-01',bindings:env,outboundService:intercept}]}));
 try{
 async function check(label,status,params={},o=origin,method='POST',path='/api/quote',type='application/json'){
  seen=[];
  const res=await mf.dispatchFetch(origin+path,{method,headers:{...(o?{Origin:o}:{}),'Content-Type':type},
    body:method==='POST'?(typeof params==='string'?params:JSON.stringify({...base,...params})):undefined});
  const text=await res.text();
  assert.equal(res.status,status,label+' '+text);
  assert.equal(res.headers.get('Access-Control-Allow-Origin'),status===403&&o!==origin||status===404?null:o);
  if(method==='OPTIONS')assert.match(res.headers.get('Access-Control-Allow-Methods'),/POST/);
  assert.ok(!/local-qa-secret|qa@example|test-only|fixture/.test(text));
  const data=text?JSON.parse(text):{};
  if(status===200){
    assert.equal(data.ok,true);assert.match(data.leadId,/^RFQ-[0-9A-F]{32}$/);
    assert.equal(data.replyHours,18);assert.equal(seen.length,3);
    const crm=seen.find(x=>x.url===env.CRM_WEBHOOK_URL),ts=crm.headers.get('X-Quote-Timestamp');
    assert.equal(crm.headers.get('Idempotency-Key'),data.leadId);
    assert.equal(crm.headers.get('X-Quote-Signature'),'sha256='+createHmac('sha256',env.CRM_WEBHOOK_SECRET).update(ts+'.'+crm.raw).digest('hex'));
    assert.equal(crm.body.leadId,data.leadId);
    const msg=seen.find(x=>x.url===env.WECOM_WEBHOOK_URL).body;
    assert.equal(msg.msgtype,'markdown');
    for(const v of ['Country: DE','Language: de',base.pageUrl,data.leadId,...crm.body.items.map(i=>i.model+' × '+i.qty)])
      assert.ok(msg.markdown.content.includes(v),v);
    const mail=seen.find(x=>x.url==='https://api.resend.com/emails');
    assert.ok(mail.body.subject.includes(data.leadId));
    assert.equal(mail.headers.get('Authorization'),'Bearer test-only');
  }else if(status!==502)assert.equal(seen.length,0);
  console.log('PASS',++checked,label,res.status,data.leadId||'');
  return seen.find(x=>x.url===env.CRM_WEBHOOK_URL)?.body;
 }
 await check('root origin',200);
 await check('www preflight',204,{},www,'OPTIONS');
 await check('missing origin',403,{},null);
 await check('lookalike domain',403,{},origin+'.invalid');
 await check('wrong route',404,{},origin,'POST','/api/quotes');
 await check('no GET',405,{},origin,'GET');
 await check('media type',415,{},origin,'POST','/api/quote','text/plain');
 await check('bad JSON',400,'{');
 await check('honeypot',400,{website:'spam'});
 await check('oversize',413,{message:'x'.repeat(33000)});
 await check('invalid source',422,{pageUrl:'https://bad.invalid/'});
 await check('no contact',422,{email:''});
 await check('no challenge',403,{turnstileToken:''});
 await check('rejected challenge',403,{turnstileToken:'bad'});
 await check('wrong hostname',403,{turnstileToken:'foreign'});
 await check('missing channel',422,{...partner,channelType:''});
 await check('missing country',422,{...partner,country:''});
 await check('missing volume',422,{...partner,annualQuantity:0});
 await check('quantity mismatch',422,{intentType:'Cart',quantity:1,items});
 await check('reject boolean quantity',422,{quantity:true});
 await check('reject array quantity',422,{items:[{name:'X21M',qty:[1]}]});
 await check('empty sample',422,{intentType:'Free Sample'});
 const cart=await check('legacy grouped Cart',200,{intentType:'Cart',quantity:3,items},www);
 assert.equal(cart.entryPoint,'Cart');assert.equal(cart.intentType,'Quote');assert.equal(cart.items.length,2);
 const sample=await check('sample',200,{intentType:'Free Sample',items:items.slice(0,1),quantity:2});
 assert.equal(sample.intentType,'Free Sample');
 const dealer=await check('OEM',200,partner);
 assert.equal(dealer.annualQuantity,120);assert.equal(dealer.channelType,'OEM / ODM');
 transport='mail';await check('only email confirms',200);
 transport='crm';await check('only signed CRM confirms',200);
 transport='none';await check('all fail incl mismatched CRM acknowledgement',502);
 assert.equal(peak,3);console.log('PASS peak simultaneous deliveries',peak,'/ real external notifications 0');
 }finally{await mf.dispose()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
