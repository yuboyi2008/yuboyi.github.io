import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const req=createRequire(import.meta.url);
const dep=async pkg=>import(pathToFileURL(req.resolve(pkg,{paths:['./qa/lh',process.cwd()]})));
const {default:lighthouse}=await dep('lighthouse');
const launcher=await dep('chrome-launcher');
const {default:desktop}=await dep('lighthouse/core/config/desktop-config.js');
const server=spawn(process.execPath,['tests/server.mjs']);
const url=String((await once(server.stdout,'data'))[0]).trim();
const path='qa/stage3/';
await mkdir(path,{recursive:true});
let chrome;
try{
 chrome=await launcher.launch({chromeFlags:['--headless=new','--disable-extensions','--no-first-run','--disable-background-networking','--disable-component-update','--disable-dev-shm-usage']});
 const bytes=(await readFile('index.html')).length;
 const scores=[];
 for(const [device,width,height] of [['mobile',390,844],['tablet',768,1024],['desktop',1440,960]]){
   const settings={formFactor:device==='desktop'?'desktop':'mobile',screenEmulation:{mobile:device!=='desktop',width,height,deviceScaleFactor:device==='desktop'?1:2,disabled:false}};
   const result=await lighthouse(url+'/',{port:chrome.port,logLevel:'error',onlyCategories:['performance','seo'],output:'json',...settings},device==='desktop'?desktop:undefined);
   const {categories:c,audits:a,runtimeError}=result.lhr;
   if(runtimeError)throw Error(runtimeError.message);
   const row={device,width,bytes,performance:Math.round(c.performance.score*100),seo:Math.round(c.seo.score*100),lcp:Math.round(a['largest-contentful-paint'].numericValue),cls:a['cumulative-layout-shift'].numericValue,transferBytes:a['total-byte-weight'].numericValue};
   scores.push(row);console.log(row);
   await writeFile(path+device+'.json',result.report);
 }
 await writeFile(path+'scores.json',JSON.stringify(scores,null,2));
 if(!scores.every(x=>x.bytes<150000&&x.performance>=90&&x.seo>=95&&x.lcp<2500&&x.cls<.1))process.exitCode=1;
}finally{server.kill();if(chrome)await chrome.kill()}
