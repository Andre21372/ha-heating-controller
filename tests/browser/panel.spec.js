import {test,expect} from './coverage-fixture.js';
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
