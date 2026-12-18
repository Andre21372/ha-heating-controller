"""Isolated synthetic fixture. Never include in Advanced Tado release packages."""
import asyncio
import logging
from types import MappingProxyType

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState, SOURCE_IMPORT
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

DOMAIN = "advanced_tado_lab"
PRODUCT = "advanced_tado"
ACK = "ISOLATED_TEST_ONLY"
MARK = "advanced_tado_lab_source"
ROOMS = tuple(range(1, 10))
SCENARIOS = ("baseline", "window_open", "window_unknown", "away", "vacation",
             "boost", "unavailable", "warming")
OUTDOOR = "sensor.advanced_tado_lab_outdoor"
PRESENCE = "binary_sensor.advanced_tado_lab_presence"
_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = vol.Schema({
    vol.Required(DOMAIN): {vol.Required("acknowledgement"): vol.In([ACK])},
}, extra=vol.ALLOW_EXTRA)


def fixture_id(kind, room):
    domain = {"thermostat": "climate", "humidity": "sensor"}.get(kind, "binary_sensor")
    return f"{domain}.advanced_tado_lab_{kind}_{room:02d}"


def room_data(room):
    return {"kind": "room", "name": f"LAB Test room {room:02d}", "lab_fixture": ACK,
            **{key: fixture_id(key, room) for key in
               ("thermostat", "humidity", "window", "away", "vacation", "boost")}}


def own_room(entry):
    return any(entry.unique_id == fixture_id("thermostat", n)
               and dict(entry.data) == room_data(n) and not entry.options for n in ROOMS)


def own_household(entry):
    return (dict(entry.data) == {"kind": "household"} and entry.unique_id == "household"
            and all(key in {"outdoor_temperature", "presence"} for key in entry.options)
            and entry.options.get("outdoor_temperature", OUTDOOR) == OUTDOOR
            and entry.options.get("presence", PRESENCE) == PRESENCE)


def source_ids():
    return {OUTDOOR, PRESENCE} | {
        fixture_id(key, n) for n in ROOMS
        for key in ("thermostat", "humidity", "window", "away", "vacation", "boost")
    }


def guard(hass):
    """Refuse mixed/real climate installations, even after the initial setup."""
    entries = hass.config_entries.async_entries()
    if any(entry.domain in {"homekit_controller", "tado", "tado_ce"} for entry in entries):
        raise ServiceValidationError("LAB only: real heating integration present")
    product = [entry for entry in entries if entry.domain == PRODUCT]
    if any(not (own_room(entry) or own_household(entry)) for entry in product):
        raise ServiceValidationError("LAB only: non-fixture Advanced Tado entry present")
    room_keys = {entry.entry_id for entry in product if own_room(entry)}
    ids = source_ids()
    for state in hass.states.async_all("climate"):
        if (state.entity_id in ids and state.attributes.get(MARK) is True):
            continue
        if (state.attributes.get("advanced_tado_virtual") is True
                and state.attributes.get("entry_key") in room_keys):
            continue
        raise ServiceValidationError("LAB only: unrelated climate state present")
    for entity_id in ids:
        state = hass.states.get(entity_id)
        if state is not None and state.attributes.get(MARK) is not True:
            raise ServiceValidationError("LAB only: synthetic entity ID collision")


def put(hass, entity_id, state, **attrs):
    # Plain state-machine fixtures, not entities registered as Tado/HomeKit
    # devices. No endpoint, credentials, discovery or actuator services.
    hass.states.async_set(entity_id, state, {
        MARK: True, "friendly_name": "LAB " + entity_id.split(".", 1)[1], **attrs
    })


def apply_scenario(hass, room, scenario):
    temperature = 16.5 + room * 0.4 + (1.0 if scenario == "warming" else 0)
    target = 20.0
    put(hass, fixture_id("thermostat", room),
        "unavailable" if scenario == "unavailable" else "heat",
        current_temperature=round(temperature, 1), temperature=target,
        current_humidity=40 + room, hvac_action="heating" if temperature < target else "idle")
    put(hass, fixture_id("humidity", room), str(40 + room), unit_of_measurement="%")
    for kind in ("window", "away", "vacation", "boost"):
        state = "on" if scenario in (kind, "window_open" if kind == "window" else "") else "off"
        if kind == "window" and scenario == "window_unknown":
            state = "unavailable"
        put(hass, fixture_id(kind, room), state)


async def async_setup(hass, config):
    """Explicit YAML opt-in, plus admin-only services. No automatic room creation."""
    if config.get(DOMAIN, {}).get("acknowledgement") != ACK:
        return False
    try:
        guard(hass)
    except ServiceValidationError as err:
        _LOGGER.error("%s", err)
        return False
    for room in ROOMS:
        apply_scenario(hass, room, "baseline")
    put(hass, OUTDOOR, "5.0", unit_of_measurement="°C", device_class="temperature")
    put(hass, PRESENCE, "on")
    lock = asyncio.Lock()

    async def seed(call):
        async with lock:
            guard(hass)
            if any(hass.states.get(entity_id) is None for entity_id in source_ids()):
                raise ServiceValidationError("LAB source missing; restart the fixture")
            existing = {entry.unique_id: entry for entry in hass.config_entries.async_entries(PRODUCT)
                        if own_room(entry)}
            for room in ROOMS:
                uid = fixture_id("thermostat", room)
                if uid in existing:
                    continue
                data = room_data(room)
                entry = ConfigEntry(domain=PRODUCT, title=data["name"], data=data,
                                    options={}, source=SOURCE_IMPORT, version=1, minor_version=1,
                                    unique_id=uid, discovery_keys=MappingProxyType({}),
                                    subentries_data=None)
                # Deliberately seed fixture entries through HA's lifecycle API.
                # This does NOT claim to complete the physical Tado wizard.
                await hass.config_entries.async_add(entry)
                if entry.state is not ConfigEntryState.LOADED:
                    raise ServiceValidationError("LAB fixture setup failed; inspect the entry")

    async def scenario(call):
        async with lock:
            guard(hass)
            apply_scenario(hass, call.data["room"], call.data["scenario"])

    async_register_admin_service(hass, DOMAIN, "seed_rooms", seed,
                                 vol.Schema({vol.Required("confirm"): vol.In([True])}))
    async_register_admin_service(hass, DOMAIN, "set_scenario", scenario,
                                 vol.Schema({vol.Required("room"): vol.All(vol.In(ROOMS), vol.Coerce(int)),
                                             vol.Required("scenario"): vol.In(SCENARIOS)}))
    return True
