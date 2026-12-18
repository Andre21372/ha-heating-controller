# Interactive isolated test fixture

The directory is **not part of the Advanced Tado package**. Never deploy it in production or alongside real heating integrations, credentials or registered devices. It intentionally does not spoof Tado or HomeKit registry metadata and does not change the normal room wizard or its discovery checks.

On a dedicated, network-isolated, disposable HAOS instance with Advanced Tado already installed and no real climate entries, copy only this repository's `lab/custom_components/advanced_tado_lab` folder into the test instance's `custom_components`. Preserve the existing configuration and snapshot or back it up before editing. Add the following to the test instance's YAML (not the product installation):

```yaml
advanced_tado_lab:
  acknowledgement: ISOLATED_TEST_ONLY
```

Restart only the test Core. In Developer Tools > Actions, call:

```yaml
action: advanced_tado_lab.seed_rooms
data:
  confirm: true
```

The service prepares nine clearly labelled synthetic room config entries through HA's entry lifecycle API. It does **not** go through the physical room wizard and does **not** validate hardware pairing. Each source is a fixed state-machine fixture, not a registered or controllable physical climate entity. The normal preview climates, room status sensors and dashboard use the unmodified Advanced Tado integration. The seed service is repeatable and refuses real or unrelated climate installations.

Use the Heating preview panel to test setpoints, schedule changes, overrides and status. Change a single room's input using:

```yaml
action: advanced_tado_lab.set_scenario
data:
  room: 1
  scenario: window_open
```

Also exercise baseline, window_unknown, away, vacation, boost, unavailable and warming. Input changes are immediate and deterministic; this is not a thermal model. Synthetic household outside temperature and presence sources are provided for manual household setup. Battery and positive physical/cloud discovery are not emulated. No network connections, real credentials or climate actuator service calls occur in the fixture.

Do not use the test fixture in production. To remove the lab, restore the disposable VM snapshot or remove the fixture room entries and YAML/component after stopping the test; product private preview stores may remain until the test snapshot is restored. The product package is unchanged.
