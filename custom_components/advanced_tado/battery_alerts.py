"""Persistent per-sensor low-battery episode tracking, independent of delivery."""
import asyncio
from .history import reading

class BatteryAlerts:
    def __init__(self,store):
        self.store=store
        self.lock=asyncio.Lock()
        self.sent=set()

    async def load(self):
        data=await self.store.async_load()
        if data is None:
            return
        if not isinstance(data,list) or any(not isinstance(key,str) for key in data):
            raise ValueError('Invalid battery alert state')
        self.sent=set(data)

    async def update(self,records,threshold,deliver):
        async with self.lock:
            for record in records:
                legacy=record['entity_id']
                key=record.get('alert_key',legacy)
                if legacy != key and legacy in self.sent:
                    updated=(self.sent-{legacy})|{key}
                    await self.store.async_save(sorted(updated))
                    self.sent=updated
                value=reading(record['percentage'],0,100)
                if value is None:
                    continue
                if value>threshold:
                    if key in self.sent:
                        updated=self.sent-{key}
                        await self.store.async_save(sorted(updated))
                        self.sent=updated
                elif key not in self.sent:
                    await deliver(record)
                    updated=self.sent|{key}
                    await self.store.async_save(sorted(updated))
                    self.sent=updated


def mobile_services(services):
    """Only registered Companion App notification service names."""
    return sorted(name for name in services if name.startswith('mobile_app_'))
