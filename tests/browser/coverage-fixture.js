import {test as base,expect} from '@playwright/test';
import {mkdir,writeFile} from 'node:fs/promises';
// V8 coverage from the real Chromium frontend, not mock source.
export const test=base.extend({page:async({page},use,testInfo)=>{
 await page.coverage.startJSCoverage({resetOnNavigation:false});
 try {await use(page);} finally {
  const coverage=await page.coverage.stopJSCoverage();
  const entries=coverage.filter(e=>e.url.includes('/custom_components/advanced_tado/frontend/'));
  const dir=testInfo.outputPath('coverage');
  await mkdir(dir,{recursive:true});
  await writeFile(dir+'/v8.json',JSON.stringify(entries));
 }
}});
export {expect};
