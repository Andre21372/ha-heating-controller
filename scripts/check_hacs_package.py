"""Validate Marketplace package layout and HA dependency pins."""
import importlib.util
import importlib.metadata
from packaging.requirements import Requirement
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
assert Version(hacs['homeassistant']) == Version('2026.12.2')  # current tested floor
assert Version(importlib.metadata.version('homeassistant')) >= Version(hacs['homeassistant'])
for name in ('__init__.py','config_flow.py','strings.json','translations/en.json','translations/nl.json','frontend/heating-panel.js'):
    assert (component/name).is_file(), name
ha=Path(importlib.util.find_spec('homeassistant').origin).parent
homekit=json.loads((ha/'components/homekit_controller/manifest.json').read_text())
print('HA HomeKit requirements:',homekit['requirements'])
assert 'zeroconf' in manifest['dependencies']
assert 'recorder' in manifest['after_dependencies']
assert 'climate.thermostats_heating' in manifest['categories']
assert manifest['iot_class']=='local_polling'
upstream=next(Requirement(req) for req in homekit['requirements'] if Requirement(req).name=='aiohomekit')
declared=next(Requirement(req) for req in manifest['requirements'] if Requirement(req).name=='aiohomekit')
installed=importlib.metadata.version('aiohomekit')
assert installed in upstream.specifier and installed in declared.specifier
assert str(declared.specifier) == '>=4.0.1'
print('Installed compatible aiohomekit:',installed)
marketplace=json.loads((ha/'components/marketplace/manifest.json').read_text())
assert marketplace['domain']=='marketplace'
assert len(list((root/'custom_components').glob('*/manifest.json')))==1
for key in ('name','documentation','issue_tracker','codeowners','version'):
    assert manifest[key], key
assert (root/'README.md').is_file()
for requirement in map(Requirement, marketplace['requirements']):
    assert importlib.metadata.version(requirement.name) in requirement.specifier
print('Marketplace package metadata and installed dependencies PASS')
