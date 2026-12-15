"""Run isolated HA Core processes using real on-disk integration storage.

The prior and candidate payloads are actual checked-out revisions, not
released-version/HACS client migrations. Never start discovery or use devices.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASELINE = "5cbc002300e534873100a1171303ba6a4e7079ea"
DOMAIN = "advanced_tado"
SOURCE = Path("custom_components") / DOMAIN
START = datetime(2026, 12, 14, 8, tzinfo=timezone.utc)
BRIDGE = "aa:bb:cc:dd:ee:01"
OTHER_BRIDGE = "aa:bb:cc:dd:ee:02"
# Deliberately fake local fixture, no real device or authorized secret.
PAIRING = {
    "Connection": "IP", "AccessoryPairingID": BRIDGE,
    "AccessoryLTPK": "00" * 32, "iOSDeviceLTSK": "11" * 32,
    "iOSDeviceLTPK": "22" * 32, "iOSPairingId": "synthetic-only",
    "AccessoryIP": "192.168.99.99", "AccessoryPort": 12345,
}
BLOCKS = [
    {"weekday": day, "minute": minute, "temperature": temperature}
    for day in range(7) for minute, temperature in ((0, 17), (540, 20))
]
STAMP = START.timestamp()
WEATHER = [
    {"start": STAMP - offset - 3600, "end": STAMP - offset,
     "gain": 1.5, "outdoor_temperature": 5}
    for offset in (12000, 8000, 4000)
]
EVIDENCE = [[row["end"], 1.5] for row in WEATHER]


def fingerprint(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def no_network(event, args):
    if event in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname"}:
        raise AssertionError("Unexpected network access in restart check")


async def exercise(config, phase):
    # Initialize HA before importing integration dependencies.
    import homeassistant
    from homeassistant.core import HomeAssistant, CoreState
    from homeassistant.helpers.storage import Store
    from custom_components import advanced_tado as component
    from custom_components.advanced_tado.preview import PreviewRuntime
    from custom_components.advanced_tado.predictions import PredictionLedger
    from custom_components.advanced_tado.forecast_observer import ForecastObserver
    from custom_components.advanced_tado.weather_learning import WeatherLearning
    from custom_components.advanced_tado.tado.pairing_store import private_pairing_store

    assert Path(component.__file__).resolve().is_relative_to(config)
    hass = HomeAssistant(str(config))
    await hass.async_start()
    assert hass.state is CoreState.running
    try:
        # Use the same keys and HA Store parameter policy as actual direct setup.
        def storage(kind):
            return Store(hass, 1, f"advanced_tado.{kind}.restart-test", private=True)

        runtime = PreviewRuntime(storage("room"))
        ledger = PredictionLedger(storage("predictions"))
        forecast = ForecastObserver(ledger, storage("learning"))
        weather = WeatherLearning(storage("weather"))
        forecast.weather = weather
        pairing = private_pairing_store(hass, BRIDGE)
        other_pairing = private_pairing_store(hass, OTHER_BRIDGE)
        await runtime.load()
        await ledger.load()
        await forecast.load(STAMP)
        await weather.load(STAMP)
        assert not runtime.controller.enabled
        assert forecast.previous is None and forecast.active_cycle is None

        if phase == "seed":
            assert await pairing.load() is None
            await runtime.schedule(BLOCKS, START)
            await runtime.manual(23, START, "1h")
            await ledger.record(STAMP - 7200, 18, 20, 45, candidate_minutes=40)
            assert await ledger.observe(STAMP - 4800, 20, continuous=True)
            await ledger.record(STAMP - 60, 19, 21, 60, candidate_minutes=55)
            await forecast.store.async_save({"cycles": EVIDENCE})
            await weather.merge(STAMP, WEATHER)
            await pairing.save(PAIRING, confirmed=True)
            await other_pairing.save({**PAIRING, "AccessoryPairingID": OTHER_BRIDGE}, confirmed=True)
        else:
            assert len(runtime.controller.state.blocks) == 14
            assert [(b.weekday, b.minute, b.temperature) for b in runtime.controller.state.blocks] == [
                (b["weekday"], b["minute"], b["temperature"]) for b in BLOCKS]
            assert forecast.learned_cycles == [tuple(row) for row in EVIDENCE]
            assert len(weather.cycles) == len(WEATHER)
            assert len(ledger.completed) == len(ledger.paired_completed) == 1
            assert ledger.paired_completed[0]["actual_minutes"] == 40
            assert await pairing.load() == PAIRING
            assert (await other_pairing.load())["AccessoryPairingID"] == OTHER_BRIDGE
            if phase == "upgrade":
                assert runtime.controller.state.deadline == STAMP + 3600
                assert runtime.controller.state.manual == 23
                assert ledger.pending is not None
                # A process restart breaks observation continuity even if heating resumes.
                await forecast.update(STAMP + 300, {"temperature": 19, "target": 21},
                                      eligible=True, heating=True)
                assert ledger.pending is None
                assert len(ledger.completed) == 1
                assert forecast.active_cycle is None
                # Repeated override edit retains original absolute deadline.
                later = START + timedelta(minutes=10)
                await runtime.manual(22, later)
                assert runtime.controller.state.deadline == STAMP + 3600
                assert await runtime.update(later, None) == ("preview", "heat", 22)
            elif phase == "rollback":
                assert ledger.pending is None
                assert runtime.controller.state.manual == 22
                assert runtime.controller.state.deadline == STAMP + 3600
                assert await runtime.update(START + timedelta(minutes=59), None) == ("preview", "heat", 22)
                assert await runtime.update(START + timedelta(hours=1), None) == ("preview", "heat", 20)
                assert runtime.controller.state.mode == "schedule"
                assert runtime.controller.state.deadline is None
            elif phase == "restart":
                assert ledger.pending is None
                assert runtime.controller.state.mode == "schedule"
                assert await runtime.update(START + timedelta(hours=2), None) == ("preview", "heat", 20)
            else:
                raise AssertionError("Unexpected phase")
    finally:
        await hass.async_stop()
        assert hass.state is CoreState.stopped
    print(f"HA Core process {phase}: PASS")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        import asyncio
        config = Path.cwd().resolve()
        sys.path.insert(0, str(config))
        sys.addaudithook(no_network)
        asyncio.run(exercise(config, sys.argv[2]))
        return

    if len(sys.argv) != 2:
        raise SystemExit("Expected path to pinned predecessor checkout")
    previous = Path(sys.argv[1]).resolve()
    actual = subprocess.check_output(["git", "-C", str(previous), "rev-parse", "HEAD"], text=True).strip()
    assert actual == BASELINE
    old_source, new_source = previous / SOURCE, ROOT / SOURCE
    snapshots = {root: fingerprint(root) for root in (old_source, new_source)}
    assert snapshots[old_source] and snapshots[new_source]
    assert snapshots[old_source] != snapshots[new_source], "Expected two different revision payloads"
    with tempfile.TemporaryDirectory(prefix="advanced-tado-restart-") as work:
        config = Path(work)
        target = config / SOURCE
        storage = config / ".storage"
        storage.mkdir()
        unrelated = storage / "unrelated-fixture"
        unrelated.write_text("unchanged", encoding="utf-8")
        for phase, source in (
            ("seed", old_source), ("upgrade", new_source),
            ("rollback", old_source), ("restart", new_source),
        ):
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            assert fingerprint(target) == snapshots[source]
            subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--child", phase],
                           cwd=config, check=True, timeout=90)
            assert unrelated.read_text(encoding="utf-8") == "unchanged"
            # HA private stores must not permit group/other access on Linux CI.
            for path in storage.glob("advanced_tado.*"):
                assert stat.S_IMODE(path.stat().st_mode) & 0o077 == 0
            assert fingerprint(target) == snapshots[source]
        print("Four separate HA Core processes and revision upgrade/rollback PASS")
        print("Disk-backed storage verified; not a full HA bootstrap or HACS client lifecycle")


if __name__ == "__main__":
    main()
