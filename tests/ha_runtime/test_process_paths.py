"""Exercise real HA service and configuration paths with synthetic sources."""
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
import pytest
from homeassistant import data_entry_flow
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant.common import MockConfigEntry

DOMAIN="advanced_tado"
SOURCE="climate.synthetic_source"

@pytest.fixture
async def room(hass):
    hass.states.async_set(SOURCE,"heat",{"current_temperature":18,"temperature":19,"hvac_action":"heating"})
    hass.states.async_set("sensor.synthetic_humidity","45")
    entry=MockConfigEntry(domain=DOMAIN,title="Synthetic room",data={"kind":"room","name":"Synthetic room","thermostat":SOURCE,"humidity":"sensor.synthetic_humidity"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all("climate") if s.attributes.get("advanced_tado_virtual"))
    sensor=next(s.entity_id for s in hass.states.async_all("sensor") if s.attributes.get("advanced_tado_preview"))
    yield entry,entity,sensor
    if entry.entry_id in hass.data.get(DOMAIN,{}):
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

async def call(hass,domain,service,entity,**data):
    await hass.services.async_call(domain,service,{"entity_id":entity,**data},blocking=True)
    await hass.async_block_till_done()

async def test_hvac_off_and_resume(hass,room):
    _,entity,_=room
    await call(hass,"climate","set_hvac_mode",entity,hvac_mode="off")
    assert hass.states.get(entity).state=="off"
    assert hass.states.get(entity).attributes["planned_action"]=="off"
    await call(hass,"climate","set_hvac_mode",entity,hvac_mode="heat")
    assert hass.states.get(entity).attributes["planned_action"]=="heat"
    assert hass.states.get(SOURCE).state=="heat"

async def test_manual_preset_and_resume(hass,room):
    _,entity,_=room
    await call(hass,"climate","set_preset_mode",entity,preset_mode="manual")
    assert hass.states.get(entity).attributes["preset_mode"]=="manual"
    await call(hass,"climate","set_preset_mode",entity,preset_mode="schedule")
    assert hass.states.get(entity).attributes["preset_mode"]=="schedule"
    assert hass.states.get(entity).attributes["override_deadline"] is None

async def test_schedule_service_roundtrip(hass,room):
    _,entity,_=room
    blocks=[{"weekday":d,"minute":0,"temperature":19.5} for d in range(7)]
    await call(hass,DOMAIN,"set_preview_schedule",entity,blocks=blocks)
    assert hass.states.get(entity).attributes["schedule_blocks"]==blocks
    assert hass.states.get(entity).attributes["temperature"]==19.5
    assert hass.states.get(SOURCE).attributes["temperature"]==19

async def test_duplicate_schedule_rejected_atomically(hass,room):
    _,entity,_=room
    blocks=[{"weekday":0,"minute":0,"temperature":20}]*2
    before=hass.states.get(entity).attributes["schedule_blocks"]
    with pytest.raises(ServiceValidationError):
        await call(hass,DOMAIN,"set_preview_schedule",entity,blocks=blocks)
    assert hass.states.get(entity).attributes["schedule_blocks"]==before

async def test_override_duration_preserved(hass,room):
    _,entity,_=room
    await call(hass,DOMAIN,"set_preview_override",entity,temperature=21,duration="1h")
    deadline=hass.states.get(entity).attributes["override_deadline"]
    assert deadline is not None
    await call(hass,"climate","set_temperature",entity,temperature=22)
    assert hass.states.get(entity).attributes["override_deadline"]==deadline
    assert hass.states.get(entity).attributes["temperature"]==22

async def test_unlimited_override(hass,room):
    _,entity,_=room
    await call(hass,DOMAIN,"set_preview_override",entity,temperature=21,duration="unlimited")
    assert hass.states.get(entity).attributes["override_deadline"] is None
    assert hass.states.get(entity).attributes["preset_mode"]=="manual"

async def test_sensor_source_changes(hass,room):
    _,entity,sensor=room
    assert hass.states.get(sensor).attributes["humidity"]=="45"
    hass.states.async_set("sensor.synthetic_humidity","55")
    hass.states.async_set(SOURCE,"heat",{"current_temperature":20,"temperature":19})
    await hass.async_block_till_done()
    assert hass.states.get(sensor).attributes["humidity"]=="55"
    assert hass.states.get(sensor).attributes["current_temperature"]==20
    assert hass.states.get(entity).attributes["current_temperature"]==20

async def test_missing_source(hass,room):
    _,entity,sensor=room
    hass.states.async_remove(SOURCE)
    await hass.async_block_till_done()
    assert hass.states.get(sensor).state=="unavailable"
    assert hass.states.get(sensor).attributes["current_temperature"] is None
    assert hass.states.get(entity).attributes.get("current_temperature") is None

async def test_reload_preserves_override(hass,room):
    entry,entity,_=room
    await call(hass,DOMAIN,"set_preview_override",entity,temperature=22,duration="unlimited")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all("climate") if s.attributes.get("advanced_tado_virtual"))
    assert hass.states.get(entity).attributes["temperature"]==22
    assert hass.states.get(entity).attributes["preset_mode"]=="manual"

