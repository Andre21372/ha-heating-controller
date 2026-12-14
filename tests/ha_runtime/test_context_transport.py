"""Real HA service context propagation using synthetic entities only."""
import pytest
from homeassistant.core import Context
from custom_components.advanced_tado.tado.local import LocalTransport

SOURCE = "climate.synthetic_context"

@pytest.mark.parametrize("action,value,service", [
    ("heat", 21, "set_temperature"),
    ("off", None, "set_hvac_mode"),
])
async def test_context_propagates_through_service(hass, action, value, service):
    calls = []
    async def handler(call):
        calls.append(call)
    hass.services.async_register("climate", service, handler)
    hass.states.async_set(SOURCE, "heat", {"temperature": 19})
    transport = LocalTransport(hass, SOURCE, lambda: [SOURCE], enabled=True)
    cid = Context().id
    await transport(action, value, cid)
    assert len(calls) == 1
    assert calls[0].context.id == cid
    assert calls[0].data["entity_id"] == SOURCE

async def test_disabled_transport_never_calls_service(hass):
    calls = []
    async def handler(call):
        calls.append(call)
    hass.services.async_register("climate", "set_temperature", handler)
    hass.states.async_set(SOURCE, "heat", {"temperature": 19})
    transport = LocalTransport(hass, SOURCE, lambda: [SOURCE])
    with pytest.raises(RuntimeError):
        await transport("heat", 21, Context().id)
    assert calls == []
