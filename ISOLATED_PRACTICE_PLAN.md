# Isolated practice validation — preparation, round 146

This is a non-production test procedure. No real Home Assistant instance or Proxmox configuration has been altered. The 9-room automated rehearsal is synthetic, not 9 physical rooms, and does not prove practical hardware compatibility.

## Lab entrance criteria

1. Confirm free Proxmox capacity and a verified current backup of the existing HA instance. Do not start a lab VM if it could constrain the active controller or other services.
2. Create a fresh Home Assistant OS VM (suggestion: 2 vCPU and 2–4 GiB RAM, 32 GiB thin-provisioned storage, only if capacity permits), distinctly named `ha-tado-lab`. See [official Proxmox installation](https://www.home-assistant.io/installation/proxmox/). Do not clone or restore a production backup into it.
3. Isolate the VM in a dedicated network segment. Deny connections to the production HA, Tado devices, HomeKit bridges and other household devices, including multicast discovery; allow only necessary provisioning traffic and administration from a trusted management workstation. Do not expose it publicly. Verify the restrictions before running the preview. If network isolation is unavailable, stop.
4. Use new lab credentials only. No Tado cloud login, no real HomeKit credentials, no mobile notifications, no integrations that actuate devices. No hardware passed through. Production HA, Tado CE and automations remain untouched.
5. The candidate must be verified by SHA/revision and both official validators/full regression. No public release exists, so use the reviewed artifact only after an explicit installation decision.

## Safe synthetic evaluation (first)

- The automated pytest rehearsal creates nine fake registered HomeKit/Tado sources solely in a disposable HA fixture; it does not start the HomeKit Device integration, emulates no actual pairing and cannot connect to physical equipment. The actual config flow must accept only these mock registry entries without disabling validation. It exercises configured rooms, low-battery data with notifications off, all-day schedule, timed overrides, physical-source observation, window/away priority, source dropout, reload and unload.
- The service audit records every attempted HA service invocation and every emitted call_service event, rejects unplanned or non-virtual targets, checks source states unchanged and asserts hardware transports disabled. Scope: synthetic HA fixture only.
- To reproduce in an isolated CI/development checkout with the installed HA 2026.12.2 test requirements, run `python -m pytest tests/ha_runtime/test_shadow_isolation.py -v`. The real Marketplace archive remains separately validated by CI. Do NOT run the pytest fixture against a live HA instance or edit production .storage to fabricate entity registry entries.
- In the fresh HAOS VM, initially test package installation, panel loading, configuration menu, safe refusal of missing Tado devices and uninstall/restart. The synthetic pytest fixtures are not a publicly supported HAOS device emulator; full room-interaction testing in a normal lab UI requires a supported synthetic adapter or approved data bridge, which is not yet implemented. Do not bypass source validation.

## Future read-only real-data phase (not authorized)

A specifically scoped, separately reviewed data bridge could provide a one-way feed of sanitized temperature, target, humidity, heating status and outdoor measurements from existing sources, **without** giving the lab access to general production HA service calls or Tado credentials. No generic HA token, direct pairing, shared cloud account or source registry spoofing is approved. A missing feed, unexpected source change or command attempt is an immediate stop condition. Review architecture and obtain express approval before adding any production-side export or connection.

## Pass / stop criteria

| Gate | Expected result |
|---|---|
| Setup | Separate lab instance; no existing integration/device/config entries copied |
| Physical commands | Zero; only explicitly initiated virtual lab actions |
| Source integrity | No lab-originated changes to source, Tado CE, existing helpers or automations |
| Network | No access to production endpoints, no cloud or discovery |
| Resource usage | No resource pressure or observed disruption of primary HA |
| Rollback | Stop/dispose of lab, no need to change existing heating |
| Actual live observations | NOT STARTED; no synthetic result counted as physical acceptance |

Backups: [official HA guidance](https://www.home-assistant.io/common-tasks/general/backups/). Record environment, candidate commit, timestamps, observations and stop/rollback results before accepting any lab or later live-data step. User approval remains required before creating or installing a VM, applying production-side data export or testing any physical control.
