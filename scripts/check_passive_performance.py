"""Deterministic passive workload checks; timing/memory are diagnostic, not SLA gates."""
import asyncio
from collections import Counter
import gc
import importlib
import json
from pathlib import Path
import sys
import time
import tracemalloc
import types
from unittest.mock import patch
import weakref

ROOT = Path(__file__).resolve().parents[1]
package = types.ModuleType("advanced_tado")
package.__path__ = [str(ROOT / "custom_components" / "advanced_tado")]
sys.modules.setdefault("advanced_tado", package)
from advanced_tado.tado.polling import LocalBridgePoller
from advanced_tado.tado.room_source import BridgeRuntimeRegistry, SharedBridgeRuntime
from advanced_tado.weather_learning import WeatherLearning

ROUNDS = 20


class Clock:
    stamp = 100000

    def __call__(self):
        return self.stamp


class PassiveConnection:
    """Synthetic HAP reads only; no socket, credentials, or write interface."""

    def __init__(self, count):
        self.inventory = [
            {"aid": aid, "services": [{"iid": 10, "type": "4A", "characteristics": [
                {"iid": iid, "type": kind, "perms": ["pr"]}
                for iid, kind in [(11, "11"), (12, "35"), (13, "10"), (14, "F"), (15, "33")]
            ]}]} for aid in range(1, count + 1)
        ]
        self.response = {(aid, iid): {"value": value}
                         for aid in range(1, count + 1)
                         for iid, value in [(11, 19.5), (12, 21), (13, 45), (14, 1), (15, 1)]}
        self.calls = Counter()
        self.offline = False

    async def connect(self, alias, credentials):
        self.calls["connect"] += 1
        return self.inventory

    async def read(self, addresses):
        self.calls["read"] += 1
        assert addresses == sorted(self.response)
        if self.offline:
            raise OSError("synthetic connection failure")
        return self.response

    async def close(self):
        self.calls["close"] += 1


async def workload(rooms, bridges):
    clock = Clock()
    counts = Counter(index % bridges for index in range(rooms))
    connections = {}
    refs = []
    mappings = []
    for index in range(rooms):
        bridge_id = f"aa:bb:cc:dd:ee:{index % bridges:02x}"
        mappings.append({"bridge_id": bridge_id, "aid": index // bridges + 1, "iid": 10})
    async def factory(bridge_id):
        connection = PassiveConnection(counts[int(bridge_id[-2:], 16)])
        connections[bridge_id] = connection
        runtime = SharedBridgeRuntime(LocalBridgePoller(connection, bridge_id, {}, clock), clock)
        refs.append(weakref.ref(runtime))
        return runtime

    registry = BridgeRuntimeRegistry(factory)
    handles = [await registry.attach(mapping) for mapping in mappings]
    assert len(refs) == bridges

    def check_snapshots(expected):
        for mapping, handle in zip(mappings, handles):
            snapshot = handle.snapshot((mapping["aid"], mapping["iid"]))
            if mapping["bridge_id"] in expected:
                assert snapshot is None
            else:
                assert snapshot == {"temperature": 19.5, "target": 21, "humidity": 45,
                                    "mode": "heat", "heating": True}

    check_snapshots(set(connections))
    gc.collect()
    tracemalloc.start()
    cpu_start, wall_start = time.process_time(), time.perf_counter()
    for _ in range(ROUNDS):
        assert await registry.refresh_all() == [None] * bridges
        check_snapshots(set())
        clock.stamp += 30
    cpu_ms = (time.process_time() - cpu_start) * 1000
    wall_ms = (time.perf_counter() - wall_start) * 1000
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert all(c.calls["read"] == ROUNDS and c.calls["connect"] == 1 for c in connections.values())

    steady_requests = sum(c.calls['read'] for c in connections.values())

    # Multiple failing bridges; healthy siblings remain fresh. Backoff suppresses reads.
    failing = set(list(connections)[:max(1, bridges // 2)])
    for key in failing:
        connections[key].offline = True
    await registry.refresh_all()
    check_snapshots(failing)
    counts_before = {key: connections[key].calls["read"] for key in failing}
    await registry.refresh_all()
    assert all(connections[key].calls["read"] == count for key, count in counts_before.items())
    check_snapshots(failing)
    for key in failing:
        connections[key].offline = False
    clock.stamp += 5
    await registry.refresh_all()
    check_snapshots(set())
    clock.stamp += 121
    check_snapshots(set(connections))
    await registry.refresh_all()
    check_snapshots(set())

    for mapping in mappings:
        await registry.detach(mapping)
    assert await registry.refresh_all() == []
    assert all(c.calls["close"] == (2 if key in failing else 1) for key, c in connections.items())
    handles.clear()
    gc.collect()
    assert all(ref() is None for ref in refs), "runtime retained after last detach"
    return {"rooms": rooms, "bridges": bridges, "rounds": ROUNDS,
            "steady_read_requests": steady_requests,
            "cpu_ms": round(cpu_ms, 2), "wall_ms": round(wall_ms, 2),
            "traced_retained_bytes": retained, "traced_peak_bytes": peak,
            "runtime_cleanup": "pass", "failure_recovery": "pass"}


class MemoryStore:
    def __init__(self):
        self.data = None
        self.saves = 0

    async def async_load(self):
        return self.data

    async def async_save(self, data):
        # Serialized data simulates a fresh persistent reading on restart.
        self.data = json.loads(json.dumps(data))
        self.saves += 1


async def weather_workload():
    store = MemoryStore()
    archive = WeatherLearning(store)
    stamp = 1000000
    rows = [{"start": i * 4000, "end": i * 4000 + 3600,
             "gain": 1 if i % 2 == 0 else 3,
             "outdoor_temperature": 2 if i % 2 == 0 else 7}
            for i in range(200)]
    await archive.merge(stamp, rows)
    real = importlib.import_module("advanced_tado.weather_learning").compare_weather
    with patch("advanced_tado.weather_learning.compare_weather", wraps=real) as compare:
        start = time.process_time()
        expected = archive.assess(stamp, 2)
        for _ in range(4):
            archive._assessment_key = None  # force cache misses for comparison
            assert archive.assess(stamp, 2) == expected
        cold = (time.process_time() - start) * 1000
        assert compare.call_count == 10
        start = time.process_time()
        for _ in range(5):
            assert archive.assess(stamp, 2) == expected
        warm = (time.process_time() - start) * 1000
        assert compare.call_count == 10, "unchanged archive recalculated models"
    await archive.merge(stamp, rows)
    await archive.prune(stamp)
    assert store.saves == 1
    restored = WeatherLearning(store)
    await restored.load(stamp)
    assert restored.assess(stamp, 2) == expected
    return {"cycles": len(rows), "forced_cold_cpu_ms": round(cold, 2),
            "warm_cpu_ms": round(warm, 2), "cold_model_calls": 10, "warm_model_calls": 0,
            "storage_writes": store.saves, "restored_evidence": "pass"}


async def main():
    report = {"python": sys.version.split()[0], "polling": [], "weather": {}}
    for rooms in (1, 9, 20, 50):
        for bridges in sorted({1, min(rooms, 5)}):
            report["polling"].append(await workload(rooms, bridges))
    report["weather"] = await weather_workload()
    print(json.dumps(report, indent=2))
    Path("passive-performance.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Passive synthetic workload PASS; no network or physical devices used")


if __name__ == "__main__":
    asyncio.run(main())
