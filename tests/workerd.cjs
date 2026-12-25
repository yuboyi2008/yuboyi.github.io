// Install Wrangler in qa/cf as documented. All Worker subrequests are intercepted here.
const {Miniflare,Response,convertV4MiniflareOptions:convert}=require(require.resolve('miniflare',{paths:['./qa/cf',process.cwd()]}));
const assert=require('node:assert/strict');
async function run(){
 let received,code=0;
 const mf=new Miniflare(convert({workers:[{name:'test',modules:true,scriptPath:'workers/quote-api/worker.js',compatibilityDate:'2025-09-01',
   bindings:{WECOM_WEBHOOK_URL:'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=fixture',REPLY_HOURS:'12'},
   outboundService:async req=>{
     assert.equal(req.url,'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=fixture');
     received=(await req.json()).markdown.content;
     return Response.json({errcode:code});
   }}]}));
 try{
   const post=async (patch={})=>mf.dispatchFetch('https://31duuv.com/api/quote',{
    method:'POST',headers:{'Content-Type':'application/json',Origin:'https://31duuv.com'},
    body:JSON.stringify({name:'Local QA',email:'test@example.invalid',intentType:'Free Sample',material:'Glass',items:[{name:'31DU-X21',qty:2}],quantity:2,...patch})
   });
   let r=await post(),data=await r.json();
   assert.equal(r.status,200,JSON.stringify(data));
   assert.ok(received.includes(data.leadId)&&received.includes('31DU-X21')&&received.includes('Glass'));
   assert.equal(data.replyHours,12);
   code=93000;
   assert.equal((await post()).status,502);
   assert.equal((await post({website:'bot'})).status,400);
   assert.equal((await post({message:'x'.repeat(33000)})).status,413);
   await mf.setOptions(convert({workers:[{name:'test',modules:true,scriptPath:'workers/quote-api/worker.js',compatibilityDate:'2025-09-01'}]}));
   assert.equal((await post()).status,503);
   console.log('PASS workerd delivery ID, reply hours, rejected delivery, honeypot, size limit, no channel');
 }finally{await mf.dispose()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
