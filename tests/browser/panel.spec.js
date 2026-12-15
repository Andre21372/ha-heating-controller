import {test,expect} from './coverage-fixture.js';
// Retry only the transient Chromium capture failure; all evidence remains mandatory.
async function captureEvidence(page, options) {
 for (let attempt=0; attempt<3; attempt++) {
  await page.evaluate(async()=>{await document.fonts.ready; await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));});
  try {
   return await page.screenshot(options);
  } catch (error) {
   if (attempt===2 || !String(error.message).includes('Page.captureScreenshot') ||
       !String(error.message).includes('Unable to capture screenshot')) throw error;
   console.warn('Transient Chromium screenshot capture failure; retrying evidence capture');
  }
 }
}

test.beforeEach(async({page})=>{await page.goto('/tests/browser/fixture.html');await expect(page.getByRole('heading',{name:'Demo room'})).toBeVisible()});
test('virtual-only target and controls',async({page})=>{await expect(page.getByText('Physical thermostat')).toHaveCount(0);await page.getByRole('button',{name:/Demo room/}).click();await page.getByRole('button',{name:'+ 0,5 °C',exact:true}).click();await expect(page.getByRole('status')).toHaveText('Preview updated');expect(await page.evaluate(()=>window.calls)).toEqual([{domain:'climate',service:'set_temperature',data:{temperature:19.5,entity_id:'climate.test_virtual'}}]);await page.evaluate(async()=>{window.panel.room='climate.test_physical';await window.panel.send('climate','set_temperature',{temperature:25})});expect(await page.evaluate(()=>window.calls.length)).toBe(1)});
test('copy and save virtual schedule',async({page})=>{await page.getByRole('button',{name:/Demo room/}).click();await page.getByRole('button',{name:'Edit schedule'}).click();await page.getByRole('button',{name:'Copy full week'}).click();await page.getByRole('button',{name:'Save schedule'}).click();await expect(page.getByRole('status')).toHaveText('Preview updated');const calls=await page.evaluate(()=>window.calls);expect(calls).toHaveLength(1);expect(calls[0].service).toBe('set_preview_schedule');expect(calls[0].data.blocks.map(b=>b.weekday)).toEqual([0,1,2,3,4,5,6])});
test('failed service reports error',async({page})=>{await page.getByRole('button',{name:/Demo room/}).click();await page.evaluate(()=>window.rejectCalls=true);await page.getByRole('button',{name:'+ 0,5 °C',exact:true}).click();await expect(page.getByRole('status')).toContainText('Simulated outage')});
test('Dutch locale and responsive overview',async({page})=>{await page.evaluate(()=>window.setLocale('nl'));await expect(page.getByRole('heading',{name:'Verwarming',exact:true})).toBeVisible();expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)});

test('cancel schedule without service call',async({page})=>{await page.getByRole('button',{name:/Demo room/}).click();await page.getByRole('button',{name:'Edit schedule'}).click();await page.getByRole('button',{name:'Copy full week'}).click();await page.getByRole('button',{name:'Cancel',exact:true}).click();await expect(page.getByRole('button',{name:'Edit schedule'})).toBeVisible();expect(await page.evaluate(()=>window.calls)).toEqual([])});
test('copy workdays only',async({page})=>{await page.getByRole('button',{name:/Demo room/}).click();await page.getByRole('button',{name:'Edit schedule'}).click();await page.getByRole('button',{name:'Copy Mon–Fri'}).click();await page.getByRole('button',{name:'Save schedule'}).click();await expect(page.getByRole('status')).toHaveText('Preview updated');expect(await page.evaluate(()=>window.calls[0].data.blocks.map(b=>b.weekday))).toEqual([0,1,2,3,4])});
test('duration service targets virtual room',async({page})=>{await page.getByRole('button',{name:/Demo room/}).click();await page.getByLabel('Override duration').selectOption('unlimited');await page.getByRole('button',{name:'Apply duration'}).click();await expect(page.getByRole('status')).toHaveText('Preview updated');expect(await page.evaluate(()=>window.calls[0])).toEqual({domain:'advanced_tado',service:'set_preview_override',data:{temperature:19,duration:'unlimited',entity_id:'climate.test_virtual'}})});
test('duplicate start time blocks save',async({page})=>{await page.getByRole('button',{name:/Demo room/}).click();await page.getByRole('button',{name:'Edit schedule'}).click();await page.getByRole('button',{name:'+ Add block'}).click();await page.getByLabel('Start time').first().fill('07:00');await page.getByRole('button',{name:'Save schedule'}).click();await expect(page.getByRole('status')).toContainText('Check duplicate');expect(await page.evaluate(()=>window.calls)).toEqual([])});

test('weekend copy, edit and remove block',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('20');
 await page.getByRole('button',{name:'Copy Sat–Sun'}).click();
 await page.getByRole('button',{name:'Sat',exact:true}).click();
 await page.getByRole('button',{name:'×',exact:true}).click();
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 expect(await page.evaluate(()=>window.calls[0].data.blocks)).toEqual([{weekday:0,minute:420,temperature:20},{weekday:6,minute:420,temperature:20}]);
});
test('off and resume schedule target only virtual room',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Virtual off'}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 await page.getByRole('button',{name:'Resume schedule'}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 expect(await page.evaluate(()=>window.calls)).toEqual([
 {domain:'climate',service:'set_hvac_mode',data:{hvac_mode:'off',entity_id:'climate.test_virtual'}},
 {domain:'climate',service:'set_preset_mode',data:{preset_mode:'schedule',entity_id:'climate.test_virtual'}}]);
});
test('keyboard navigation and back',async({page})=>{
 const card=page.getByRole('button',{name:/Demo room/});
 await card.focus();await card.press('Enter');
 await expect(page.getByRole('heading',{name:'Weekly schedule'})).toBeVisible();
 await page.getByRole('button',{name:'← Rooms'}).click();
 await expect(card).toBeVisible();
 await card.focus();await card.press('Space');
 await expect(page.getByRole('heading',{name:'Weekly schedule'})).toBeVisible();
});
test('empty overview has guidance',async({page})=>{
 await page.evaluate(()=>{window.panel.hass={...window.panel._hass,states:{}}});
 await expect(page.getByText('Add a Tado room via Integrations.')).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('read-only room and window heat data',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass,states:{...p._hass.states,
 'sensor.linked':{entity_id:'sensor.linked',attributes:{advanced_tado_preview:true,entry_key:'demo',humidity:45,window:'on',hvac_action:'heating',cloud:{heat_percentage:42}}},
 'sensor.other':{entity_id:'sensor.other',attributes:{advanced_tado_preview:true,entry_key:'other',room:'Readout only',current_temperature:17}}}}});
 await expect(page.getByText('Read only',{exact:true})).toBeVisible();
 await expect(page.getByText(/Window open/)).toBeVisible();
 await expect(page.getByText(/Heating power 42%/)).toBeVisible();
 await expect(page.getByRole('button',{name:/Readout only/})).toHaveCount(0);
});
test('failed schedule save keeps draft',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('22');
 await page.evaluate(()=>window.rejectCalls=true);
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('status')).toContainText('Simulated outage');
 await expect(page.getByLabel('Temperature',{exact:true})).toHaveValue('22');
 await page.evaluate(()=>window.rejectCalls=false);
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('button',{name:'Edit schedule'})).toBeVisible();
 expect(await page.evaluate(()=>window.calls[1].data.blocks[0].temperature)).toBe(22);
});

