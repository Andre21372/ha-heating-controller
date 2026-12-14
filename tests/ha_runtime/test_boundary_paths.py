"""Target uncovered defensive paths with real HA entity classes and offline fixtures."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from datetime import timedelta
import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from custom_components.advanced_tado.climate import PreviewClimate
from custom_components.advanced_tado.config_flow import HeatingConfigFlow

@pytest.mark.parametrize("method,args,error",[
    ("async_set_temperature",{},ValueError),
    ("async_set_hvac_mode",{"hvac_mode":"cool"},ValueError),
    ("async_set_preset_mode",{"preset_mode":"invalid"},ValueError),
    ("async_set_preview_override",{"temperature":26,"duration":"next"},ServiceValidationError),
])
async def test_defensive_entity_validation(hass,method,args,error):
    runtime=SimpleNamespace(manual=AsyncMock(side_effect=ValueError("Invalid temperature")),mode=AsyncMock())
    entity=PreviewClimate(SimpleNamespace(data={"name":"Synthetic","thermostat":"climate.synthetic"},entry_id="test",title="Synthetic"),runtime)
    entity.hass=hass
    with pytest.raises(error):
        await getattr(entity,method)(**args)
    runtime.mode.assert_not_awaited()
    if method!="async_set_preview_override":
        runtime.manual.assert_not_awaited()

async def test_unapproved_thermostat_rejected(hass):
    flow=HeatingConfigFlow()
    flow.hass=hass
    with patch("custom_components.advanced_tado.config_flow.discover",return_value=["climate.approved"]):
        result=await flow.async_step_room({"name":"Synthetic","thermostat":"climate.unapproved"})
    assert result["reason"]=="no_tado_homekit"

async def test_cloud_sensor_missing_account(hass):
    hass.states.async_set("climate.synthetic","heat",{"temperature":19})
    entry=MockConfigEntry(domain="advanced_tado",title="Synthetic",data={"kind":"room","name":"Synthetic","thermostat":"climate.synthetic","cloud_entry":"missing","zone_id":"1"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    sensor=next(s.entity_id for s in hass.states.async_all("sensor") if s.attributes.get("advanced_tado_preview"))
    async_fire_time_changed(hass,dt_util.utcnow()+timedelta(hours=1,seconds=1))
    await hass.async_block_till_done()
    assert hass.states.get(sensor).attributes["cloud"] is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_p20_08_foreign_extra_device_rejected(hass):
    flow=HeatingConfigFlow()
    flow.hass=hass
    with patch("custom_components.advanced_tado.config_flow.discover",return_value=["climate.approved"]):
        result=await flow.async_step_room({"name":"Synthetic","thermostat":"climate.approved","battery_devices":["missing"]})
    assert result["reason"]=="invalid_battery_devices"
