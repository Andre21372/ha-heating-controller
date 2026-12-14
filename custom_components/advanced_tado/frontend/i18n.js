// Bundled locale dictionaries; no runtime translation service.
const EN = {
  "preview_updated": "Preview updated",
  "change_not_saved": "Change not saved: ",
  "heating": "Heating",
  "shadow_development_preview_controls_change_virtual_thermostats_only_physical_heating_is_not_affected": "Shadow development preview · controls change virtual thermostats only. Physical heating is not affected.",
  "add_a_tado_room_via_integrations": "Add a Tado room via Integrations.",
  "window_open": "Window open",
  "planned_target": "Planned target",
  "actual_target": "Actual target",
  "heating_power": "Heating power",
  "read_only": "Read only",
  "rooms": "← Rooms",
  "virtual_target_temperature": "Virtual target temperature",
  "indoor": "Indoor",
  "planned_action": "Planned action",
  "mode": "Mode",
  "resume_schedule": "Resume schedule",
  "virtual_off": "Virtual off",
  "override_duration": "Override duration",
  "next_block": "Next block",
  "end_of_day": "End of day",
  "unlimited": "Unlimited",
  "apply_duration": "Apply duration",
  "end_time": "End time",
  "weekly_schedule": "Weekly schedule",
  "edit_schedule": "Edit schedule",
  "saved_start_blocks": "saved start blocks",
  "each_block_applies_from_its_start_time_until_the_next_block": "Each block applies from its start time until the next block.",
  "start_time": "Start time",
  "temperature": "Temperature",
  "add_block": "+ Add block",
  "copy_mon_fri": "Copy Mon–Fri",
  "copy_sat_sun": "Copy Sat–Sun",
  "copy_full_week": "Copy full week",
  "cancel": "Cancel",
  "save_schedule": "Save schedule",
  "check_duplicate_start_times_and_temperatures": "Check duplicate start times and temperatures.",
  "humidity": "RH",
  "heat": "Heat",
  "off": "Off",
  "hold": "Hold",
  "schedule": "Schedule",
  "manual": "Manual",
  "remove_block": "Remove block",
  "history": "History",
  "history_loading": "Loading history…",
  "history_empty": "No recorded history",
  "history_error": "History unavailable",
  "history_refresh": "Refresh history",
  "history_zoom_in": "Zoom in",
  "history_zoom_out": "Zoom out",
  "history_zoom_reset": "Reset zoom"
};
const NL = {
  "preview_updated": "Voorbeeld bijgewerkt",
  "change_not_saved": "Wijziging niet opgeslagen: ",
  "heating": "Verwarming",
  "shadow_development_preview_controls_change_virtual_thermostats_only_physical_heating_is_not_affected": "Passieve ontwikkelversie · alle bediening verandert uitsluitend de virtuele thermostaat. De echte verwarming blijft ongewijzigd.",
  "add_a_tado_room_via_integrations": "Voeg een Tado-kamer toe via Integraties.",
  "window_open": "Raam open",
  "planned_target": "Voorspeld doel",
  "actual_target": "Werkelijk ingesteld",
  "heating_power": "Warmtevraag",
  "read_only": "Alleen uitlezen",
  "rooms": "← Kamers",
  "virtual_target_temperature": "Virtuele doeltemperatuur",
  "indoor": "Binnen",
  "planned_action": "Voorspelde actie",
  "mode": "Modus",
  "resume_schedule": "Schema hervatten",
  "virtual_off": "Virtueel uit",
  "override_duration": "Handmatige duur",
  "next_block": "Volgend blok",
  "end_of_day": "Einde dag",
  "unlimited": "Onbeperkt",
  "apply_duration": "Duur toepassen",
  "end_time": "Eindtijd",
  "weekly_schedule": "Weekschema",
  "edit_schedule": "Weekschema bewerken",
  "saved_start_blocks": "opgeslagen startblokken",
  "each_block_applies_from_its_start_time_until_the_next_block": "Elk blok geldt vanaf de starttijd tot het volgende blok.",
  "start_time": "Starttijd",
  "temperature": "Temperatuur",
  "add_block": "+ Blok toevoegen",
  "copy_mon_fri": "Kopieer ma–vr",
  "copy_sat_sun": "Kopieer za–zo",
  "copy_full_week": "Kopieer hele week",
  "cancel": "Annuleren",
  "save_schedule": "Schema opslaan",
  "check_duplicate_start_times_and_temperatures": "Controleer dubbele starttijden en temperaturen.",
  "humidity": "RV",
  "heat": "Verwarmen",
  "off": "Uit",
  "hold": "Wachten",
  "schedule": "Weekschema",
  "manual": "Handmatig",
  "remove_block": "Blok verwijderen",
  "history": "Geschiedenis",
  "history_loading": "Geschiedenis laden…",
  "history_empty": "Geen geregistreerde geschiedenis",
  "history_error": "Geschiedenis niet beschikbaar",
  "history_refresh": "Geschiedenis vernieuwen",
  "history_zoom_in": "Inzoomen",
  "history_zoom_out": "Uitzoomen",
  "history_zoom_reset": "Zoom herstellen"
};
const BUNDLED = Object.assign(Object.create(null),{en:EN,nl:NL});
export class Translator {
  constructor(onChange=()=>{}) { this.onChange=onChange; this.locale='en'; this.messages=EN; this.generation=0; }
  get direction(){return /^(ar|fa|he|ur|ps|yi|dv|ku)(-|$)/i.test(this.locale)?'rtl':'ltr';}
  t(key){return Object.hasOwn(this.messages,key)?this.messages[key]:key;}
  async setLocale(input){
    let locale;try{locale=Intl.getCanonicalLocales(String(input).replaceAll('_','-'))[0];}catch{locale='en';}
    if(locale===this.locale)return;
    this.locale=locale; const token=++this.generation;
    const parts=locale.toLowerCase().split('-'); const base=parts[0];
    this.messages=BUNDLED[base]??EN;
    if(!BUNDLED[base]||parts.length>1){
      for(const candidate of [...new Set([parts.join('-'),base])]){
        if(token!==this.generation)return;
        try{const response=await fetch(new URL('./translations/'+candidate+'.json',import.meta.url));if(!response.ok)continue;const data=await response.json();if(token!==this.generation)return;this.messages={...EN,...(BUNDLED[base]??{}),...Object.fromEntries(Object.entries(data).filter(([k,v])=>Object.hasOwn(EN,k)&&typeof v==='string'&&v.trim()))};break;}catch{/* English fallback */}
      }
    }
    if(token===this.generation)this.onChange();
  }
}
