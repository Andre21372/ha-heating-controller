# Test status

Updated: 2026-12-14

## Recorded evidence
| Check | Result |
|---|---|
| dev.5 local Python unit suite | 46/46 passed before publication (historical result; rerun on current main) |
| dev.5 JavaScript syntax | Passed before publication |
| dev.5 GitHub import | Commit and main update confirmed; exhaustive read-back was interrupted by tool call limit |
| dev.6 translation extraction | 43 keys; extraction checks passed |
| dev.6 runtime / complete regression | Not run / not verified |
| Existing HA dashboard inventory | 36 views inspected |
| Existing HA dashboard outdoor-temperature references | PASS: all 10 stale references corrected; zero remaining on read-back |
| Replacement outdoor sensor history | PASS: numeric history observed, 86 changes in roughly 24 hours; alternative statistics sensor agreed |
| Existing HA dashboard correction | Applied using hash-guarded targeted patch; verified |
| Existing dashboard navigation | PASS: 36 unique views, 99 valid internal links; 18 swapped room-route references corrected |
| Existing dashboard entity references | PASS: 176 actual entity IDs exist; one previously counted string is a service name |
| Outdoor raw history | Available for 24h and 7d; approximately 10 days retained |
| Outdoor 30-day history | RISK / INSUFFICIENT DATA: only approximately 10 days of raw history and 10 daily statistics available |
| Outdoor raw source long-term statistics | No statistics metadata; separate statistics source exists. Validate long-period chart data-source handling |
| Heating estimates and models | RISK / INSUFFICIENT DATA pending cause validation: 23 unknown states; do not classify missing cycles alone as a defect |
| 24h / 7d / 30d chart rendering and button toggles | NOT VERIFIED |

## Classification of test outcomes
- PASS: expected behavior demonstrated with sufficient evidence.
- FAIL: reproducible functional/configuration defect, including invalid references, incorrect data handling, or available data not rendered correctly.
- RISK / INSUFFICIENT DATA: the required measurement history or valid heating cycles do not yet exist. This is not a defect or a failed test solely because data is missing. Keep the test and risk open, record observed coverage and required evidence, and reassess on every regression run until sufficient data permits a conclusive result.
- NOT VERIFIED: execution or observation was not possible; never treat this as PASS.
- Missing data must be presented truthfully; incorrect presentation or missing data caused by a confirmed software/configuration defect is still FAIL. Never fabricate history. Insufficient-data risks alone do not fail regression, but remain visible in release reporting.

## Required regression gates
- Static syntax, manifest, configuration, translations, CI and unit tests.
- Entity existence, availability, numeric validity, units, dependencies and stale references.
- History availability for each requested period; missing data must be shown explicitly, never fabricated.
- UI: chart series toggles must show/hide actual plotted values; 24h/7d/30d; navigation; every room; mobile and desktop.
- Scheduling, manual override duration persistence, window/away logic, read-only safety, cloud quota/cache/retry behavior, restart persistence.
- Localization: supported locale inventory, keys, placeholders, fallback, RTL, regional formats and unit conversion.
- No changes to production heating as a side effect of testing; test physical-control paths using mocks until explicitly authorized.
- On failure, record evidence, correct and rerun full suite. Separate automated checks from real browser/manual verification. Never claim a pass based solely on configuration.

## Open risks and checks
- R01: 30-day outdoor history coverage. Recheck at every regression run until sufficient history exists. Validate chart behavior for partial data now and full coverage when available.
- R02: Unknown heating-analysis/model values. Determine whether each is expected due to insufficient valid cycles; retain as data risk when confirmed, but classify actual logic/configuration defects as FAIL.
- Chart rendering, toggles, periods, and real browser navigation are still NOT VERIFIED. Review long-term statistics source selection independently of data coverage.

## Automated regression environment
Added Node locale tests, Playwright desktop/mobile tests using the actual preview panel with mock HA services, and GitHub Actions for Python, syntax and browser tests. See REGRESSION.md. CI run 49273787893 passed: 46 Python, 3 Node, 8 browser tests. Legacy production dashboard F01–F11 corrected with component-level evidence; full live interaction/mobile validation and transfer of all legacy regression scenarios remain open. No physical heating changes authorized.

