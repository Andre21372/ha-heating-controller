import {readdir,readFile,writeFile,mkdir,appendFile} from 'node:fs/promises';
import {join} from 'node:path';
import coverage from 'istanbul-lib-coverage';
import report from 'istanbul-lib-report';
import reports from 'istanbul-reports';
const map=coverage.createCoverageMap({});
async function walk(dir){
 for(const e of await readdir(dir,{withFileTypes:true})){
  const p=join(dir,e.name);
  if(e.isDirectory())await walk(p);
  else if(e.name==='istanbul.json')map.merge(JSON.parse(await readFile(p,'utf8')));
 }
}
await walk('instrumented-test-results');
const expected=['heating-panel.js','i18n.js'];
for(const name of expected)if(!map.files().some(f=>f.endsWith('/'+name)))throw Error('Missing coverage: '+name);
const dir='instrumented-test-results/coverage-summary';
await mkdir(dir,{recursive:true});
const context=report.createContext({dir,coverageMap:map});
for(const type of ['json','json-summary','html','text'])reports.create(type).execute(context);
const lines=['## Instrumented Chromium coverage','','| Module | Statements | Lines | Functions | Branches |','|---|---:|---:|---:|---:|'];
const failures=[];
for(const file of map.files()){
 const fc=map.fileCoverageFor(file),s=fc.toSummary().data;
 for(const metric of ['statements','lines','functions','branches']){
  if(s[metric].total===0||s[metric].covered!==s[metric].total)failures.push(file+' '+metric+': '+s[metric].covered+'/'+s[metric].total);
 }
 lines.push('| '+file.split('/').pop()+' | '+['statements','lines','functions','branches'].map(k=>s[k].covered+'/'+s[k].total+' ('+s[k].pct+'%)').join(' | ')+' |');
 for(const [id,counts] of Object.entries(fc.b))for(let i=0;i<counts.length;i++)if(!counts[i]){
  const loc=fc.branchMap[id].locations[i];
  const branch=fc.branchMap[id];
  console.log('Missing branch',file,'id='+id,branch.type,'decision='+JSON.stringify(branch.loc),'arm='+i,'location='+JSON.stringify(loc));
 }
}
const summary=lines.join('\n')+'\n';
console.log(summary);
if(process.env.GITHUB_STEP_SUMMARY)await appendFile(process.env.GITHUB_STEP_SUMMARY,summary);

if(failures.length)throw Error('Exact frontend coverage gate failed:\n'+failures.join('\n'));
