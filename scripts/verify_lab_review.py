"""Read-only verification of the exact approved Marketplace review artifact.

No extraction, installation, network access or Home Assistant connection.
Expected revision and SHA256 must be obtained independently from green CI.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

COMPONENT = "custom_components/advanced_tado/"
ROOT_FILES = {"README.md", "LICENSE", "hacs.json", "RELEASE_NOTES.md"}
REQUIRED = {"__init__.py", "manifest.json", "config_flow.py", "strings.json",
            "translations/en.json", "translations/nl.json", "frontend/heating-panel.js",
            "brand/icon.png"}
MAX_ARCHIVE = 20 * 1024 * 1024
MAX_PAYLOAD = 50 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(archive, evidence_path, expected_revision, expected_sha):
    archive, evidence_path = Path(archive), Path(evidence_path)
    require(re.fullmatch(r"[a-f0-9]{40}", expected_revision), "Invalid trusted revision")
    require(re.fullmatch(r"[a-f0-9]{64}", expected_sha), "Invalid trusted SHA256")
    require(archive.stat().st_size <= MAX_ARCHIVE, "Archive too large")
    require(evidence_path.stat().st_size <= MAX_ARCHIVE, "Evidence too large")
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    require(isinstance(evidence, dict), "Malformed evidence")
    require(evidence.get("revision") == expected_revision, "Revision mismatch")
    require(evidence.get("sha256") == expected_sha, "Evidence hash mismatch")
    require(evidence.get("published") is False and evidence.get("publish_authorized") is False
            and evidence.get("prerelease") is True, "Not an unpublished review artifact")
    version = evidence.get("version")
    require(isinstance(version, str) and re.fullmatch(r"0\.\d+\.\d+-dev\.\d+", version),
            "Invalid development version")
    require(evidence.get("proposed_tag") == version
            and evidence.get("minimum_home_assistant") == "2026.12.2", "Invalid release metadata")
    require(evidence.get("archive") == archive.name == f"advanced-tado-{version}-review.zip",
            "Unexpected archive filename")
    raw = archive.read_bytes()
    require(digest(raw) == expected_sha, "Archive hash mismatch")
    inventory = evidence.get("files")
    require(isinstance(inventory, dict) and ROOT_FILES <= inventory.keys()
            and {COMPONENT + name for name in REQUIRED} <= inventory.keys(), "Incomplete inventory")
    for path, sha in inventory.items():
        parts = path.split("/")
        require(path in ROOT_FILES or path.startswith(COMPONENT), "Unexpected inventory path")
        require(all(p not in ("", ".", "..", "__pycache__") and not p.startswith(".")
                    and re.fullmatch(r"[A-Za-z0-9_.-]+", p) and not p.endswith(".")
                    for p in parts), "Unsafe inventory path")
        require(not path.lower().endswith((".pyc", ".pyo", ".pem", ".key", ".sqlite", ".db")),
                "Forbidden payload type")
        require(isinstance(sha, str) and re.fullmatch(r"[a-f0-9]{64}", sha),
                "Invalid inventory hash")
    require(len({p.casefold() for p in inventory}) == len(inventory), "Case-colliding paths")
    prefix = f"ha-heating-controller-{version}/"
    # Operate on the exact bytes that passed the independent hash check.
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        members = bundle.infolist()
        names = [m.filename for m in members]
        require(len(names) == len(set(names)) and set(names) == {prefix + p for p in inventory},
                "ZIP membership mismatch")
        require(sum(m.file_size for m in members) <= MAX_PAYLOAD, "Payload too large")
        for member in members:
            require(not member.is_dir() and member.create_system == 3
                    and stat.S_ISREG(member.external_attr >> 16), "Non-regular ZIP member")
            relative = member.filename.removeprefix(prefix)
            require(PurePosixPath(member.filename).as_posix() == member.filename, "Unsafe ZIP member")
            require(digest(bundle.read(member)) == inventory[relative], "File hash mismatch: " + relative)
        manifest = json.loads(bundle.read(prefix + COMPONENT + "manifest.json"))
        metadata = json.loads(bundle.read(prefix + "hacs.json"))
        require(manifest.get("domain") == "advanced_tado" and manifest.get("version") == version
                and metadata.get("homeassistant") == evidence["minimum_home_assistant"]
                and metadata.get("name") == manifest.get("name"), "Manifest mismatch")
    return {"revision": expected_revision, "sha256": expected_sha, "version": version,
            "verified_files": len(inventory), "component_files": sum(p.startswith(COMPONENT) for p in inventory),
            "installation_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--revision", required=True, help="Full tested commit SHA from independently verified CI")
    parser.add_argument("--sha256", required=True, help="Trusted archive SHA256 from verified CI log")
    args = parser.parse_args()
    try:
        result = verify(args.archive, args.evidence, args.revision, args.sha256)
    except (OSError, ValueError, TypeError, KeyError, zipfile.BadZipFile, RuntimeError) as err:
        parser.exit(1, f"STOP: {err}\n")
    print(json.dumps(result, indent=2))
    print("PASS: review bytes verified; no extraction or installation performed.")


if __name__ == "__main__":
    main()
