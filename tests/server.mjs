import {gzipSync} from 'node:zlib';
// Local-only preview. Load the actual Worker with isolated notification transports.
import http from 'node:http';
import {readFile} from 'node:fs/promises';
import worker from '../worker.mjs';
let mode='ok',sent=[];
globalThis.fetch=async (url,opts)=>{
 const body=JSON.parse(opts.body);
   if(url.includes('siteverify'))return Response.json({success:body.response==='good',hostname:'31duuv.com'});
 if(url.includes('resend.com'))return Response.json(mode==='bothfail'?{error:'failed'}:{id:'local-only'});
 if(url!=='https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=fixture')throw Error('Unrecognised upstream');
 sent.push(body.markdown.content);
 return Response.json({errcode:['fail','dual','bothfail'].includes(mode)?93000:0});
};
const server=http.createServer(async(req,res)=>{
 try{
 const root='http://127.0.0.1:'+server.address().port;
 const path=new URL(req.url,root).pathname;
 const respond=(status,type,data)=>{res.writeHead(status,{'Content-Type':type,'Cache-Control':'no-store'});res.end(data)};
 if(path.startsWith('/__mode/')){mode=path.split('/').pop();return respond(200,'text/plain',mode)}
 if(path==='/__sent')return respond(200,'application/json',JSON.stringify(sent));
 if(path.startsWith('/api/')){
  let body='';for await(const part of req)body+=part;
  if(mode==='timeout')await new Promise(r=>setTimeout(r,1000));
  if(mode==='html')return respond(200,'text/html','<html></html>');
  if(mode==='empty')return respond(200,'application/json','{"ok":true}');
  // Translate only this loopback fixture. The Worker always uses its production origin policy.
  const headers={...req.headers};
  if(headers.origin===root){
    headers.origin='https://31duuv.com';
    if(body)try{
      const payload=JSON.parse(body);
      if(payload.pageUrl?.startsWith(root+'/'))payload.pageUrl=payload.pageUrl.replace(root,headers.origin);
      body=JSON.stringify(payload);
    }catch{}
  }
  const env={REPLY_HOURS:mode==='noeta'?'':'18'};
  if(mode!=='off')env.WECOM_WEBHOOK_URL='https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=fixture';
  if(mode==='token')env.TURNSTILE_SECRET='local';
  if(['dual','bothfail'].includes(mode))Object.assign(env,{RESEND_API_KEY:'local',NOTIFY_TO_EMAIL:'test@example.invalid'});
  const r=await worker.fetch(new Request(root+req.url,{method:req.method,headers,body:body||undefined}),env);
  res.writeHead(r.status,Object.fromEntries(r.headers));res.end(await r.text());return;
 }
 const file=path==='/'?'index.html':path.slice(1);
 if(!/^(?:index\.html|(?:home|product|guide)\.(?:css|js)|products\/[\w-]+\.html|catalog\.css|inquiry\.js|sitemap\.xml|robots\.txt|llms\.txt|catalog-public\.json|assets\/[\w.-]+\.(?:png|jpg|webp)|i18n\/[a-z]+\.json)$/.test(file))throw Error();
 const type={html:'text/html',js:'text/javascript',css:'text/css',json:'application/json',webp:'image/webp',jpg:'image/jpeg',png:'image/png',xml:'application/xml',txt:'text/plain'}[file.split('.').pop()];
 const content=await readFile(file);
 if(!type.startsWith('image/')&&/\bgzip\b/.test(req.headers['accept-encoding']||'')){
   res.setHeader('Content-Encoding','gzip');res.setHeader('Vary','Accept-Encoding');
   return respond(200,type+'; charset=utf-8',gzipSync(content));
 }
 respond(200,type+'; charset=utf-8',content);
 }catch{res.writeHead(404);res.end()}
});
server.listen(0,'127.0.0.1',()=>console.log('http://127.0.0.1:'+server.address().port));
