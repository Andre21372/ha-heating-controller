import { Translator } from './i18n.js';
class AdvancedTadoPanel extends HTMLElement {
  constructor() {
    super(); this.attachShadow({mode:'open'}); this.room=null; this.draft=null; this.view='all'; this.homeView='rooms';
    this.weatherImport=null; this.history=null; this.historyToken=0; this.hiddenMetrics=new Set(); this.historyZoom=1;
    this.day=0; this.selectedBlock=null; this.groupedSchedule=true; this.groupDays=null; this.busy=false; this.message=''; this.duration='next'; this.i18n=new Translator(()=>{if(!this.busy)this.render();});
  }
  set hass(value) {
    this._hass=value; this.i18n.setLocale(value?.locale?.language || value?.language || 'en');
    if(!this.draft && !this.busy) this.render();
  }
  t(key){return this.i18n.t(key);}
  virtual(){return Object.values(this._hass.states).filter(s=>s.entity_id.startsWith('climate.')&&s.attributes.advanced_tado_virtual===true&&s.attributes.preview_only===true);}
  readouts(){return Object.values(this._hass.states).filter(s=>s.attributes.advanced_tado_preview===true||s.attributes.advanced_tado_direct_readout===true);}
  el(tag,text,parent,cls){const e=document.createElement(tag); if(text!==null)e.textContent=text;if(cls)e.className=cls;parent.append(e);return e;}
  button(label,parent,fn,cls){const b=this.el('button',label,parent,cls);b.type='button';b.disabled=this.busy;b.onclick=fn;return b;}
  async send(domain,service,data){
    if(this.busy||!this.virtual().some(s=>s.entity_id===this.room))return;
    this.busy=true;this.message='';this.render();
    try { await this._hass.callService(domain,service,{...data,entity_id:this.room});this.message=this.t('preview_updated');return true; }
    catch(e){this.message=this.t('change_not_saved')+(e?.message||String(e));return false;}
    finally{this.busy=false;this.render();}
  }
  render(){
    if(!this._hass)return;const root=this.shadowRoot;root.replaceChildren();const st=this.el('style',null,root);
    st.textContent=`:host{display:block;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,sans-serif)}main{max-width:1000px;margin:auto;padding:20px}h1{font-size:26px;margin:12px 0}h2{font-size:20px}.banner{background:var(--secondary-background-color);border-radius:12px;padding:12px;margin:12px 0;color:var(--secondary-text-color);line-height:1.5}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}article{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:18px;padding:18px;min-width:0}article.hot{border-color:#b8794e}article.clickable{cursor:pointer}article:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}strong{font-size:32px;display:block;margin:10px 0;font-variant-numeric:tabular-nums}small{color:var(--secondary-text-color)}button,input,select{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:10px;padding:10px;box-sizing:border-box}button{cursor:pointer}button:disabled{opacity:.5;cursor:default}.primary{background:#a56942;color:white}.row{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:10px 0}.row select{flex:1;min-width:130px}.controls{justify-content:center}.temp{font-size:48px;text-align:center;margin:10px}.block{display:grid;grid-template-columns:1fr 1fr auto;gap:8px;margin:8px 0}.block input{min-width:0;width:100%}.days button.active{border-color:var(--primary-color);font-weight:bold}.status{min-height:1.4em;font-size:14px;overflow-wrap:anywhere}.subtle{font-size:14px;color:var(--secondary-text-color)}@media(max-width:500px){main{padding:12px}article{padding:12px}section{grid-template-columns:repeat(2,minmax(0,1fr))}}`;
    st.textContent+=`
main{max-width:1120px;padding:24px}section{grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}
article{margin-block:12px;border-radius:22px;box-shadow:0 3px 14px #0000000c}
section article{margin:0}.room-tile{background:#526d68;color:#fff;min-height:180px;display:flex;flex-direction:column;justify-content:space-between;overflow-wrap:anywhere;border:0}
.room-tile.hot{background:#99613f}.room-tile.cool{background:#465f78}.room-tile.inactive{background:#626771}.room-tile.paused{background:#4f6675}
.room-tile small{color:#fff}.room-tile h3{margin:10px 0 0;font-size:17px}.room-tile strong{font-size:clamp(29px,5vw,46px);margin:8px 0;letter-spacing:-.05em}.room-tile p{margin:5px 0;font-size:14px}
.room-nav{position:static;background:var(--primary-background-color);padding:8px 0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}.room-nav button{min-width:0;overflow-wrap:anywhere;min-height:44px;font-size:13px}.room-nav button[aria-pressed=true]{background:#526d68;color:#fff;border-color:#526d68}.room-meta{font-size:12px;line-height:1.6;display:flex;justify-content:space-between;align-items:center;gap:6px}.window-mark{font-size:18px;line-height:1}.room-status{font-weight:600;letter-spacing:.01em}.room-tile:focus-visible{outline:3px solid var(--primary-color);outline-offset:3px}
.room-control{background:#526d68;color:white;display:grid;justify-items:center;gap:8px;padding:24px}.room-control small{color:white}.room-control .temp{font-size:clamp(44px,9vw,74px);margin:0;letter-spacing:-.05em}.room-control .controls{flex-direction:column;gap:12px;margin:0}.room-control button{min-width:110px;min-height:44px;background:#ffffff20;color:#fff;border:1px solid #ffffff80}
.room-control .range{writing-mode:vertical-lr;direction:rtl;width:44px;height:150px;accent-color:#fff;padding:0;background:transparent;border:0}.room-control p{margin:4px 0;text-align:center}.room-control .row{justify-content:center}.room-control select{color:var(--primary-text-color);min-width:120px}.room-control .duration-row{width:100%;max-width:460px}
.preheat-card{border-inline-start:5px solid #85769b}.preheat-card h2{margin-top:0}.preheat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px}.preheat-metric{background:var(--secondary-background-color);border-radius:12px;padding:12px}.preheat-metric strong{font-size:22px;margin:5px 0}.preheat-metric small{display:block}.preheat-hero{font-size:32px;font-weight:600;margin:8px 0}.preheat-card p{overflow-wrap:anywhere}
.schedule-strip{display:flex;min-height:26px;border-radius:9px;overflow:hidden;background:var(--secondary-background-color);margin:8px 0}.editor-timeline{display:flex;flex-wrap:wrap;gap:6px;margin-block:12px}.editor-timeline button[aria-pressed=true]{background:#526d68;color:#fff}.selected-block{outline:2px solid #526d68;border-radius:8px;outline-offset:3px}.schedule-segment[role=button]{cursor:pointer}.schedule-segment:focus-visible{outline:2px solid white;outline-offset:-3px}.schedule-segment{min-width:0;overflow:hidden;white-space:nowrap;color:white;font-size:11px;text-align:center;line-height:26px}
.device-status{display:grid;gap:4px;text-align:center;overflow-wrap:anywhere}.history-events{display:grid;gap:4px;margin-block:8px}.schedule-overview{display:grid;gap:6px;margin-block:12px}.schedule-day{display:grid;grid-template-columns:minmax(48px,23%) minmax(0,1fr);align-items:center;gap:8px}.schedule-day small{overflow-wrap:anywhere}.schedule-day .schedule-strip{margin:0}
@media(max-width:500px){main{padding:12px}section{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.room-tile{padding:12px;min-height:156px}.room-tile h3{font-size:15px}.room-tile p{font-size:12px}.room-control{padding:16px}.preheat-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
`;
    st.textContent+=`
:host{--at-idle:#526d68;--at-heat:#99613f;--at-wait:#465f78;--at-off:#626771;--at-paused:#4f6675}
main{box-sizing:border-box;min-width:0}h1,h2,h3{line-height:1.25;overflow-wrap:anywhere}button{min-height:44px}
.room-tile{background:var(--at-idle);justify-content:flex-start;gap:3px;box-shadow:none}
.room-tile.hot{background:var(--at-heat)}.room-tile.cool{background:var(--at-wait)}.room-tile.inactive{background:var(--at-off)}.room-tile.paused{background:var(--at-paused)}
.room-tile strong{line-height:1.08;letter-spacing:-.035em;margin:8px 0 4px}.room-tile small{line-height:1.4}.room-tile .room-status{margin-block-start:auto;padding-block-start:5px}
.room-meta{min-height:22px}.room-tile h3{margin-block-start:3px}.room-tile p{margin:2px 0}.room-control{background:var(--at-idle)}
.room-nav button[aria-pressed=true],.editor-timeline button[aria-pressed=true]{background:var(--at-idle);border-color:var(--at-idle)}
@media(max-width:500px){main{padding:10px}.room-tile{padding:12px;min-height:174px}.room-tile strong{font-size:clamp(24px,7vw,34px)}.room-nav{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}.room-nav button{font-size:14px}.room-control .duration-row{max-width:100%}.room-control .duration-row select{min-width:0}.room-control .duration-row button{min-width:0}}
@media(max-width:340px){section{grid-template-columns:minmax(0,1fr)}.preheat-grid{grid-template-columns:minmax(0,1fr)}}
`;
    st.textContent+=`
:host{--at-idle:#4f5d64;--at-heat:#3d6652;--at-wait:#465f78;--at-off:#626771;--at-paused:#4f6675;--at-accent:#507564}
.room-tile{min-height:180px;border-radius:20px;gap:4px;padding:14px}
.room-tile .room-status{background:#ffffff20;border-radius:12px;padding:9px 10px;margin-block-start:5px}
.room-tile .room-status:last-child{margin-block-start:auto}
.room-tile strong{font-size:clamp(28px,4vw,36px);letter-spacing:-.025em}
.room-meta{font-weight:600}.room-tile h3{margin-block-start:8px}
.room-control{background:var(--card-background-color);color:var(--primary-text-color);max-width:500px;box-sizing:border-box;margin-inline:auto;border:1px solid var(--divider-color)}
.room-control small{color:var(--secondary-text-color)}.room-control .temp{font-size:clamp(34px,7vw,48px)}
.room-control button{color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color)}
.room-control .range{height:240px;width:112px;accent-color:#c99560;border-radius:60px;background:#d4a36f22}
.room-control .controls{gap:8px}.room-control .duration-row{max-width:100%}
.room-nav button[aria-pressed=true],.editor-timeline button[aria-pressed=true],.primary{background:var(--at-accent);color:#fff;border-color:var(--at-accent)}
.schedule-day{border:1px solid var(--divider-color);border-radius:14px;padding:12px;grid-template-columns:1fr;gap:8px;background:var(--card-background-color)}
.schedule-day .schedule-strip{min-height:40px}.schedule-day .schedule-segment{line-height:40px}
@media(min-width:900px){section{grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}}
@media(max-width:500px){.room-tile{padding:10px;min-height:174px}.room-control .range{height:220px;width:96px}}
`;
    st.textContent+=`
.control-metrics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;width:100%}.control-metric{background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:12px;padding:10px;min-width:0}.control-metric small{display:block;font-weight:600}.control-metric strong{font-size:22px;margin:4px 0 0;overflow-wrap:anywhere}
.temperature-track{display:flex;align-items:stretch;gap:12px;height:240px}.temperature-scale{display:flex;flex-direction:column;justify-content:space-between;padding-block:10px;font-size:12px;color:var(--secondary-text-color);pointer-events:none}
.room-control .range{appearance:none;-webkit-appearance:none;display:block;margin:0;height:100%;width:112px;border:1px solid #c99560;border-radius:60px;background:linear-gradient(to top,#e8c49d 0%,#e8c49d var(--temperature-fill),#d4a36f12 var(--temperature-fill),#d4a36f12 100%);box-sizing:border-box;cursor:pointer}
.room-control .range::-webkit-slider-thumb{appearance:none;-webkit-appearance:none;width:88px;height:30px;border:1px solid #c99560;border-radius:20px;background:#fff;box-shadow:0 2px 6px #0002}
.room-control .range::-moz-range-thumb{width:88px;height:30px;border:1px solid #c99560;border-radius:20px;background:#fff}
.room-control .range:disabled{opacity:.5;cursor:default}
@media(max-width:500px){.temperature-track{height:220px}.room-control .range{width:96px}.room-control .range::-webkit-slider-thumb{width:76px}}
`;
    st.textContent+=`
.room-meta{justify-content:space-between}.room-signals{display:flex;align-items:center;gap:8px}.heat-bars{display:inline-flex;align-items:flex-end;gap:3px;height:20px}.heat-bars i{display:block;width:4px;border-radius:2px;background:#ffffff35}.heat-bars i:nth-child(1){height:7px}.heat-bars i:nth-child(2){height:13px}.heat-bars i:nth-child(3){height:19px}.heat-bars i[data-active=true]{background:#fff}.heat-bars[data-known=false]{opacity:.55}
.room-reading{display:grid;grid-template-columns:38px minmax(0,1fr);align-items:center;gap:10px}.room-icon{display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:#ffffff20;font-size:23px;line-height:1}.room-reading h3{margin:4px 0}.room-reading strong{margin:4px 0}.room-reading p{margin:2px 0}.room-tile .room-status:last-child{font-weight:600}
@media(max-width:500px){.room-reading{grid-template-columns:28px minmax(0,1fr);gap:6px}.room-icon{width:28px;height:30px;font-size:18px}.room-reading strong{font-size:clamp(22px,6.5vw,32px)}}
`;
    st.textContent+=`
.schedule-axis{display:flex;justify-content:space-between;font-size:11px;color:var(--secondary-text-color);font-variant-numeric:tabular-nums;direction:ltr}
.schedule-day .schedule-strip{position:relative;direction:ltr;gap:0;min-height:44px;border-radius:10px}
.schedule-day .schedule-segment{color:#233b36;font-weight:600;line-height:44px;box-shadow:inset -1px 0 #ffffff66}
.schedule-day .schedule-segment:focus-visible{outline:2px solid #233b36;outline-offset:-3px}
.schedule-day .schedule-now{position:absolute;inset-block:0;left:var(--now-position);width:2px;background:#233b36;box-shadow:0 0 0 1px #fff;pointer-events:none;z-index:1}
.schedule-day .schedule-day-label{font-size:14px;font-weight:600}
.schedule-day .schedule-day-label[data-today=true]{color:var(--primary-text-color)}
@media(max-width:500px){.schedule-day{padding:10px}.schedule-axis{font-size:10px}}
`;
    st.textContent+=`
.home-summary{border-radius:16px;padding:14px;background:var(--card-background-color);border:1px solid var(--divider-color);margin:12px 0}.home-summary h2{font-size:16px;margin:0 0 8px}.home-summary p{margin:4px 0;font-size:14px}.home-demand-track{height:8px;display:flex;border-radius:8px;overflow:hidden;background:var(--secondary-background-color);margin:10px 0}.home-demand-track span{height:100%}.home-demand-active{background:#507564}.home-demand-low{background:#c99560}.home-demand-idle{background:#82949e}.home-demand-unknown{background:repeating-linear-gradient(45deg,#8884,#8884 3px,transparent 3px,transparent 6px)}.home-demand-counts{display:flex;flex-wrap:wrap;gap:6px 16px}.home-demand-counts small{font-variant-numeric:tabular-nums}
`;
    st.textContent+=`
.household-context{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}.household-context span{display:inline-flex;align-items:center;min-height:36px;padding:4px 12px;border:1px solid var(--divider-color);border-radius:20px;background:var(--card-background-color);font-size:14px;font-weight:600;box-sizing:border-box}
`;
    st.textContent+=`
.home-nav{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-block:12px}.home-nav button{min-width:0;overflow-wrap:anywhere}.home-nav button[aria-pressed=true]{background:var(--at-accent);color:white;border-color:var(--at-accent)}
.home-panel{margin-block:12px}.home-panel h2{margin-top:0}.home-panel a{display:inline-flex;align-items:center;min-height:44px;color:var(--primary-color);font-weight:600;overflow-wrap:anywhere}.paired-validation table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:14px;line-height:1.45}.paired-validation th:first-child{width:44%}.paired-validation td{font-variant-numeric:tabular-nums}.paired-validation thead th{background:var(--secondary-background-color)}.paired-validation tbody tr:nth-child(even){background:var(--secondary-background-color)}.paired-validation th,.paired-validation td{text-align:start;padding:8px 4px;border-bottom:1px solid var(--divider-color);overflow-wrap:anywhere}.paired-validation progress{width:100%;accent-color:var(--primary-color)}.paired-validation p{overflow-wrap:anywhere}
 .device-status{text-align:start}.home-panel .household-context{margin-bottom:12px}.home-room-row{display:grid;grid-template-columns:minmax(90px,1fr) repeat(3,minmax(0,1fr));gap:8px;align-items:center;padding:12px 0;border-bottom:1px solid var(--divider-color)}.home-room-row>*{min-width:0;overflow-wrap:anywhere}.home-room-row strong{font-size:16px;margin:0}.home-room-row span{font-size:14px}.quality-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.quality-grid div{background:var(--secondary-background-color);padding:12px;border-radius:12px}.quality-grid strong{font-size:26px;margin:4px 0}
@media(max-width:500px){.home-nav{grid-template-columns:repeat(2,minmax(0,1fr))}.home-room-row{grid-template-columns:minmax(72px,1fr) repeat(3,minmax(0,1fr));gap:6px}.home-room-row span{font-size:12px}}
`;
    st.textContent+=`
.history-controls,.history-zoom{gap:8px;align-items:stretch}.history-controls button,.history-zoom button{min-width:0;white-space:normal;overflow-wrap:anywhere}.history-controls button[aria-pressed=true]{background:var(--at-accent);color:#fff;border-color:var(--at-accent)}.history-charts{display:grid;gap:16px;grid-template-columns:minmax(0,1fr)}.history-charts>div{min-width:0}.paired-validation h2{margin-top:0}.paired-validation th,.paired-validation td{padding:10px 6px;vertical-align:middle}.paired-validation progress{height:12px}
@media(min-width:900px){.history-charts{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:500px){.paired-validation table{font-size:13px}.paired-validation th,.paired-validation td{padding:8px 4px;overflow-wrap:normal;hyphens:auto}.paired-validation th:first-child{width:42%}.history-controls{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}.history-controls button:first-child{grid-column:1/-1}.history-zoom{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}}
`;
    const main=this.el('main',null,root);main.dir=this.i18n.direction;this.el('h1',this.t('heating'),main);this.el('div',this.t('shadow_development_preview_controls_change_virtual_thermostats_only_physical_heating_is_not_affected'),main,'banner');
    const rooms=this.virtual(), readouts=this.readouts();
    const chosen=rooms.find(s=>s.entity_id===this.room);
    const direct=readouts.find(s=>s.entity_id===this.room&&s.attributes.advanced_tado_direct_readout===true);
    if(direct){this.directDetail(main,direct);return;}
    if(chosen){this.detail(main,chosen,readouts.find(s=>s.attributes.entry_key===chosen.attributes.entry_key));return;}
    const homeNav=this.el('nav',null,main,'home-nav');
    homeNav.setAttribute('aria-label',this.t('home_navigation'));
    for(const [view,label] of [['rooms','home_rooms'],['insight','home_insight'],['settings','home_settings'],['quality','home_quality']]){
      const button=this.button(this.t(label),homeNav,()=>{this.homeView=view;this.render();});
      button.setAttribute('aria-pressed',String(this.homeView===view));
    }
    if(this.homeView==='settings'){this.homeSettings(main,readouts);return;}
    if(this.homeView==='insight'){this.homeInsight(main,rooms,readouts);return;}
    if(this.homeView==='quality'){this.homeQuality(main,rooms,readouts);return;}
    if(!readouts.length&&!rooms.length){this.el('p',this.t('add_a_tado_room_via_integrations'),main);return;}
    this.householdContext(main);
    this.homeSummary(main,rooms,readouts);
    const grid=this.el('section',null,main);
    for(const s of rooms){
      const a=s.attributes,r=readouts.find(x=>x.attributes.entry_key===a.entry_key)?.attributes||{};
      const tone=this.roomTone(s,r),card=this.el('article',null,grid,tone+' room-tile clickable');
      card.tabIndex=0;card.setAttribute('role','button');
      const select=()=>{this.room=s.entity_id;this.view='all';this.message='';this.render();};
      card.onclick=select;card.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select();}};
      const meta=this.el('div',null,card,'room-meta');this.el('small',`${this.t('humidity')} ${r.humidity??'—'}%`,meta);
      const signals=this.el('div',null,meta,'room-signals');
      const power=r.cloud?.heat_percentage;
      const known=this.knownHeatPower(power);
      const bars=this.el('span',null,signals,'heat-bars');bars.setAttribute('aria-hidden','true');bars.dataset.known=String(known);
      for(const limit of [0,33,66])this.el('i',null,bars).dataset.active=String(known&&power>limit);
      if(r.window==='on'){const mark=this.el('span','▥',signals,'window-mark');mark.setAttribute('aria-hidden','true');}
      const reading=this.el('div',null,card,'room-reading');
      const icon=this.el('span',this.roomIcon(a.room),reading,'room-icon');icon.setAttribute('aria-hidden','true');
      const values=this.el('div',null,reading);this.el('h3',a.room,values);this.el('strong',`${a.current_temperature??'—'} °C`,values);
      this.el('p',`${this.t('planned_target')} ${a.temperature??'—'} °C`,values);
      this.el('small',`${this.t('actual_target')} ${r.target_temperature??'—'} °C`,card);
      this.el('small',`${this.t('heating_power')} ${known?power+'%':'—'}`,card);
      if((r.batteries??[]).some(b=>b.low))this.el('small','⚠ '+this.t('battery_low'),card,'room-status');
      if(r.device_available===false)this.el('small',this.t('device_unavailable'),card,'room-status');
      this.el('small',this.t(tone==='paused'?'window_open':tone==='hot'?'room_heating':tone==='inactive'?'off':tone==='cool'?'room_waiting':'room_idle'),card,'room-status');
    }
    for(const s of readouts.filter(s=>!rooms.some(v=>v.attributes.entry_key===s.attributes.entry_key))){const a=s.attributes;const card=this.el('article',null,grid);this.el('h3',a.room,card);this.el('strong',`${a.current_temperature??'—'} °C`,card);this.el('p',this.t('read_only'),card);if(a.advanced_tado_direct_readout===true){this.button(this.t('home_rooms')+' · '+a.room,card,()=>{this.room=s.entity_id;this.render();});if(!a.device_available)this.el('small',this.t('device_unavailable'),card);}}
  }
  directDetail(main,state){
    const a=state.attributes;
    this.button('← '+this.t('home_rooms'),main,()=>{this.room=null;this.render();});
    const card=this.el('article',null,main,'room-control');
    this.el('h2',a.room,card);
    this.el('p',this.t('read_only'),card);
    this.el('strong',`${a.current_temperature??'—'} °C`,card);
    this.el('p',`${this.t('actual_target')} ${a.target_temperature??'—'} °C`,card);
    this.el('p',`${this.t('humidity')} ${a.humidity??'—'}%`,card);
    this.el('p',this.t(!a.device_available?'device_unavailable':a.heating===true?'room_heating':a.heating===false?(a.mode==='off'?'off':'room_idle'):'read_only'),card);
  }
  homeSettings(main,readouts){
    const card=this.el('article',null,main,'home-panel');
    this.el('h2',this.t('home_settings'),card);
    this.el('p',this.t('home_settings_description'),card);
    this.householdContext(card);
    const link=this.el('a',this.t('home_open_integrations'),card);
    link.href='/config/integrations';
    this.el('h2',this.t('home_devices'),card);
    if(!readouts.length)this.el('p',this.t('home_no_rooms'),card);
    for(const state of readouts){
      const room=this.el('article',null,card);
      this.el('h3',state.attributes.room,room);
      this.deviceStatus(room,state.attributes);
    }
  }
  homeRows(rooms,readouts){
    return Array.from(new Set([...rooms,...readouts].map(s=>s.attributes.entry_key)),key=>{
      const room=rooms.find(s=>s.attributes.entry_key===key)?.attributes;
      const reading=readouts.find(s=>s.attributes.entry_key===key)?.attributes;
      return {name:room?.room??reading?.room,indoor:reading?.current_temperature,target:reading?.target_temperature,power:reading?.cloud?.heat_percentage,available:reading?.device_available};
    });
  }
  homeInsight(main,rooms,readouts){
    const card=this.el('article',null,main,'home-panel');
    this.el('h2',this.t('home_insight'),card);
    this.householdContext(card);
    const rows=this.homeRows(rooms,readouts);
    if(!rows.length){this.el('p',this.t('home_no_rooms'),card);return;}
    this.homeSummary(card,rooms,readouts);
    const head=this.el('div',null,card,'home-room-row');
    for(const label of ['home_rooms','indoor','actual_target','heating_power'])this.el('strong',this.t(label),head);
    for(const r of rows){
      const row=this.el('div',null,card,'home-room-row');
      this.el('strong',r.name,row);
      for(const value of [r.indoor,r.target])this.el('span',Number.isFinite(value)?value+' °C':'—',row);
      this.el('span',this.knownHeatPower(r.power)?r.power+'%':'—',row);
    }
  }
  homeQuality(main,rooms,readouts){
    const card=this.el('article',null,main,'home-panel');
    this.el('h2',this.t('home_quality'),card);
    const rows=this.homeRows(rooms,readouts);
    if(!rows.length){this.el('p',this.t('home_no_rooms'),card);return;}
    const grid=this.el('div',null,card,'quality-grid');
    for(const [label,count] of [
      ['home_known_temperature',rows.filter(r=>Number.isFinite(r.indoor)).length],
      ['home_known_target',rows.filter(r=>Number.isFinite(r.target)).length],
      ['home_known_power',rows.filter(r=>this.knownHeatPower(r.power)).length],
      ['home_known_device',rows.filter(r=>r.available===true).length]
    ]){
      const item=this.el('div',null,grid);
      this.el('small',this.t(label),item);
      this.el('strong',count+' / '+rows.length,item);
    }
    this.el('p',this.t('home_quality_description'),card,'subtle');
  }
  householdContext(main){
    const household=Object.values(this._hass.states).find(s=>s.attributes.advanced_tado_household===true)?.attributes;
    const context=this.el('div',null,main,'household-context');
    const raw=household?.outdoor_temperature,unit=household?.outdoor_unit;
    const value=typeof raw==='string'&&raw.trim()!==''?Number(raw):NaN;
    const celsius=unit==='°C'?value:unit==='°F'?(value-32)*5/9:NaN;
    const temperature=Number.isFinite(celsius)?new Intl.NumberFormat(this.i18n.locale,{maximumFractionDigits:1}).format(celsius)+' °C':'—';
    const presence=household?.presence==='on'?this.t('household_home'):household?.presence==='off'?this.t('household_away'):'—';
    this.el('span',this.t('household_outdoor')+': '+temperature,context,'household-outdoor');
    this.el('span',this.t('household_presence')+': '+presence,context,'household-presence');
  }
  knownHeatPower(power){return typeof power==='number'&&Number.isFinite(power)&&power>=0&&power<=100;}
  homeSummary(main,rooms,readouts){
    const keys=new Set([...rooms,...readouts].map(s=>s.attributes.entry_key));
    const counts={active:0,low:0,idle:0,unknown:0};
    for(const key of keys){
      const power=readouts.find(s=>s.attributes.entry_key===key)?.attributes.cloud?.heat_percentage;
      if(!this.knownHeatPower(power))counts.unknown++;
      else if(power>=10)counts.active++;
      else if(power>0)counts.low++;
      else counts.idle++;
    }
    const card=this.el('div',null,main,'home-summary');
    this.el('h2',this.t('home_summary'),card);
    this.el('p',counts.active+' / '+(keys.size-counts.unknown)+' · '+this.t('home_measured_demand'),card);
    const track=this.el('div',null,card,'home-demand-track');track.setAttribute('aria-hidden','true');
    const legend=this.el('div',null,card,'home-demand-counts');
    for(const [kind,count] of Object.entries(counts)){
      const part=this.el('span',null,track,'home-demand-'+kind);part.style.width=count/keys.size*100+'%';
      const label=this.el('small',this.t('home_demand_'+kind)+': '+count,legend);label.dataset.category=kind;
    }
  }
  roomIcon(name){
    const labels=[[/woonkamer|living|lounge/i,'▰'],[/kantoor|office|study/i,'▣'],[/slaapkamer|bedroom/i,'▤'],[/badkamer|bathroom|toilet/i,'◉'],[/gang|hall|entry/i,'▥'],[/zolder|attic/i,'⌂']];
    return labels.find(([pattern])=>pattern.test(name))?.[1]??'⌂';
  }
  detail(main,s,readout){
    const a=s.attributes,r=readout?.attributes||{};
    this.button(this.t('rooms'),main,()=>{this.room=null;this.view='all';this.draft=null;this.message='';this.history=null;this.historyToken++;this.hiddenMetrics.clear();this.historyZoom=1;this.render();});
    this.el('h2',a.room,main);
    const nav=this.el('nav',null,main,'row room-nav');nav.setAttribute('aria-label',this.t('room_navigation'));
    for(const [view,label] of [['all','room_all'],['control','room_control'],['schedule','weekly_schedule'],['insight','room_insight']]){
      const button=this.button(this.t(label),nav,()=>{this.view=view;this.render();});
      button.setAttribute('aria-pressed',String(this.view===view));
    }
    if(this.view==='all'||this.view==='control')this.controlSection(main,a,r);
    const status=this.el('p',this.message,main,'status');status.setAttribute('role','status');
    if(this.view==='all'||this.view==='insight'){
      if(a.preheat)this.preheatSection(main,a.preheat);
      if(a.preheat?.weather_evidence)this.learningSection(main,a.preheat.weather_evidence);
      if(a.preheat?.model_selection)this.selectionSection(main,a.preheat.model_selection);
      if(a.preheat?.paired_validation)this.pairedSection(main,a.preheat.paired_validation);
      if(readout)this.historySection(main,readout.entity_id,readout.attributes.advanced_tado_direct_readout!==true);
    }
    if(this.view==='all'||this.view==='schedule')this.scheduleSection(main,a);
  }
  controlSection(main,a,r){
    const card=this.el('article',null,main,'room-control');
    const metrics=this.el('div',null,card,'control-metrics');
    const indoor=this.el('div',null,metrics,'control-metric');this.el('small',this.t('indoor'),indoor);this.el('strong',`${a.current_temperature??'—'} °C`,indoor);
    const humidity=this.el('div',null,metrics,'control-metric');this.el('small',this.t('humidity'),humidity);this.el('strong',`${r.humidity??'—'}%`,humidity);
    this.el('small',this.t('virtual_target_temperature'),card);const liveValue=this.el('strong',`${a.temperature??'—'} °C`,card,'temp');
    const row=this.el('div',null,card,'row controls');
    const step=delta=>{const target=Number(a.temperature??20);return this.send('climate','set_temperature',{temperature:Math.max(5,Math.min(25,Math.round((target+delta)*2)/2))});};
    this.button('+ 0,5 °C',row,()=>step(.5));
    const track=this.el('div',null,row,'temperature-track');
    const slider=this.el('input',null,track,'range');slider.type='range';slider.min='5';slider.max='25';slider.step='0.5';slider.value=String(a.temperature??20);slider.disabled=this.busy;slider.setAttribute('aria-label',this.t('virtual_target_temperature'));
    const scale=this.el('div',null,track,'temperature-scale');scale.setAttribute('aria-hidden','true');
    for(const tick of [25,20,15,10,5])this.el('span',tick+'°',scale);
    const paint=()=>{slider.style.setProperty('--temperature-fill',((Number(slider.value)-5)/20*100)+'%');};
    paint();
    slider.oninput=()=>{paint();liveValue.textContent=new Intl.NumberFormat(this.i18n.locale,{minimumFractionDigits:1,maximumFractionDigits:1}).format(Number(slider.value))+' °C';};
    slider.onchange=()=>this.send('climate','set_temperature',{temperature:Number(slider.value)});
    this.button('− 0,5 °C',row,()=>step(-.5));
    this.el('p',`${this.t('indoor')} ${a.current_temperature??'—'} °C · ${this.t('actual_target')} ${r.target_temperature??'—'} °C`,card);
    this.el('small',`${this.t('planned_action')}: ${a.planned_action?this.t(a.planned_action):'—'} · ${this.t('mode')}: ${a.preset_mode?this.t(a.preset_mode):'—'}`,card);
    this.deviceStatus(card,r);
    const modes=this.el('div',null,card,'row');this.button(this.t('resume_schedule'),modes,()=>this.send('climate','set_preset_mode',{preset_mode:'schedule'}));this.button(this.t('virtual_off'),modes,()=>this.send('climate','set_hvac_mode',{hvac_mode:'off'}));
    const duration=this.el('div',null,card,'row duration-row');const sel=this.el('select',null,duration);sel.setAttribute('aria-label',this.t('override_duration'));
    for(const [v,label] of [['next',this.t('next_block')],['today',this.t('end_of_day')],['30m','30 min'],['1h','1 h'],['2h','2 h'],['unlimited',this.t('unlimited')]]){const o=this.el('option',label,sel);o.value=v;o.selected=v===this.duration;}
    sel.onchange=()=>{this.duration=sel.value;};this.button(this.t('apply_duration'),duration,()=>this.send('advanced_tado','set_preview_override',{temperature:Number(a.temperature??20),duration:this.duration}));
    if(a.override_deadline)this.el('small',`${this.t('end_time')}: ${new Date(a.override_deadline*1000).toLocaleString(this.i18n.locale)}`,card);
  }
  deviceStatus(parent,r){
    const box=this.el('div',null,parent,'device-status');
    this.el('small',this.t('device_status')+': '+this.t(r.device_available===true?'device_available':r.device_available===false?'device_unavailable':'device_unknown'),box);
    const batteries=r.batteries??[];
    if(!batteries.length)this.el('small',this.t('battery_no_data'),box);
    for(const b of batteries){
      const label=b.name+(b.serial?' · '+b.serial:'');
      const value=b.percentage==null?'—':new Intl.NumberFormat(this.i18n.locale,{maximumFractionDigits:1}).format(b.percentage)+'%';
      this.el('small',label+' · '+value+(b.low?' · '+this.t('battery_low'):''),box);
    }
  }
  scheduleSection(main,a){
    this.el('h2',this.t('weekly_schedule'),main);
    if(!this.draft){this.scheduleOverview(main,a.schedule_blocks||[]);this.button(this.t('edit_schedule'),main,()=>{this.beginSchedule(a.schedule_blocks||[],0);},'primary');this.el('p',`${(a.schedule_blocks||[]).length} ${this.t('saved_start_blocks')}`,main,'subtle');return;}
    this.editor(main);
  }
  beginSchedule(blocks,day,minute=null){
    this.draft=blocks.map(b=>({...b}));
    this.day=day;this.groupDays=null;
    this.selectedBlock=this.draft.find(b=>b.weekday===day&&b.minute===minute)??null;
    this.render();
  }
  roomTone(s,r){
    if(r.window==='on')return 'paused';
    if(r.hvac_action==='heating')return 'hot';
    if(s.state==='off')return 'inactive';
    if(Number.isFinite(s.attributes.current_temperature)&&Number.isFinite(s.attributes.temperature)&&s.attributes.current_temperature<s.attributes.temperature)return 'cool';
    return 'idle';
  }
  scheduleOverview(parent,blocks){
    if(!blocks.length)return;
    const toggle=this.button(this.t('group_schedule_days'),parent,()=>{this.groupedSchedule=!this.groupedSchedule;this.render();});
    toggle.setAttribute('aria-pressed',String(this.groupedSchedule));
    const week=this.el('div',null,parent,'schedule-overview');
    const ordered=[...blocks].sort((a,b)=>a.weekday*1440+a.minute-b.weekday*1440-b.minute);
    const groups=new Map();
    for(let day=0;day<7;day++){
      const earlier=ordered.filter(b=>b.weekday<day);
      const carry=earlier.at(-1)??ordered.at(-1);
      const starts=ordered.filter(b=>b.weekday===day);
      const segments=starts[0]?.minute===0?starts:[{minute:0,temperature:carry.temperature},...starts];
      const effective=[];
      for(const b of segments){
        if(effective.at(-1)?.temperature!==b.temperature)effective.push({minute:b.minute,temperature:b.temperature});
      }
      const signature=this.groupedSchedule?JSON.stringify(effective):String(day);
      if(groups.has(signature))groups.get(signature).days.push(day);
      else groups.set(signature,{days:[day],segments:effective});
    }
    const formatDay=day=>new Intl.DateTimeFormat(this.i18n.locale,{weekday:'short',timeZone:'UTC'}).format(new Date(Date.UTC(2024,0,1+day)));
    const now=new Date(),today=(now.getDay()+6)%7,minute=now.getHours()*60+now.getMinutes();
    for(const {days,segments} of groups.values()){
      const row=this.el('div',null,week,'schedule-day');
      const label=this.el('small',days.map(formatDay).join(', '),row,'schedule-day-label');
      const current=days.includes(today);label.dataset.today=String(current);
      const axis=this.el('div',null,row,'schedule-axis');
      for(const tick of ['00:00','06:00','12:00','18:00','24:00'])this.el('span',tick,axis);
      const strip=this.el('div',null,row,'schedule-strip');
      segments.forEach((b,index)=>{
        const end=segments[index+1]?.minute??1440;
        const segment=this.el('span',b.temperature+'°',strip,'schedule-segment');
        segment.style.flexBasis=(end-b.minute)/1440*100+'%';
        segment.style.background=b.temperature>=20?'#e7b98b':b.temperature>=18?'#b8d5c1':'#b5cadc';
        segment.title=this.formatMinute(b.minute)+' – '+this.formatMinute(end)+' · '+b.temperature+' °C';
        segment.tabIndex=0;segment.setAttribute('role','button');
        segment.setAttribute('aria-label',this.t('edit_time_block')+' '+days.map(formatDay).join(', ')+' · '+this.formatMinute(b.minute)+' · '+b.temperature+' °C');
        const open=()=>this.beginSchedule(blocks,days[0],b.minute);
        segment.onclick=open;
        segment.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open();}};
      });
      if(current){
        const marker=this.el('span',null,strip,'schedule-now');
        marker.style.setProperty('--now-position',minute/1440*100+'%');
        marker.setAttribute('role','img');
        marker.setAttribute('aria-label',this.t('schedule_current_time')+' '+this.formatMinute(minute));
      }
    }
  }
  preheatSection(main,data){
    const card=this.el('article',null,main,'preheat-card');
    this.el('h2',this.t('preheat_title'),card);
    this.el('small',this.t('preheat_passive'),card);
    const plan=data.recommendation,q=data.reliability;
    this.el('p',this.t('preheat_'+plan.status),card);
    const fmt=v=>v==null?'—':new Intl.NumberFormat(this.i18n.locale,{maximumFractionDigits:1}).format(v);
    const date=v=>v==null?'—':new Date(v*1000).toLocaleString(this.i18n.locale);
    this.el('div',date(plan.start_at),card,'preheat-hero');
    const grid=this.el('div',null,card,'preheat-grid');
    for(const [key,value] of [
      ['preheat_comfort_time',date(plan.target_at)],['preheat_target',fmt(plan.target)+' °C'],
      ['preheat_lead',fmt(plan.lead_minutes)+' min'],['preheat_margin',fmt(q.margin_minutes)+' min'],
      ['warming_rate',fmt(data.learned_rate)+' °C/h'],['warming_cycles',fmt(data.learned_cycle_count)],
      ['preheat_accuracy',fmt(q.within_tolerance_percent)+'%'],['warming_validation_count',fmt(q.count)],
      ['warming_mae',fmt(q.mae_minutes)+' min'],['warming_bias',fmt(q.bias_minutes)+' min']]){
      const cell=this.el('div',null,grid,'preheat-metric');
      this.el('small',this.t(key),cell);this.el('strong',value,cell);
    }
    this.el('small',this.t('preheat_tolerance')+' ±'+fmt(q.tolerance_minutes)+' min',card);
    if(q.status!=='measured')this.el('p',this.t('warming_insufficient_validation'),card);
  }
  pairedSection(main,paired){
    const card=this.el('article',null,main,'paired-validation');
    this.el('h2',this.t('paired_title'),card);
    this.el('p',this.t('paired_count')+': '+paired.count+' / 20',card);
    const progress=this.el('progress',null,card);
    progress.max=20;progress.value=paired.count;progress.setAttribute('aria-label',this.t('paired_count'));
    this.el('p',this.t(paired.qualified?'paired_qualified':'paired_pending'),card);
    const fmt=v=>v==null?'—':new Intl.NumberFormat(this.i18n.locale,{maximumFractionDigits:1}).format(v);
    const table=this.el('table',null,card);
    const header=this.el('tr',null,this.el('thead',null,table));
    for(const key of ['paired_metric','selection_baseline','selection_weather'])this.el('th',this.t(key),header).scope='col';
    const body=this.el('tbody',null,table);
    for(const [label,key,unit] of [['warming_mae','mae_minutes',' min'],['warming_bias','bias_minutes',' min'],['preheat_accuracy','within_tolerance_percent','%'],['preheat_margin','margin_minutes',' min']]){
      const row=this.el('tr',null,body);
      this.el('th',this.t(label),row).scope='row';
      for(const model of ['baseline','weather'])this.el('td',fmt(paired[model][key])+unit,row);
    }
    this.el('small',this.t('paired_passive'),card);
  }
  selectionSection(main,selection){
    const card=this.el('article',null,main,'model-selection');
    this.el('h2',this.t('selection_title'),card);
    this.el('p',this.t('selection_candidate')+': '+this.t('selection_'+selection.selected_model),card);
    this.el('p',this.t('selection_'+selection.reason),card);
    this.el('small',this.t('selection_passive'),card);
  }
  learningSection(main,evidence){
    const card=this.el('article',null,main,'weather-learning');
    this.el('h2',this.t('learning_title'),card);
    this.el('p',this.t(evidence.qualified?'learning_qualified':'learning_pending'),card);
    this.el('p',this.t('learning_active')+': '+this.t('learning_baseline'),card);
    this.el('p',this.t('learning_matching')+': '+evidence.matching_cycles,card);
    this.weatherSection(card,evidence.validation);
  }
  async importWeather(entity){
    this.busy=true;this.weatherImport={entity,status:'loading'};this.render();
    try{
      const data=await this._hass.callWS({type:'advanced_tado/import_weather',entity_id:entity});
      this.weatherImport={entity,status:'ready',...data};
    }catch{
      this.weatherImport={entity,status:'error'};
    }finally{
      this.busy=false;this.render();
    }
  }
  async loadHistory(entity,period){
    this.historyZoom=1;
    const token=++this.historyToken;
    const room=this.room;
    this.history={entity,period,status:'loading',samples:[]};
    this.render();
    try{
      const data=await this._hass.callWS({type:'advanced_tado/history',entity_id:entity,period});
      if(token!==this.historyToken||room!==this.room)return;
      this.history={entity,period,status:'ready',...data};
    }catch{
      if(token!==this.historyToken||room!==this.room)return;
      this.history={entity,period,status:'error',samples:[]};
    }
    this.render();
  }
  historySection(main,entity,weatherAllowed=true){
    const card=this.el('article',null,main,'history-card');
    this.el('h2',this.t('history'),card);
    const controls=this.el('div',null,card,'row history-controls');
    const imported=this.weatherImport;
    if(weatherAllowed)this.button(this.t('learning_import'),controls,()=>this.importWeather(entity));
    if(imported?.entity===entity){
      const message=imported.status==='ready'
        ? this.t('learning_import_done')+': '+imported.observed_cycles+' · '+this.t('learning_archive')+': '+imported.archive_cycles
        : this.t(imported.status==='loading'?'learning_import_loading':'learning_import_error');
      const status=this.el('p',message,card);status.setAttribute('aria-live','polite');
    }
    const history=this.history;
    for(const period of ['24h','7d','30d']){
      const b=this.button(period,controls,()=>this.loadHistory(entity,period));
      b.setAttribute('aria-pressed',String(history?.period===period));
    }
    if(!history||history.entity!==entity)return;
    this.button(this.t('history_refresh'),controls,()=>this.loadHistory(entity,history.period));
    if(history.status==='loading'){this.el('p',this.t('history_loading'),card);return;}
    if(history.status==='error'){this.el('p',this.t('history_error'),card);return;}
    if(history.analysis)this.analysisSection(card,history.analysis);
    if(!history.samples.length){this.el('p',this.t('history_empty'),card);return;}
    const zoom=this.el('div',null,card,'row history-zoom');
    const zoomIn=this.button(this.t('history_zoom_in'),zoom,()=>{this.historyZoom*=2;this.render();});
    zoomIn.disabled=this.busy||this.historyZoom>=8;
    const zoomOut=this.button(this.t('history_zoom_out'),zoom,()=>{this.historyZoom/=2;this.render();});
    zoomOut.disabled=this.busy||this.historyZoom<=1;
    this.button(this.t('history_zoom_reset'),zoom,()=>{this.historyZoom=1;this.render();});
    const start=history.end-(history.end-history.start)/this.historyZoom;
    const prior=history.samples.filter(row=>row.time<start).at(-1);
    const visible=history.samples.filter(row=>row.time>=start);
    if(prior)visible.unshift({...prior,time:start});
    this.combinedHistory(card,visible,start,history.end,history.events??[]);
    const chart=this.el('div',null,card);
    chart.className='history-charts';
    for(const [key,label,low,high,color,unit] of [
      ['current_temperature','indoor',-10,40,'#b8794e','°C'],
      ['target_temperature','actual_target',-10,40,'#527765','°C'],
      ['humidity','humidity',0,100,'#4e83b8','%'],
      ['heat_percentage','heating_power',0,100,'#b89b4e','%']]){
      const group=this.el('div',null,chart);
      const points=visible.filter(row=>Number.isFinite(row[key]));
      const last=points.at(-1);
      const heading=this.button(this.t(label)+' · '+(last?last[key]+' '+unit:'—'),group,()=>{
        if(this.hiddenMetrics.has(key))this.hiddenMetrics.delete(key);
        else this.hiddenMetrics.add(key);
        this.render();
      });
      heading.setAttribute('aria-pressed',String(!this.hiddenMetrics.has(key)));
      if(this.hiddenMetrics.has(key))continue;
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox','0 0 320 84');
      svg.setAttribute('role','img');
      svg.setAttribute('aria-label',this.t(label));
      svg.style.cssText='width:100%;height:auto;display:block';
      group.append(svg);
      let path='';
      let previous=null;
      for(const row of visible){
        if(!Number.isFinite(row[key])){previous=null;continue;}
        const x=4+312*(row.time-start)/(history.end-start);
        const y=80-76*(Math.max(low,Math.min(high,row[key]))-low)/(high-low);
        path+=previous===null?'M'+x+' '+y:'H'+x+'V'+y;
        previous=row;
        const dot=document.createElementNS(svg.namespaceURI,'circle');
        dot.setAttribute('cx',x);dot.setAttribute('cy',y);dot.setAttribute('r','1.5');dot.setAttribute('fill',color);svg.append(dot);
      }
      const line=document.createElementNS(svg.namespaceURI,'path');
      line.setAttribute('d',path);line.setAttribute('fill','none');line.setAttribute('stroke',color);line.setAttribute('stroke-width','2');svg.append(line);
    }
    this.el('small',new Date(start*1000).toLocaleString(this.i18n.locale)+' — '+new Date(history.end*1000).toLocaleString(this.i18n.locale),card);
  }
  combinedHistory(parent,rows,start,end,events){
    const box=this.el('div',null,parent,'combined-history');
    this.el('h3',this.t('climate_report'),box);
    this.el('small',this.t('climate_report_axes'),box);
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 360 200');
    svg.setAttribute('role','img');
    svg.setAttribute('aria-label',this.t('climate_report'));
    svg.style.cssText='width:100%;height:auto;display:block';
    box.append(svg);
    const node=(tag,attrs,text=null)=>{
      const item=document.createElementNS(svg.namespaceURI,tag);
      for(const [key,value] of Object.entries(attrs))item.setAttribute(key,value);
      if(text!==null)item.textContent=text;
      svg.append(item);return item;
    };
    const x=t=>32+296*(t-start)/(end-start);
    const temperature=rows.flatMap(row=>[row.current_temperature,row.target_temperature]).filter(Number.isFinite);
    const low=Math.floor(Math.min(15,...temperature)/5)*5;
    const high=Math.ceil(Math.max(25,...temperature)/5)*5;
    const y=(value,min,max)=>172-144*(value-min)/(max-min);
    for(let i=0;i<=4;i++){
      const level=172-i*36;
      node('line',{x1:32,y1:level,x2:328,y2:level,stroke:'currentColor','stroke-opacity':'.16'});
      node('text',{x:28,y:level+3,'text-anchor':'end',fill:'currentColor','font-size':'10'},String(low+(high-low)*i/4)+'°');
      node('text',{x:332,y:level+3,fill:'currentColor','font-size':'10'},String(i*25)+'%');
    }
    const colors=[['heat_percentage','heating_power',0,100,'#b8794e'],['humidity','humidity',0,100,'#4e83b8'],['target_temperature','actual_target',low,high,'#527765'],['current_temperature','indoor',low,high,'#a56942']];
    const legend=this.el('div',null,box,'row');
    for(const [key,label,min,max,color] of colors){
      if(this.hiddenMetrics.has(key))continue;
      const item=this.el('small',this.t(label),legend);
      item.style.cssText='border-inline-start:5px solid '+color+';padding-inline-start:5px';
      let path='',previous=false;
      for(const [index,row] of rows.entries()){
        if(!Number.isFinite(row[key])){previous=false;continue;}
        const xx=x(row.time),yy=y(row[key],min,max);
        if(key==='heat_percentage'){
          const until=rows[index+1]?.time??end;
          node('rect',{x:xx,y:yy,width:Math.max(0,x(until)-xx),height:172-yy,fill:color,opacity:'.18','data-metric':key});
        }else{
          path+=previous?'L'+xx+' '+yy:'M'+xx+' '+yy;
          node('circle',{cx:xx,cy:yy,r:1.6,fill:color,'data-metric':key});
        }
        previous=true;
      }
      if(key!=='heat_percentage')node('path',{d:path,stroke:color,fill:'none','stroke-width':2,'stroke-dasharray':key==='target_temperature'?'5 3':'none','data-metric':key});
    }
    const eventRows=this.el('div',null,box,'history-events');
    for(const event of events){
      if(event.time<start||event.time>end)continue;
      const label=this.t('event_'+event.kind)+(event.value==null?'':' · '+event.value+' °C');
      const xx=x(event.time);
      const marker=node('line',{x1:xx,y1:28,x2:xx,y2:172,stroke:'#85769b','stroke-width':1.5,'stroke-dasharray':'3 3','data-event':event.kind});
      const title=document.createElementNS(svg.namespaceURI,'title');title.textContent=label;marker.append(title);
      this.el('small',new Date(event.time*1000).toLocaleString(this.i18n.locale)+' · '+label,eventRows);
    }
    node('text',{x:32,y:190,fill:'currentColor','font-size':'10'},new Date(start*1000).toLocaleTimeString(this.i18n.locale,{hour:'2-digit',minute:'2-digit'}));
    node('text',{x:328,y:190,fill:'currentColor','font-size':'10','text-anchor':'end'},new Date(end*1000).toLocaleTimeString(this.i18n.locale,{hour:'2-digit',minute:'2-digit'}));
  }
  analysisSection(parent,analysis){
    const box=this.el('div',null,parent);
    this.el('h2',this.t('warming_analysis'),box);
    this.el('small',this.t('warming_passive'),box);
    const format=value=>value===null?'—':new Intl.NumberFormat(this.i18n.locale,{maximumFractionDigits:1}).format(value);
    this.el('p',this.t('warming_cycles')+': '+format(analysis.cycle_count),box);
    this.el('p',this.t('warming_rate')+': '+format(analysis.rate)+' °C/h',box);
    this.el('p',this.t('warming_estimate')+': '+format(analysis.estimated_minutes)+' min',box);
    if(analysis.status!=='estimated')this.el('p',this.t('warming_insufficient'),box);
    const q=analysis.quality;
    this.el('p',this.t('warming_validation_count')+': '+format(q.count),box);
    this.el('p',this.t('warming_mae')+': '+format(q.mae_minutes)+' min',box);
    this.el('p',this.t('warming_bias')+': '+format(q.bias_minutes)+' min',box);
    if(q.status!=='measured')this.el('p',this.t('warming_insufficient_validation'),box);
    if(analysis.weather)this.weatherSection(box,analysis.weather);
    if(!analysis.validations.length)return;
    this.validationChart(box,analysis.validations);
    const table=this.el('table',null,box);
    table.style.cssText='width:100%;font-size:13px;border-collapse:collapse';
    const header=this.el('tr',null,this.el('thead',null,table));
    for(const key of ['warming_date','warming_predicted','warming_actual','warming_error'])this.el('th',this.t(key),header);
    const body=this.el('tbody',null,table);
    for(const item of [...analysis.validations].reverse()){
      const tr=this.el('tr',null,body);
      this.el('td',new Date(item.start*1000).toLocaleDateString(this.i18n.locale),tr);
      for(const value of [item.predicted_minutes,item.actual_minutes,item.error_minutes])this.el('td',format(value),tr);
    }
  }
  weatherSection(parent,weather){
    const box=this.el('div',null,parent,'weather-analysis');
    this.el('h3',this.t('weather_analysis'),box);
    this.el('p',this.t('weather_evidence')+': '+weather.measured_cycles+' / '+weather.total_cycles,box);
    const format=value=>new Intl.NumberFormat(this.i18n.locale,{maximumFractionDigits:2}).format(value);
    for(const band of weather.bands){
      this.el('p',format(band.minimum)+' – <'+format(band.maximum)+' °C · '+band.count+' · '+format(band.rate)+' °C/h',box);
    }
    this.el('p',this.t('weather_holdout_count')+': '+weather.validation_count,box);
    if(weather.status==='measured'){
      this.el('p',this.t('weather_baseline_error')+': '+format(weather.baseline_mae)+' min',box);
      this.el('p',this.t('weather_candidate_error')+': '+format(weather.weather_mae)+' min',box);
    }else this.el('p',this.t('weather_insufficient'),box);
    this.el('small',this.t('weather_passive'),box);
  }
  validationChart(parent,items){
    const chart=this.el('div',null,parent);
    this.el('h3',this.t('warming_comparison'),chart);
    const scale=Math.max(1,...items.flatMap(item=>[item.predicted_minutes,item.actual_minutes]));
    const errorScale=Math.max(1,...items.map(item=>Math.abs(item.error_minutes)));
    const legend=this.el('div',null,chart,'row');
    for(const [label,color] of [['warming_predicted','#b8794e'],['warming_actual','#527765']]){
      const key=this.el('small',this.t(label),legend);
      key.style.borderInlineStart='5px solid '+color;
      key.style.paddingInlineStart='6px';
    }
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 320 144');
    svg.setAttribute('role','img');
    svg.setAttribute('aria-label',this.t('warming_comparison'));
    svg.style.cssText='display:block;width:100%;height:auto';
    chart.append(svg);
    const rect=(x,y,width,height,color,label)=>{
      const bar=document.createElementNS(svg.namespaceURI,'rect');
      for(const [key,value] of Object.entries({x,y,width,height,fill:color}))bar.setAttribute(key,value);
      const title=document.createElementNS(svg.namespaceURI,'title');
      title.textContent=label;bar.append(title);svg.append(bar);
    };
    const width=304/items.length;
    items.forEach((item,index)=>{
      const x=8+index*width;
      const date=new Date(item.start*1000).toLocaleString(this.i18n.locale);
      for(const [offset,value,color,label] of [[0,item.predicted_minutes,'#b8794e','warming_predicted'],[1,item.actual_minutes,'#527765','warming_actual']]){
        const height=value/scale*88;
        rect(x+offset*width*.4,96-height,width*.35,height,color,date+' · '+this.t(label)+': '+value);
      }
      const error=item.error_minutes;
      const height=Math.abs(error)/errorScale*18;
      rect(x,120-(error>=0?height:0),width*.75,height,'#4e83b8',date+' · '+this.t('warming_error')+': '+error);
    });
    this.el('small',this.t('warming_error_axis')+' · ±'+errorScale+' min',chart);
  }
  formatMinute(minute){return String(Math.floor(minute/60)).padStart(2,'0')+':'+String(minute%60).padStart(2,'0');}
  matchingDays(blocks,day){
    const signature=d=>JSON.stringify(blocks.filter(b=>b.weekday===d).sort((a,b)=>a.minute-b.minute).map(b=>[b.minute,b.temperature]));
    const selected=signature(day);
    return Array.from({length:7},(_,i)=>i).filter(i=>signature(i)===selected);
  }
  editor(main){
    const card=this.el('article',null,main);const days=Array.from({length:7},(_,i)=>new Intl.DateTimeFormat(this.i18n.locale,{weekday:'short',timeZone:'UTC'}).format(new Date(Date.UTC(2024,0,1+i))));
    const dayRow=this.el('div',null,card,'row days');days.forEach((d,i)=>this.button(d,dayRow,()=>{this.day=i;this.groupDays=null;this.selectedBlock=null;this.render();},i===this.day?'active':''));
    this.el('p',this.t('each_block_applies_from_its_start_time_until_the_next_block'),card,'subtle');
    const blocks=this.draft.filter(b=>b.weekday===this.day).sort((a,b)=>a.minute-b.minute);
    const matches=this.groupDays??this.matchingDays(this.draft,this.day);
    if(matches.length>1){
      const scope=this.el('div',null,card,'row');
      this.el('small',this.t('matching_days')+': '+matches.map(d=>days[d]).join(', '),scope);
      const single=this.button(this.t('edit_one_day'),scope,()=>{this.groupDays=null;this.render();});
      single.setAttribute('aria-pressed',String(this.groupDays===null));
      const all=this.button(this.t('edit_matching_days'),scope,()=>{this.groupDays=matches;this.render();});
      all.setAttribute('aria-pressed',String(this.groupDays!==null));
    }
    const applyGroup=()=>{
      if(this.groupDays===null)return;
      const source=this.draft.filter(b=>b.weekday===this.day);
      this.draft=this.draft.filter(b=>b.weekday===this.day||!this.groupDays.includes(b.weekday))
        .concat(this.groupDays.filter(day=>day!==this.day).flatMap(day=>source.map(b=>({...b,weekday:day}))));
    };
    const timeline=this.el('div',null,card,'editor-timeline');
    for(const b of blocks){
      const label=this.formatMinute(b.minute)+' · '+b.temperature+' °C';
      const chip=this.button(label,timeline,()=>{this.selectedBlock=b;this.render();});
      chip.setAttribute('aria-pressed',String(this.selectedBlock===b));
    }
    const addAt=this.el('div',null,card,'row');
    const start=this.el('input',null,addAt);start.type='time';start.value='12:00';start.disabled=this.busy;start.setAttribute('aria-label',this.t('new_block_start'));
    this.button(this.t('insert_time_block'),addAt,()=>{
      const [h,m]=start.value.split(':').map(Number);
      const minute=h*60+m;
      if(!Number.isInteger(minute)||minute<0||minute>=1440||blocks.some(b=>b.minute===minute)){
        this.message=this.t('check_duplicate_start_times_and_temperatures');this.render();return;
      }
      const previous=blocks.filter(b=>b.minute<minute).at(-1);
      const block={weekday:this.day,minute,temperature:previous?.temperature??18};
      this.draft.push(block);this.selectedBlock=block;applyGroup();this.render();
    });
    for(const b of blocks){const line=this.el('div',null,card,'block');line.classList.toggle('selected-block',this.selectedBlock===b);const time=this.el('input',null,line);time.type='time';time.value=String(Math.floor(b.minute/60)).padStart(2,'0')+':'+String(b.minute%60).padStart(2,'0');time.disabled=this.busy;time.setAttribute('aria-label',this.t('start_time'));time.oninput=()=>{const parts=time.value.split(':').map(Number);b.minute=time.value?parts[0]*60+parts[1]:NaN;applyGroup();};const temp=this.el('input',null,line);temp.type='number';temp.min='5';temp.max='25';temp.step='0.5';temp.value=b.temperature;temp.disabled=this.busy;temp.setAttribute('aria-label',this.t('temperature'));temp.oninput=()=>{b.temperature=temp.valueAsNumber;applyGroup();};this.button('×',line,()=>{this.draft=this.draft.filter(x=>x!==b);this.selectedBlock=null;applyGroup();this.render();});}
    this.button(this.t('add_block'),card,()=>{let m=0;while(this.draft.some(b=>b.weekday===this.day&&b.minute===m)&&m<1440)m+=30;if(m<1440){this.draft.push({weekday:this.day,minute:m,temperature:18});applyGroup();this.render();}});
    const copies=this.el('div',null,card,'row');const copy=(targets)=>{this.groupDays=null;this.selectedBlock=null;const src=this.draft.filter(b=>b.weekday===this.day).map(x=>({...x}));this.draft=this.draft.filter(b=>!targets.includes(b.weekday)).concat(targets.flatMap(day=>src.map(b=>({...b,weekday:day}))));this.render();};this.button(this.t('copy_mon_fri'),copies,()=>copy([0,1,2,3,4]));this.button(this.t('copy_sat_sun'),copies,()=>copy([5,6]));this.button(this.t('copy_full_week'),copies,()=>copy([0,1,2,3,4,5,6]));
    const actions=this.el('div',null,card,'row');this.button(this.t('cancel'),actions,()=>{this.draft=null;this.render();});this.button(this.t('save_schedule'),actions,async()=>{if(this.draft.some(b=>!Number.isInteger(b.minute)||b.minute<0||b.minute>=1440||!Number.isFinite(b.temperature)||b.temperature<5||b.temperature>25)||new Set(this.draft.map(b=>`${b.weekday}:${b.minute}`)).size!==this.draft.length){this.message=this.t('check_duplicate_start_times_and_temperatures');this.render();return;}const ok=await this.send('advanced_tado','set_preview_schedule',{blocks:this.draft.map(x=>({...x}))});if(ok){this.draft=null;this.render();}},'primary');
  }
}
if(!customElements.get('advanced-tado-panel'))customElements.define('advanced-tado-panel',AdvancedTadoPanel);
