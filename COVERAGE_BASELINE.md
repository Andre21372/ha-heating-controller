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

## HA Core runtime increment
CI run 49275821030 passed both jobs (199 tests); combined Python coverage 66%, controller 98%, mapping and local transport 100%, auth 92%. Raised interim unit floor to 66%. Added separate HA Core 2026.12.2 / Python 3.14 pytest-homeassistant job with five synthetic lifecycle tests and separate coverage report. New CI result pending; this is not yet a full lifecycle suite or combined coverage result. No production connection or real Tado calls.

## Unified integration regression gate
Run 49276637111: unit, browser and HA Core jobs all successful; 204 distinct tests (180 Python, 3 Node, 16 browser, 5 integration). F13 verified resolved. HA-only combined statement/branch coverage 45%; unit-only 66% (different Python versions, do not add percentages). Runtime CI now reruns the unit suite on the same Python 3.14 interpreter and combines raw coverage data with integration coverage, reporting statements and branches separately. Duplicate executions are not new distinct tests. Interim combined floor 66%; full regression gate requires unit, browser and HA runtime jobs all to succeed, including failed/cancelled/skipped outcomes. New combined metric and gate execution pending. Repository branch-protection configuration has not been changed; release readiness still requires complete functional coverage, not just a green CI gate. No production changes.

## Verified run 49277264079 and cloud-path increment
All 216 distinct tests and central gate passed. Combined Python coverage 89% (575/623 statements, 188 branches total), not functional completeness. F14 browser installation succeeded on rerun; transient dependency risk remains. Reviewed 22 warnings: one HA HTTP Application inheritance deprecation, four backoff asyncio deprecations, 17 HA HTTP AppKey warnings. All originate in dependencies, not integration source; retain visibility, monitor upstream; no suppression. Added eight HA integration cases covering pending/successful OAuth, three failure paths, three zone-link choices, cloud sensor failure/recovery. 224 distinct tests planned. Raised combined coverage floor to 89% (unit-only floor stays 66%). New CI pending; remaining paths and features remain open. No production changes.

## Verified run 49277930563 and remaining statement paths
All 224 tests and central gate passed. Combined Python coverage 96% (615/623 statements, 188 branches total), config flow 98%, sensor 96%. Added six HA defensive validation/missing account scenarios and one malformed migration scenario (231 distinct tests planned). Raised combined floor to 96%. Added Node experimental unit coverage reporting for frontend JS; browser coverage and full frontend branch evidence remain open. Next verify actual results and inspect remaining branch exits (including Python-version tracing effects) without excluding real process paths. Feature completeness remains open. No production changes.

## Verified run 49279945053 and exceptional branch increment
All 246 distinct tests and central gate passed. Python 623/623 statements, combined coverage 98%, 19 partial branches. Node i18n lines/functions 100%, branches 92.59%; Chromium source-range panel 96.62%, i18n 88.37%. Added 14 exceptional-path Python cases (controller, auth, cloud and runtime) and three browser cases on each viewport (266 distinct tests planned). Raised combined floor to rounded 98%; no exclusions. Remaining branch metrics and full functional completeness pending. No production changes.