test('temperature bounds and decrement',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'− 0,5 °C',exact:true}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 expect(await page.evaluate(()=>window.calls[0].data.temperature)).toBe(18.5);
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.temperature=5;p.render()});
 await page.getByRole('button',{name:'− 0,5 °C',exact:true}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 expect(await page.evaluate(()=>window.calls[1].data.temperature)).toBe(5);
});
test('blank schedule temperature rejected',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('');
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('status')).toContainText('Check duplicate');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('deadline and localized RTL layout',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.override_deadline=1797253200;window.setLocale('ar')});
 await expect(page.locator('advanced-tado-panel main')).toHaveAttribute('dir','rtl');
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.getByText(/^End time:/)).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('busy guard prevents duplicate service requests',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.evaluate(async()=>{const p=window.panel;let release;p._hass.callService=async(...args)=>{window.calls.push(args);await new Promise(r=>release=r)};const first=p.send('climate','set_temperature',{temperature:20});await p.send('climate','set_temperature',{temperature:21});release();await first});
 expect(await page.evaluate(()=>window.calls.length)).toBe(1);
 await expect(page.getByRole('status')).toHaveText('Preview updated');
});
test('missing readings and localized legacy language fallback',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;const a=p._hass.states['climate.test_virtual'].attributes;delete a.temperature;delete a.current_temperature;delete a.schedule_blocks;p.hass={...p._hass,locale:undefined,language:'nl'}});
 await expect(page.getByRole('heading',{name:'Verwarming'})).toBeVisible();
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.locator('advanced-tado-panel .room-control .temp')).toHaveText('— °C');
 await expect(page.locator('advanced-tado-panel .control-metric').first().locator('strong')).toHaveText('— °C');
 await page.getByRole('button',{name:'+ 0,5 °C',exact:true}).click();
 expect(await page.evaluate(()=>window.calls[0].data.temperature)).toBe(20.5);
 await page.getByRole('button',{name:'Weekschema bewerken'}).click();
 await expect(page.getByLabel('Starttijd')).toHaveCount(0);
});
test('blank start time rejected without sending',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.getByLabel('Start time').fill('');
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('status')).toContainText('Check duplicate');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('full day cannot add another default half-hour block',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.evaluate(()=>{const p=window.panel;p.draft=Array.from({length:48},(_,i)=>({weekday:0,minute:i*30,temperature:19}));p.render()});
 await page.getByRole('button',{name:'+ Add block'}).click();
 expect(await page.evaluate(()=>window.panel.draft.length)).toBe(48);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('non Error service failure is displayed',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.evaluate(()=>{window.panel._hass.callService=async()=>{throw 'offline'}});
 await page.getByRole('button',{name:'+ 0,5 °C',exact:true}).click();
 await expect(page.getByRole('status')).toContainText('offline');
});

test('uninitialized panel and default locale are safe',async({page})=>{
 await page.evaluate(()=>{const p=document.createElement('advanced-tado-panel');p.render();p.hass={...window.panel._hass,locale:undefined,language:undefined};document.body.append(p)});
 await expect(page.getByRole('heading',{name:'Heating',exact:true})).toHaveCount(2);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('readout gaps and planned action labels',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.planned_action='heat';p._hass.states['climate.test_virtual'].attributes.preset_mode='schedule';p.hass={...p._hass,states:{...p._hass.states,
 'sensor.linked':{entity_id:'sensor.linked',attributes:{advanced_tado_preview:true,entry_key:'demo',target_temperature:19,cloud:{}}},
 'sensor.other':{entity_id:'sensor.other',attributes:{advanced_tado_preview:true,entry_key:'other',room:'No reading'}}}}});
 await expect(page.getByRole('button',{name:/Demo room/}).getByText('Heating power —',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:/Demo room/}).locator('.heat-bars')).toHaveAttribute('data-known','false');
 await expect(page.getByText('No reading',{exact:true})).toBeVisible();
 const card=page.getByRole('button',{name:/Demo room/});await card.focus();await card.press('Escape');
 await expect(card).toBeVisible();await card.click();
 await expect(page.getByText('Planned action: Heat · Mode: Schedule')).toBeVisible();
 await expect(page.getByText('Indoor 18 °C · Actual target 19 °C')).toBeVisible();
});
test('invalid schedule boundaries do not reach service',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 for(const patch of [{minute:-1},{minute:1440},{temperature:4},{temperature:26}]){
  await page.evaluate(patch=>{const p=window.panel;p.draft=[{weekday:0,minute:420,temperature:19,...patch}];p.render()},patch);
  await page.getByRole('button',{name:'Save schedule'}).click();
  await expect(page.getByRole('status')).toContainText('Check duplicate');
 }
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('regional translation response and invalid locale fallback',async({page})=>{
 await page.route('**/translations/fr-ca.json',route=>route.fulfill({json:{heating:'Chauffage test',humidity:'',unknown:'ignored'}}));
 await page.evaluate(async()=>{await window.panel.i18n.setLocale('fr_CA')});
 await expect(page.getByRole('heading',{name:'Chauffage test'})).toBeVisible();
 await page.evaluate(async()=>{await window.panel.i18n.setLocale('bad locale!')});
 await expect(page.getByRole('heading',{name:'Heating',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('failed translation fetch falls back without stale locale overwrite',async({page})=>{
 await page.route('**/translations/fr.json',async route=>{
  await route.fulfill({status:200,contentType:'application/json',body:'invalid json'});
 });
 await page.evaluate(async()=>{await window.panel.i18n.setLocale('fr')});
 await expect(page.getByRole('heading',{name:'Heating',exact:true})).toBeVisible();
 await page.evaluate(async()=>{const p=window.panel;const original=window.fetch;let release;window.fetch=()=>new Promise(r=>release=r);try{const pending=p.i18n.setLocale('de');await p.i18n.setLocale('nl');release(new Response(JSON.stringify({heating:'STALE'})));await pending;}finally{window.fetch=original}});
 await expect(page.getByRole('heading',{name:'Verwarming',exact:true})).toBeVisible();
});

test('default translator callback and unknown key in Chromium',async({page})=>{
 const result=await page.evaluate(async()=>{
  const {Translator}=await import('/custom_components/advanced_tado/frontend/i18n.js');
  const translator=new Translator();
  await translator.setLocale('nl');
  return [translator.t('heating'),translator.t('unknown_test_key')];
 });
 expect(result).toEqual(['Verwarming','unknown_test_key']);
});
test('superseded failed regional request stops before base fallback',async({page})=>{
 const result=await page.evaluate(async()=>{
  const {Translator}=await import('/custom_components/advanced_tado/frontend/i18n.js');
  const calls=[];let release;const original=window.fetch;
  const translator=new Translator();
  window.fetch=url=>{calls.push(String(url));return new Promise(r=>release=r)};
  try{
   const pending=translator.setLocale('fr-CA');
   await translator.setLocale('nl');
   release(new Response('',{status:404}));
   await pending;
   return {calls,locale:translator.locale,heating:translator.t('heating')};
  }finally{window.fetch=original}
 });
 expect(result.calls).toHaveLength(1);
 expect(result.locale).toBe('nl');
 expect(result.heating).toBe('Verwarming');
});
test('source state updates preserve draft and busy status',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('22');
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass}});
 await expect(page.getByLabel('Temperature',{exact:true})).toHaveValue('22');
 await page.getByRole('button',{name:'Cancel',exact:true}).click();
 const result=await page.evaluate(async()=>{
  const p=window.panel;let release;
  p._hass.callService=()=>new Promise(r=>release=r);
  const pending=p.send('climate','set_temperature',{temperature:21});
  const root=p.shadowRoot.firstChild;
  p.hass={...p._hass,locale:{language:'nl'}};
  const unchanged=root===p.shadowRoot.firstChild;
  release();await pending;
  return unchanged;
 });
 expect(result).toBe(true);
 await expect(page.getByRole('status')).toHaveText('Voorbeeld bijgewerkt');
});
test('read-only sensor alone and duplicate module registration',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass,states:{'sensor.solo':{entity_id:'sensor.solo',attributes:{advanced_tado_preview:true,entry_key:'solo',room:'Solo sensor',current_temperature:18}}}}});
 await expect(page.getByText('Solo sensor')).toBeVisible();
 await expect(page.getByText('Read only',{exact:true})).toBeVisible();
 const same=await page.evaluate(async()=>{const before=customElements.get('advanced-tado-panel');await import('/custom_components/advanced_tado/frontend/heating-panel.js?duplicate=1');return before===customElements.get('advanced-tado-panel')});
 expect(same).toBe(true);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('duration selection with missing target uses safe default',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;delete p._hass.states['climate.test_virtual'].attributes.temperature;p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByLabel('Override duration').selectOption('1h');
 await page.getByRole('button',{name:'Apply duration'}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 expect(await page.evaluate(()=>window.calls)).toEqual([{domain:'advanced_tado',service:'set_preview_override',data:{temperature:20,duration:'1h',entity_id:'climate.test_virtual'}}]);
});
test('superseded final rejected translation cannot notify',async({page})=>{
 const result=await page.evaluate(async()=>{
  const {Translator}=await import('/custom_components/advanced_tado/frontend/i18n.js');
  const original=window.fetch;let reject;const notifications=[];
  const translator=new Translator(()=>notifications.push(translator.locale));
  window.fetch=()=>new Promise((_,r)=>reject=r);
  try{
   const pending=translator.setLocale('fr');
   await translator.setLocale('nl');
   reject(Error('offline'));
   await pending;
   return {notifications,locale:translator.locale,heating:translator.t('heating')};
  }finally{window.fetch=original}
 });
 expect(result).toEqual({notifications:['nl'],locale:'nl',heating:'Verwarming'});
});

