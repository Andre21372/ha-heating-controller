"""Explicit local room mapping for the passive heating engine."""
import asyncio

def room_snapshot(observation, identity, now, max_age=120):
    """Translate a fresh selected thermostat service; reject absent/ambiguous data."""
    if observation is None or not 0 <= now - observation['observed_at'] <= max_age:
        return None
    matches = [row for row in observation['services']
               if (row['aid'], row['iid']) == identity and row['kind'] == '4A']
    if len(matches) != 1:
        return None
    values = matches[0]['values']
    mode = {0: 'off', 1: 'heat'}.get(values.get('target_state'))
    if values.get('temperature') is None or mode is None:
        return None
    return {'temperature': values['temperature'], 'target': values.get('target'),
            'humidity': values.get('humidity'), 'mode': mode,
            'heating': {0: False, 1: True}.get(values.get('heating_state'))}


def available_room_services(services, assigned):
    """Offer only unique, readable thermostat identities not assigned to a room.

    Scope assigned identities to the same bridge before calling. Reject ambiguous
    inventory entries rather than silently selecting the first one.
    """
    counts = {}
    for service in services:
        identity = (service['aid'], service['iid'])
        counts[identity] = counts.get(identity, 0) + 1
    return {
        (service['aid'], service['iid']): service
        for service in services
        if counts[(service['aid'], service['iid'])] == 1
        and service['kind'] == '4A'
        and {'temperature', 'target_state'} <= service['fields'].keys()
        and (service['aid'], service['iid']) not in assigned
    }


async def inspect_room_services(connection, alias, credentials, assigned):
    """Read an authorized bridge inventory for the wizard, then close it.

    This is a read-only probe, not pairing or credential storage. The caller
    must supply explicitly authorized credentials and a dedicated connection.
    """
    from .characteristics import discover_accessories

    try:
        inventory = await connection.connect(alias, credentials)
        return available_room_services(discover_accessories(inventory), assigned)
    finally:
        await connection.close()


class RoomSelection:
    """Transient wizard selection; never persists credentials or creates HA entries."""

    def __init__(self, bridge_id, services):
        self.bridge_id = bridge_id
        self._services = services

    def choices(self, assigned):
        """Recheck assignments when displaying or submitting the form."""
        return {
            f'{aid}:{iid}': service.get('name') or f'Thermostat {aid}:{iid}'
            for (aid, iid), service in self._services.items()
            if (aid, iid) not in assigned
        }

    def select(self, key, assigned):
        """Return a credential-free mapping; reject stale or forged choices."""
        if key not in self.choices(assigned):
            raise ValueError('Unavailable thermostat service')
        aid, iid = map(int, key.split(':'))
        return {'bridge_id': self.bridge_id, 'aid': aid, 'iid': iid}


class DirectRoomRuntime:
    """Passive room view over a poller; no physical writes or HA entity dependency."""

    def __init__(self, poller, identity, clock):
        self._poller = poller
        self._identity = identity
        self._clock = clock
        self._observation = None

    @property
    def snapshot(self):
        return room_snapshot(self._observation, self._identity, self._clock())

    async def refresh(self):
        # Invalidate first, including on exceptions or cancellation.
        self._observation = None
        self._observation = await self._poller.poll()
        return self.snapshot

    async def close(self):
        self._observation = None
        await self._poller.close()


def direct_room_identity(mapping):
    """Validate persisted room references independently of secret storage."""
    from .authorization import _ID
    bridge_id = mapping.get("bridge_id")
    if not isinstance(bridge_id, str) or not _ID.fullmatch(bridge_id):
        raise ValueError("Invalid bridge identity")
    aid, iid = mapping.get("aid"), mapping.get("iid")
    if type(aid) is not int or type(iid) is not int or aid <= 0 or iid <= 0:
        raise ValueError("Invalid thermostat identity")
    return bridge_id.lower(), (aid, iid)


async def load_direct_room(mapping, store, connection_factory, clock):
    """Restore a passive room with explicitly stored credentials after restart."""
    from .polling import LocalBridgePoller
    bridge_id, identity = direct_room_identity(mapping)
    credentials = await store.load()
    if credentials is None:
        raise ValueError("No authorized pairing stored")
    from .authorization import authorized_pairing
    credentials = authorized_pairing(bridge_id, credentials, confirmed=True)
    poller = LocalBridgePoller(connection_factory(), bridge_id, credentials, clock)
    return DirectRoomRuntime(poller, identity, clock)


class SharedBridgeRuntime:
    """One passive polling session and observation for all rooms on one bridge."""

    def __init__(self, poller, clock):
        self._poller = poller
        self._clock = clock
        self._observation = None
        self._rooms = set()
        self._closed = False
        self._lock = asyncio.Lock()

    async def attach(self, identity):
        async with self._lock:
            if self._closed or identity in self._rooms:
                raise ValueError("Bridge closed or room already attached")
            self._rooms.add(identity)

    def snapshot(self, identity):
        if identity not in self._rooms:
            return None
        return room_snapshot(self._observation, identity, self._clock())

    async def refresh(self):
        async with self._lock:
            self._observation = None
            if self._closed or not self._rooms:
                return
            self._observation = await self._poller.poll()

    async def detach(self, identity):
        """Close the poller exactly once when its last room leaves."""
        async with self._lock:
            if identity not in self._rooms:
                raise ValueError("Room not attached")
            self._rooms.remove(identity)
            if not self._rooms:
                self._closed = True
                self._observation = None
                await self._poller.close()


class BridgeRuntimeRegistry:
    """Serialize bridge creation and removal, sharing one runtime per identity."""

    def __init__(self, factory):
        self._factory = factory
        self._bridges = {}
        self._lock = asyncio.Lock()

    async def refresh_all(self):
        """Poll each active bridge once; isolate failures across bridges."""
        async with self._lock:
            runtimes = [runtime for runtime, rooms in self._bridges.values()]
            return await asyncio.gather(*(runtime.refresh() for runtime in runtimes),
                                        return_exceptions=True)

    async def attach(self, mapping):
        bridge_id, identity = direct_room_identity(mapping)
        async with self._lock:
            runtime, rooms = self._bridges.get(bridge_id, (None, set()))
            if runtime is None:
                runtime = await self._factory(bridge_id)
            await runtime.attach(identity)
            rooms.add(identity)
            self._bridges[bridge_id] = (runtime, rooms)
            return runtime

    async def detach(self, mapping):
        bridge_id, identity = direct_room_identity(mapping)
        async with self._lock:
            runtime, rooms = self._bridges[bridge_id]
            if identity not in rooms:
                raise ValueError("Room not attached")
            try:
                await runtime.detach(identity)
            finally:
                rooms.discard(identity)
                if not rooms:
                    self._bridges.pop(bridge_id)


async def load_shared_bridge(bridge_id, store, connection_factory, clock):
    """Restore one authorized poller per bridge, independent of room count."""
    from .authorization import authorized_pairing
    from .polling import LocalBridgePoller
    credentials = await store.load()
    if credentials is None:
        raise ValueError("No authorized pairing stored")
    credentials = authorized_pairing(bridge_id, credentials, confirmed=True)
    return SharedBridgeRuntime(
        LocalBridgePoller(connection_factory(), bridge_id.lower(), credentials, clock), clock)
