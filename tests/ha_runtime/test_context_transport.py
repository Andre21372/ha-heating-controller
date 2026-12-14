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


@pytest.mark.parametrize("child_context", [False, True])
async def test_p12_01_complete_synthetic_feedback_loop(hass, child_context):
    from copy import deepcopy
    from homeassistant.helpers.event import async_track_state_change_event
    from homeassistant.util import dt as dt_util
    from custom_components.advanced_tado.controller import RoomController
    from custom_components.advanced_tado.external import observe_external

    class Store:
        data = None
        async def async_load(self):
            return deepcopy(self.data)
        async def async_save(self, data):
            self.data = deepcopy(data)

    store = Store()
    transport = LocalTransport(hass, SOURCE, lambda: [SOURCE], enabled=True)
    controller = RoomController(store, transport, enabled=True, contextual_transport=transport)
    await controller.load()
    hass.states.async_set(SOURCE, "heat", {"temperature": 19})
    calls, accepted = [], []

    async def handler(call):
        calls.append(call)
        # Deliberately different from requested 15: value matching alone cannot suppress this.
        context = Context(parent_id=call.context.id) if child_context else call.context
        hass.states.async_set(SOURCE, "heat", {"temperature": 23}, context=context)

    async def observe(event):
        accepted.append(await observe_external(controller,event,SOURCE,dt_util.now()))

    hass.services.async_register("climate", "set_temperature", handler)
    unsubscribe = async_track_state_change_event(hass, [SOURCE], observe)
    try:
        assert await controller.reconcile(dt_util.now(), {"mode":"heat","target":19}) == ("sent","heat",15)
        await hass.async_block_till_done()
        assert len(calls) == 1
        assert calls[0].context.id == store.data["contexts"][-1][0]
        assert accepted == [False]
        assert controller.state.mode == "schedule"
        hass.states.async_set(SOURCE,"heat",{"temperature":24},context=Context())
        await hass.async_block_till_done()
        assert accepted == [False,True]
        assert controller.state.mode == "manual"
        assert controller.state.manual == 24
        assert len(calls) == 1
    finally:
        unsubscribe()
        hass.services.async_remove("climate","set_temperature")