async def test_unload_failure_preserves_runtime(hass,room):
    entry,_,_=room
    from custom_components.advanced_tado import async_unload_entry
    with patch.object(hass.config_entries,"async_unload_platforms",new_callable=AsyncMock,return_value=False):
        assert not await async_unload_entry(hass,entry)
    assert entry.entry_id in hass.data[DOMAIN]

async def test_local_room_config_flow(hass):
    with patch("custom_components.advanced_tado.config_flow.discover",return_value=[SOURCE]):
        result=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"user"})
        result=await hass.config_entries.flow.async_configure(result["flow_id"],{"next_step_id":"room"})
        assert result["type"] is data_entry_flow.FlowResultType.FORM
        result=await hass.config_entries.flow.async_configure(result["flow_id"],{"name":"Synthetic room","thermostat":SOURCE})
        assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY
        assert result["data"]["kind"]=="room"
        await hass.async_block_till_done()

async def test_cloud_authorization_start_failure(hass):
    runtime=SimpleNamespace(load=AsyncMock(),auth=SimpleNamespace(begin=AsyncMock(side_effect=RuntimeError("offline"))))
    with patch("custom_components.advanced_tado.config_flow.CloudRuntime",return_value=runtime):
        result=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"user"})
        result=await hass.config_entries.flow.async_configure(result["flow_id"],{"next_step_id":"cloud"})
        assert result["type"] is data_entry_flow.FlowResultType.ABORT
        assert result["reason"]=="cloud_error"

async def test_external_setpoint_updates_virtual_only(hass,room):
    _,entity,_=room
    hass.states.async_set(SOURCE,"heat",{"current_temperature":18,"temperature":23})
    await hass.async_block_till_done()
    state=hass.states.get(entity)
    assert state.attributes["preset_mode"]=="manual"
    assert state.attributes["temperature"]==23
    assert hass.states.get(SOURCE).attributes["temperature"]==23

async def test_external_setpoint_preserves_manual_duration(hass,room):
    _,entity,_=room
    await call(hass,DOMAIN,"set_preview_override",entity,temperature=21,duration="1h")
    deadline=hass.states.get(entity).attributes["override_deadline"]
    hass.states.async_set(SOURCE,"heat",{"temperature":23})
    await hass.async_block_till_done()
    state=hass.states.get(entity)
    assert state.attributes["temperature"]==23
    assert state.attributes["override_deadline"]==deadline

async def test_source_reconnect_not_external_override(hass,room):
    _,entity,_=room
    hass.states.async_set(SOURCE,"unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(SOURCE,"heat",{"temperature":23})
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["preset_mode"]=="schedule"

async def test_invalid_source_setpoint_ignored(hass,room):
    _,entity,_=room
    hass.states.async_set(SOURCE,"heat",{"temperature":99})
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["preset_mode"]=="schedule"

async def test_source_context_feedback_ignored(hass,room):
    from homeassistant.core import Context
    from homeassistant.util import dt as dt_util
    entry,entity,_=room
    controller=hass.data[DOMAIN][entry.entry_id].controller
    context=Context()
    controller.state.contexts=[[context.id,dt_util.now().timestamp()]]
    hass.states.async_set(SOURCE,"heat",{"temperature":23},context=context)
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["preset_mode"]=="schedule"
    hass.states.async_set(SOURCE,"heat",{"temperature":24},context=Context(parent_id=context.id))
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["preset_mode"]=="schedule"
