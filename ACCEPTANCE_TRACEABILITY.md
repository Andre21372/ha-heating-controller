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

P10-03, P10-04 and P11-01: tests/ha_runtime/test_priority_paths.py — real HA priority sequence, unavailable advisory flags and external override guards. PASS — run 49317336967. Optional binary inputs are passive preview only; absent/unknown away, vacation or boost treated as inactive, unknown window continues to hold. This is a conservative preview design choice, not approval of live heating behavior.

## Verified run 49317336967; schedule and temporal acceptance increment
All 342 distinct tests and exact code gates PASS at ffdaba548a7e07dbf17d95c48fd4652f265efca4: 223 Python, 11 Node, 66 Chromium, 42 HA. Python 688/688 statements, 206/206 branches; both Istanbul modules all four metrics 100%; 39 HA dependency warnings retained. P10-03/P10-04/P11-01 passed. Added five permanent methods in tests/test_time_acceptance.py: full week at every five-minute point (2016 subcases), sparse rollover, relative durations crossing spring/autumn DST with reload and repeat edits, 23/25-hour end-of-day expiration, unlimited duration across DST/week. Planned 347 distinct tests; NOT VERIFIED pending CI. These tests do not resolve ambiguous/nonexistent scheduled wall times or concurrent editing semantics; those require explicit policy and further tests. No production changes, no deleted tests or lowered gates.

## Verified run 49320693904; end-to-end feedback and concurrency acceptance
All 347 distinct tests PASS at b775120df0e6d78be32693ac23a10977f5eadbdd: 228 Python, 11 Node, 66 Chromium, 42 HA. Python 688/688 statements, 206/206 branches; both Istanbul modules exact 100% in all metrics; 39 dependency warnings. P08-01/P08-02/P09-01/P09-02/P09-03 verified PASS. Add P12-01 direct and child context synthetic real HA service/event feedback loops, deliberately mismatched feedback temperature, and unrelated external override acceptance. Add P11-02 delayed-event rejection, P12-02 32 concurrent reconciliations with one persisted command, P12-03 reload/retry/context/confirmation. Planned 352 distinct tests, NOT VERIFIED pending CI. No real device calls: only synthetic service handlers in isolated HA tests. No production changes or lowered coverage gates. DST ambiguous/nonexistent scheduled wall-time policy remains open.

## Verified run 49321639825; ambiguous and nonexistent schedule times
All 352 distinct tests and exact code gates PASS at 6fd5f203c0d548b803b5e452960389b194c43851: 231 Python, 11 Node, 66 Chromium, 44 HA. Python 688/688 statements, 206/206 branches; both Istanbul modules exact 100% in all metrics; 39 dependency warnings. P11-02 and P12-01/02/03 verified PASS, synthetic service/event context loops included. Address static DST findings: compare actual timestamps rather than repeated wall-clock values; select first occurrence of ambiguous scheduled times, do not replay already executed blocks on clock reversal; nonexistent start times take effect at first valid local minute, latest scheduled wall block wins on collision. Preserve existing end-of-day override semantics. These are explicit preview design choices pending acceptance, not live control authorization. Four tests P08-03/04 and P09-04/05 added for spring/autumn boundaries and next-block override expiry. Planned 356 distinct tests, NOT VERIFIED pending CI. No production changes, no tests removed, no lowered gates.

## Verified run 49325335288; historical data foundation P16
All 356 distinct tests PASS at 12f32519b5fddd0b51d13d7b061486ff77e6ade3: 235 Python, 11 Node, 66 Chromium, 44 HA. Python 705/705 statements and 212/212 branches; exact frontend gates 100%; 39 dependency warnings. DST tests P08-03/04 and P09-04/05 PASS. Add isolated history normalization module and five acceptance tests P16-01–05: 24h/7d/30d elapsed ranges, numeric/bounded readings, explicit null gaps, zero heat demand preservation, timestamp ordering/deduplication, last known state at left boundary, missing/invalid interval. Duplicate timestamps use last input row; carry-forward only from recorded state, not synthetic zero; no interpolation. This is data foundation, not a recorder integration or rendered graph. Planned 361 distinct tests; NOT VERIFIED pending CI. Next connect authorized HA recorder reads for preview sensor history and render graphs with period/toggle controls, test missing/empty history and stale responses. No production changes, no tests removed, no lowered gates.

