"""Shadow runtime: deliberately incapable of sending commands to hardware."""
from .controller import RoomController, temperature
from .engine import Block
from .tado.room_source import room_snapshot

async def forbidden_transport(action, value):
    raise RuntimeError('Preview cannot control hardware')

class PreviewRuntime:
    def __init__(self, store):
        self.controller = RoomController(store, forbidden_transport, enabled=False)
        self.result = None

    async def load(self):
        await self.controller.load()

    async def update(self, now, actual, window=False, *, away=False, vacation=False, boost=False):
        self.result = await self.controller.reconcile(now, actual, window=window, away=away, vacation=vacation, boost=boost)
        return self.result

    async def update_local(self, now, observation, identity, window=False, *, away=False, vacation=False, boost=False):
        """Reconcile a fresh explicitly mapped local measurement, never hardware."""
        actual = room_snapshot(observation, identity, now.timestamp())
        return await self.update(now, actual, window, away=away, vacation=vacation, boost=boost)

    async def manual(self, value, now, duration=None):
        await self.controller.manual(temperature(value), now, duration)

    async def mode(self, mode, now):
        await self.controller.mode(mode, now)

    async def schedule(self, blocks, now):
        await self.controller.schedule([Block(**b) for b in blocks], now)
