"""Home Assistant lifecycle for explicitly configured passive local rooms."""
import asyncio
import logging
from time import monotonic

from homeassistant.components import zeroconf
from homeassistant.exceptions import ConfigEntryNotReady
from .bridge_service import BridgePollingService
from .tado.browser_connection import BrowserConnection
from .tado.pairing_store import private_pairing_store
from .tado.room_source import BridgeRuntimeRegistry, direct_room_identity, load_shared_bridge

_LOGGER = logging.getLogger(__name__)


class DirectRoomManager:
    def __init__(self, hass):
        self._hass = hass
        self._registry = BridgeRuntimeRegistry(self._create_bridge)
        self._timer = BridgePollingService(hass, self._registry)
        self._rooms = {}
        self._lock = asyncio.Lock()

    async def _create_bridge(self, bridge_id):
        instance = await zeroconf.async_get_async_instance(self._hass)
        return await load_shared_bridge(
            bridge_id, private_pairing_store(self._hass, bridge_id),
            lambda: BrowserConnection(instance), monotonic)

    async def attach(self, entry):
        async with self._lock:
            try:
                _, identity = direct_room_identity(entry.data)
                runtime = await self._registry.attach(entry.data)
            except Exception:
                raise ConfigEntryNotReady("Local bridge configuration unavailable") from None
            self._rooms[entry.entry_id] = (runtime, identity)
            self._timer.start()

    def snapshot(self, entry_id):
        room = self._rooms.get(entry_id)
        if room is None:
            return None
        runtime, identity = room
        return runtime.snapshot(identity)

    async def detach(self, entry):
        async with self._lock:
            try:
                await self._registry.detach(entry.data)
            except Exception:
                _LOGGER.warning("Direct bridge cleanup failed")
            finally:
                self._rooms.pop(entry.entry_id, None)
                if not self._rooms:
                    await self._timer.stop()