## CI run 1
Python tests, compilation, JS syntax and Node tests passed. Browser setup failed before any browser tests ran: ubuntu-latest resolved to Ubuntu 26.04, unsupported by pinned Playwright 1.58.2. Pin runner to Ubuntu 24.04 and rerun both jobs. Run 49273659401. New outcome pending.

## Reconstructed regression suite
F12 verified resolved by CI run 49273787893 (57 tests passed). Added 91 individually named reconstructed legacy cases, grouped according to recovered historical counts. See REGRESSION_CATALOG.md for provenance, IDs and unresolved equivalence gaps. New CI result pending. Next: verify every new case, correct functional defects, rerun full suite, then implement missing context-ID and HA-runtime scenarios. No production changes.

## Expanded regression matrix
CI run 49274679623 succeeded for the reconstructed suite. Added 23 Python tests (cloud, migration, persistence) and four browser scenarios executed on both desktop and mobile, plus REGRESSION_MATRIX.md with 24 packages and explicit gaps. New CI result pending. Legacy production and new preview remain separate; no real device changes.

## Comprehensive coverage requirement
CI run 49275108132 passed both unit and browser jobs for the 179-test suite. Full functional and process-path traceability is now a release requirement; see COVERAGE_POLICY.md and PROCESS_PATHS.md. Python branch coverage collection added; baseline and enforcement pending. Next obtain coverage report, implement isolated HA runtime tests and expand uncovered paths, frontend coverage and feature requirements. No release until required paths are evidenced; insufficient-data risks remain tracked separately.

## Measured coverage baseline and next increment
CI run 49275589592: both jobs successful; combined Python statement/branch coverage 63%. Four HA lifecycle modules at 0%. Added 20 isolated path tests and interim 63% regression floor. See COVERAGE_BASELINE.md. New CI result pending. Next prioritize actual HA Core integration fixture and lifecycle tests; no release or production changes.

## HA Core runtime increment
CI run 49275821030 passed both jobs (199 tests); combined Python coverage 66%, controller 98%, mapping and local transport 100%, auth 92%. Raised interim unit floor to 66%. Added separate HA Core 2026.12.2 / Python 3.14 pytest-homeassistant job with five synthetic lifecycle tests and separate coverage report. New CI result pending; this is not yet a full lifecycle suite or combined coverage result. No production connection or real Tado calls.

## F13 — HA runtime frontend dependency
Run 49276059399: unit and browser jobs passed; all five HA tests failed at dependency setup because hass_frontend was missing. Install the exact frontend requirements from the installed HA Core manifest before running pytest. Do not mock or skip frontend setup. Correction published; full rerun pending. No production changes.

## Unified integration regression gate
Run 49276637111: unit, browser and HA Core jobs all successful; 204 distinct tests (180 Python, 3 Node, 16 browser, 5 integration). F13 verified resolved. HA-only combined statement/branch coverage 45%; unit-only 66% (different Python versions, do not add percentages). Runtime CI now reruns the unit suite on the same Python 3.14 interpreter and combines raw coverage data with integration coverage, reporting statements and branches separately. Duplicate executions are not new distinct tests. Interim combined floor 66%; full regression gate requires unit, browser and HA runtime jobs all to succeed, including failed/cancelled/skipped outcomes. New combined metric and gate execution pending. Repository branch-protection configuration has not been changed; release readiness still requires complete functional coverage, not just a green CI gate. No production changes.

## Integration process-path expansion
Added 12 real HA runtime scenarios for service roundtrip, off/resume, presets, atomic schedule rejection, override duration, sensor changes/missing source, reload, failed unload, local config flow and cloud authorization failure. 216 distinct tests planned; latest prior verified full run remains 204. Run 49277023506 browser job failed during dependency installation due to external Microsoft apt repository HTTP 403 (F14 environment failure, not a functional finding). Added bounded three-attempt install retry; no skipped tests or success masking. If persistent, diagnose dependency repository configuration. Combined coverage and new scenarios pending verification. No production changes.