test('history periods render measured values and explicit gaps',async({page},testInfo)=>{
 await page.evaluate(()=>{
  const p=window.panel;
  p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo',room:'Demo room'}};
  window.historyCalls=[];
  p._hass.callWS=async request=>{
   window.historyCalls.push(request);
   return {start:100,end:200,samples:[{time:100,current_temperature:18,target_temperature:20,humidity:45,heat_percentage:0},{time:150,current_temperature:null,target_temperature:20,humidity:null,heat_percentage:50},{time:200,current_temperature:19,target_temperature:21,humidity:50,heat_percentage:100}]};
  };
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 for(const period of ['24h','7d','30d']){
  await page.getByRole('button',{name:period,exact:true}).click();
  await expect(page.getByRole('img',{name:'Indoor',exact:true})).toBeVisible();
  await expect(page.getByRole('button',{name:period,exact:true})).toHaveAttribute('aria-pressed','true');
 }
 await expect(page.getByRole('img',{name:'Indoor',exact:true}).locator('path')).toHaveAttribute('d',/M.*M/);
 const charts=page.locator('advanced-tado-panel .history-charts');
 await expect(charts).toBeVisible();
 const columns=await charts.evaluate(el=>getComputedStyle(el).gridTemplateColumns.split(' ').length);
 expect(columns).toBe(page.viewportSize().width>=900?2:1);
 const controls=page.locator('advanced-tado-panel .history-controls');
 const zoom=page.locator('advanced-tado-panel .history-zoom');
 await expect(controls.getByRole('button',{name:'30d',exact:true})).toHaveCSS('background-color','rgb(80, 117, 100)');
 for(const group of [controls,zoom]){
  expect(await group.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
  for(const button of await group.getByRole('button').all()){
   expect((await button.boundingBox()).height).toBeGreaterThanOrEqual(44);
  }
 }
 await captureEvidence(page,{path:testInfo.outputPath('visual-history-measured.png'),fullPage:true,animations:'disabled'});
 await page.getByRole('button',{name:'Refresh history'}).click();
 await expect(page.getByRole('img',{name:'Heating power',exact:true})).toBeVisible();
 expect((await page.evaluate(()=>window.historyCalls)).map(x=>x.period)).toEqual(['24h','7d','30d','30d']);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('history loading empty failure and null metrics',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  p._hass.callWS=()=>new Promise(resolve=>window.finishHistory=resolve);p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 await expect(page.getByText('Loading history…')).toBeVisible();
 await page.evaluate(()=>window.finishHistory({start:100,end:200,samples:[]}));
 await expect(page.getByText('No recorded history')).toBeVisible();
 await page.evaluate(()=>window.panel._hass.callWS=async()=>{throw Error('offline')});
 await page.getByRole('button',{name:'Refresh history'}).click();
 await expect(page.getByText('History unavailable')).toBeVisible();
 await page.evaluate(()=>window.panel._hass.callWS=async()=>({start:100,end:200,samples:[{time:100}]}));
 await page.getByRole('button',{name:'Refresh history'}).click();
 await expect(page.getByRole('img',{name:'Indoor',exact:true})).toBeVisible();
 await expect(page.getByRole('img',{name:'Indoor',exact:true}).locator('path')).toHaveAttribute('d','');
});
test('history stale success and failure cannot replace latest period or room',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  window.pendingHistory=[];
  p._hass.callWS=()=>new Promise((resolve,reject)=>window.pendingHistory.push({resolve,reject}));p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 await page.getByRole('button',{name:'7d',exact:true}).click();
 await page.evaluate(()=>{window.pendingHistory[1].resolve({start:100,end:200,samples:[]});window.pendingHistory[0].resolve({start:100,end:200,samples:[{time:100,current_temperature:18}]})});
 await expect(page.getByText('No recorded history')).toBeVisible();
 await page.getByRole('button',{name:'30d',exact:true}).click();
 await page.getByRole('button',{name:/Rooms/}).click();
 await page.evaluate(()=>window.pendingHistory[2].reject(Error('obsolete')));
 await expect(page.getByRole('heading',{name:'Demo room'})).toBeVisible();
 expect(await page.evaluate(()=>window.panel.history)).toBeNull();
});

test('history metric visibility and zoom stay local without extra requests',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;
  p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  window.historyCalls=[];
  p._hass.callWS=async request=>{
   window.historyCalls.push(request);
   return {start:100,end:200,samples:[{time:100,current_temperature:18,humidity:45,heat_percentage:0},{time:150,current_temperature:19,humidity:50,heat_percentage:50},{time:200,current_temperature:20,humidity:55,heat_percentage:100}]};
  };p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 await expect(page.getByRole('img',{name:'Heating power',exact:true})).toBeVisible();
 for(const [button,image] of [[/Heating power ·/,'Heating power'],[/RH ·/,'RH']]){
  await page.getByRole('button',{name:button}).click();
  await expect(page.getByRole('img',{name:image,exact:true})).toHaveCount(0);
  await expect(page.getByRole('button',{name:button})).toHaveAttribute('aria-pressed','false');
  await page.getByRole('button',{name:button}).click();
  await expect(page.getByRole('img',{name:image,exact:true})).toBeVisible();
 }
 await expect(page.getByRole('button',{name:'Zoom out',exact:true})).toBeDisabled();
 for(let i=0;i<3;i++)await page.getByRole('button',{name:'Zoom in',exact:true}).click();
 await expect(page.getByRole('button',{name:'Zoom in',exact:true})).toBeDisabled();
 await expect(page.getByRole('img',{name:'Indoor',exact:true}).locator('path')).toHaveAttribute('d',/^M4 /);
 await page.getByRole('button',{name:'Zoom out',exact:true}).click();
 expect(await page.evaluate(()=>window.panel.historyZoom)).toBe(4);
 await page.getByRole('button',{name:'Reset zoom'}).click();
 expect(await page.evaluate(()=>window.panel.historyZoom)).toBe(1);
 expect(await page.evaluate(()=>window.historyCalls.length)).toBe(1);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('warming analysis shows measured errors and latest validation rows',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;
  p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  p._hass.callWS=async()=>({start:100,end:200,samples:[{time:100,current_temperature:18}],analysis:{weather:{total_cycles:6,measured_cycles:6,bands:[{minimum:-5,maximum:0,count:3,rate:1.2},{minimum:5,maximum:10,count:3,rate:1.8}],validation_count:3,baseline_mae:12,weather_mae:8,status:'measured'},cycle_count:6,rate:1.5,estimated_minutes:80,status:'estimated',quality:{count:3,mae_minutes:2.5,bias_minutes:-1,status:'measured'},validations:[{start:100,predicted_minutes:40,actual_minutes:41,error_minutes:-1},{start:150,predicted_minutes:80,actual_minutes:78,error_minutes:2}]}});
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Warming analysis'})).toBeVisible();
 await expect(page.getByText('Estimated warming time: 80 min')).toBeVisible();
 await expect(page.getByText('Baseline mean absolute error: 12 min')).toBeVisible();
 await expect(page.getByText('Weather model mean absolute error: 8 min')).toBeVisible();
 await expect(page.getByText('-5 – <0 °C · 3 · 1.2 °C/h')).toBeVisible();
 await expect(page.getByText('Mean absolute error: 2.5 min')).toBeVisible();
 await expect(page.getByRole('table').locator('tbody tr')).toHaveCount(2);
 const graph=page.getByRole('img',{name:'Predicted versus actual warming time'});
 await expect(graph).toBeVisible();
 await expect(graph.locator('rect')).toHaveCount(6);
 await expect(graph.locator('rect').nth(2)).toHaveAttribute('y','120');
 await expect(graph.locator('rect').nth(5)).toHaveAttribute('y','102');
 await expect(page.getByRole('table').locator('tbody tr').first()).toContainText('80');
 await page.evaluate(()=>window.setLocale('nl'));
 await expect(page.getByRole('heading',{name:'Opwarmanalyse'})).toBeVisible();
 await expect(page.getByRole('img',{name:'Voorspelde versus werkelijke opwarmduur'})).toBeVisible();
 await expect(page.getByText('Gemiddelde absolute afwijking: 2,5 min')).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('warming analysis insufficient evidence is not displayed as zero',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;
  p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  p._hass.callWS=async()=>({start:100,end:200,samples:[],analysis:{weather:{total_cycles:0,measured_cycles:0,bands:[],validation_count:0,baseline_mae:null,weather_mae:null,status:'insufficient_data'},cycle_count:0,rate:null,estimated_minutes:null,status:'insufficient_data',quality:{count:0,mae_minutes:null,bias_minutes:null,status:'insufficient_data'},validations:[]}});
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 await expect(page.getByText('Estimated warming time: — min')).toBeVisible();
 await expect(page.getByText('Insufficient comparable measurements')).toBeVisible();
 await expect(page.getByText('Insufficient historical validation data.')).toBeVisible();
 await expect(page.getByText('Insufficient data or invalid input for an estimate.')).toBeVisible();
 await expect(page.getByRole('table')).toHaveCount(0);
 await expect(page.getByText('No recorded history')).toBeVisible();
});

test('warming comparison handles zero error and zero duration without invalid coordinates',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  p._hass.callWS=async()=>({start:100,end:200,samples:[{time:100}],analysis:{cycle_count:4,rate:1,estimated_minutes:0,status:'estimated',quality:{count:1,mae_minutes:null,bias_minutes:null,status:'insufficient_data'},validations:[{start:100,predicted_minutes:0,actual_minutes:0,error_minutes:0}]}});
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 const graph=page.getByRole('img',{name:'Predicted versus actual warming time'});
 await expect(graph.locator('rect')).toHaveCount(3);
 expect(await graph.locator('rect').evaluateAll(bars=>bars.every(b=>['x','y','width','height'].every(k=>Number.isFinite(Number(b.getAttribute(k))))))).toBe(true);
 await expect(graph.locator('rect').nth(2)).toHaveAttribute('height','0');
});

test('calm room tiles distinguish actual heating, window pause and virtual target',async({page})=>{
 const card=page.getByRole('button',{name:/Demo room/});
 await expect(card).toHaveClass(/cool/);
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.design']={entity_id:'sensor.design',attributes:{advanced_tado_preview:true,entry_key:'demo',hvac_action:'heating'}};p.render()});
 await expect(card).toHaveClass(/hot/);
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.design'].attributes.window='on';p.render()});
 await expect(card).toHaveClass(/paused/);
 await expect(card.getByText('Window open',{exact:true})).toHaveCount(1);
 await expect(card.locator('.window-mark')).toHaveAttribute('aria-hidden','true');
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.design'].attributes.window='off';p._hass.states['sensor.design'].attributes.hvac_action='idle';p._hass.states['climate.test_virtual'].state='off';p.render()});
 await expect(card).toHaveClass(/inactive/);
 await expect(card.locator('.window-mark')).toHaveCount(0);
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].state='heat';p._hass.states['climate.test_virtual'].attributes.current_temperature=21;p.render()});
 await expect(card).toHaveClass(/idle/);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});
