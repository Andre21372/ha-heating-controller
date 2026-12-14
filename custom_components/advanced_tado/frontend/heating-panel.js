class AdvancedTadoPanel extends HTMLElement {
  constructor() {
    super(); this.attachShadow({mode:'open'}); this.room=null; this.draft=null;
    this.day=0; this.busy=false; this.message=''; this.duration='next';
  }
  set hass(value) {
    this._hass=value;
    if(!this.draft && !this.busy) this.render();
  }
  get nl(){ return this._hass?.language?.startsWith('nl'); }
  t(nl,en){return this.nl?nl:en;}
  virtual(){return Object.values(this._hass.states).filter(s=>s.entity_id.startsWith('climate.')&&s.attributes.advanced_tado_virtual===true&&s.attributes.preview_only===true);}
  readouts(){return Object.values(this._hass.states).filter(s=>s.attributes.advanced_tado_preview===true);}
  el(tag,text,parent,cls){const e=document.createElement(tag); if(text!==null)e.textContent=text;if(cls)e.className=cls;parent.append(e);return e;}
  button(label,parent,fn,cls){const b=this.el('button',label,parent,cls);b.type='button';b.disabled=this.busy;b.onclick=fn;return b;}
  async send(domain,service,data){
    if(this.busy||!this.virtual().some(s=>s.entity_id===this.room))return;
    this.busy=true;this.message='';this.render();
    try { await this._hass.callService(domain,service,{...data,entity_id:this.room});this.message=this.t('Voorbeeld bijgewerkt','Preview updated');return true; }
    catch(e){this.message=this.t('Wijziging niet opgeslagen: ','Change not saved: ')+(e?.message||String(e));return false;}
    finally{this.busy=false;this.render();}
  }
  render(){
    if(!this._hass)return;const root=this.shadowRoot;root.replaceChildren();const st=this.el('style',null,root);
    st.textContent=`:host{display:block;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,sans-serif)}main{max-width:1000px;margin:auto;padding:20px}h1{font-size:26px;margin:12px 0}h2{font-size:20px}.banner{background:var(--secondary-background-color);border-radius:12px;padding:12px;margin:12px 0;color:var(--secondary-text-color);line-height:1.5}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}article{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:18px;padding:18px;min-width:0}article.hot{border-color:#b8794e}article.clickable{cursor:pointer}article:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}strong{font-size:32px;display:block;margin:10px 0;font-variant-numeric:tabular-nums}small{color:var(--secondary-text-color)}button,input,select{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:10px;padding:10px;box-sizing:border-box}button{cursor:pointer}button:disabled{opacity:.5;cursor:default}.primary{background:#a56942;color:white}.row{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:10px 0}.row select{flex:1;min-width:130px}.controls{justify-content:center}.temp{font-size:48px;text-align:center;margin:10px}.block{display:grid;grid-template-columns:1fr 1fr auto;gap:8px;margin:8px 0}.block input{min-width:0;width:100%}.days button.active{border-color:var(--primary-color);font-weight:bold}.status{min-height:1.4em;font-size:14px;overflow-wrap:anywhere}.subtle{font-size:14px;color:var(--secondary-text-color)}@media(max-width:500px){main{padding:12px}article{padding:12px}section{grid-template-columns:repeat(2,minmax(0,1fr))}}`;
    const main=this.el('main',null,root);this.el('h1',this.t('Verwarming','Heating'),main);this.el('div',this.t('Passieve ontwikkelversie · alle bediening verandert uitsluitend de virtuele thermostaat. De echte verwarming blijft ongewijzigd.','Shadow development preview · controls change virtual thermostats only. Physical heating is not affected.'),main,'banner');
    const rooms=this.virtual(), readouts=this.readouts();
    const chosen=rooms.find(s=>s.entity_id===this.room);
    if(chosen){this.detail(main,chosen,readouts.find(s=>s.attributes.entry_key===chosen.attributes.entry_key));return;}
    if(!readouts.length&&!rooms.length){this.el('p',this.t('Voeg een Tado-kamer toe via Integraties.','Add a Tado room via Integrations.'),main);return;}
    const grid=this.el('section',null,main);
    for(const s of rooms){const a=s.attributes,r=readouts.find(x=>x.attributes.entry_key===a.entry_key)?.attributes||{};const card=this.el('article',null,grid,(r.hvac_action==='heating'?'hot ':'')+'clickable');card.tabIndex=0;card.setAttribute('role','button');const select=()=>{this.room=s.entity_id;this.message='';this.render();};card.onclick=select;card.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select();}};this.el('small',`RH ${r.humidity??'—'}%${r.window==='on'?' · '+this.t('Raam open','Window open'):''}`,card);this.el('h3',a.room,card);this.el('strong',`${a.current_temperature??'—'} °C`,card);this.el('p',`${this.t('Voorspeld doel','Planned target')} ${a.temperature??'—'} °C`,card);this.el('small',`${this.t('Werkelijk ingesteld','Actual target')} ${r.target_temperature??'—'} °C`,card);if(r.cloud)this.el('small',` · ${this.t('Warmtevraag','Heating power')} ${r.cloud.heat_percentage??'—'}%`,card);}
    for(const s of readouts.filter(s=>!rooms.some(v=>v.attributes.entry_key===s.attributes.entry_key))){const a=s.attributes;const card=this.el('article',null,grid);this.el('h3',a.room,card);this.el('strong',`${a.current_temperature??'—'} °C`,card);this.el('p',this.t('Alleen uitlezen','Read only'),card);}
  }
  detail(main,s,readout){
    const a=s.attributes,r=readout?.attributes||{};
    this.button(this.t('← Kamers','← Rooms'),main,()=>{this.room=null;this.draft=null;this.message='';this.render();});
    this.el('h2',a.room,main);const card=this.el('article',null,main);
    this.el('small',this.t('Virtuele doeltemperatuur','Virtual target temperature'),card);this.el('strong',`${a.temperature??'—'} °C`,card,'temp');
    const row=this.el('div',null,card,'row controls');
    const step=delta=>{const target=Number(a.temperature??20);return this.send('climate','set_temperature',{temperature:Math.max(5,Math.min(25,Math.round((target+delta)*2)/2))});};
    this.button('− 0,5 °C',row,()=>step(-.5));this.button('+ 0,5 °C',row,()=>step(.5));
    this.el('p',`${this.t('Binnen','Indoor')} ${a.current_temperature??'—'} °C · ${this.t('Werkelijk ingesteld','Actual target')} ${r.target_temperature??'—'} °C`,card);
    this.el('small',`${this.t('Voorspelde actie','Planned action')}: ${a.planned_action??'—'} · ${this.t('Modus','Mode')}: ${a.preset_mode??'—'}`,card);
    const modes=this.el('div',null,card,'row');this.button(this.t('Schema hervatten','Resume schedule'),modes,()=>this.send('climate','set_preset_mode',{preset_mode:'schedule'}));this.button(this.t('Virtueel uit','Virtual off'),modes,()=>this.send('climate','set_hvac_mode',{hvac_mode:'off'}));
    const duration=this.el('div',null,card,'row');const sel=this.el('select',null,duration);sel.setAttribute('aria-label',this.t('Handmatige duur','Override duration'));
    for(const [v,label] of [['next',this.t('Volgend blok','Next block')],['today',this.t('Einde dag','End of day')],['30m','30 min'],['1h','1 h'],['2h','2 h'],['unlimited',this.t('Onbeperkt','Unlimited')]]){const o=this.el('option',label,sel);o.value=v;o.selected=v===this.duration;}
    sel.onchange=()=>{this.duration=sel.value;};this.button(this.t('Duur toepassen','Apply duration'),duration,()=>this.send('advanced_tado','set_preview_override',{temperature:Number(a.temperature??20),duration:this.duration}));
    if(a.override_deadline)this.el('small',`${this.t('Eindtijd','End time')}: ${new Date(a.override_deadline*1000).toLocaleString(this.nl?'nl-NL':'en')}`,card);
    const status=this.el('p',this.message,main,'status');status.setAttribute('role','status');
    this.el('h2',this.t('Weekschema','Weekly schedule'),main);
    if(!this.draft){this.button(this.t('Weekschema bewerken','Edit schedule'),main,()=>{this.draft=(a.schedule_blocks||[]).map(x=>({...x}));this.day=0;this.render();},'primary');this.el('p',`${(a.schedule_blocks||[]).length} ${this.t('opgeslagen startblokken','saved start blocks')}`,main,'subtle');return;}
    this.editor(main);
  }
  editor(main){
    const card=this.el('article',null,main);const days=this.nl?['Ma','Di','Wo','Do','Vr','Za','Zo']:['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
    const dayRow=this.el('div',null,card,'row days');days.forEach((d,i)=>this.button(d,dayRow,()=>{this.day=i;this.render();},i===this.day?'active':''));
    this.el('p',this.t('Elk blok geldt vanaf de starttijd tot het volgende blok.','Each block applies from its start time until the next block.'),card,'subtle');
    const blocks=this.draft.filter(b=>b.weekday===this.day).sort((a,b)=>a.minute-b.minute);
    for(const b of blocks){const line=this.el('div',null,card,'block');const time=this.el('input',null,line);time.type='time';time.value=String(Math.floor(b.minute/60)).padStart(2,'0')+':'+String(b.minute%60).padStart(2,'0');time.disabled=this.busy;time.setAttribute('aria-label',this.t('Starttijd','Start time'));time.oninput=()=>{const parts=time.value.split(':').map(Number);b.minute=time.value?parts[0]*60+parts[1]:NaN;};const temp=this.el('input',null,line);temp.type='number';temp.min='5';temp.max='25';temp.step='0.5';temp.value=b.temperature;temp.disabled=this.busy;temp.setAttribute('aria-label',this.t('Temperatuur','Temperature'));temp.oninput=()=>{b.temperature=temp.valueAsNumber;};this.button('×',line,()=>{this.draft=this.draft.filter(x=>x!==b);this.render();});}
    this.button(this.t('+ Blok toevoegen','+ Add block'),card,()=>{let m=0;while(this.draft.some(b=>b.weekday===this.day&&b.minute===m)&&m<1440)m+=30;if(m<1440){this.draft.push({weekday:this.day,minute:m,temperature:18});this.render();}});
    const copies=this.el('div',null,card,'row');const copy=(targets)=>{const src=this.draft.filter(b=>b.weekday===this.day).map(x=>({...x}));this.draft=this.draft.filter(b=>!targets.includes(b.weekday)).concat(targets.flatMap(day=>src.map(b=>({...b,weekday:day}))));this.render();};this.button(this.t('Kopieer ma–vr','Copy Mon–Fri'),copies,()=>copy([0,1,2,3,4]));this.button(this.t('Kopieer za–zo','Copy Sat–Sun'),copies,()=>copy([5,6]));this.button(this.t('Kopieer hele week','Copy full week'),copies,()=>copy([0,1,2,3,4,5,6]));
    const actions=this.el('div',null,card,'row');this.button(this.t('Annuleren','Cancel'),actions,()=>{this.draft=null;this.render();});this.button(this.t('Schema opslaan','Save schedule'),actions,async()=>{if(this.draft.some(b=>!Number.isInteger(b.minute)||b.minute<0||b.minute>=1440||!Number.isFinite(b.temperature)||b.temperature<5||b.temperature>25)||new Set(this.draft.map(b=>`${b.weekday}:${b.minute}`)).size!==this.draft.length){this.message=this.t('Controleer dubbele starttijden en temperaturen.','Check duplicate start times and temperatures.');this.render();return;}const ok=await this.send('advanced_tado','set_preview_schedule',{blocks:this.draft.map(x=>({...x}))});if(ok){this.draft=null;this.render();}},'primary');
  }
}
if(!customElements.get('advanced-tado-panel'))customElements.define('advanced-tado-panel',AdvancedTadoPanel);