## Verified run 49277264079 and cloud-path increment
All 216 distinct tests and central gate passed. Combined Python coverage 89% (575/623 statements, 188 branches total), not functional completeness. F14 browser installation succeeded on rerun; transient dependency risk remains. Reviewed 22 warnings: one HA HTTP Application inheritance deprecation, four backoff asyncio deprecations, 17 HA HTTP AppKey warnings. All originate in dependencies, not integration source; retain visibility, monitor upstream; no suppression. Added eight HA integration cases covering pending/successful OAuth, three failure paths, three zone-link choices, cloud sensor failure/recovery. 224 distinct tests planned. Raised combined coverage floor to 89% (unit-only floor stays 66%). New CI pending; remaining paths and features remain open. No production changes.

## Verified run 49277930563 and remaining statement paths
All 224 tests and central gate passed. Combined Python coverage 96% (615/623 statements, 188 branches total), config flow 98%, sensor 96%. Added six HA defensive validation/missing account scenarios and one malformed migration scenario (231 distinct tests planned). Raised combined floor to 96%. Added Node experimental unit coverage reporting for frontend JS; browser coverage and full frontend branch evidence remain open. Next verify actual results and inspect remaining branch exits (including Python-version tracing effects) without excluding real process paths. Feature completeness remains open. No production changes.

## Frontend path expansion
Run 49279641632 unit and browser jobs passed; HA runtime not yet confirmed at time of change. Node i18n baseline 100% lines, 70% branches, 83.33% functions (i18n only). Added three locale tests and six browser scenarios on both viewports: 246 distinct tests planned. Browser V8 raw coverage collected per test; source-range summary is not a branch/statement metric. Pending CI verification and remaining Python branch analysis. No production changes.

## Verified run 49279945053 and exceptional branch increment
All 246 distinct tests and central gate passed. Python 623/623 statements, combined coverage 98%, 19 partial branches. Node i18n lines/functions 100%, branches 92.59%; Chromium source-range panel 96.62%, i18n 88.37%. Added 14 exceptional-path Python cases (controller, auth, cloud and runtime) and three browser cases on each viewport (266 distinct tests planned). Raised combined floor to rounded 98%; no exclusions. Remaining branch metrics and full functional completeness pending. No production changes.

## Verified run 49280685747 and locale race hardening
Run https://github.com/Andre21372/ha-heating-controller/actions/runs/49280685747 at 00b58847640f9a64a9b2e8d5e8cda94614fda16c: PASS, 266 distinct tests (195 Python unit, 6 Node, 17 desktop, 17 mobile, 31 HA integration), all four jobs including the gate successful. Python 623/623 statements, 170/188 branches (90.43%), combined 793/811 (97.78%, rounded 98%). Remaining 18 partial branches in controller (6), auth (8), cloud (4); investigate actual exceptional exits versus interpreter tracing, without exclusions. Node i18n lines/functions 100%, branches 92.59%; Chromium source-range panel 97.86%, i18n 94.95% (not branch coverage). 31 HA dependency warnings (1 HTTP inheritance, 4 backoff deprecations, 26 AppKey); monitor, no suppression. Static review found obsolete regional fallback requests after locale switching and inherited prototype keys returned as translations. Added guards and three permanent Node tests for stale requests, unknown prototype keys and regional bundled overlay. New total planned: 269; NOT VERIFIED until new CI completes. All earlier tests retained. Next inspect remaining Python arcs and JS branches, then locale inventory and missing features per roadmap. Issue #1 remains open; historical data risks and exact legacy equivalence remain unresolved. No production changes.

