"""Dedicated private HA storage for explicitly authorized local pairing data."""
import asyncio

from .authorization import authorized_pairing


class PairingStore:
    """One bridge per store; callers must share the instance per bridge.

    Private HA storage limits file permissions, not encryption at rest.
    Never expose stored data through diagnostics, entities or logs.
    """

    def __init__(self, store, bridge_id):
        self._store = store
        self._bridge_id = bridge_id
        self._lock = asyncio.Lock()

    async def save(self, credentials, *, confirmed=False):
        data = authorized_pairing(self._bridge_id, credentials, confirmed=confirmed)
        async with self._lock:
            await self._store.async_save(data)

    async def load(self):
        async with self._lock:
            data = await self._store.async_load()
            if data is None:
                return None
            return authorized_pairing(self._bridge_id, data, confirmed=True)

    async def remove(self):
        """Remove only our stored copy, never unpair the physical device."""
        async with self._lock:
            await self._store.async_remove()


def private_pairing_store(hass, bridge_id):
    """Use a private atomic HA Store with a validated storage filename."""
    from .authorization import _ID
    from homeassistant.helpers.storage import Store

    if not isinstance(bridge_id, str) or not _ID.fullmatch(bridge_id):
        raise ValueError("Invalid bridge identity")
    key = "advanced_tado.pairing." + bridge_id.lower().replace(":", "")
    return PairingStore(Store(hass, 1, key, private=True, atomic_writes=True), bridge_id)
