# Acceptance traceability — functional/process coverage
Baseline: GitHub Actions run 49315710816 at a8dc2a191adfbe5f2e906862712259302bd50516. All 337 distinct tests and exact Python/frontend coverage gates passed. Code coverage is not acceptance coverage. This inventory tracks 24 families; partial evidence does not imply the family passes. Stable acceptance IDs are added incrementally; preserve historical cases and three insufficient-data risks.
 
| Family | Existing evidence (partial) | Next acceptance gap |
|---|---|---|
| P01 bootstrap | HA lifecycle | failure and repeated setup end-to-end |
| P02 entry lifecycle | HA lifecycle, reload, failed unload | storage recovery and removal |
| P03 room configuration | HA config flow and discovery | complete duplicate/optional sensor/link matrix |
| P04 authorization | auth unit and cloud flow | reauthorization end-to-end |
| P05 mapping | mapping unit tests | malformed payload and live contract |
| P06 climate | HA process paths | interval/order/recovery |
| P07 sensors | HA source/cloud paths | lifecycle and cleanup |
| P08 scheduling | controller, migration, browser | DST and simultaneous changes |
| P09 override | controller, HA, browser | DST and duration across restart |
| P10 priority | engine and controller | P10-01 and P10-02 added below; HA presence/vacation/boost wiring remains NOT VERIFIED |
| P11 external | HA context feedback and pure adapter | end-to-end ordering and legacy four-entry equivalence |
| P12 reconciliation | controller persistence and retries | isolated full transport feedback loop |
| P13 cloud | cache/quota tests | restart quota persistence |
| P14 local transport | synthetic HA services | hardware verification separately authorized |
| P15 dashboard | desktop/mobile Chromium | HA frontend and other browsers |
| P16 graphs | legacy component checks only | new graph implementation NOT VERIFIED |
| P17 analytics | legacy evidence only | new implementation NOT VERIFIED |
| P18 preheating | legacy passive trial only | new implementation NOT VERIFIED |
| P19 localization | EN/NL and fallback | complete locale inventory and units |
| P20 migration | pure converter | wizard, backup and rollback |
| P21 notifications | no new implementation | battery/recovery/delivery |
| P22 HACS | repository foundation | installation/update/removal |
| P23 performance | cache/coalescing | resource and burst measurements |
| P24 security | virtual-only tests | end-to-end isolation and failure paths |

## Executable acceptance increment
| ID | Test | Expected evidence | Status |
|---|---|---|---|
| P10-01 | tests/test_priority_matrix.py::PriorityAcceptance.test_p10_01_all_priority_combinations | 96 combinations: 4 modes × 3 window states × 2³ flags; off > hold > vacation > away > boost > manual > schedule | PASS — run 49316506974 |
| P10-02 | tests/test_priority_matrix.py::PriorityAcceptance.test_p10_02_manual_deadline_priority_matrix | 96 combinations: 4 deadline states × 3 window states × 2³ flags; expired override resumes schedule unless higher priority applies | PASS — run 49316506974 |

The 192 subcases are two distinct unittest methods, not 192 additional CI tests. No percentage of functional completeness is claimed from family counts. Next verify CI and expand HA priority wiring and acceptance paths. No production changes.

P10-03, P10-04 and P11-01: tests/ha_runtime/test_priority_paths.py — real HA priority sequence, unavailable advisory flags and external override guards. NOT VERIFIED pending CI. Optional binary inputs are passive preview only; absent/unknown away, vacation or boost treated as inactive, unknown window continues to hold. This is a conservative preview design choice, not approval of live heating behavior.
