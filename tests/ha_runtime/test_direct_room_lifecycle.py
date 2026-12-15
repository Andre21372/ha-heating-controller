"""Real HA lifecycle with synthetic direct bridge readings."""
from unittest.mock import AsyncMock, Mock, patch
from types import SimpleNamespace
import pytest
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from custom_components.advanced_tado.direct_manager import DirectRoomManager
from custom_components.advanced_tado.climate import DirectObservedClimate
from custom_components.advanced_tado.tado.room_source import SharedBridgeRuntime

DOMAIN = "advanced_tado"
BRIDGE = "aa:bb:cc:dd:ee:01"


@pytest.mark.asyncio
async def test_direct_room_entry_lifecycle(hass):
    entries = [MockConfigEntry(domain=DOMAIN, title=f"Direct room {iid}",
               data={"kind": "direct_room", "bridge_id": BRIDGE, "aid": 2, "iid": iid})
               for iid in (10, 20)]
    poller = AsyncMock()
    runtime = SharedBridgeRuntime(poller, lambda: 100)
    poller.poll.return_value = {"observed_at": 100, "services": [
        {"aid": 2, "iid": iid, "kind": "4A",
         "values": {"temperature": temp, "target_state": 1, "target": 21, "humidity": 45, "heating_state": 1}}
        for iid, temp in [(10, 19.5), (20, 18.0)]]}
    for entry in entries:
        entry.add_to_hass(hass)
    with patch.object(DirectRoomManager, "_create_bridge", new=AsyncMock(return_value=runtime)) as create:
        # Loading the integration can automatically set up its other entries.
        for entry in entries:
            await hass.async_block_till_done()
            if entry.state is ConfigEntryState.NOT_LOADED:
                assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
            assert entry.state is ConfigEntryState.LOADED
        manager = hass.data[DOMAIN]["_direct_manager"]
        create.assert_awaited_once_with(BRIDGE)
        sensors = [s for s in hass.states.async_all("sensor") if s.name.startswith("Tado local Direct room")]
        assert len(sensors) == 2
        assert all(s.state == "unavailable" for s in sensors)
        virtuals = [s for s in hass.states.async_all("climate") if s.attributes.get("advanced_tado_virtual")]
        assert len(virtuals) == 2
        assert all(s.attributes["preview_only"] is True for s in virtuals)
        # HA omits custom state attributes while entities are unavailable.
        # Resolve stable registered identities before the first measurement.
        registry = entity_registry.async_get(hass)
        observed_ids = [registry.async_get_entity_id('climate', DOMAIN, entry.entry_id + '_direct_observed')
                        for entry in entries]
        assert all(observed_ids)
        observed = [hass.states.get(entity_id) for entity_id in observed_ids]
        readouts = [s for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_direct_readout')]
        assert len(readouts) == 2
        assert all(s.state == 'disconnected' and s.attributes['current_temperature'] is None for s in readouts)
        assert len(observed) == 2
        assert all(s.state == 'unavailable' for s in observed)
        await manager._timer.refresh()
        await hass.async_block_till_done()
        assert {float(hass.states.get(s.entity_id).state) for s in sensors} == {19.5, 18.0}
        for state in observed:
            current = hass.states.get(state.entity_id)
            assert current.state == 'heat'
            assert current.attributes['advanced_tado_direct'] is True
            assert current.attributes['read_only'] is True
            assert current.attributes['hvac_action'] == 'heating'
            assert current.attributes['observed_target'] == 21
            assert current.attributes['current_humidity'] == 45
        for state in sensors:
            current = hass.states.get(state.entity_id)
            assert current.attributes['advanced_tado_direct'] is True
            assert current.attributes['read_only'] is True
            assert current.attributes['target_temperature'] == 21
            assert current.attributes['device_available'] is True
        for state in readouts:
            current = hass.states.get(state.entity_id)
            assert current.state == 'connected'
            assert current.attributes['device_available'] is True
            assert current.attributes['target_temperature'] == 21
            assert current.attributes['humidity'] == 45
            assert current.attributes['heating'] is True
        for state in virtuals:
            current = hass.states.get(state.entity_id)
            assert current.attributes['current_temperature'] in (19.5, 18.0)
        virtual_id = virtuals[0].entity_id
        key = virtuals[0].attributes['entry_key']
        assert hass.data[DOMAIN][key].forecast.previous is not None
        previous = hass.data[DOMAIN][key].forecast.previous
        await hass.services.async_call('advanced_tado', 'set_preview_schedule', {'entity_id': virtual_id, 'blocks': [{'weekday': 0, 'minute': 0, 'temperature': 20}]}, blocking=True)
        await hass.services.async_call('advanced_tado', 'set_preview_override', {'entity_id': virtual_id, 'temperature': 23, 'duration': 'unlimited'}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get(virtual_id).attributes['temperature'] == 23
        assert hass.states.get(virtual_id).attributes['preset_mode'] == 'manual'
        assert hass.data[DOMAIN][key].controller.state.manual == 23
        assert hass.data[DOMAIN][key].forecast.previous == previous
        assert hass.states.get(virtual_id).attributes['preheat']['learned_cycle_count'] == 0
        assert all(hass.states.get(s.entity_id).attributes['observed_target'] == 21 for s in observed)
        poller.poll.assert_awaited_once()
        poller.poll.return_value = None
        await manager._timer.refresh()
        await hass.async_block_till_done()
        assert all(hass.states.get(s.entity_id).state == "unavailable" for s in sensors)
        assert all(hass.states.get(s.entity_id).state == "unavailable" for s in observed)
        assert hass.states.get(virtual_id).attributes['temperature'] == 23
        assert hass.states.get(virtual_id).attributes.get('current_temperature') is None
        assert hass.data[DOMAIN][key].forecast.previous is None
        for state in readouts:
            current = hass.states.get(state.entity_id)
            assert current.state == 'disconnected'
            assert current.attributes['entry_key'] == state.attributes['entry_key']
            assert current.attributes['room'] == state.attributes['room']
            assert current.attributes['device_available'] is False
            for key in ('current_temperature','target_temperature','humidity','heating','mode'):
                assert current.attributes[key] is None
        assert await hass.config_entries.async_unload(entries[0].entry_id)
        assert manager.snapshot(entries[0].entry_id) is None
        poller.close.assert_not_awaited()
        assert await hass.config_entries.async_unload(entries[1].entry_id)
        poller.close.assert_awaited_once()
        assert manager._timer._unsubscribe is None


@pytest.mark.asyncio
async def test_manager_factory_and_failures(hass, caplog):
    manager = DirectRoomManager(hass)
    entry = SimpleNamespace(entry_id="synthetic", data={"bridge_id": BRIDGE, "aid": 2, "iid": 10})
    instance, store, connection = object(), object(), object()
    poller = AsyncMock()
    runtime = SharedBridgeRuntime(poller, lambda: 100)
    with patch("custom_components.advanced_tado.direct_manager.zeroconf.async_get_async_instance",
               new=AsyncMock(return_value=instance)), patch(
        "custom_components.advanced_tado.direct_manager.private_pairing_store", return_value=store), patch(
        "custom_components.advanced_tado.direct_manager.BrowserConnection", return_value=connection) as browser, patch(
        "custom_components.advanced_tado.direct_manager.load_shared_bridge",
        new=AsyncMock(return_value=runtime)) as load:
        load.side_effect = ValueError("private secret")
        with pytest.raises(ConfigEntryNotReady, match="Local bridge configuration unavailable"):
            await manager.attach(entry)
        load.side_effect = None
        await manager.attach(entry)
        assert load.call_args.args[0:2] == (BRIDGE, store)
        assert load.call_args.args[2]() is connection
        browser.assert_called_once_with(instance)
        assert manager.snapshot(entry.entry_id) is None
        poller.close.side_effect = OSError("private secret")
        await manager.detach(entry)
        assert "Direct bridge cleanup failed" in caplog.text
        assert "private secret" not in caplog.text
        assert manager.snapshot(entry.entry_id) is None


@pytest.mark.asyncio
async def test_direct_entry_platform_failure_and_unload_refusal(hass):
    from custom_components.advanced_tado import async_setup_entry, async_unload_entry
    manager = AsyncMock()
    entry = MockConfigEntry(domain=DOMAIN, title="Synthetic", data={"kind": "direct_room"})
    hass.data[DOMAIN] = {"_direct_manager": manager}
    with patch.object(hass.config_entries, "async_forward_entry_setups",
                      new=AsyncMock(side_effect=RuntimeError("platform failed"))):
        with pytest.raises(RuntimeError, match="platform failed"):
            await async_setup_entry(hass, entry)
    manager.detach.assert_awaited_once_with(entry)
    with patch.object(hass.config_entries, "async_unload_platforms", new=AsyncMock(return_value=False)):
        assert await async_unload_entry(hass, entry) is False
    manager.detach.assert_awaited_once_with(entry)


@pytest.mark.asyncio
async def test_observed_climate_read_only_and_unknown(hass):
    manager = Mock()
    entry = SimpleNamespace(entry_id="synthetic", title="Synthetic")
    entity = DirectObservedClimate(entry, manager)
    manager.snapshot.return_value = None
    assert not entity.available
    assert entity.current_temperature is None
    assert entity.target_temperature is None
    assert entity.current_humidity is None
    assert entity.hvac_mode is None
    assert entity.hvac_action is None
    for mode, heating, action in [('heat', True, 'heating'), ('heat', False, 'idle'),
                                  ('off', False, 'off'), ('heat', None, None)]:
        manager.snapshot.return_value = dict(temperature=19.5, target=21, humidity=45,
                                             mode=mode, heating=heating)
        assert entity.available
        assert entity.current_temperature == 19.5
        assert entity.target_temperature == 21
        assert entity.current_humidity == 45
        assert entity.hvac_mode == mode
        assert entity.hvac_action == action
        assert entity.extra_state_attributes['read_only'] is True
    for method, args, kwargs in [
        (entity.async_set_hvac_mode, ('off',), {}),
        (entity.async_set_temperature, (), {'temperature': 23}),
        (entity.async_set_preview_schedule, ([],), {}),
        (entity.async_set_preview_override, (23, 'today'), {}),
    ]:
        with pytest.raises(ServiceValidationError, match='read-only'):
            await method(*args, **kwargs)


@pytest.mark.asyncio
async def test_direct_passive_learning_persists_and_never_changes_plan(hass):
    from datetime import timedelta
    from homeassistant.helpers.storage import Store
    from custom_components.advanced_tado.climate import DirectPreviewClimate
    from custom_components.advanced_tado.preview import PreviewRuntime
    from custom_components.advanced_tado.predictions import PredictionLedger
    from custom_components.advanced_tado.forecast_observer import ForecastObserver
    from custom_components.advanced_tado.weather_learning import WeatherLearning
    entry = SimpleNamespace(entry_id='direct_learning', title='Learning room', data={})
    runtime = PreviewRuntime(Store(hass, 1, 'direct_learning.plan', private=True))
    await runtime.load()
    ledger_store = Store(hass, 1, 'direct_learning.predictions', private=True)
    learning_store = Store(hass, 1, 'direct_learning.cycles', private=True)
    runtime.predictions = PredictionLedger(ledger_store)
    await runtime.predictions.load()
    runtime.forecast = ForecastObserver(runtime.predictions, learning_store)
    weather_store = Store(hass, 1, 'direct_learning.weather', private=True)
    runtime.forecast.weather = WeatherLearning(weather_store)
    await runtime.forecast.weather.load(dt_util.utcnow().timestamp())
    hass.states.async_set('sensor.learning_household', 'ready', {'advanced_tado_household':True,'outdoor_temperature':5,'outdoor_unit':'°C'})
    manager = Mock()
    entity = DirectPreviewClimate(entry, runtime, manager)
    entity.hass = hass
    base = dt_util.utcnow() - timedelta(hours=2)
    with patch.object(entity, 'async_write_ha_state'):
        for i in range(6):
            for seconds, temp, heating in [(0,18,False),(60,18,True),(360,19,True),(660,20,False)]:
                now = base + timedelta(seconds=i*1000+seconds)
                manager.snapshot.return_value = dict(temperature=temp,target=20,mode='heat',heating=heating)
                with patch.object(dt_util,'utcnow',return_value=now), patch.object(dt_util,'now',return_value=now):
                    await entity.observe_bridge()
        assert len(runtime.forecast.learned_cycles) == 6
        assert len(runtime.predictions.completed) == 3
        assert len(runtime.forecast.weather.cycles) == 6
        assert all(c['outdoor_temperature'] == 5 for c in runtime.forecast.weather.cycles)
        assert len(runtime.predictions.paired_completed) == 3
        assert entity.preheat['outdoor_temperature'] == 5
        assert entity.preheat['weather_evidence']['matching_cycles'] == 6
        assert entity.preheat['learned_cycle_count'] == 6
        assert runtime.controller.state.mode == 'schedule'
        restored_ledger = PredictionLedger(ledger_store)
        await restored_ledger.load()
        restored = ForecastObserver(restored_ledger, learning_store)
        await restored.load(now.timestamp())
        assert len(restored.learned_cycles) == 6
        assert len(restored_ledger.completed) == 3
        assert restored.previous is None
        restored_weather = WeatherLearning(weather_store)
        await restored_weather.load(now.timestamp())
        assert restored_weather.cycles == runtime.forecast.weather.cycles
        hass.states.async_remove('sensor.learning_household')
        await entity.refresh()
        assert entity.preheat['outdoor_temperature'] is None
        assert len(runtime.forecast.weather.cycles) == 6
        manager.snapshot.return_value = dict(temperature=20,target=20,mode='heat',heating=None)
        with patch.object(dt_util,'utcnow',return_value=now+timedelta(seconds=30)):
            await entity.observe_bridge()
        assert runtime.forecast.previous is None
        # Daily maintenance must leave current evidence intact and remove expired evidence durably.
        await entity.maintain_learning(now)
        assert len(runtime.forecast.weather.cycles) == 6
        await entity.maintain_learning(now + timedelta(days=366))
        assert runtime.forecast.weather.cycles == []
        await restored_weather.load((now + timedelta(days=366)).timestamp())
        assert restored_weather.cycles == []


@pytest.mark.asyncio
async def test_last_configured_room_removal_cleans_only_local_pairing(hass):
    from custom_components.advanced_tado import async_remove_entry
    bridge='aa:bb:cc:dd:ee:01'
    first=MockConfigEntry(domain=DOMAIN,title='First',data={'kind':'direct_room','bridge_id':bridge,'aid':2,'iid':10})
    sibling=MockConfigEntry(domain=DOMAIN,title='Sibling',data={'kind':'direct_room','bridge_id':bridge.upper(),'aid':2,'iid':20})
    other=MockConfigEntry(domain=DOMAIN,title='Other bridge',data={'kind':'direct_room','bridge_id':'aa:bb:cc:dd:ee:02','aid':2,'iid':10})
    ordinary=MockConfigEntry(domain=DOMAIN,title='Ordinary',data={'kind':'room'})
    for entry in (first,sibling,other,ordinary):
        entry.add_to_hass(hass)
    store=AsyncMock()
    with patch('custom_components.advanced_tado.private_pairing_store',return_value=store) as factory:
        await async_remove_entry(hass,ordinary)
        await async_remove_entry(hass,first)
        factory.assert_not_called()
        # Simulate the config entry list after removal, without starting hardware.
        with patch.object(hass.config_entries,'async_entries',return_value=[sibling,other,ordinary]):
            await async_remove_entry(hass,sibling)
            factory.assert_called_once_with(hass,bridge)
            store.remove.assert_awaited_once()
            store.remove.side_effect=OSError('synthetic disk failure')
            with pytest.raises(OSError):
                await async_remove_entry(hass,sibling)
            store.remove.side_effect=None
            await async_remove_entry(hass,sibling)
            assert store.remove.await_count==3


@pytest.mark.asyncio
async def test_direct_room_reload_restores_virtual_plan_and_removes_local_pairing(hass):
    entry=MockConfigEntry(domain=DOMAIN,title='Reload room',
        data={'kind':'direct_room','bridge_id':BRIDGE,'aid':2,'iid':10})
    entry.add_to_hass(hass)
    pollers=[AsyncMock(),AsyncMock()]
    runtimes=[SharedBridgeRuntime(poller,lambda:100) for poller in pollers]
    observation={'observed_at':100,'services':[{'aid':2,'iid':10,'kind':'4A',
        'values':{'temperature':19,'target_state':1,'target':21,'humidity':45,'heating_state':1}}]}
    for poller in pollers:
        poller.poll.return_value=observation
    with patch.object(DirectRoomManager,'_create_bridge',new=AsyncMock(side_effect=runtimes)) as create:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        manager=hass.data[DOMAIN]['_direct_manager']
        await manager._timer.refresh()
        await hass.async_block_till_done()
        registry=entity_registry.async_get(hass)
        virtual=registry.async_get_entity_id('climate',DOMAIN,entry.entry_id+'_virtual_preview')
        observed=registry.async_get_entity_id('climate',DOMAIN,entry.entry_id+'_direct_observed')
        await hass.services.async_call(DOMAIN,'set_preview_schedule',{'entity_id':virtual,'blocks':[{'weekday':0,'minute':0,'temperature':20}]},blocking=True)
        await hass.services.async_call(DOMAIN,'set_preview_override',{'entity_id':virtual,'temperature':23,'duration':'unlimited'},blocking=True)
        assert hass.states.get(virtual).attributes['temperature']==23
        assert hass.states.get(observed).attributes['observed_target']==21
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert create.await_count==2
        pollers[0].close.assert_awaited_once()
        assert hass.states.get(virtual).attributes['temperature']==23
        assert hass.states.get(virtual).attributes['preset_mode']=='manual'
        assert hass.states.get(observed).state=='unavailable'
        assert hass.data[DOMAIN][entry.entry_id].forecast.previous is None
        await manager._timer.refresh()
        await hass.async_block_till_done()
        assert hass.states.get(observed).attributes['observed_target']==21
        assert hass.states.get(virtual).attributes['temperature']==23
        store=AsyncMock()
        with patch('custom_components.advanced_tado.private_pairing_store',return_value=store):
            await hass.config_entries.async_remove(entry.entry_id)
            await hass.async_block_till_done()
        store.remove.assert_awaited_once()
        pollers[1].close.assert_awaited_once()
        assert hass.config_entries.async_get_entry(entry.entry_id) is None
        assert entry.entry_id not in hass.data[DOMAIN]
        assert manager._timer._unsubscribe is None
