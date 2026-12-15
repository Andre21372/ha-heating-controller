"""Validate package layout and report HA's own HomeKit dependency pin."""
import importlib.util
import json
from pathlib import Path
from packaging.version import Version

root=Path(__file__).resolve().parents[1]
component=root/'custom_components'/'advanced_tado'
manifest=json.loads((component/'manifest.json').read_text())
hacs=json.loads((root/'hacs.json').read_text())
assert manifest['domain']==component.name
assert manifest['config_flow'] is True
assert Version(manifest['version']).is_prerelease
assert Version(hacs['homeassistant'])<=Version('2026.12.2')
for name in ('__init__.py','config_flow.py','strings.json','translations/en.json','translations/nl.json','frontend/heating-panel.js'):
    assert (component/name).is_file(), name
ha=Path(importlib.util.find_spec('homeassistant').origin).parent
homekit=json.loads((ha/'components/homekit_controller/manifest.json').read_text())
print('HA HomeKit requirements:',homekit['requirements'])
print('HACS package metadata PASS (not a marketplace installation)')
