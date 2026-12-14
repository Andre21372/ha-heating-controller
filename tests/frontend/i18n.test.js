import test from 'node:test';
import assert from 'node:assert/strict';
import {Translator} from '../../custom_components/advanced_tado/frontend/i18n.js';
test('bundled Dutch and English', async()=>{const t=new Translator();assert.equal(t.t('heating'),'Heating');await t.setLocale('nl');assert.equal(t.t('heating'),'Verwarming');await t.setLocale('en');assert.equal(t.t('heating'),'Heating')});
test('missing locale falls back and retains RTL',async()=>{const original=globalThis.fetch;globalThis.fetch=async()=>({ok:false});try{const t=new Translator();await t.setLocale('ar');assert.equal(t.direction,'rtl');assert.equal(t.t('heating'),'Heating');await t.setLocale('not a locale');assert.equal(t.direction,'ltr')}finally{globalThis.fetch=original}});
test('stale locale response cannot overwrite newer selection',async()=>{const original=globalThis.fetch;let resolve;globalThis.fetch=()=>new Promise(r=>{resolve=r});try{const t=new Translator();const pending=t.setLocale('fr');await t.setLocale('nl');resolve({ok:true,json:async()=>({heating:'Chauffage'})});await pending;assert.equal(t.t('heating'),'Verwarming')}finally{globalThis.fetch=original}});
