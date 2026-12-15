"""Read-only development preview; deliberately contains no climate service calls."""
from pathlib import Path
import asyncio
from .tado.room_source import direct_room_identity
from .tado.pairing_store import private_pairing_store
import voluptuous as vol
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service
from homeassistant.components.http import StaticPathConfig
from homeassistant.components import panel_custom
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .runtime import CloudRuntime
from .preview import PreviewRuntime
from .history_api import register_history
from .predictions import PredictionLedger
from .forecast_observer import ForecastObserver
from .weather_learning import WeatherLearning
from .direct_manager import DirectRoomManager

DOMAIN = 'advanced_tado'
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

async def async_setup(hass, config):
    hass.data.setdefault(DOMAIN, {})
    register_history(hass)
    block_schema=vol.Schema({vol.Required('weekday'):vol.All(int,vol.Range(min=0,max=6)),vol.Required('minute'):vol.All(int,vol.Range(min=0,max=1439)),vol.Required('temperature'):vol.All(vol.Coerce(float),vol.Range(min=5,max=25))})
    async_register_platform_entity_service(hass,DOMAIN,'set_preview_schedule',entity_domain='climate',func='async_set_preview_schedule',schema={vol.Required('blocks'):vol.All([block_schema],vol.Length(max=336))})
    async_register_platform_entity_service(hass,DOMAIN,'set_preview_override',entity_domain='climate',func='async_set_preview_override',schema={vol.Required('temperature'):vol.All(vol.Coerce(float),vol.Range(min=5,max=25)),vol.Required('duration'):vol.In(['next','today','unlimited','30m','1h','2h'])})
    await hass.http.async_register_static_paths([StaticPathConfig('/advanced_tado_static', str(Path(__file__).parent / 'frontend'), False)])
    await panel_custom.async_register_panel(hass, frontend_url_path='advanced-tado', webcomponent_name='advanced-tado-panel', sidebar_title='Heating preview', sidebar_icon='mdi:radiator', module_url='/advanced_tado_static/heating-panel.js', require_admin=True, config={})
    return True

async def async_setup_entry(hass, entry):
    if entry.data.get('kind') == 'direct_room':
        manager = hass.data[DOMAIN].setdefault('_direct_manager', DirectRoomManager(hass))
        await manager.attach(entry)
        try:
            runtime = PreviewRuntime(Store(hass, 1, f'advanced_tado.room.{entry.entry_id}', private=True))
            await runtime.load()
            runtime.predictions = PredictionLedger(Store(hass, 1, f'advanced_tado.predictions.{entry.entry_id}', private=True))
            await runtime.predictions.load()
            runtime.forecast = ForecastObserver(runtime.predictions, Store(hass, 1, f'advanced_tado.learning.{entry.entry_id}', private=True))
            await runtime.forecast.load(dt_util.utcnow().timestamp())
            runtime.forecast.weather = WeatherLearning(Store(hass, 1, f'advanced_tado.weather.{entry.entry_id}', private=True))
            await runtime.forecast.weather.load(dt_util.utcnow().timestamp())
            hass.data[DOMAIN][entry.entry_id] = runtime
            await hass.config_entries.async_forward_entry_setups(entry, ['sensor','climate'])
        except BaseException:
            hass.data[DOMAIN].pop(entry.entry_id, None)
            await manager.detach(entry)
            raise
        entry.async_on_unload(entry.add_update_listener(async_reload_room))
        return True
    if entry.data.get('kind') == 'cloud':
        runtime = CloudRuntime(Store(hass, 1, 'advanced_tado.cloud', private=True), async_get_clientsession(hass))
        await runtime.load()
        hass.data[DOMAIN][entry.entry_id] = runtime
        return True
    if entry.data.get('kind') == 'household':
        await hass.config_entries.async_forward_entry_setups(entry, ['sensor'])
        entry.async_on_unload(entry.add_update_listener(async_reload_room))
        return True
    runtime = PreviewRuntime(Store(hass, 1, f'advanced_tado.room.{entry.entry_id}', private=True))
    await runtime.load()
    runtime.predictions = PredictionLedger(Store(hass, 1, f'advanced_tado.predictions.{entry.entry_id}', private=True))
    await runtime.predictions.load()
    runtime.forecast = ForecastObserver(runtime.predictions, Store(hass, 1, f'advanced_tado.learning.{entry.entry_id}', private=True))
    await runtime.forecast.load(dt_util.utcnow().timestamp())
    runtime.forecast.weather=WeatherLearning(Store(hass,1,f'advanced_tado.weather.{entry.entry_id}',private=True))
    await runtime.forecast.weather.load(dt_util.utcnow().timestamp())
    hass.data[DOMAIN][entry.entry_id] = runtime
    await hass.config_entries.async_forward_entry_setups(entry, ['sensor','climate'])
    entry.async_on_unload(entry.add_update_listener(async_reload_room))
    return True

async def async_reload_room(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    kind=entry.data.get('kind')
    if kind == 'direct_room':
        if not await hass.config_entries.async_unload_platforms(entry, ['sensor','climate']):
            return False
        await hass.data[DOMAIN]['_direct_manager'].detach(entry)
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    if kind == 'household':
        return await hass.config_entries.async_unload_platforms(entry, ['sensor'])
    if kind != 'cloud' and not await hass.config_entries.async_unload_platforms(entry, ['sensor','climate']):
        return False
    hass.data[DOMAIN].pop(entry.entry_id, None)
    return True


async def async_remove_entry(hass, entry):
    """Delete only the last removed direct bridge's local credential copy.

    A disabled or unloaded sibling still owns its pairing. Never unpair hardware.
    Serialize with the authorization wizard; a failed removal can be retried.
    """
    if entry.data.get('kind') != 'direct_room':
        return
    bridge_id, _ = direct_room_identity(entry.data)
    lock = hass.data.setdefault('advanced_tado_pairing_lock', asyncio.Lock())
    async with lock:
        siblings = (other for other in hass.config_entries.async_entries(DOMAIN)
                    if other.entry_id != entry.entry_id and other.data.get('kind') == 'direct_room')
        if any(other.data.get('bridge_id', '').lower() == bridge_id for other in siblings):
            return
        await private_pairing_store(hass, bridge_id).remove()