test('vertical preview control and weekly strip preserve virtual-only commands',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.schedule_blocks=[{weekday:0,minute:0,temperature:16},{weekday:0,minute:420,temperature:20},{weekday:0,minute:600,temperature:18},{weekday:1,minute:420,temperature:20}];p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 const slider=page.getByRole('slider',{name:'Virtual target temperature'});
 await expect(slider).toBeVisible();
 await page.getByRole('button',{name:'Group identical days'}).click();
 await expect(page.locator('advanced-tado-panel .schedule-day')).toHaveCount(7);
 await expect(page.locator('advanced-tado-panel .schedule-day').first().locator('.schedule-segment')).toHaveCount(3);
 await slider.fill('21.5');
 expect(await page.evaluate(()=>window.calls.at(-1).data)).toEqual({temperature:21.5,entity_id:'climate.test_virtual'});
});
test('preheat advice displays measured performance and missing evidence separately',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.preheat={recommendation:{status:'planned',start_at:1797253200,target_at:1797257400,target:20,lead_minutes:70},reliability:{status:'measured',count:10,margin_minutes:10,within_tolerance_percent:80,tolerance_minutes:10,mae_minutes:6,bias_minutes:-2},learned_rate:2,learned_cycle_count:5};p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.getByRole('heading',{name:'Smart preheating'})).toBeVisible();
 await expect(page.getByText('80%',{exact:true})).toBeVisible();
 await expect(page.getByText('70 min',{exact:true})).toBeVisible();
 await page.evaluate(()=>{const p=window.panel;const a=p._hass.states['climate.test_virtual'].attributes.preheat;a.recommendation={status:'insufficient_data',start_at:null,target_at:null,target:null,lead_minutes:null};a.reliability={status:'insufficient_data',count:0,margin_minutes:null,within_tolerance_percent:null,tolerance_minutes:10,mae_minutes:null,bias_minutes:null};a.learned_rate=null;a.learned_cycle_count=0;window.setLocale('nl')});
 await expect(page.getByRole('heading',{name:'Slimme voorverwarming'})).toBeVisible();
 await expect(page.getByText('Onvoldoende recente betrouwbare metingen')).toBeVisible();
 await expect(page.getByText('Onvoldoende historische validatiegegevens.')).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('combined climate report preserves gaps, dual units and local metric toggles',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.combined']={entity_id:'sensor.combined',attributes:{advanced_tado_preview:true,entry_key:'demo'}};window.combinedCalls=0;p._hass.callWS=async()=>{window.combinedCalls++;return {start:100,end:400,samples:[{time:100,current_temperature:18,target_temperature:20,humidity:45,heat_percentage:0},{time:200,current_temperature:null,target_temperature:20,humidity:null,heat_percentage:50},{time:300,current_temperature:19,target_temperature:21,humidity:50,heat_percentage:100}]}};p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 const graph=page.getByRole('img',{name:'Combined climate report'});
 await expect(graph).toBeVisible();
 await expect(graph.locator('path[data-metric="target_temperature"]')).toHaveAttribute('stroke-dasharray','5 3');
 expect((await graph.locator('path[data-metric="current_temperature"]').getAttribute('d')).match(/M/g)).toHaveLength(2);
 await expect(graph.locator('rect[data-metric="heat_percentage"]')).toHaveCount(3);
 await page.getByRole('button',{name:/Heating power ·/}).click();
 await expect(graph.locator('[data-metric="heat_percentage"]')).toHaveCount(0);
 await page.getByRole('button',{name:/Heating power ·/}).click();
 await expect(graph.locator('rect[data-metric="heat_percentage"]')).toHaveCount(3);
 await page.getByRole('button',{name:'Zoom in'}).click();
 expect(await page.evaluate(()=>window.combinedCalls)).toBe(1);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});

