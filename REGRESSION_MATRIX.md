# Permanent regression matrix

Use PASS only for executed assertions; NOT VERIFIED for missing implementation or evidence; RISK / INSUFFICIENT DATA for absent measurement coverage, not functional defects. Historical legacy fixes and preview tests are distinct.

| Package | Scope | Current executable coverage / gap |
|---|---|---|
| REG-01 | Temperature priorities | engine and reconstructed suite |
| REG-02 | Schedule | controller, migration, browser; legacy F09/F11 equivalence open |
| REG-03 | Manual controls | controller and browser; legacy F10 equivalence open |
| REG-04 | Deadline | reconstructed suite |
| REG-05 | Window | controller and preview |
| REG-06 | Presence/vacation | priority and guard unit tests; HA wiring open |
| REG-07 | External controls | controller; live events open |
| REG-08 | Feedback | timestamp/value tests; context ID NOT VERIFIED |
| REG-09 | API | retries, cache, quota, concurrent reads, cooldown |
| REG-10 | Concurrency | mocked controller/cloud; real HA event ordering open |
| REG-11 | Restart | persisted deadline, retry, invalid state |
| REG-12 | Dashboard | preview browser; legacy F01/F02 separately verified |
| REG-13 | Graphs | legacy F03–F08 component checks; new graphs NOT VERIFIED |
| REG-14 | Heating analysis | NOT VERIFIED in new integration |
| REG-15 | Preheating | NOT VERIFIED in new integration |
| REG-16 | Desktop | Playwright preview |
| REG-17 | Mobile | Playwright preview |
| REG-18 | Languages | EN/NL fallback and RTL; complete locales and units open |
| REG-19 | Tado communication | mocked auth/cloud/local; real device integration open |
| REG-20 | Migration | pure converter, preservation and rejection; wizard open |
| REG-21 | Safety | virtual targets, invalid data, outage, persisted debit |
| REG-22 | HACS | NOT VERIFIED installation/update/removal |
| REG-23 | Notifications | NOT VERIFIED in new integration |
| REG-24 | Performance | request deduplication; memory/runtime profiling open |

F12 CI runner compatibility is enforced by executing browser installation and tests on pinned Ubuntu 24.04. Historical F01–F11 fixes are not automatically certified by testing the separate preview. Three legacy data risks remain open. No real household data or hardware commands in tests.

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
