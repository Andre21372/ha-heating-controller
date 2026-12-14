# First measured Python coverage baseline

CI run 49275589592, commit c553048: 160 Python tests, 3 Node tests, both browser and unit jobs successful. Coverage.py combined statement/branch metric 63% (390 of 627 statements executed; 188 branches total). This is not a functional coverage percentage.

| Module | Combined coverage |
|---|---:|
| Integration bootstrap | 0% |
| Climate | 0% |
| Config flow | 0% |
| Sensor | 0% |
| Controller | 94% |
| Engine | 100% |
| Mapping | 82% |
| Migration | 96% |
| Preview | 100% |
| Runtime | 98% |
| Auth | 85% |
| Cloud | 97% |
| Local | 90% |

Added 20 isolated scenarios for missing mapping, migration, controller, auth and transport paths. Set interim CI floor at measured 63%, not a release target. Next obtain new report, prioritize real HA lifecycle tests for the four untested modules, then ratchet coverage upward. No exclusion or fake coverage for unimplemented functionality. Browser code coverage and full requirements traceability remain open.
