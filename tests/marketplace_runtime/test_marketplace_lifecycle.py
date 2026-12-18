"""Offline transaction tests against the Marketplace shipped with HA Core 2026.12.2.

Only repository metadata/downloads are fixtures. The Marketplace itself resolves
the archive, checks the manifest, replaces files, restores backups and uninstalls.
No public release is created and no account or physical Tado is contacted.
"""
import hashlib
import io
import json
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock, MagicMock, patch
import zipfile

from awesomeversion import AwesomeVersion
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.marketplace.base import MarketplaceManager
from homeassistant.components.marketplace.enums import RepositoryCategory
from homeassistant.components.marketplace.exceptions import MarketplaceError
from homeassistant.components.marketplace.repositories.base import RepositoryManifest
from homeassistant.components.marketplace.repositories.integration import IntegrationRepository
from homeassistant.loader import Integration
from homeassistant.config_entries import ConfigEntryState
from homeassistant.components.marketplace.websocket import async_register_websocket_commands
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "custom_components" / "advanced_tado"
PREDECESSOR = ROOT / ".previous-revision" / "custom_components" / "advanced_tado"
REPOSITORY = "Andre21372/ha-heating-controller"
OLD = "0.1.0-dev.5"
NEW = "0.1.0-dev.6"
BAD = "0.1.0-dev.7"
FUTURE = "0.1.0-dev.8"
RELATIVE = "custom_components/advanced_tado"