## Verified run 49326683696; recorder history API increment
All 361 distinct tests PASS at 34fe98e24b02157b75dd4f4753671aa0a7f639f6: 240 Python, 11 Node, 66 Chromium, 44 HA. Python 740/740 statements, 230/230 branches; exact frontend coverage 100%; 39 dependency warnings. P16-01–05 PASS. Add admin-only websocket command advanced_tado/history, restricted to current registered advanced_tado preview sensor entities, fixed 24h/7d/30d periods, recorder executor read, normalized samples, empty history and generic outage error. Recorder is read-only and optional at runtime; unavailable recorder is an explicit error. Add five HA test executions P16-06–08 for all periods, zero readings, empty/failing recorder and invalid/foreign entities. Planned 366 distinct tests; NOT VERIFIED pending CI. Recorder queries mocked at executor boundary; actual database integration and non-admin denial need separate acceptance tests. No dashboard rendering yet, no production changes or lowered gates.

## Verified run 49328707135; initial historical graphs
All 366 distinct tests PASS at e6ccc24f9b93dcc9501e4a1bf2b9bf1f3087a971: 240 Python, 11 Node, 66 Chromium, 49 HA. Python 770/770 statements, 232/232 branches; history API 28/28 statements and 2/2 branches; exact frontend coverage 100%; 46 warnings retained. P16-06–08 PASS at mocked recorder executor boundary. Add initial room history section with 24h/7d/30d selection, manual refresh, localized EN/NL loading/empty/error states, four responsive SVG step-series for measured temperature, actual target, humidity and heat percentage; gaps break paths, zero remains valid, stale responses invalidated. Graphs load on explicit selection only, not every HA update. Three browser scenarios across two viewports (six executions), planned 372 distinct tests, NOT VERIFIED pending CI. Fixed chart axes and step rendering are initial design choices; toggles, zoom, full locale/units, exact raw chart integrity and real Recorder database/non-admin tests remain open. No production changes, no lowered gates.

## Verified run 49329663893; interactive history increment
All 372 distinct tests PASS at 19c5af77554683f7693d49df33770659b15f1ec4: 240 Python, 11 Node, 72 Chromium, 49 HA. Python 770/770 statements, 232/232 branches; panel Istanbul 305/305 statements, 102/102 lines, 62/62 functions, 128/128 branches; i18n all exact metrics 100%; 46 warnings retained. Initial historical graph scenarios PASS. Add per-metric clickable visibility toggles and bounded 1x/2x/4x/8x zoom anchored to latest period endpoint, zoom reset, local redraw without Recorder refetch, and carry-in recorded state on zoom boundary. Add one browser scenario executed on both viewports. Planned 374 distinct tests, NOT VERIFIED pending CI. Zoom anchoring and reset on refresh/room exit are design choices; free panning, real Recorder database and non-admin tests remain open. No production changes or lowered coverage gates.

## Verified run 49331267929; passive heating analysis foundation P17
All 374 distinct tests PASS at 93c4e28c3f939f6d745e27376216a23d4594166a: 240 Python, 11 Node, 74 Chromium, 49 HA. Python 770/770 statements and 232/232 branches; panel Istanbul 336/336 statements, 118/118 lines, 68/68 functions, 138/138 branches; i18n all exact metrics 100%. 46 warnings retained. Interactive history tests PASS. Add pure passive analytics.py and five acceptance methods P17-01–05: recognize complete observed zero-to-positive-to-zero heat-demand cycles, reject gaps, partial cycles, target changes, duplicate/nonmonotonic timestamps, missing readings, short cycles or negligible gain; derive median warming rate and estimate duration only with at least three completed cycles. Initial design thresholds: max 15-minute sample gap, min 10-minute cycle, min 0.3°C gain, three valid cycles. These are conservative prototype assumptions, not empirically calibrated accuracy or live control approval; hourly cloud heat samples may yield insufficient evidence and need a better observation source. Planned 379 distinct tests; NOT VERIFIED pending CI. Dashboard/API integration, prediction error, confidence and passive preheating remain open. No production changes, no lowered gates.

## Verified run 49331926563; chronological prediction validation
All 379 distinct tests PASS at 92988f98edb82c525547c82cc087b7c89a185e78: 245 Python, 11 Node, 74 Chromium, 49 HA. Python 823/823 statements, 252/252 branches; analytics 53/53 statements and 20/20 branches; all exact frontend gates 100%; 46 warnings retained. P17-01–05 PASS. Add chronological backtesting with only previously completed non-overlapping training cycles, latest 20 validation observations, signed error, absolute error, mean absolute error and bias. Four acceptance methods P17-06–09 exercise temporal ordering/no future leakage, overlap rejection, retention and minimum evidence. Backtest predicts duration for observed temperature gain, not independently verified time to desired target; no calibrated confidence probability is claimed. Twenty results are reconstructed from available history, not separately persisted. Planned 383 distinct tests; NOT VERIFIED pending CI. Dashboard/API integration, real observation quality and passive preheating remain open. No production changes, no removed tests or lowered gates.
