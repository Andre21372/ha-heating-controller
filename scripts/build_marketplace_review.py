"""Build and validate a reproducible, non-published Marketplace review archive."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = "custom_components/advanced_tado"
ROOT_FILES = {"README.md", "LICENSE", "hacs.json", "RELEASE_NOTES.md"}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def build():
    revision = git("rev-parse", "HEAD").decode().strip()
    tracked = git("ls-tree", "-r", "-z", revision, "--", COMPONENT, *sorted(ROOT_FILES))
    files = {}
    for entry in tracked.split(b"\0"):
        if not entry:
            continue
        attributes, rawpath = entry.split(b"\t", 1)
        mode, kind, oid = attributes.decode().split()
        path = rawpath.decode()
        assert kind == "blob" and mode in {"100644", "100755"}, path
        assert path in ROOT_FILES or path.startswith(COMPONENT + "/"), path
        assert not any(part.startswith(".") or part == "__pycache__"
                       for part in PurePosixPath(path).parts), path
        assert not path.endswith((".pyc", ".pyo", ".pem", ".key", ".sqlite", ".db")), path
        files[path] = git("cat-file", "blob", oid)
    assert ROOT_FILES <= files.keys()
    required = ("__init__.py", "manifest.json", "config_flow.py", "strings.json",
                "translations/en.json", "translations/nl.json", "frontend/heating-panel.js",
                "brand/icon.png")
    assert all(f"{COMPONENT}/{name}" in files for name in required)
    manifest = json.loads(files[f"{COMPONENT}/manifest.json"])
    metadata = json.loads(files["hacs.json"])
    assert manifest["domain"] == "advanced_tado"
    assert metadata["name"] == manifest["name"]
    assert metadata["homeassistant"] == "2026.12.2"
    version = manifest["version"]
    assert re.fullmatch(r"0\.\d+\.\d+-dev\.\d+", version), "review archive requires an explicit development prerelease"
    notes = files["RELEASE_NOTES.md"].decode()
    assert notes.splitlines()[0] == f"# Advanced Tado Controller {version}"
    assert f"Proposed tag: `{version}`." in notes
    assert "NOT PUBLISHED" in notes and "development preview" in notes
    assert manifest["version"] in files["README.md"].decode()
    icon = files[f"{COMPONENT}/brand/icon.png"]
    assert icon[:8] == b"\x89PNG\r\n\x1a\n" and icon[12:16] == b"IHDR"
    assert struct.unpack(">II", icon[16:24]) == (256, 256)
    prefix = f"ha-heating-controller-{manifest['version']}/"
    def archive():
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for path, data in sorted(files.items()):
                info = zipfile.ZipInfo(prefix + path, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(info, data)
        return output.getvalue()
    bundle = archive()
    assert bundle == archive(), "archive is not reproducible"
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {prefix + path for path in files}
        assert all(z.read(prefix + path) == data for path, data in files.items())
    out = ROOT / "marketplace-review"
    out.mkdir(exist_ok=True)
    name = f"advanced-tado-{manifest['version']}-review.zip"
    (out / name).write_bytes(bundle)
    evidence = {"revision": revision, "version": manifest["version"],
                "minimum_home_assistant": metadata["homeassistant"], "published": False,
                "proposed_tag": version, "prerelease": True, "publish_authorized": False,
                "archive": name, "sha256": hashlib.sha256(bundle).hexdigest(),
                "files": {p: hashlib.sha256(data).hexdigest() for p, data in sorted(files.items())}}
    (out / "release-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"Marketplace review archive PASS: {len(files)} tracked files, SHA256 {evidence['sha256']}")


if __name__ == "__main__":
    build()
