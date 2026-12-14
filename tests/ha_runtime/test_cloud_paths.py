"""Cloud configuration and sensor paths in real HA, with offline fake transport."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from datetime import timedelta
import pytest
from homeassistant import data_entry_flow
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

DOMAIN="advanced_tado"
SOURCE="climate.synthetic_source"
FORM=data_entry_flow.FlowResultType.FORM
ABORT=data_entry_flow.FlowResultType.ABORT
CREATE=data_entry_flow.FlowResultType.CREATE_ENTRY

def fake_runtime():
    return SimpleNamespace(load=AsyncMock(),auth=SimpleNamespace(
        begin=AsyncMock(return_value={"user_code":"TEST","verification_uri":"https://example.invalid","expires_in":300}),
        poll=AsyncMock(return_value="fake")),read=AsyncMock(return_value={"homes":[{"id":1,"name":"Synthetic home"}]}))

async def start(hass,step):
    r=await hass.config_entries.flow.async_init(DOMAIN,context={"source":"user"})
    return await hass.config_entries.flow.async_configure(r["flow_id"],{"next_step_id":step})

async def advance(hass,r,data):
    return await hass.config_entries.flow.async_configure(r["flow_id"],data)

async def test_authorize_pending_then_success(hass):
    runtime=fake_runtime()
    runtime.auth.poll.side_effect=[None,"fake"]
    with patch("custom_components.advanced_tado.config_flow.CloudRuntime",return_value=runtime), patch("custom_components.advanced_tado.CloudRuntime",return_value=runtime):
        r=await start(hass,"cloud")
        assert r["step_id"]=="authorize"
        assert r["description_placeholders"]["user_code"]=="TEST"
        r=await advance(hass,r,{})
        assert r["errors"]["base"]=="pending"
        r=await advance(hass,r,{})
        assert r["step_id"]=="home"
        r=await advance(hass,r,{"home":"1"})
        assert r["type"] is CREATE
        assert r["data"]=={"kind":"cloud","home_id":"1"}
        await hass.async_block_till_done()

@pytest.mark.parametrize("failure",["poll","read","empty"])
async def test_authorize_failure_paths(hass,failure):
    runtime=fake_runtime()
    if failure=="poll": runtime.auth.poll.side_effect=RuntimeError("denied")
    elif failure=="read": runtime.read.side_effect=RuntimeError("offline")
    else: runtime.read.return_value={"homes":[]}
    with patch("custom_components.advanced_tado.config_flow.CloudRuntime",return_value=runtime):
        r=await start(hass,"cloud")
        r=await advance(hass,r,{})
        assert r["type"] is ABORT
        assert r["reason"]=="cloud_error"

@pytest.fixture
async def cloud(hass):
    runtime=fake_runtime()
    entry=MockConfigEntry(domain=DOMAIN,title="Synthetic cloud",unique_id="cloud_account",data={"kind":"cloud","home_id":"1"})
    entry.add_to_hass(hass)
    with patch("custom_components.advanced_tado.CloudRuntime",return_value=runtime):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    yield entry,runtime
    if entry.entry_id in hass.data.get(DOMAIN,{}):
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

@pytest.mark.parametrize("choice",["1","none","offline"])
async def test_room_cloud_link(hass,cloud,choice):
    account,runtime=cloud
    runtime.read.return_value=[{"id":1,"name":"Synthetic zone","type":"HEATING"},{"id":2,"name":"Water","type":"HOT_WATER"}]
    if choice=="offline": runtime.read.side_effect=RuntimeError("offline")
    with patch("custom_components.advanced_tado.config_flow.discover",return_value=[SOURCE]):
        r=await start(hass,"room")
        r=await advance(hass,r,{"name":"Synthetic room","thermostat":SOURCE})
        assert r["step_id"]=="link"
        r=await advance(hass,r,{"zone":"none" if choice=="offline" else choice})
        assert r["type"] is CREATE
        if choice=="1":
            assert r["data"]["cloud_entry"]==account.entry_id
            assert r["data"]["zone_id"]=="1"
        else:
            assert "cloud_entry" not in r["data"]
        await hass.async_block_till_done()

async def test_cloud_sensor_refresh_failure_and_recovery(hass,cloud):
    account,runtime=cloud
    hass.states.async_set(SOURCE,"heat",{"temperature":19,"current_temperature":18})
    entry=MockConfigEntry(domain=DOMAIN,title="Synthetic linked room",data={"kind":"room","name":"Synthetic linked room","thermostat":SOURCE,"cloud_entry":account.entry_id,"zone_id":"1"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all("sensor") if s.attributes.get("advanced_tado_preview"))
    runtime.read.return_value={"zoneStates":{"1":{"activityDataPoints":{"heatingPower":{"percentage":42}}}}}
    now=dt_util.utcnow()
    async_fire_time_changed(hass,now+timedelta(hours=1,seconds=1))
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["cloud"]["heat_percentage"]==42
    runtime.read.side_effect=RuntimeError("offline")
    async_fire_time_changed(hass,now+timedelta(hours=2,seconds=2))
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["cloud"] is None
    runtime.read.side_effect=None
    async_fire_time_changed(hass,now+timedelta(hours=3,seconds=3))
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["cloud"]["heat_percentage"]==42
    assert hass.states.get(SOURCE).attributes["temperature"]==19
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