def payload(source, version):
    files = {path.relative_to(source).as_posix(): path.read_bytes()
             for path in source.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"}
    manifest = json.loads(files["manifest.json"])
    manifest["version"] = version  # synthetic release tag, not a released version
    files["manifest.json"] = json.dumps(manifest).encode()
    return files


def archive(payload_files, metadata):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr("repo-release/hacs.json", metadata)
        bundle.writestr("repo-release/README.md", "Release fixture only")
        for path, content in payload_files.items():
            bundle.writestr(f"repo-release/{RELATIVE}/{path}", content)
    return output.getvalue()


def read_payload(path):
    return {entry.relative_to(path).as_posix(): entry.read_bytes()
            for entry in path.rglob("*")
            if entry.is_file() and "__pycache__" not in entry.parts and entry.suffix != ".pyc"}


@pytest.mark.asyncio
async def test_marketplace_release_install_update_rollback_uninstall(hass, tmp_path, monkeypatch, hass_ws_client):
    """Use actual built-in catalog transaction path with deterministic remote bytes."""
    hass.config.config_dir = str(tmp_path)
    root = types.ModuleType("custom_components")
    root.__path__ = [str(tmp_path / "custom_components")]
    monkeypatch.setitem(sys.modules, "custom_components", root)
    hass.data[LOVELACE_DATA] = types.SimpleNamespace(resource_mode="storage")
    entry = MockConfigEntry(domain="marketplace", title="Marketplace test", data={})
    entry.add_to_hass(hass)
    # No HTTP client/real authentication is used by this test.
    with patch("homeassistant.components.marketplace.base.async_get_clientsession", return_value=MagicMock()):
        marketplace = MarketplaceManager(hass, entry)
    entry.runtime_data = marketplace
    entry._async_set_state(hass, ConfigEntryState.LOADED, None)
    assert await async_setup_component(hass, "websocket_api", {})
    async_register_websocket_commands(hass)
    client = await hass_ws_client(hass)

    async def command(kind, **data):
        await client.send_json_auto_id({"type": f"marketplace/{kind}", **data})
        result = await client.receive_json()
        assert result["type"] == "result"
        return result

    assert marketplace.version == AwesomeVersion("2026.12.2")
    marketplace.enable_category(RepositoryCategory.INTEGRATION)
    repository = IntegrationRepository(marketplace, REPOSITORY)
    repository.data.id = "908001"
    repository.data.default_branch = "main"
    repository.data.releases = True
    marketplace.repositories.register(repository, default=True)

    def inputs():
        metadata = (ROOT / "hacs.json").read_bytes()
        files = {OLD: payload(PREDECESSOR, OLD), NEW: payload(SOURCE, NEW),
                 BAD: payload(SOURCE, BAD), FUTURE: payload(SOURCE, FUTURE)}
        # The remote manifest is valid, but the archive contains invalid content.
        damaged = dict(files[BAD])
        broken_manifest = json.loads(damaged["manifest.json"])
        del broken_manifest["version"]
        damaged["manifest.json"] = json.dumps(broken_manifest).encode()
        manifests = {version: metadata for version in files}
        manifests[FUTURE] = json.dumps({**json.loads(metadata), "homeassistant": "2099.1.0"}).encode()
        archives = {version: archive(damaged if version == BAD else value, manifests[version])
                    for version, value in files.items()}
        return files, manifests, archives

    files, manifests, archives = await hass.async_add_executor_job(inputs)
    assert files[OLD] != files[NEW]
    downloads = []

    async def download(remote, **kwargs):
        path = remote.path
        downloads.append(path)
        for version in files:
            if path == f"{REPOSITORY}/{version}/hacs.json":
                return manifests[version]
            if path == f"{REPOSITORY}/{version}/{RELATIVE}/manifest.json":
                return files[version]["manifest.json"]
            if path == f"{REPOSITORY}/archive/refs/tags/{version}.zip":
                return archives[version]
        raise AssertionError(f"Unexpected remote fixture path: {path}")

    folder = tmp_path / RELATIVE
    untouched = tmp_path / ".storage" / "advanced_tado.synthetic"
    sibling = tmp_path / "custom_components" / "unrelated" / "sentinel.txt"

    def initialize_files():
        untouched.parent.mkdir(parents=True, exist_ok=True)
        untouched.write_text("virtual-plan-preserved")
        sibling.parent.mkdir(parents=True)
        sibling.write_text("other-integration-preserved")

    def untouched_files():
        assert untouched.read_text() == "virtual-plan-preserved"
        assert sibling.read_text() == "other-integration-preserved"
        backup_root = tmp_path / ".storage" / "marketplace_backups"
        assert not backup_root.exists() or not list(backup_root.iterdir())

    async def assert_installed_manifest(version, expected_type):
        loaded = await hass.async_add_executor_job(Integration.resolve_from_root, hass, root, "advanced_tado")
        assert loaded is not None
        assert str(loaded.version) == version
        assert loaded.integration_type == expected_type

    async def install(version, expected_type):
        repository.data.last_version = version
        await repository.async_install_repository()
        assert repository.data.installed
        assert repository.data.installed_version == version
        assert repository.data.domain == "advanced_tado"
        assert repository.data.config_flow
        assert not repository.installing
        assert await hass.async_add_executor_job(read_payload, folder) == files[version]
        await assert_installed_manifest(version, expected_type)
        await hass.async_add_executor_job(untouched_files)

    await hass.async_add_executor_job(initialize_files)
    with (
        patch.object(marketplace, "async_download_file", side_effect=download),
        patch.object(marketplace, "async_github_api_method",
                     new=AsyncMock(side_effect=AssertionError("Unexpected GitHub API fallback"))),
    ):
        # Fresh install through real catalog resolution; failed first install
        # removes its partially written files, including its backup metadata.
        repository.data.last_version = BAD
        with pytest.raises(MarketplaceError):
            await repository.async_install_repository()
        assert not repository.data.installed
        assert not folder.exists()
        await hass.async_add_executor_job(untouched_files)

        # The panel's real WebSocket API must enforce consent before install.
        repository.data.last_version = OLD
        blocked = await command("repository/install", repository=repository.data.id)
        assert not blocked["success"]
        assert blocked["error"]["code"] == "warning_not_accepted"
        assert not folder.exists()
        assert (await command("warning/accept"))["success"]
        assert (await command("info"))["result"]["warning_accepted"]
        missing = await command("repository/install", repository="nonexistent")
        assert missing["error"]["code"] == "repository_not_found"
        # Custom repository detection cannot use GitHub until connected.
        denied = await command("repositories/detect", repository=REPOSITORY)
        assert denied["error"]["code"] == "github_not_connected"
        await install(OLD, "helper")
        assert not repository.pending_restart
        repository.data.last_version = NEW
        assert repository.pending_update
        # Execute update through the actual panel API, not a direct method.
        updated = await command("repository/install", repository=repository.data.id)
        assert updated["success"], updated
        assert repository.data.installed_version == NEW
        assert await hass.async_add_executor_job(read_payload, folder) == files[NEW]
        await assert_installed_manifest(NEW, "hub")
        repository.updated_info = True
        details = await command("repository/info", repository_id=repository.data.id)
        assert details["success"]
        assert details["result"]["installed_version"] == NEW
        assert details["result"]["installed"]

        repository.data.last_version = BAD
        with pytest.raises(MarketplaceError):
            await repository.async_install_repository()
        assert repository.data.installed_version == NEW
        assert await hass.async_add_executor_job(read_payload, folder) == files[NEW]
        await assert_installed_manifest(NEW, "hub")
        await hass.async_add_executor_job(untouched_files)

        repository.data.last_version = FUTURE
        with pytest.raises(MarketplaceError):
            await repository.async_install_repository()
        assert repository.data.installed_version == NEW
        assert not any(FUTURE in path and path.endswith(".zip") for path in downloads)
        assert await hass.async_add_executor_job(read_payload, folder) == files[NEW]
        await assert_installed_manifest(NEW, "hub")

        # A controlled catalog version selection exercises the same real
        # replacement machinery as rollback (not a public GitHub release).
        await install(OLD, "helper")
        # UI uninstall must reject an integration with a config entry.
        room = MockConfigEntry(domain="advanced_tado", title="Virtual room", data={})
        room.add_to_hass(hass)
        blocked = await command("repository/uninstall", repository=repository.data.id)
        assert blocked["error"]["code"] == "repository_in_use"
        assert repository.data.installed
        await hass.config_entries.async_remove(room.entry_id)
        removed = await command("repository/uninstall", repository=repository.data.id)
        assert removed["success"], removed
        assert not repository.data.installed
        assert repository.data.installed_version is None
        assert not folder.exists()
        await hass.async_add_executor_job(untouched_files)
        await install(NEW, "hub")

        # A non-catalog repository consumes GitHub metadata via its update
        # boundary. Supply resolved metadata only; keep installation, archive
        # download, manifest validation, storage and removal implementations.
        await repository.uninstall()
        marketplace.repositories.unregister(repository)
        custom = IntegrationRepository(marketplace, REPOSITORY)
        custom.data.id = "908002"
        custom.data.default_branch = "main"
        custom.data.last_version = NEW
        custom.data.releases = True
        marketplace.repositories.register(custom)
        async def metadata(**kwargs):
            custom.repository_manifest = RepositoryManifest.from_dict(json.loads(manifests[NEW]))
            custom._use_integration_manifest(json.loads(files[NEW]["manifest.json"]))
            custom.content.path.remote = RELATIVE
            custom.content.path.local = custom.localpath
        with patch.object(custom, "update_repository", side_effect=metadata):
            await custom.async_install_repository(ref=NEW)
        assert custom.data.installed_version == NEW
        assert await hass.async_add_executor_job(read_payload, folder) == files[NEW]
        await assert_installed_manifest(NEW, "hub")
        await custom.uninstall()
        assert not folder.exists()
        await hass.async_add_executor_job(untouched_files)
        # Install the exact CI review artifact, not a regenerated synthetic ZIP.
        # Its manifest bytes and proposed tag remain unmodified.
        marketplace.repositories.unregister(custom)

        def review_inputs():
            output = ROOT / "marketplace-review"
            evidence = json.loads((output / "release-evidence.json").read_text())
            blob = (output / evidence["archive"]).read_bytes()
            assert hashlib.sha256(blob).hexdigest() == evidence["sha256"]
            assert evidence["published"] is False
            assert evidence["publish_authorized"] is False
            assert evidence["prerelease"] is True
            version = evidence["version"]
            assert evidence["proposed_tag"] == version
            prefix = f"ha-heating-controller-{version}/"
            with zipfile.ZipFile(io.BytesIO(blob)) as zip_file:
                members = {name.removeprefix(prefix): zip_file.read(name)
                           for name in zip_file.namelist()}
            assert set(members) == set(evidence["files"])
            assert all(hashlib.sha256(data).hexdigest() == evidence["files"][name]
                       for name, data in members.items())
            expected = {name.removeprefix(RELATIVE + "/"): data
                        for name, data in members.items() if name.startswith(RELATIVE + "/")}
            assert expected == read_payload(SOURCE)
            assert json.loads(expected["manifest.json"])["version"] == version
            assert members["RELEASE_NOTES.md"].startswith(
                f"# Advanced Tado Controller {version}".encode()
            )
            return version, expected, members["hacs.json"], blob

        version, release_files, release_metadata, release_zip = await hass.async_add_executor_job(review_inputs)
        files[version] = release_files
        manifests[version] = release_metadata
        archives[version] = release_zip
        repository = IntegrationRepository(marketplace, REPOSITORY)
        repository.data.id = "908003"
        repository.data.default_branch = "main"
        repository.data.releases = True
        marketplace.repositories.register(repository, default=True)
        await install(version, "hub")
        await repository.uninstall()
        assert not folder.exists()
        await hass.async_add_executor_job(untouched_files)
        print("Exact SHA-256 review archive install and removal PASS")
    entry._async_set_state(hass, ConfigEntryState.NOT_LOADED, None)
    await hass.async_block_till_done()
    print("Built-in Marketplace catalog and custom-repository transaction PASS (offline release fixtures)")
