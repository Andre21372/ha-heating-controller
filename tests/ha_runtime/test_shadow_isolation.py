"""Isolated multi-room shadow rehearsal: no credentials, network or physical devices."""
from unittest.mock import patch

from homeassistant import data_entry_flow
from homeassistant.const import EVENT_CALL_SERVICE
from homeassistant.core import Context, callback
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

DOMAIN = "advanced_tado"
ROOMS = 9


async def test_nine_room_shadow_rehearsal_never_commands_sources(hass, caplog):
    """Use real HA wizard, entity services and lifecycle with only synthetic inputs."""
    assert await async_setup_component(hass, DOMAIN, {})
    registry = entity_registry.async_get(hass)
    devices = device_registry.async_get(hass)
    # A fixture registration only; HomeKit Device itself is never set up or paired.
    source_entry = MockConfigEntry(domain="homekit_controller", title="Synthetic source registry", data={})
    source_entry.add_to_hass(hass)
    sources, windows, away_flags, batteries = [], [], [], []
    expected_sources = {}
    for index in range(ROOMS):
        device = devices.async_get_or_create(
            config_entry_id=source_entry.entry_id,
            identifiers={("shadow_rehearsal", f"fixture-{index}")},
            manufacturer="tado°",
            name=f"Lab knob {index + 1}",
        )
        source = registry.async_get_or_create(
            "climate", "homekit_controller", f"shadow-fixture-{index}",
            device_id=device.id, suggested_object_id=f"shadow_source_{index}",
        ).entity_id
        battery = registry.async_get_or_create(
            "sensor", "homekit_controller", f"shadow-battery-{index}",
            device_id=device.id, original_device_class="battery",
        ).entity_id
        window = f"binary_sensor.shadow_window_{index}"
        away = f"binary_sensor.shadow_away_{index}"
        sources.append(source)
        windows.append(window)
        away_flags.append(away)
        batteries.append(battery)
        expected_sources[source] = ("heat", {"current_temperature": 17 + index / 4,
                                          "temperature": 19, "hvac_action": "heating"})
        state, attrs = expected_sources[source]
        hass.states.async_set(source, state, attrs)
        hass.states.async_set(battery, "8", {"device_class": "battery", "unit_of_measurement": "%"})
        hass.states.async_set(window, "off")
        hass.states.async_set(away, "off")

    expected, attempted, emitted = [], [], []
    original_call = hass.services.async_call
    virtual_ids = set()

    def signature(domain, service, data, context):
        entity = (data or {}).get("entity_id")
        if isinstance(entity, list):
            assert len(entity) == 1
            entity = entity[0]
        return domain, service, entity, context.id if context else None

    async def audited_call(self, domain, service, service_data=None, *args, **kwargs):
        assert self is hass.services
        record = signature(domain, service, service_data, kwargs.get("context"))
        attempted.append(record)
        # Reject any unexpected call (even one an integration might catch).
        assert len(attempted) <= len(expected), f"Unexpected service attempt {record}"
        assert record == expected[len(attempted) - 1]
        assert record[2] in virtual_ids, f"Non-virtual target {record}"
        return await original_call(domain, service, service_data, *args, **kwargs)

    @callback
    def on_service(event):
        emitted.append(signature(event.data["domain"], event.data["service"],
                                 event.data.get("service_data"), event.context))

    stop_listening = hass.bus.async_listen(EVENT_CALL_SERVICE, on_service)

    def verify_sources():
        for source, (state, attrs) in expected_sources.items():
            current = hass.states.get(source)
            assert current.state == state
            assert dict(current.attributes) == attrs

    def virtual(entry):
        return next(s for s in hass.states.async_all("climate")
                    if s.attributes.get("advanced_tado_virtual")
                    and s.attributes.get("entry_key") == entry.entry_id)

    def room_sensor(entry):
        return next(s for s in hass.states.async_all("sensor")
                    if s.attributes.get("advanced_tado_preview")
                    and s.attributes.get("entry_key") == entry.entry_id)

    async def issue(entry, domain, service, **data):
        entity = virtual(entry).entity_id
        context = Context()
        expected.append((domain, service, entity, context.id))
        await hass.services.async_call(domain, service, {"entity_id": entity, **data},
                                      blocking=True, context=context)
        await hass.async_block_till_done()
        verify_sources()

    entries = []
    try:
        with patch.object(type(hass.services), "async_call", new=audited_call):
            for index in range(ROOMS):
                flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
                assert flow["type"] is data_entry_flow.FlowResultType.MENU
                form = await hass.config_entries.flow.async_configure(flow["flow_id"], {"next_step_id": "room"})
                assert form["type"] is data_entry_flow.FlowResultType.FORM
                result = await hass.config_entries.flow.async_configure(form["flow_id"], {
                    "name": f"Lab room {index + 1}", "thermostat": sources[index],
                    "window": windows[index], "away": away_flags[index],
                    "battery_notifications": False,
                })
                assert result["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY, result
                entries.append(result["result"])
                await hass.async_block_till_done()
                virtual_ids.add(virtual(entries[-1]).entity_id)
                assert not hass.data[DOMAIN][entries[-1].entry_id].controller.enabled
                assert virtual(entries[-1]).attributes["preview_only"] is True
                assert room_sensor(entries[-1]).attributes["batteries"][0]["low"]
            assert len(virtual_ids) == ROOMS
            assert len(set(sources) & virtual_ids) == 0
            assert attempted == emitted == []
            verify_sources()

            for index, entry in enumerate(entries):
                temp = 18 + index * 0.5
                blocks = [{"weekday": day, "minute": 0, "temperature": temp} for day in range(7)]
                await issue(entry, DOMAIN, "set_preview_schedule", blocks=blocks)
                assert virtual(entry).attributes["temperature"] == temp
                await issue(entry, DOMAIN, "set_preview_override", temperature=22, duration="1h")
                assert virtual(entry).attributes["temperature"] == 22
                assert virtual(entry).attributes["override_deadline"] is not None

            # Simulated source-side windows and away flags affect plans, not sources.
            for index in range(ROOMS):
                hass.states.async_set(windows[index], "on" if index % 2 == 0 else "off")
                hass.states.async_set(away_flags[index], "on")
            await hass.async_block_till_done()
            for index, entry in enumerate(entries):
                attrs = virtual(entry).attributes
                assert attrs["planned_action"] == ("off" if index % 2 == 0 else "heat")
                assert attrs.get("temperature") == (None if index % 2 == 0 else 10)
            verify_sources()
            for flag in windows + away_flags:
                hass.states.async_set(flag, "off")
            await hass.async_block_till_done()
            assert all(virtual(entry).attributes["temperature"] == 22 for entry in entries)

            # A room's source-side outage and recovery are deliberately injected,
            # must not erase the other eight virtual deadlines or send commands.
            deadlines = [virtual(entry).attributes["override_deadline"] for entry in entries]
            source = sources[0]
            saved = expected_sources[source]
            expected_sources[source] = ("unavailable", {})
            hass.states.async_set(source, "unavailable")
            await hass.async_block_till_done()
            assert room_sensor(entries[0]).state == "unavailable"
            verify_sources()
            expected_sources[source] = saved
            hass.states.async_set(source, saved[0], saved[1])
            await hass.async_block_till_done()
            assert [virtual(entry).attributes["override_deadline"] for entry in entries] == deadlines

            for entry in entries:
                assert await hass.config_entries.async_reload(entry.entry_id)
                await hass.async_block_till_done()
                assert virtual(entry).attributes["temperature"] == 22
                assert not hass.data[DOMAIN][entry.entry_id].controller.enabled
            verify_sources()
            for entry in entries:
                await issue(entry, "climate", "set_preset_mode", preset_mode="schedule")
                await issue(entry, "climate", "set_hvac_mode", hvac_mode="off")
                assert virtual(entry).attributes["planned_action"] == "off"
                await issue(entry, "climate", "set_hvac_mode", hvac_mode="heat")
                assert virtual(entry).attributes["planned_action"] == "heat"
            for entry in entries:
                assert await hass.config_entries.async_unload(entry.entry_id)
                await hass.async_block_till_done()
            assert not [s for s in hass.states.async_all("climate")
                        if s.attributes.get("advanced_tado_virtual")]
            verify_sources()
            assert len(expected) == 45
            assert attempted == emitted == expected
            assert not any('advanced_tado' in record.getMessage() and 'device_registry.devices' in record.getMessage() for record in caplog.records)
    finally:
        stop_listening()
