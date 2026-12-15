"""Real HA Core lifecycle with synthetic entities; no production connection."""
from unittest.mock import AsyncMock, patch
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant import data_entry_flow
from pytest_homeassistant.common import MockConfigEntry

DOMAIN = "advanced_tado"
SOURCE = "climate.synthetic_source"

@pytest.mark.asyncio
async def test_bootstrap(hass: HomeAssistant):
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    assert hass.services.has_service(DOMAIN, "set_preview_schedule")
    assert hass.services.has_service(DOMAIN, "set_preview_override")

@pytest.mark.asyncio
async def test_room_setup_services_and_unload(hass: HomeAssistant):
    hass.states.async_set(SOURCE, "heat", {"current_temperature":18, "temperature":19})
    entry=MockConfigEntry(domain=DOMAIN,title="Synthetic room",data={"kind":"room","name":"Synthetic room","thermostat":SOURCE})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    virtual=[s for s in hass.states.async_all("climate") if s.attributes.get("advanced_tado_virtual")]
    assert len(virtual)==1
    entity=virtual[0].entity_id
    await hass.services.async_call("climate","set_temperature",{"entity_id":entity,"temperature":21},blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["temperature"]==21
    assert hass.states.get(SOURCE).attributes["temperature"]==19
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.entry_id not in hass.data[DOMAIN]

@pytest.mark.asyncio
async def test_window_state_transition(hass: HomeAssistant):
    hass.states.async_set(SOURCE,"heat",{"current_temperature":18,"temperature":19})
    hass.states.async_set("binary_sensor.synthetic_window","off")
    entry=MockConfigEntry(domain=DOMAIN,title="Window room",data={"kind":"room","name":"Window room","thermostat":SOURCE,"window":"binary_sensor.synthetic_window"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all("climate") if s.attributes.get("advanced_tado_virtual"))
    for state,action in [("on","off"),("unavailable","hold"),("off","heat")]:
        hass.states.async_set("binary_sensor.synthetic_window",state)
        await hass.async_block_till_done()
        assert hass.states.get(entity).attributes["planned_action"]==action
    assert hass.states.get(SOURCE).attributes["temperature"]==19

@pytest.mark.asyncio
async def test_config_menu_and_no_device(hass: HomeAssistant):
    result=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"user"})
    assert result["type"] is data_entry_flow.FlowResultType.MENU
    result=await hass.config_entries.flow.async_configure(result["flow_id"],{"next_step_id":"room"})
    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"]=="no_tado_homekit"

@pytest.mark.asyncio
async def test_cloud_entry_lifecycle_without_network(hass: HomeAssistant):
    entry=MockConfigEntry(domain=DOMAIN,title="Synthetic cloud",data={"kind":"cloud","home_id":"1"})
    entry.add_to_hass(hass)
    with patch("custom_components.advanced_tado.CloudRuntime.load",new_callable=AsyncMock) as load:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        load.assert_awaited_once()
        assert entry.entry_id in hass.data[DOMAIN]
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert entry.entry_id not in hass.data[DOMAIN]

@pytest.mark.asyncio
async def test_config_entry_only_schema(hass: HomeAssistant, caplog):
    """YAML is not a supported setup path; config entries remain the only input."""
    assert await async_setup_component(hass, DOMAIN, {})
    from custom_components.advanced_tado import CONFIG_SCHEMA
    assert CONFIG_SCHEMA({}) == {}
    CONFIG_SCHEMA({DOMAIN: {}})
    assert "does not support YAML setup" in caplog.text