## Verified run 49281225070 and quota/locale increment
All 269 distinct tests and central gate PASS at 863fcbdff461dd2fcf1ae30e9d7ca00b54697919 (195 Python, 9 Node, 34 browser, 31 HA integration). Python 623/623 statements, 170/188 branches (90.43%), combined 97.78%. Node i18n lines/functions 100%, branches 91.18% (down from 92.59% after adding defensive branches); Chromium panel 97.86%, i18n 94.51%. 31 upstream warnings retained. Static finding: server reset time was ignored when remaining quota was positive but at/below reserve, causing unnecessary unavailability until local daily reset. Honor reported reset for positive quota too; add deterministic boundary regression. Locale dictionary lookup now uses null-prototype bundled map; remove redundant English lookup (all message maps already include EN), redundant empty canonical-locale fallback and candidate regex (canonical locale validation precedes candidate construction). Add two tests for malformed regional response and stale final failure. New planned total 272, NOT VERIFIED pending CI. No prior tests removed; no coverage exclusions; branch denominator changes must be reported. Next verify CI and remaining Python arcs, then functional roadmap. No production changes.

## Verified run 49281622818 and context-feedback foundation
All 272 tests and central gate PASS at 17c8ca8428e0ecf1a279fcbb593a1fa85b004358: 196 Python, 11 Node, 34 browser, 31 HA integration. Python 623/623 lines, 170/188 branches (90.43%), combined 97.78%. Node i18n 100% lines/functions/branches; Chromium panel 97.86%, i18n 95.35%. Add blocking 100% coverage thresholds specifically for i18n in Node CI (not the whole dashboard). Implement optional contextual transport in pure RoomController: unique command ID persisted before send, bounded 180-second/eight-entry context history, direct and parent ID feedback suppression, retaining legacy two-argument transport and timestamp/value protection. Eight isolated regression scenarios cover direct/parent feedback, reload, unrelated/expired context, failed send/storage and passive preview. This is a foundation only: HA event/context transport wiring and exact legacy four-entry equivalence remain NOT VERIFIED. No production activation. Planned total 280 tests; new CI pending. Remaining Python arcs, dashboard instrumentation, localization inventory and graphs/analytics/preheating still open. No exclusions or deleted tests.

## Verified run 49282171489 and HA service context adapter
All 280 tests and gate PASS at 3e1a1a63efaa2504af55dfbbf458cf3ad8377682. Python 633/633 statements, 175/194 branches (90.21%), combined 808/827 (97.70%, rounded 98%); 19 partial branches. Node i18n 100% across metrics, browser panel 97.86%, i18n 95.35%. Added optional HA Context propagation to LocalTransport without enabling it or changing legacy calls. Added persisted context validation, concurrent command uniqueness/bounded history tests, and three real HA synthetic service scenarios (heat, off, disabled). Planned 285 tests, NOT VERIFIED pending CI. External HA event ingestion remains open; preview remains physically incapable of sending commands. No production changes. Next verify CI, then implement isolated external-event ingestion and remaining coverage paths.

## Verified run 49282753058 and passive external event ingestion
All 285 tests and full gate PASS at 578d2e1c3cebbf8deb133ce59b4f338535f4d8d3: 206 Python, 11 Node, 34 browser, 34 HA. Python 642/642 statements, 183/202 branches (90.59%), combined 825/844 (97.75%, rounded 98%). Node i18n 100%. Browser installation required two retries before success; 31 dependency warnings retained. External source setpoint changes now update virtual preview through existing controller guards and HA context/parent IDs; periodic readings, reconnects, unchanged targets and invalid setpoints do not become overrides. Repeated external adjustments preserve active override expiry. Five synthetic HA integration tests added, planned total 290, NOT VERIFIED pending CI. No hardware writes or production changes. Remaining: full end-to-end context tests, coverage paths, localization and analytics roadmap.

## Failed run 49283578287: unit coverage gate correction
At 07ee589a9458088c01982d5f0b723f5911c10a5e, 206 Python tests, 39 HA tests and 34 browser tests passed. Standalone unit coverage 65% failed unchanged 66% threshold, so Node tests were skipped and central gate FAILED. Combined Python 656/656 statements, 191/210 branches (90.95%), 847/866 (97.81%, rounded 98%); 36 HA/dependency warnings. Extract external event recognition into a pure adapter with six isolated unit tests; preserve HA integration tests and both existing coverage thresholds. Also reject missing/invalid previous setpoints to avoid treating initial valid readings as manual changes. No exclusions or deleted tests. Planned 296 distinct tests; NOT VERIFIED until full CI completes. Production untouched.

