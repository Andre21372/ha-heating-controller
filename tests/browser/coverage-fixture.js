import {test as base,expect} from '@playwright/test';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
import {createInstrumenter} from 'istanbul-lib-instrument';
import {resolve} from 'node:path';
// Instrument only the isolated browser test responses, never deployed files.
// V8 coverage from the real Chromium frontend, not mock source.
export const test=base.extend({page:async({page},use,testInfo)=>{
 const instrumented=process.env.FRONTEND_INSTRUMENT==='1';
 if(instrumented){
  await page.route(/\/custom_components\/advanced_tado\/frontend\/(heating-panel|i18n)\.js(?:\?.*)?$/,async route=>{
   const name=new URL(route.request().url()).pathname.split('/').pop();
   const path='custom_components/advanced_tado/frontend/'+name;
   const source=await readFile(resolve(path),'utf8');
   const code=createInstrumenter({esModules:true,compact:false}).instrumentSync(source,path);
   await route.fulfill({contentType:'text/javascript',body:code});
  });
 }
 await page.coverage.startJSCoverage({resetOnNavigation:false});
 try {await use(page);} finally {
  const coverage=await page.coverage.stopJSCoverage();
  const entries=coverage.filter(e=>e.url.includes('/custom_components/advanced_tado/frontend/'));
  const dir=testInfo.outputPath('coverage');
  await mkdir(dir,{recursive:true});
  if(instrumented){
   const counters=await page.evaluate(()=>globalThis.__coverage__||{});
   await writeFile(dir+'/istanbul.json',JSON.stringify(counters));
  }else await writeFile(dir+'/v8.json',JSON.stringify(entries));
 }
}});
export {expect};
