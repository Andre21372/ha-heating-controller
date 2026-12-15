"""Offline review verification: positive and adversarial archives."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from scripts.verify_lab_review import COMPONENT, REQUIRED, ROOT_FILES, verify


class LabReviewTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.revision = "a" * 40
        self.version = "0.1.0-dev.5"
        self.prefix = f"ha-heating-controller-{self.version}/"
        self.archive = root / f"advanced-tado-{self.version}-review.zip"
        self.evidence = root / "release-evidence.json"
        self.files = {name: b"fixture" for name in ROOT_FILES | {COMPONENT + n for n in REQUIRED}}
        self.files[COMPONENT + "manifest.json"] = json.dumps({
            "domain": "advanced_tado", "version": self.version, "name": "Advanced Tado Controller"}).encode()
        self.files["hacs.json"] = json.dumps({
            "homeassistant": "2026.12.2", "name": "Advanced Tado Controller"}).encode()
        self.rebuild()

    def rebuild(self, *, extra=None, special=None):
        with zipfile.ZipFile(self.archive, "w") as archive:
            for name, data in self.files.items():
                member = zipfile.ZipInfo(self.prefix + name)
                member.create_system = 3
                member.external_attr = (0o120777 if name == special else 0o100644) << 16
                archive.writestr(member, data)
            if extra:
                member = zipfile.ZipInfo(self.prefix + extra)
                member.create_system = 3
                member.external_attr = 0o100644 << 16
                archive.writestr(member, b"extra")
        self.sha = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.metadata = {"revision": self.revision, "sha256": self.sha, "version": self.version,
                         "minimum_home_assistant": "2026.12.2", "archive": self.archive.name,
                         "published": False, "publish_authorized": False, "prerelease": True,
                         "proposed_tag": self.version,
                         "files": {p: hashlib.sha256(data).hexdigest() for p, data in self.files.items()}}
        self.save()

    def save(self):
        self.evidence.write_text(json.dumps(self.metadata), encoding="utf-8")

    def check(self, revision=None, sha=None):
        return verify(self.archive, self.evidence, revision or self.revision, sha or self.sha)

    def test_exact_review(self):
        before = {p.name: p.read_bytes() for p in self.archive.parent.iterdir()}
        report = self.check()
        self.assertEqual(report["verified_files"], len(self.files))
        self.assertFalse(report["installation_authorized"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.archive.parent.iterdir()})

    def test_wrong_trusted_revision(self):
        with self.assertRaisesRegex(ValueError, "Revision mismatch"):
            self.check(revision="b" * 40)

    def test_wrong_trusted_digest(self):
        with self.assertRaisesRegex(ValueError, "Evidence hash mismatch"):
            self.check(sha="b" * 64)

    def test_archive_modified_after_evidence(self):
        with self.archive.open("ab") as file:
            file.write(b"altered")
        with self.assertRaisesRegex(ValueError, "Archive hash mismatch"):
            self.check()

    def test_release_flag_rejected(self):
        self.metadata["publish_authorized"] = True
        self.save()
        with self.assertRaisesRegex(ValueError, "unpublished"):
            self.check()

    def test_inventory_omission_rejected(self):
        del self.metadata["files"][COMPONENT + "manifest.json"]
        self.save()
        with self.assertRaisesRegex(ValueError, "Incomplete inventory"):
            self.check()

    def test_inventory_hash_mismatch(self):
        self.metadata["files"]["README.md"] = "b" * 64
        self.save()
        with self.assertRaisesRegex(ValueError, "File hash mismatch"):
            self.check()

    def test_unlisted_member_rejected(self):
        self.rebuild(extra="unlisted.txt")
        with self.assertRaisesRegex(ValueError, "ZIP membership mismatch"):
            self.check()

    def test_traversal_member_rejected_even_with_inventory(self):
        self.files[COMPONENT + "../escape.txt"] = b"bad"
        self.rebuild()
        with self.assertRaisesRegex(ValueError, "Unsafe inventory path"):
            self.check()

    def test_case_collision_rejected(self):
        self.files[COMPONENT + "MANIFEST.json"] = b"bad"
        self.rebuild()
        with self.assertRaisesRegex(ValueError, "Case-colliding"):
            self.check()

    def test_symlink_member_rejected(self):
        self.rebuild(special="README.md")
        with self.assertRaisesRegex(ValueError, "Non-regular ZIP member"):
            self.check()

    def test_manifest_inconsistent_rejected(self):
        self.files[COMPONENT + "manifest.json"] = b'{"domain":"other","version":"0.1.0-dev.5"}'
        self.rebuild()
        with self.assertRaisesRegex(ValueError, "Manifest mismatch"):
            self.check()

    def test_private_payload_rejected(self):
        self.files[COMPONENT + "credential.key"] = b"synthetic"
        self.rebuild()
        with self.assertRaisesRegex(ValueError, "Forbidden payload type"):
            self.check()