test('room navigation separates controls schedule and insights without losing draft',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.navigation']={entity_id:'sensor.navigation',attributes:{advanced_tado_preview:true,entry_key:'demo'}};p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 const nav=page.getByRole('navigation',{name:'Room navigation'});
 await expect(nav).toHaveCSS('position','static');
 await expect(nav.getByRole('button',{name:'Overview'})).toHaveAttribute('aria-pressed','true');
 const slider=page.getByRole('slider');
 await slider.scrollIntoViewIfNeeded();
 const navBox=await nav.boundingBox(), sliderBox=await slider.boundingBox();
 expect(navBox.y+navBox.height).toBeLessThanOrEqual(sliderBox.y);
 const history=page.getByRole('button',{name:'24h',exact:true});
 await history.scrollIntoViewIfNeeded();
 const scrolledNav=await nav.boundingBox(), historyBox=await history.boundingBox();
 expect(scrolledNav.y+scrolledNav.height).toBeLessThanOrEqual(historyBox.y);
 await nav.getByRole('button',{name:'Controls'}).click();
 await expect(page.getByRole('slider')).toBeVisible();
 await expect(page.getByRole('heading',{name:'Weekly schedule'})).toHaveCount(0);
 await expect(page.getByRole('button',{name:'24h',exact:true})).toHaveCount(0);
 await nav.getByRole('button',{name:'Weekly schedule'}).click();
 await expect(page.getByRole('slider')).toHaveCount(0);
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('22');
 await nav.getByRole('button',{name:'Insights'}).click();
 await expect(page.getByRole('button',{name:'24h',exact:true})).toBeVisible();
 await expect(page.getByRole('heading',{name:'Weekly schedule'})).toHaveCount(0);
 await nav.getByRole('button',{name:'Weekly schedule'}).click();
 await expect(page.getByLabel('Temperature',{exact:true})).toHaveValue('22');
 await page.getByRole('button',{name:'Cancel',exact:true}).click();
 await nav.getByRole('button',{name:'Overview'}).click();
 await expect(page.getByRole('slider')).toBeVisible();
 await expect(page.getByRole('heading',{name:'Weekly schedule'})).toBeVisible();
 await expect(page.getByRole('button',{name:'24h',exact:true})).toBeVisible();
 await page.getByRole('button',{name:'← Rooms'}).click();
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(nav.getByRole('button',{name:'Overview'})).toHaveAttribute('aria-pressed','true');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});