## Verified run 49283948669; decision-arc remediation
All 296 tests and gate PASS at 241a6947a85f15e57e889910f2e30d77c00c537d. Python 662/662 statements, 189/208 branches (90.87%), combined 851/870 (97.82%); standalone unit 67%, i18n 100%, Chromium panel 97.86%, i18n 95.35%; 36 warnings. Remaining arcs are controller 110,119,129,130,132,141,148 -> exit; auth 9->11 and 31,48,49,65,66,67,70 -> exit; cloud 7->9 and 29,32,34 -> exit. Existing tests already exercise many of these outcomes; compact one-line conditional returns/raises and exception class declarations can produce ambiguous coverage arcs. Expand these into distinct executable lines, without exclusions or lowered thresholds. Add nine independent boundary regression tests covering custom duration, mode rejection, external tolerance/history, preview, retry, authorization polling, token expiry, and cloud path/cache/reserve. Planned total 305 tests; actual new coverage and arc closure NOT VERIFIED pending CI. No production changes.

## Verified run 49284430095 — 100% Python coverage milestone
All 305 distinct tests and central gate PASS at 8869c32a9cc5eb08f26abff5ced3163028561541: 221 Python, 11 Node, 34 Chromium, 39 HA integration. Combined Python 679/679 statements and 204/204 branches, 883/883 combined (100%); zero missing branches. Prior 19 missing arcs resolved by explicit control-flow formatting and independent boundary regression tests; measured branch denominator changed from 208 to 204, no coverage exclusions or removed tests. Unit-only Python 69% (different interpreter/HA modules not imported), 36 dependency warnings retained. Node i18n 100%. Ratchet combined Python gate to 100%, with exact independent line and branch assertions (no rounding loophole). Gate change pending CI; same 305 tests retained. This is coverage of implemented Python, not complete product or process-path coverage. Next dashboard instrumentation and outstanding roadmap features; no production changes.

## Verified run 49284969489; dashboard coverage increment
All 305 tests and exact 100% combined Python gate passed at 848be03b345d1c6055790e6a74d65c9a1feb1dce. Added five browser scenarios (ten viewport executions): concurrent request guard, missing readings/legacy locale fallback, blank time rejection, full day capacity, non-Error service failure. Add line-addressable V8 uncovered-range diagnostics as JSON artifact and CI log; source-range metric remains distinct from statement/branch coverage. Planned total 315 tests, NOT VERIFIED pending CI. No production changes, no tests removed, no thresholds lowered. Next inspect gap report and implement precise frontend branch instrumentation.

## Verified run 49285299772; browser gap scenarios
All 315 distinct tests PASS at 381e8efaff9010526f2fd6b0bfe7dfff68ab2ceb: 221 Python, 11 Node, 44 Chromium, 39 HA. Exact combined Python 679/679 statements and 204/204 branches (100%), unit-only 69%, 36 warnings. Chromium panel source-range 98.61%, i18n 95.35%; gap diagnostics identified panel lines 8,20,21,24,29,32,33,36,44,48 and i18n 94,96,98,105,106. Add five browser scenarios (ten viewport executions) for uninitialized panel/default locale, missing readout and action labels, invalid schedule boundaries, regional translations/invalid locale, and malformed/stale translation requests. Planned 325 tests; NOT VERIFIED pending CI. Source-range coverage is not branch coverage; precise frontend instrumentation remains open. No production changes or lowered gates.

## Verified run 49293412792; exact frontend coverage instrumentation
All 325 distinct tests and central gate PASS at e2a6cc75fa39aa0216624d6e543489c390635435: 221 Python, 11 Node, 54 Chromium, 39 HA. Python 679/679 statements, 204/204 branches (100%); 36 warnings retained. Chromium source-range panel 99.91%, i18n 99.66%. Remaining raw offsets: panel lines 20,21,48; i18n 94,96,105. Introduce pinned Istanbul tooling and separate instrumented Chromium execution of the same suite, preserving original V8 evidence and uninstrumented browser run. Generate exact statements/lines/functions/branches, branch location diagnostics, JSON and HTML artifacts. No additional distinct tests counted for duplicated execution. Baseline NOT VERIFIED pending CI; raise frontend gates only after actual measured baseline and remediation. No production code, existing tests or thresholds removed or changed.

