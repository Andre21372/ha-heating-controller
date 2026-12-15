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

## Round 148 — operator preflight and exact artifact verification

The operator authorizes a fresh lab VM **only after capacity and network isolation have been verified**. No Proxmox access, host inventory or verified network segment is yet evidenced. Before creation, collect read-only host results:

```sh
pveversion
free -h
pvesm status
qm list
pct list
ip -br link
```

Check the Proxmox node's Summary (CPU/RAM pressure over 24 hours), Datacenter > Storage (disk image support and free space), actual VM/CT allocations, backup status and the network bridge/VLAN/firewall design. Do not copy passwords, tokens, private keys or full configuration dumps into evidence. A proposed 2 vCPU/2 GiB lab requires at least 32 GiB available for its virtual disk plus image import space, with additional reserve for all running workloads; 2 GiB free alone is not adequate. A separate 2 GiB host RAM reserve is a conservative planning target, not a guarantee or HA requirement. If existing workloads are near capacity, use a different host or postpone. Do not stop or resize production services.

Use the official HAOS Proxmox installation procedure only after the network plan is approved (https://www.home-assistant.io/installation/proxmox/). The installer may modify storage import settings and defaults to attaching a network bridge: do not approve automatic storage changes or attach to the household LAN. Prefer a dedicated pre-existing isolated test bridge/segment with an explicit deny policy to all household address ranges, production HA and Tado, including IPv6 and multicast discovery. Allow only trusted management and narrowly required provisioning traffic. Verify enforcement at the actual routing/firewall boundary with a separate authorized synthetic test endpoint; do not rely solely on a VM name, subnet, disabled Tado integration or unsuccessful ping. Never test a physical service or pair devices. If no such segment exists, stop and request a separately reviewed network change.

### Verified archive (offline on the management workstation)

Download the two files inside the `marketplace-review-archive` artifact of the verified run (round 147: https://github.com/Andre21372/ha-heating-controller/actions/runs/49635676479). Use the actual round being evaluated, not a moving main branch. Extract only the outer GitHub artifact wrapper to an ordinary local temporary directory; do not extract the inner review ZIP into a HA config directory. Obtain its independently recorded digest and exact tested commit from TEST_STATUS.md and the CI log.

```sh
python scripts/verify_lab_review.py advanced-tado-0.1.0-dev.5-review.zip release-evidence.json --revision 078d83bdeb3564e683b54540ac7e8e3680161c71 --sha256 5499d6dcac6e1abfa24c3caf1355c3c1964138888f2aebd704584b066521a3a2
```

This check is read-only and refuses revision/hash mismatches, incomplete or altered inventory, unexpected ZIP members, unsafe paths, symlinks, credential-like files and inconsistent metadata. Expected revision and SHA must come from an independently trusted CI record (not just the downloaded JSON). CI also exercises the verifier against its freshly built archive; this is consistency evidence, not independent provenance. Passing verification never authorizes installation.

### Practice evidence sheet

Record PASS, FAIL, BLOCKED or NOT RUN, timestamp, exact artifact/revision and evidence per gate:
- L01 Proxmox capacity and verified existing HA backup; no resource pressure.
- L02 network diagram and enforcement evidence in both IPv4/IPv6; no production route, discovery, cloud or public exposure.
- L03 fresh HAOS installation on separate VM with approved isolation; no physical credentials or production restore.
- L04 review archive verification and HA version, manually install only into the identified lab, restart only lab; check panel and configuration menu.
- L05 missing Tado devices rejected; check logs and confirm no pairing or notifications requested.
- L06 uninstall only from lab, restart and verify lab clean; production remains unchanged.
- L07 nine-room synthetic HAOS UI test remains BLOCKED until supported local emulator/data adapter is reviewed; CI fixture alone is not a HAOS source.

Stop at the first failed or unverified prerequisite. Report observations rather than treating an unexecuted check as passed. After each stage record the lab's resource use and leave production heating unchanged.
