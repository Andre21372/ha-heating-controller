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
