"""Passive local bridge polling with bounded reconnect and fresh observations."""
import asyncio
from copy import deepcopy
from .characteristics import discover_accessories, measured_values


class LocalBridgePoller:
    """One serialized poll; retry transient failures on later scheduled polls.

    Credentials remain in the owning runtime's memory. A failed read never
    returns previous temperatures as fresh measurements.
    """

    def __init__(self, connection, alias, credentials, clock, *,
                 initial_delay=5, maximum_delay=300, transient_errors=(OSError, TimeoutError)):
        self._connection = connection
        self._alias = alias
        self._credentials = deepcopy(credentials)
        self._clock = clock
        self._initial_delay = initial_delay
        self._maximum_delay = maximum_delay
        self._transient_errors = transient_errors
        self._delay = initial_delay
        self._retry_at = 0
        self._services = None
        self._closed = False
        self._lock = asyncio.Lock()

    async def poll(self):
        """Return a fresh inventory and readings, or None while unavailable."""
        async with self._lock:
            if self._closed or self._clock() < self._retry_at:
                return None
            try:
                if self._services is None:
                    inventory = await self._connection.connect(self._alias, self._credentials)
                    self._services = discover_accessories(inventory)
                addresses = sorted({address for service in self._services
                                    for address in service['fields'].values()})
                response = await self._connection.read(addresses) if addresses else {}
                rows = [dict(service, values=measured_values(service, response))
                        for service in self._services]
            except self._transient_errors:
                self._services = None
                self._retry_at = self._clock() + self._delay
                self._delay = min(self._delay * 2, self._maximum_delay)
                try:
                    await self._connection.close()
                except self._transient_errors:
                    # Cleanup errors must not defeat the scheduled reconnect.
                    pass
                return None
            except BaseException:
                self._services = None
                try:
                    await self._connection.close()
                except self._transient_errors:
                    # Preserve the original failure, including cancellation.
                    pass
                raise
            self._delay = self._initial_delay
            self._retry_at = 0
            return {'observed_at': self._clock(), 'services': deepcopy(rows)}

    async def close(self):
        """Stop future reconnects without changing bridge pairing."""
        async with self._lock:
            self._closed = True
            self._services = None
            self._credentials.clear()
            await self._connection.close()