test('matching day scope applies edits and additions only to selected identical schedules',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.schedule_blocks=[{weekday:0,minute:420,temperature:20},{weekday:1,minute:420,temperature:20},{weekday:2,minute:420,temperature:18}];p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Edit schedule'}).click();
 await expect(page.getByText('Matching days: Mon, Tue')).toBeVisible();
 await page.getByRole('button',{name:'All matching days'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('21');
 await page.getByRole('button',{name:'+ Add block'}).click();
 await page.getByLabel('Start time').first().fill('06:00');
 await page.getByRole('button',{name:'×',exact:true}).first().click();
 await page.getByRole('button',{name:'This day only'}).click();
 await page.getByLabel('Temperature',{exact:true}).fill('22');
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 const blocks=await page.evaluate(()=>window.calls.at(-1).data.blocks);
 expect(blocks.sort((a,b)=>a.weekday-b.weekday)).toEqual([{weekday:0,minute:420,temperature:22},{weekday:1,minute:420,temperature:21},{weekday:2,minute:420,temperature:18}]);
});

test('effective schedule overview groups only equal day curves including overnight carry',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.schedule_blocks=[
 {weekday:0,minute:420,temperature:20},{weekday:0,minute:1200,temperature:16},
 {weekday:1,minute:0,temperature:16},{weekday:1,minute:420,temperature:20},{weekday:1,minute:600,temperature:20},{weekday:1,minute:1200,temperature:16},
 {weekday:2,minute:1200,temperature:18},{weekday:6,minute:1200,temperature:16}];p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 const toggle=page.getByRole('button',{name:'Group identical days'});
 await expect(toggle).toHaveAttribute('aria-pressed','true');
 const rows=page.locator('advanced-tado-panel .schedule-day');
 await expect(rows).toHaveCount(4);
 await expect(rows.first()).toContainText('Mon, Tue');
 await expect(rows.first().locator('.schedule-segment')).toHaveCount(3);
 await expect(rows.nth(1)).toContainText('Wed');
 await expect(rows.nth(2)).toContainText('Thu, Fri, Sat');
 await expect(rows.nth(3)).toContainText('Sun');
 await toggle.click();
 await expect(rows).toHaveCount(7);
 await toggle.click();
 await expect(rows).toHaveCount(4);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('graphical schedule blocks open editor and support precise insertion without physical commands',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.schedule_blocks=[{weekday:0,minute:420,temperature:20},{weekday:0,minute:1200,temperature:16},{weekday:1,minute:420,temperature:20},{weekday:1,minute:1200,temperature:16}];p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:/Edit time block Mon, Tue · 07:00/}).click();
 await expect(page.locator('advanced-tado-panel .selected-block')).toHaveCount(1);
 await page.getByRole('button',{name:'20:00 · 16 °C'}).click();
 await expect(page.locator('advanced-tado-panel .selected-block input[type=time]')).toHaveValue('20:00');
 await page.getByLabel('New block start').fill('12:15');
 await page.getByRole('button',{name:'Insert time block'}).click();
 await expect(page.locator('advanced-tado-panel .selected-block input[type=time]')).toHaveValue('12:15');
 await expect(page.locator('advanced-tado-panel .selected-block input[type=number]')).toHaveValue('20');
 await page.getByLabel('New block start').fill('12:15');
 await page.getByRole('button',{name:'Insert time block'}).click();
 await expect(page.getByRole('status')).toContainText('Check duplicate');
 await page.getByRole('button',{name:'Save schedule'}).click();
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 const calls=await page.evaluate(()=>window.calls);
 expect(calls).toHaveLength(1);
 expect(calls[0].data.entity_id).toBe('climate.test_virtual');
 expect(calls[0].data.blocks).toContainEqual({weekday:0,minute:735,temperature:20});
 expect(calls[0].data.blocks.some(b=>b.weekday===1&&b.minute===735)).toBe(false);
});
test('graphical carry segment opens correct day and keyboard activation is supported',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.schedule_blocks=[{weekday:0,minute:420,temperature:20},{weekday:0,minute:1200,temperature:16}];p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 const carry=page.getByRole('button',{name:/Edit time block Mon · 00:00/});
 await carry.focus();await carry.press('Space');
 await expect(page.locator('advanced-tado-panel .selected-block')).toHaveCount(0);
 await page.getByLabel('New block start').fill('06:00');
 await page.getByRole('button',{name:'Insert time block'}).click();
 await expect(page.locator('advanced-tado-panel .selected-block input[type=number]')).toHaveValue('18');
 await page.getByRole('button',{name:'Cancel',exact:true}).click();
 await page.getByRole('button',{name:/Edit time block Mon · 00:00/}).press('Escape');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('climate report marks observed events without guessing manual or preheat cause',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.events']={entity_id:'sensor.events',attributes:{advanced_tado_preview:true,entry_key:'demo'}};p._hass.callWS=async()=>({start:100,end:400,samples:[{time:100,current_temperature:18},{time:400,current_temperature:20}],events:[{time:50,kind:'window_off'},{time:150,kind:'window_on'},{time:350,kind:'target_changed',value:20},{time:450,kind:'away_on'}]});p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'24h',exact:true}).click();
 const graph=page.getByRole('img',{name:'Combined climate report'});
 await expect(graph.locator('[data-event]')).toHaveCount(2);
 await expect(page.locator('advanced-tado-panel .history-events')).toContainText('Window opened');
 await expect(page.locator('advanced-tado-panel .history-events')).toContainText('Actual target changed · 20 °C');
 await page.getByRole('button',{name:'Zoom in'}).click();
 await expect(graph.locator('[data-event]')).toHaveCount(1);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('battery warning and device status retain unknown and serial information',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.battery_demo']={entity_id:'sensor.battery_demo',attributes:{advanced_tado_preview:true,entry_key:'demo',device_available:true,batteries:[{name:'Knob',serial:'SN-TEST',percentage:10,low:true},{name:'Second knob',serial:null,percentage:null,low:false},{name:'Third knob',serial:null,percentage:50,low:false}]}};p.render()});
 await expect(page.getByText('⚠ Low battery',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.getByText('Device status: Available',{exact:true})).toBeVisible();
 await expect(page.getByText('Knob · SN-TEST · 10% · Low battery',{exact:true})).toBeVisible();
 await expect(page.getByText('Second knob · —',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:'← Rooms'}).click();
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.battery_demo'].attributes.device_available=false;p._hass.states['sensor.battery_demo'].attributes.batteries=[];p.render()});
 await expect(page.getByText('Unavailable',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.getByText('No battery data available',{exact:true})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('room visual hierarchy and compact navigation fit narrow screens',async({page})=>{
 await page.setViewportSize({width:320,height:740});
 const card=page.getByRole('button',{name:/Demo room/});
 await expect(card).toBeVisible();
 const bounds=await card.boundingBox();
 expect(bounds.x).toBeGreaterThanOrEqual(0);
 expect(bounds.x+bounds.width).toBeLessThanOrEqual(320);
 await card.click();
 const nav=page.locator('advanced-tado-panel .room-nav');
 await expect(nav).toBeVisible();
 const buttons=await nav.locator('button').evaluateAll(nodes=>nodes.map(node=>{const r=node.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,height:r.height}}));
 expect(buttons).toHaveLength(4);
 expect(buttons.every(b=>b.left>=0&&b.right<=320&&b.height>=44)).toBe(true);
 expect(buttons[2].top).toBeGreaterThan(buttons[0].top);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await page.setViewportSize({width:1280,height:800});
 const desktop=await nav.locator('button').evaluateAll(nodes=>nodes.map(node=>node.getBoundingClientRect().top));
 expect(new Set(desktop).size).toBe(1);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('capture visual acceptance evidence for room views',async({page},testInfo)=>{
 await page.evaluate(()=>{
  const p=window.panel, base=p._hass.states['climate.test_virtual'];
  const states={...p._hass.states};
  base.state='heat';
  states['sensor.visual_demo']={entity_id:'sensor.visual_demo',attributes:{advanced_tado_preview:true,entry_key:'demo',humidity:45,hvac_action:'heating',target_temperature:19,device_available:true,batteries:[{name:'Radiator',serial:'DEMO',percentage:10,low:true}],cloud:{heat_percentage:42}}};
  for(const [key,name,temp,mode,window] of [['office','Office',21,'heat','off'],['bedroom','Bedroom',17,'heat','on'],['hall','Hall',16,'off','off']]){
   const id='climate.visual_'+key;
   states[id]={entity_id:id,state:mode,attributes:{...base.attributes,entry_key:key,room:name,current_temperature:temp,temperature:19}};
   states['sensor.visual_'+key]={entity_id:'sensor.visual_'+key,attributes:{advanced_tado_preview:true,entry_key:key,humidity:50,window,target_temperature:19,device_available:true}};
  }
  p.hass={...p._hass,states};
 });
 await expect(page.getByRole('button',{name:/Bedroom/})).toBeVisible();
 await captureEvidence(page,{path:testInfo.outputPath('visual-overview.png'),fullPage:true,animations:'disabled'});
 await page.getByRole('button',{name:/Demo room/}).click();
 const nav=page.locator('advanced-tado-panel .room-nav button');
 for(const [index,name] of [[1,'controls'],[2,'schedule'],[3,'insights']]){
  await nav.nth(index).click();
  await expect(nav.nth(index)).toHaveAttribute('aria-pressed','true');
  await captureEvidence(page,{path:testInfo.outputPath('visual-'+name+'.png'),fullPage:true,animations:'disabled'});
 }
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('HA-inspired status footer and neutral control surface',async({page})=>{
 const card=page.getByRole('button',{name:/Demo room/});
 await expect(card.locator('.room-status').last()).toHaveCSS('border-top-left-radius','12px');
 await card.click();
 const control=page.locator('advanced-tado-panel .room-control');
 await expect(control).toHaveCSS('background-color','rgb(255, 255, 255)');
 const slider=control.locator('input[type=range]');
 expect((await slider.boundingBox()).height).toBeGreaterThanOrEqual(220);
 await expect(page.getByRole('button',{name:'+ 0,5 °C',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('capsule temperature scale and live preview preserve virtual-only control',async({page})=>{
 await page.getByRole('button',{name:/Demo room/}).click();
 const panel=page.locator('advanced-tado-panel');
 await expect(panel.locator('.control-metrics')).toContainText('18 °C');
 await expect(panel.locator('.temperature-scale span')).toHaveText(['25°','20°','15°','10°','5°']);
 const slider=panel.locator('input.range');
 await slider.evaluate(el=>{el.value='21.5';el.dispatchEvent(new Event('input',{bubbles:true}));});
 await expect(panel.locator('.temp')).toHaveText('21.5 °C');
 expect(await slider.evaluate(el=>el.style.getPropertyValue('--temperature-fill'))).toBe('82.5%');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
 await slider.dispatchEvent('change');
 await expect(page.getByRole('status')).toHaveText('Preview updated');
 expect(await page.evaluate(()=>window.calls)).toEqual([{domain:'climate',service:'set_temperature',data:{temperature:21.5,entity_id:'climate.test_virtual'}}]);
});


test('room icons and measured heat indicators distinguish unknown from zero',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel,base=p._hass.states['climate.test_virtual'],states={...p._hass.states};
  const names=['Living room','Office','Bedroom','Bathroom','Hall','Attic','Other'];
  const powers=[0,25,50,100,null,-1,101];
  names.forEach((room,i)=>{
   const id='climate.icon_'+i,key='icon'+i;
   states[id]={...base,entity_id:id,attributes:{...base.attributes,room,entry_key:key}};
   const sid='sensor.icon_'+i;
   states[sid]={entity_id:sid,attributes:{advanced_tado_preview:true,entry_key:key,cloud:{heat_percentage:powers[i]}}};
  });
  p.hass={...p._hass,states};
 });
 const names=['Living room','Office','Bedroom','Bathroom','Hall','Attic','Other'];
 const counts=[0,1,2,3,0,0,0];
 for(let i=0;i<names.length;i++){
  const tile=page.getByRole('button',{name:new RegExp(names[i])});
  await expect(tile.locator('.room-icon')).toBeVisible();
  await expect(tile.locator('.heat-bars')).toHaveAttribute('data-known',String(i<4));
  await expect(tile.locator('.heat-bars i[data-active=true]')).toHaveCount(counts[i]);
  await expect(tile).toContainText(i<4?'Heating power '+[0,25,50,100][i]+'%':'Heating power —');
 }
 await page.evaluate(()=>{const p=window.panel;p._hass.states['sensor.icon_6'].attributes.cloud.heat_percentage='50';p.render()});
 await expect(page.getByRole('button',{name:/Other/}).locator('.heat-bars')).toHaveAttribute('data-known','false');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('schedule time axis and current-day marker preserve grouped editing',async({page})=>{
 await page.clock.setFixedTime(new Date(2026,11,14,12,0,0));
 await page.evaluate(()=>{const p=window.panel;p._hass.states['climate.test_virtual'].attributes.schedule_blocks=[
 {weekday:0,minute:0,temperature:16},{weekday:0,minute:420,temperature:19},{weekday:0,minute:1080,temperature:21},
 {weekday:1,minute:0,temperature:16},{weekday:1,minute:420,temperature:19},{weekday:1,minute:1080,temperature:21}];p.render()});
 await page.getByRole('button',{name:/Demo room/}).click();
 const panel=page.locator('advanced-tado-panel');
 const rows=panel.locator('.schedule-day');
 await expect(rows.first().locator('.schedule-axis span')).toHaveText(['00:00','06:00','12:00','18:00','24:00']);
 await expect(rows.first()).toContainText('Mon, Tue');
 const marker=page.getByRole('img',{name:'Current time 12:00'});
 await expect(marker).toHaveCount(1);
 expect(await marker.evaluate(el=>el.style.getPropertyValue('--now-position'))).toBe('50%');
 await expect(rows.first().locator('.schedule-segment').first()).toHaveAttribute('title','00:00 – 07:00 · 16 °C');
 await page.getByRole('button',{name:'Group identical days'}).click();
 await expect(rows).toHaveCount(7);
 await expect(marker).toHaveCount(1);
 await page.getByRole('button',{name:/Edit time block Mon · 07:00/}).click();
 await expect(panel.locator('.selected-block')).toHaveCount(1);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('home heat summary counts unique rooms and distinguishes unknown demand',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel,base=p._hass.states['climate.test_virtual'],states={...p._hass.states};
  [10,5,0,null].forEach((power,i)=>{
   const key='home'+i,id='climate.home_'+i,sid='sensor.home_'+i;
   states[id]={...base,entity_id:id,attributes:{...base.attributes,room:'Sample '+i,entry_key:key}};
   states[sid]={entity_id:sid,attributes:{advanced_tado_preview:true,entry_key:key,cloud:{heat_percentage:power}}};
  });
  states['sensor.read_only_home']={entity_id:'sensor.read_only_home',attributes:{advanced_tado_preview:true,entry_key:'read_only_home',room:'Read only sample',cloud:{heat_percentage:100}}};
  p.hass={...p._hass,states};
 });
 const summary=page.locator('advanced-tado-panel .home-summary');
 await expect(summary).toContainText('2 / 4 · measured rooms with demand ≥10%');
 for(const [kind,count] of [['active',2],['low',1],['idle',1],['unknown',2]]){
  await expect(summary.locator('[data-category='+kind+']')).toContainText(': '+count);
 }
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(summary).toHaveCount(0);
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('central household badges display measured sources and unknown states without commands',async({page})=>{
 const panel=page.locator('advanced-tado-panel');
 const outdoor=panel.locator('.household-outdoor'),presence=panel.locator('.household-presence');
 await expect(outdoor).toHaveText('Outside: —');
 await expect(presence).toHaveText('Presence: —');
 const update=async(attributes)=>page.evaluate(attributes=>{
  const p=window.panel;
  p.hass={...p._hass,states:{...p._hass.states,'sensor.household':{entity_id:'sensor.household',attributes:{advanced_tado_household:true,...attributes}}}};
 },attributes);
 await update({outdoor_temperature:'8.5',outdoor_unit:'°C',presence:'on'});
 await expect(outdoor).toHaveText('Outside: 8.5 °C');
 await expect(presence).toHaveText('Presence: Home');
 await update({outdoor_temperature:'50',outdoor_unit:'°F',presence:'off'});
 await expect(outdoor).toHaveText('Outside: 10 °C');
 await expect(presence).toHaveText('Presence: Away');
 for(const [raw,unit] of [['unknown','°C'],['','°C'],[null,'°C'],['8','K'],['Infinity','°C']]){
  await update({outdoor_temperature:raw,outdoor_unit:unit,presence:'unavailable'});
  await expect(outdoor).toHaveText('Outside: —');
  await expect(presence).toHaveText('Presence: —');
 }
 await update({outdoor_temperature:'8.5',outdoor_unit:'°C',presence:'on'});
 await page.evaluate(()=>window.setLocale('nl'));
 await expect(outdoor).toHaveText('Buiten: 8,5 °C');
 await expect(presence).toHaveText('Aanwezigheid: Thuis');
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('central navigation, settings, measured insight and data quality',async({page})=>{
 const panel=page.locator('advanced-tado-panel');
 const nav=panel.locator('.home-nav');
 await nav.getByRole('button',{name:'Settings',exact:true}).click();
 await expect(panel.getByRole('link',{name:'Open Home Assistant integrations'})).toHaveAttribute('href','/config/integrations');
 await expect(panel.getByText('No room data available.',{exact:true})).toBeVisible();
 await page.evaluate(()=>{
  const p=window.panel;
  p.hass={...p._hass,states:{...p._hass.states,
   'sensor.demo':{entity_id:'sensor.demo',attributes:{advanced_tado_preview:true,entry_key:'demo',room:'Demo room',current_temperature:18,target_temperature:19,device_available:true,cloud:{heat_percentage:0},batteries:[]}},
   'sensor.other':{entity_id:'sensor.other',attributes:{advanced_tado_preview:true,entry_key:'other',room:'Other room',device_available:false}}
  }};
 });
 await expect(panel.getByRole('heading',{name:'Demo room',exact:true})).toBeVisible();
 await nav.getByRole('button',{name:'Home insights',exact:true}).click();
 await expect(panel.locator('.home-room-row').nth(1)).toContainText('18 °C');
 await expect(panel.locator('.home-room-row').nth(1)).toContainText('0%');
 await expect(panel.locator('.home-room-row').nth(2)).toContainText('—');
 await nav.getByRole('button',{name:'Data quality',exact:true}).click();
 await expect(panel.locator('.quality-grid strong')).toHaveText(['1 / 2','1 / 2','1 / 2','1 / 2']);
 await page.evaluate(()=>window.setLocale('nl'));
 await expect(panel.getByRole('heading',{name:'Datakwaliteit',exact:true})).toBeVisible();
 await nav.getByRole('button',{name:'Kamers',exact:true}).click();
 await expect(panel.getByRole('button',{name:/Demo room/})).toBeVisible();
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass,states:{}}});
 await nav.getByRole('button',{name:'Woninginzicht',exact:true}).click();
 await expect(panel.getByText('Geen kamergegevens beschikbaar.',{exact:true})).toBeVisible();
 await nav.getByRole('button',{name:'Datakwaliteit',exact:true}).click();
 await expect(panel.getByText('Geen kamergegevens beschikbaar.',{exact:true})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('historical learning import displays loading success and failure without climate commands',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel;
  p._hass.states['sensor.history_demo']={entity_id:'sensor.history_demo',attributes:{advanced_tado_preview:true,entry_key:'demo'}};
  window.importRequests=[];
  p._hass.callWS=request=>{window.importRequests.push(request);return new Promise((resolve,reject)=>{window.resolveImport=resolve;window.rejectImport=reject;});};
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await page.getByRole('button',{name:'Import historical learning'}).click();
 await expect(page.getByText('Importing available history…')).toBeVisible();
 await expect(page.getByRole('button',{name:'Import historical learning'})).toBeDisabled();
 await page.evaluate(()=>window.resolveImport({observed_cycles:3,archive_cycles:5,net_added:2}));
 await expect(page.getByText('Historical cycles found: 3 · Stored cycles: 5')).toBeVisible();
 await page.getByRole('button',{name:'Import historical learning'}).click();
 await page.evaluate(()=>window.rejectImport(new Error('synthetic outage')));
 await expect(page.getByText('Historical import unavailable; check the shared source and recorder.')).toBeVisible();
 expect(await page.evaluate(()=>window.importRequests)).toEqual(Array(2).fill({type:'advanced_tado/import_weather',entity_id:'sensor.history_demo'}));
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});
test('learning archive shows qualified and insufficient evidence in passive mode',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel,a=p._hass.states['climate.test_virtual'].attributes;
  a.preheat={recommendation:{status:'insufficient_data'},reliability:{status:'insufficient_data'},weather_evidence:{qualified:false,matching_cycles:0,validation:{total_cycles:0,measured_cycles:0,bands:[],validation_count:0,status:'insufficient_data'}}};
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.getByRole('heading',{name:'Learning archive'})).toBeVisible();
 await expect(page.getByText('Not enough evidence for the weather candidate')).toBeVisible();
 await page.evaluate(()=>{
  const p=window.panel,e=p._hass.states['climate.test_virtual'].attributes.preheat.weather_evidence;
  e.qualified=true;e.matching_cycles=10;e.validation={total_cycles:30,measured_cycles:30,bands:[],validation_count:24,baseline_mae:15,weather_mae:10,status:'measured'};p.render();
 });
 await expect(page.getByText('Weather candidate meets historical comparison criteria')).toBeVisible();
 await expect(page.getByText('Active prediction model: Baseline')).toBeVisible();
 await page.evaluate(()=>window.setLocale('nl'));
 await expect(page.getByRole('heading',{name:'Leerarchief'})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('shadow model selection displays candidate and fallback without control',async({page})=>{
 await page.evaluate(()=>{
  const p=window.panel,a=p._hass.states['climate.test_virtual'].attributes;
  a.preheat={recommendation:{status:'planned'},reliability:{status:'measured'},model_selection:{selected_model:'weather',active_model:'baseline',reason:'qualified_shadow'}};
  p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 await expect(page.getByRole('heading',{name:'Automatic model selection'})).toBeVisible();
 await expect(page.getByText('Selected validation model: Weather model')).toBeVisible();
 await page.evaluate(()=>{
  const p=window.panel;p._hass.states['climate.test_virtual'].attributes.preheat.model_selection={selected_model:'baseline',active_model:'baseline',reason:'no_matching_weather'};p.render();
 });
 await expect(page.getByText('Selected validation model: Baseline')).toBeVisible();
 await expect(page.getByText('No matching weather observations')).toBeVisible();
 await page.evaluate(()=>window.setLocale('nl'));
 await expect(page.getByRole('heading',{name:'Automatische modelselectie'})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});

test('paired practical evidence displays unknown values then measured comparison',async({page},testInfo)=>{
 await page.evaluate(()=>{
  const p=window.panel,a=p._hass.states['climate.test_virtual'].attributes;
  a.preheat={recommendation:{status:'insufficient_data'},reliability:{status:'insufficient_data'},paired_validation:{count:0,qualified:false,baseline:{},weather:{}}};p.render();
 });
 await page.getByRole('button',{name:/Demo room/}).click();
 const card=page.locator('advanced-tado-panel .paired-validation');
 await expect(card.getByRole('heading',{name:'Practical forecast comparison'})).toBeVisible();
 await expect(card.getByText('Completed paired forecasts: 0 / 20')).toBeVisible();
 await expect(card.getByText('Practical acceptance criteria not yet met')).toBeVisible();
 await expect(card.getByRole('row').nth(1)).toContainText('— min');
 await captureEvidence(page,{path:testInfo.outputPath('visual-practical-insufficient.png'),fullPage:true,animations:'disabled'});
 await page.evaluate(()=>{
  const p=window.panel;p._hass.states['climate.test_virtual'].attributes.preheat.paired_validation={count:20,qualified:true,baseline:{mae_minutes:20,bias_minutes:-5,within_tolerance_percent:40,margin_minutes:12},weather:{mae_minutes:8,bias_minutes:-2,within_tolerance_percent:80,margin_minutes:4}};p.render();
 });
 await expect(card.getByText('Completed paired forecasts: 20 / 20')).toBeVisible();
 await expect(card.getByText('Practical comparison meets the numerical criteria')).toBeVisible();
 await expect(card.getByRole('row').nth(1)).toContainText('20 min');
 await expect(card.getByRole('row').nth(1)).toContainText('8 min');
 await expect(card.getByRole('row').nth(4)).toContainText('12 min');
 await expect(card.getByRole('row').nth(4)).toContainText('4 min');
 await captureEvidence(page,{path:testInfo.outputPath('visual-practical-measured-en.png'),fullPage:true,animations:'disabled'});
 await page.evaluate(()=>window.setLocale('nl'));
 await expect(card.getByRole('heading',{name:'Praktijkvergelijking voorspellingen'})).toBeVisible();
 const table=card.locator('table');
 await expect(table).toHaveCSS('table-layout','fixed');
 expect(await table.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 expect(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 for(const row of await table.getByRole('row').all()){
  expect(await row.evaluate(el=>Array.from(el.cells).every(cell=>cell.scrollWidth<=cell.clientWidth+1))).toBe(true);
 }
 await captureEvidence(page,{path:testInfo.outputPath('visual-practical-measured-nl.png'),fullPage:true,animations:'disabled'});
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('direct room observations appear only as read-only dashboard cards',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass,states:{...p._hass.states,
 'sensor.direct':{entity_id:'sensor.direct',state:'connected',attributes:{advanced_tado_direct_readout:true,entry_key:'local',room:'Local Tado room',current_temperature:19.5,target_temperature:21,device_available:true}},
 'climate.direct':{entity_id:'climate.direct',state:'heat',attributes:{advanced_tado_direct:true,entry_key:'local',room:'Local Tado room',current_temperature:19.5,temperature:21}}}}});
 await expect(page.getByRole('heading',{name:'Local Tado room',exact:true})).toHaveCount(1);
 await expect(page.getByText('19.5 °C',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:/Local Tado room/})).toHaveCount(1);
 await page.getByRole('button',{name:/Local Tado room/}).click();
 await expect(page.getByRole('heading',{name:'Local Tado room',exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'Edit schedule'})).toHaveCount(0);
 await page.getByRole('button',{name:/←/}).click();
 await page.evaluate(async()=>{window.panel.room='climate.direct';await window.panel.send('climate','set_temperature',{temperature:25})});
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('direct room detail survives outage and distinguishes observed heating modes',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass,states:{...p._hass.states,
 'sensor.direct':{entity_id:'sensor.direct',state:'disconnected',attributes:{advanced_tado_direct_readout:true,entry_key:'local',room:'Local Tado room',device_available:false}}}}});
 await expect(page.getByRole('heading',{name:'Local Tado room',exact:true})).toBeVisible();
 await page.getByRole('button',{name:/Local Tado room/}).click();
 await expect(page.locator('advanced-tado-panel .room-control')).toContainText('— °C');
 for(const [heating,mode] of [[true,'heat'],[false,'heat'],[false,'off'],[null,'heat']]){
  await page.evaluate(([heating,mode])=>{const p=window.panel,s=p._hass.states['sensor.direct'];s.state='connected';Object.assign(s.attributes,{device_available:true,current_temperature:19.5,target_temperature:21,humidity:45,heating,mode});p.render()},[heating,mode]);
  await expect(page.locator('advanced-tado-panel .room-control')).toContainText('19.5 °C');
  await expect(page.locator('advanced-tado-panel .room-control')).toContainText('21 °C');
  await expect(page.locator('advanced-tado-panel .room-control')).toContainText('45%');
 }
 await page.evaluate(()=>{const p=window.panel,s=p._hass.states['sensor.direct'];s.state='disconnected';Object.assign(s.attributes,{device_available:false,current_temperature:null,target_temperature:null,humidity:null,heating:null,mode:null});p.render()});
 await expect(page.getByRole('heading',{name:'Local Tado room',exact:true})).toBeVisible();
 await expect(page.locator('advanced-tado-panel .room-control')).not.toContainText('19.5 °C');
 await page.getByRole('button',{name:/←/}).click();
 await expect(page.getByRole('heading',{name:'Local Tado room',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>window.calls)).toEqual([]);
});


test('direct virtual plan stays distinct from observed thermostat and supports read-only history',async({page})=>{
 await page.evaluate(()=>{const p=window.panel;p.hass={...p._hass,states:{...p._hass.states,
 'sensor.direct':{entity_id:'sensor.direct',state:'connected',attributes:{advanced_tado_direct_readout:true,entry_key:'local',room:'Local Tado room',current_temperature:19.5,target_temperature:21,humidity:45,device_available:true}},
 'climate.direct':{entity_id:'climate.direct',state:'heat',attributes:{advanced_tado_direct:true,entry_key:'local',room:'Local Tado room',temperature:21}},
 'climate.direct_virtual':{entity_id:'climate.direct_virtual',state:'heat',attributes:{advanced_tado_virtual:true,preview_only:true,entry_key:'local',room:'Local Tado room',current_temperature:19.5,temperature:23,preset_mode:'manual',schedule_blocks:[]}}}}});
 await expect(page.getByRole('heading',{name:'Local Tado room',exact:true})).toHaveCount(1);
 await page.getByRole('button',{name:/Local Tado room/}).click();
 await expect(page.locator('advanced-tado-panel .room-control')).toContainText('21 °C');
 await expect(page.locator('advanced-tado-panel .room-control')).toContainText('23 °C');
 await expect(page.locator('advanced-tado-panel .history-card')).toHaveCount(1);
 await expect(page.locator('advanced-tado-panel .history-controls button')).toHaveCount(4);
 await page.evaluate(()=>{window.historyRequests=[];window.panel._hass.callWS=async request=>{window.historyRequests.push(request);if(request.type==='advanced_tado/import_weather')return {observed_cycles:3,archive_cycles:3,net_added:3};return {start:100,end:300,samples:[{time:100,current_temperature:19,target_temperature:21,humidity:45},{time:200,current_temperature:null,target_temperature:null,humidity:null},{time:300,current_temperature:20,target_temperature:21,humidity:46}]};}});
 await page.getByRole('button',{name:'24h',exact:true}).click();
 await expect(page.locator('advanced-tado-panel .history-charts')).toBeVisible();
 expect(await page.evaluate(()=>window.historyRequests)).toEqual([{type:'advanced_tado/history',entity_id:'sensor.direct',period:'24h'}]);
 await page.locator('advanced-tado-panel .history-controls button').first().click();
 await expect(page.locator('advanced-tado-panel .history-card [aria-live]')).toContainText('3');
 expect(await page.evaluate(()=>window.historyRequests.at(-1))).toEqual({type:'advanced_tado/import_weather',entity_id:'sensor.direct'});
 await expect(page.getByRole('button',{name:'Edit schedule'})).toBeVisible();
 await page.getByRole('button',{name:'+ 0,5 °C',exact:true}).click();
 expect(await page.evaluate(()=>window.calls)).toEqual([{domain:'climate',service:'set_temperature',data:{temperature:23.5,entity_id:'climate.direct_virtual'}}]);
});
