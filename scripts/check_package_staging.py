"""Exercise the actual integration payload in a disposable HA config directory.

This is a package staging/import/remove/reinstall check, not an actual HACS
client install or a test of migration between different released versions.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "advanced_tado"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def check_import(config):
    code = """
import homeassistant  # initialize HA before importing integration dependencies
import importlib
from pathlib import Path
root = Path.cwd()
component = importlib.import_module("custom_components.advanced_tado")
assert Path(component.__file__).resolve().is_relative_to(root)
assert component.DOMAIN == "advanced_tado"
assert callable(component.async_setup_entry)
assert callable(component.async_unload_entry)
assert callable(component.async_remove_entry)
for name in ("config_flow", "climate", "sensor"):
    importlib.import_module("custom_components.advanced_tado." + name)
from custom_components.advanced_tado.preview import forbidden_transport
import asyncio
try:
    asyncio.run(forbidden_transport("set_temperature", 25))
except RuntimeError as err:
    assert str(err) == "Preview cannot control hardware"
else:
    raise AssertionError("Preview accepted a physical command")
"""
    subprocess.run([sys.executable, "-B", "-c", code], cwd=config, check=True, timeout=60)


def main():
    source = fingerprint(COMPONENT)
    assert source
    with tempfile.TemporaryDirectory(prefix="advanced-tado-staging-") as work:
        root = Path(work)
        archive = root / "integration.zip"
        config = root / "config"
        installed = config / "custom_components" / "advanced_tado"
        unrelated = config / "configuration.yaml"
        storage = config / ".storage" / "synthetic_preview"
        storage.parent.mkdir(parents=True)
        unrelated.write_text("default_config:\n")
        storage.write_text(json.dumps({"temperature": 23, "kind": "synthetic"}))
        preserved = {unrelated: digest(unrelated), storage: digest(storage)}
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name in sorted(source):
                bundle.write(COMPONENT / name, name)
        for cycle in range(2):
            installed.mkdir(parents=True)
            with zipfile.ZipFile(archive) as bundle:
                assert set(bundle.namelist()) == set(source)
                # The archive is generated solely from this checked-out component.
                for name in bundle.namelist():
                    assert (installed / name).resolve().is_relative_to(installed)
                bundle.extractall(installed)
            assert fingerprint(installed) == source
            assert not (installed.parent / "tado_ce").exists()
            check_import(config)
            shutil.rmtree(installed)
            assert not installed.exists()
            assert all(digest(path) == expected for path, expected in preserved.items())
        print(f"Staged package install/import/remove/reinstall PASS ({len(source)} verified payload files)")
        print("Isolated same-revision package check; actual HACS client and version migration NOT verified")


if __name__ == "__main__":
    main()
