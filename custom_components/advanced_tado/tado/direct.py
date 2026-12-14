"""Read-only direct HomeKit IP session foundation, independent of Tado CE.

The controller is injected; the caller owns its lifecycle and must provide
explicitly authorized pairing credentials. Never initiate pairing, unpairing
or writes here. No implicit access to another integration's storage.
"""
import asyncio
from copy import deepcopy


class DirectTadoSession:
    """Serialize access to one explicitly authorized bridge session."""

    def __init__(self, controller):
        self._controller = controller
        self._pairing = None
        self._lock = asyncio.Lock()

    async def connect(self, alias, credentials):
        """Load existing credentials and verify the bridge is Tado before use."""
        async with self._lock:
            if self._pairing is not None:
                raise RuntimeError('Session already connected')
            pairing = self._controller.load_pairing(alias, deepcopy(credentials))
            try:
                accessories = await pairing.list_accessories_and_characteristics()
                if not any(
                    str(characteristic.get('value', '')).strip().casefold() in ('tado', 'tado°', 'tado gmbh')
                    for accessory in accessories
                    for service in accessory.get('services', [])
                    if service.get('type', '').upper() in ('3E', '0000003E-0000-1000-8000-0026BB765291')
                    for characteristic in service.get('characteristics', [])
                    if characteristic.get('type', '').upper() in ('20', '00000020-0000-1000-8000-0026BB765291')
                ):
                    raise ValueError('Not a verified Tado accessory')
            except BaseException:
                await pairing.close()
                raise
            self._pairing = pairing
            return deepcopy(accessories)

    async def read(self, characteristics):
        """Read only explicitly selected (aid, iid) tuples; propagate errors."""
        async with self._lock:
            if self._pairing is None:
                raise RuntimeError('Session not connected')
            return await self._pairing.get_characteristics(characteristics)

    async def close(self):
        """Close the connection without removing the bridge pairing."""
        async with self._lock:
            if self._pairing is not None:
                pairing, self._pairing = self._pairing, None
                await pairing.close()
