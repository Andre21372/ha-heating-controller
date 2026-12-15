"""Real HA lifecycle with synthetic direct bridge readings."""
from unittest.mock import AsyncMock, Mock, patch
from types import SimpleNamespace
import pytest
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from custom_components.advanced_tado.direct_manager import DirectRoomManager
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
         "values": {"temperature": temp, "target_state": 1}}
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
        assert not [s for s in hass.states.async_all("climate") if s.attributes.get("advanced_tado_virtual")]
        await manager._timer.refresh()
        await hass.async_block_till_done()
        assert {float(hass.states.get(s.entity_id).state) for s in sensors} == {19.5, 18.0}
        poller.poll.assert_awaited_once()
        poller.poll.return_value = None
        await manager._timer.refresh()
        await hass.async_block_till_done()
        assert all(hass.states.get(s.entity_id).state == "unavailable" for s in sensors)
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