## Verified run 49294694255; instrumented branch remediation
All 325 distinct tests PASS at c068b3cd106c7d6f530ff2c23a18a756b8e76cd4, including repeated instrumented browser suite. Python 679/679 statements and 204/204 branches (100%). Istanbul browser baseline: panel 228/228 statements, 51/51 lines, 57/57 functions, 98/102 branches (96.07%); i18n 34/35 statements, 16/16 lines, 5/6 functions, 22/26 branches (84.61%). V8 source range panel 99.91%, i18n 99.66%. Add four browser scenarios (eight viewport executions) for default translator callback/unknown key, superseded failed regional request, draft/busy state updates, sensor-only view/duplicate registration. Improve missing-branch diagnostics with decision location and arm ID even when implicit else location is absent. Planned 333 distinct tests; coverage closure NOT VERIFIED pending CI. No production changes or lowered gates.

## Verified run 49311621481; final two frontend decision arms
All 333 distinct tests and central gate PASS at 2eb9da92b6d499eb0faaaf17d0418df1119578ae: 221 Python, 11 Node, 62 Chromium, 39 HA. Instrumented Chromium repeats the browser suite without inflating distinct count. Python 679/679 statements, 204/204 branches (100%); 36 warnings. Istanbul panel 228/228 statements, 51/51 lines, 57/57 functions, 101/102 branches (99.01%); i18n 35/35 statements, 16/16 lines, 6/6 functions, 25/26 branches (96.15%). Six of eight missing arms resolved. V8 panel 99.91%, i18n 100%. Add two browser tests on both viewports for panel missing temperature during override duration application (line 48 nullish fallback) and i18n final failed request superseded by newer locale (line 109 false notification guard). Planned 337 distinct tests, NOT VERIFIED pending CI. Next verify exact Istanbul counters and enforce 100% frontend gate if achieved; source-range is separately reported. No production changes, no tests removed, no thresholds lowered.

## Verified run 49313261675 — exact frontend coverage milestone
All 337 distinct tests and central gate PASS at fdc2be77dc4535862f437133fec1258bd64f6bae: 221 Python, 11 Node, 66 Chromium, 39 HA. Instrumented Chromium repeat also 66/66, not additional distinct tests. Python 679/679 statements, 204/204 branches; dashboard Istanbul 228/228 statements, 51/51 lines, 57/57 functions, 102/102 branches; i18n Istanbul 35/35 statements, 16/16 lines, 6/6 functions, 26/26 branches. All exact metrics 100%; previous two missing arms closed. V8 raw source-range panel 99.95%, i18n 100%, separately reported (includes non-executable source units). 36 warnings retained. Enforce exact per-module frontend counters for all four metrics, rejecting zero denominators and missing modules, after writing reports. New gate pending CI; 337 distinct tests retained. This is coverage of implemented source, not full product/process-path coverage. Next map outstanding requirements to executable acceptance scenarios, then implement remaining roadmap features while preserving both 100% gates. No production changes, exclusions or deleted tests.

## Verified run 49315710816; functional acceptance increment
All 337 tests and both exact 100% code coverage gates PASS at a8dc2a191adfbe5f2e906862712259302bd50516. Python 679/679 statements, 204/204 branches; dashboard and i18n all four Istanbul metrics 100%. 36 warnings retained. Added ACCEPTANCE_TRACEABILITY.md with all 24 process families and explicit remaining gaps; added two permanent unit acceptance methods P10-01/P10-02 containing 192 priority/deadline combinations. Planned 339 distinct tests; NOT VERIFIED pending CI. HA presence/vacation/boost wiring and other unfinished features remain open. No source behavior or production changes, no tests removed, no thresholds lowered.
