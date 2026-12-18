"""Run the separate, explicitly synthetic lab adapter on real HA Core."""
from pathlib import Path

import pytest
from homeassistant import data_entry_flow
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component
from homeassistant.helpers import entity_registry
from pytest_homeassistant.common import MockConfigEntry

LAB = "advanced_tado_lab"
PRODUCT = "advanced_tado"
ROOT = Path(__file__).resolve().parents[2]
ACK = {"acknowledgement": "ISOLATED_TEST_ONLY"}


@pytest.fixture
def lab_path(monkeypatch):
    import custom_components
    # Intentionally keep the fixture out of the production custom_components tree.
    assert not (ROOT / "custom_components" / LAB).exists()
    monkeypatch.setattr(custom_components, "__path__",
                        [*custom_components.__path__, str(ROOT / "lab" / "custom_components")])


async def test_lab_fixture_seed_scenario_and_isolation(hass, lab_path):
    assert await async_setup_component(hass, LAB, {LAB: ACK})
    await hass.async_block_till_done()
    from custom_components.advanced_tado_lab import MARK, ROOMS, fixture_id, source_ids

    # No fake registry entities, devices, physical discovery or real authentication.
    assert all(hass.states.get(entity_id).attributes[MARK] is True for entity_id in source_ids())
    registry = entity_registry.async_get(hass)
    assert all(registry.async_get(entity_id) is None for entity_id in source_ids())
    result = await hass.config_entries.flow.async_init(PRODUCT, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "room"})
    assert result["type"] is data_entry_flow.FlowResultType.ABORT
    assert result["reason"] == "no_tado_homekit"

    async def seed():
        await hass.services.async_call(LAB, "seed_rooms", {"confirm": True}, blocking=True)
        await hass.async_block_till_done()
    await seed()
    await seed()
    entries = hass.config_entries.async_entries(PRODUCT)
    assert len(entries) == len(ROOMS) == 9
    assert all(entry.state is ConfigEntryState.LOADED for entry in entries)
    virtual = {state.attributes["entry_key"]: state.entity_id
               for state in hass.states.async_all("climate")
               if state.attributes.get("advanced_tado_virtual")}
    assert len(virtual) == 9
    room = next(entry for entry in entries if entry.unique_id == fixture_id("thermostat", 1))
    entity = virtual[room.entry_id]
    source = fixture_id("thermostat", 1)
    untouched = {eid: (hass.states.get(eid).state, dict(hass.states.get(eid).attributes))
                 for eid in source_ids()}

    await hass.services.async_call("climate", "set_temperature",
                                   {"entity_id": entity, "temperature": 22}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes["temperature"] == 22
    assert {eid: (hass.states.get(eid).state, dict(hass.states.get(eid).attributes))
            for eid in source_ids()} == untouched

    async def scenario(name):
        await hass.services.async_call(LAB, "set_scenario", {"room": 1, "scenario": name},
                                       blocking=True)
        await hass.async_block_till_done()
    for name, action in (("window_open", "off"), ("window_unknown", "hold"), ("baseline", "heat")):
        await scenario(name)
        assert hass.states.get(entity).attributes["planned_action"] == action
    for flag in ("away", "vacation", "boost"):
        await scenario(flag)
        assert hass.states.get(fixture_id(flag, 1)).state == "on"
    await scenario("warming")
    assert hass.states.get(entity).attributes["current_temperature"] == 17.9
    await scenario("unavailable")
    assert hass.states.get(entity).attributes.get("current_temperature") is None
    await scenario("baseline")
    assert hass.states.get(source).attributes["temperature"] == 20
    assert hass.states.get(fixture_id("thermostat", 2)).attributes == untouched[fixture_id("thermostat", 2)][1]

    # Normal lifecycle works; remove one fixture and reseed that room only.
    old_keys = {entry.entry_id for entry in entries if entry is not room}
    await hass.config_entries.async_remove(room.entry_id)
    await hass.async_block_till_done()
    await seed()
    assert len(hass.config_entries.async_entries(PRODUCT)) == 9
    assert old_keys <= {entry.entry_id for entry in hass.config_entries.async_entries(PRODUCT)}

    # Fail closed if unrelated climate appears after startup.
    hass.states.async_set("climate.unrelated", "heat", {"temperature": 19})
    with pytest.raises(ServiceValidationError):
        await scenario("boost")
    with pytest.raises(ServiceValidationError):
        await seed()
    assert hass.states.get("climate.unrelated").attributes["temperature"] == 19
    assert hass.states.get(source).attributes["temperature"] == 20
    assert len(hass.config_entries.async_entries(PRODUCT)) == 9


async def test_lab_fixture_refuses_real_entries(hass, lab_path):
    MockConfigEntry(domain="homekit_controller", title="Unrelated HomeKit entry", data={}).add_to_hass(hass)
    assert not await async_setup_component(hass, LAB, {LAB: ACK})
    assert not hass.services.has_service(LAB, "seed_rooms")
    assert hass.states.get("climate.advanced_tado_lab_thermostat_01") is None


async def test_lab_fixture_requires_explicit_acknowledgement(hass, lab_path):
    assert not await async_setup_component(hass, LAB, {LAB: {"acknowledgement": "no"}})
    assert not hass.services.has_service(LAB, "seed_rooms")
