"""Admin-only history endpoint for registered preview and direct room readouts."""
from datetime import datetime, timezone
import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.recorder import get_instance, history
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util
from .history import PERIODS, normalize_history, period_start, outdoor_history
from .history_events import observed_events
from .weather_analysis import compare_weather
from .weather_import import import_weather
from .analytics import heating_cycles, summarize, backtest, prediction_quality

def register_history(hass):
    websocket_api.async_register_command(hass, async_room_history)
    websocket_api.async_register_command(hass, async_weather_import)

@websocket_api.websocket_command({
    vol.Required('type'): 'advanced_tado/history',
    vol.Required('entity_id'): str,
    vol.Required('period'): vol.In(list(PERIODS)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def async_room_history(hass, connection, msg):
    entity_id = msg['entity_id']
    state = hass.states.get(entity_id)
    entry = entity_registry.async_get(hass).async_get(entity_id)
    if (state is None or entry is None or entry.platform != 'advanced_tado'
            or entry.domain != 'sensor'
            or (state.attributes.get('advanced_tado_preview') is not True
                and state.attributes.get('advanced_tado_direct_readout') is not True)):
        connection.send_error(msg['id'], 'invalid_entity', 'Not a registered room readout')
        return
    end = dt_util.utcnow().timestamp()
    start = period_start(end, msg['period'])
    try:
        rows = await get_instance(hass).async_add_executor_job(
            history.get_significant_states, hass,
            datetime.fromtimestamp(start, timezone.utc),
            datetime.fromtimestamp(end, timezone.utc),
            [entity_id], None, True, False, False)
        observations = [(s.last_updated.timestamp(), s.attributes) for s in rows.get(entity_id, [])]
        samples = normalize_history(observations,start,end)
        events = observed_events(observations,start,end)
    except Exception:
        connection.send_error(msg['id'], 'history_unavailable', 'Room history unavailable')
        return
    outdoor = outdoor_history(observations,start,end)
    cycles = heating_cycles(samples)
    validations = backtest(cycles)
    analysis = summarize(cycles, state.attributes.get('current_temperature'),
                         state.attributes.get('target_temperature'))
    analysis['quality'] = prediction_quality(validations)
    analysis['validations'] = validations
    analysis['weather'] = compare_weather(cycles, outdoor)
    connection.send_result(msg['id'], {'start':start,'end':end,'samples':samples,'analysis':analysis,'events':events,'outdoor_samples':outdoor})

@websocket_api.websocket_command({
    vol.Required('type'): 'advanced_tado/import_weather',
    vol.Required('entity_id'): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def async_weather_import(hass,connection,msg):
    state=hass.states.get(msg['entity_id'])
    registry=entity_registry.async_get(hass).async_get(msg['entity_id'])
    if (state is None or registry is None or registry.platform!='advanced_tado'
            or registry.domain!='sensor' or (state.attributes.get('advanced_tado_preview') is not True
                and state.attributes.get('advanced_tado_direct_readout') is not True)):
        connection.send_error(msg['id'],'invalid_entity','Not a registered preview room sensor')
        return
    entry=hass.config_entries.async_get_entry(registry.config_entry_id)
    runtime=hass.data.get('advanced_tado',{}).get(registry.config_entry_id)
    household=next((e for e in hass.config_entries.async_entries('advanced_tado')
                    if e.data.get('kind')=='household'),None)
    outdoor=household.options.get('outdoor_temperature') if household is not None else None
    if entry is None or runtime is None or not outdoor:
        connection.send_error(msg['id'],'missing_source','Configure the central outdoor source first')
        return
    try:
        source = msg['entity_id'] if entry.data.get('kind') == 'direct_room' else entry.data['thermostat']
        result=await import_weather(hass,runtime.forecast.weather,source,outdoor,dt_util.utcnow().timestamp())
    except Exception:
        connection.send_error(msg['id'],'history_unavailable','Historical learning import unavailable')
        return
    connection.send_result(msg['id'],result)
