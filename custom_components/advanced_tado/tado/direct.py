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


class DirectTadoConnection:
    """Own one IP controller per connection, with bounded reads and cleanup.

    The factory uses an existing authorized Zeroconf browser. This class
    neither discovers credentials nor pairs/unpairs an accessory.
    """

    def __init__(self, controller_factory, *, timeout=15):
        self._factory = controller_factory
        self._timeout = timeout
        self._controller = None
        self._session = None
        self._lock = asyncio.Lock()

    async def connect(self, alias, credentials):
        async with self._lock:
            if self._session is not None:
                raise RuntimeError('Connection already open')
            if credentials.get('Connection', 'IP') != 'IP':
                raise ValueError('Only HomeKit IP is supported')
            controller = self._factory()
            session = DirectTadoSession(controller)
            try:
                await asyncio.wait_for(controller.async_start(), self._timeout)
                data = await asyncio.wait_for(
                    session.connect(alias, dict(credentials, Connection='IP')), self._timeout)
            except BaseException:
                await session.close()
                await controller.async_stop()
                raise
            self._controller, self._session = controller, session
            return data

    async def read(self, characteristics):
        async with self._lock:
            if self._session is None:
                raise RuntimeError('Connection not open')
            return await asyncio.wait_for(self._session.read(characteristics), self._timeout)

    async def close(self):
        async with self._lock:
            if self._session is not None:
                controller, session = self._controller, self._session
                self._controller, self._session = None, None
                try:
                    await session.close()
                finally:
                    await controller.async_stop()


def ip_controller_factory(zeroconf_instance):
    """Use the common aiohomekit 3.2.20/4.0.1 IP controller API.

    Caller owns the Zeroconf instance and its HAP TCP browser. Imports
    are deferred so existing HA-entity preview remains independent.
    """
    from aiohomekit.characteristic_cache import CharacteristicCacheMemory
    from aiohomekit.controller.ip.controller import IpController

    return lambda: IpController(char_cache=CharacteristicCacheMemory(),
                                zeroconf_instance=zeroconf_instance)
