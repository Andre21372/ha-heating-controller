# Process-path inventory and acceptance backlog

Each row identifies a required family of paths. Existing tests are partial evidence; expand into individually traced assertions and preserve these requirements for future features.

| ID | Process | Required paths | Evidence / gap |
|---|---|---|---|
| P01 | Integration bootstrap | first setup, service schemas, static paths, panel registration, repeated setup, failure | HA runtime open |
| P02 | Entry lifecycle | room/cloud setup, storage load failure, forwarding, successful/failed unload, reload, removal | HA runtime open |
| P03 | Room configuration | discovery empty/valid/disabled/foreign, duplicate, optional sensors, local-only, cloud link, unavailable account, already-used zone | pure discovery partial; flow open |
| P04 | Cloud authorization | begin success/failure, pending, slow down, timeout, denial, token persistence, refresh, reauthorization | auth unit partial; flow open |
| P05 | Home/zone mapping | malformed response, valid/empty lists, heating filter, IDs, missing zone, power bounds, open-window states | mapping tests partial |
| P06 | Climate entity | attributes, state changes, interval, removal cleanup, target, preset, HVAC mode, invalid services, refresh failure | HA runtime open |
| P07 | Sensor entity | missing/unavailable source, optional sensors, local events, hourly cloud update, absent account, error, removal | HA runtime open |
| P08 | Scheduling | normal, empty, rollover, overlap, duplicate, invalid inputs, edits/copy/cancel, concurrent save, boundaries, DST | controller/migration/browser partial |
| P09 | Manual override | next/today/custom/relative/unlimited, repeat edits, expiry, resume, off, stale requests, restart, DST | controller partial |
| P10 | Priority | all combinations of off/window/unknown/vacation/away/boost/manual/schedule and unavailable values | engine partial; HA wiring open |
| P11 | External control | stable/unstable, stale/future, own history, context IDs, thresholds, mailbox races, window/away/boost guards | controller partial; context/event semantics open |
| P12 | Reconciliation | preview, disabled, unavailable, confirmed, changed target, retry boundaries, exhaustion, failed send/save, simultaneous events | controller partial |
| P13 | Cloud reads | allowlist, cache TTL, isolation, concurrent reads, quota reserve, reset, 429, 5xx, network, restart persistence | unit partial |
| P14 | Local transport | discovery, authorization, unavailable, invalid target/action, mock send failure | unit partial; no real control |
| P15 | Dashboard | all rooms, read-only rooms, empty, unavailable, window, heat, navigation, keyboard/touch, errors, mobile layouts | preview browser partial |
| P16 | Graphs | 24h/7d/30d, source/merge, missing values, zero, step changes, toggles, zoom, stale fetch, refresh, empty history | legacy F03–F08 evidence; new feature open |
| P17 | Analytics | valid cycles, invalid/stale samples, minimum evidence, model accuracy, remaining duration, history limits | new feature open |
| P18 | Preheating | passive comparison, target arrival, insufficient evidence, cancel, no unauthorized heat | new feature open |
| P19 | Localization | all supported HA locales, key parity, placeholders, fallback, RTL, dates, number formatting, Celsius/Fahrenheit | EN/NL partial |
| P20 | Migration | inventory, conversion, gaps/overlap, extra attributes, preview/diff, backup, rollback, idempotency, no cleanup without authorization | pure converter partial |
| P21 | Notifications | low battery threshold, recovery, duplicate suppression, recipients, unavailable data, delivery failure | new feature open |
| P22 | HACS lifecycle | manifest, install/update, dependency compatibility, restart, removal, rollback | open |
| P23 | Performance | request coalescing, quota, event bursts, memory, CPU, long history, resource cleanup | request tests partial |
| P24 | Security | virtual-only targeting, no secret exposure, no external translation, invalid input, unauthorized requests, storage failure | partial |

Cross-reference historical F01–F12 and the 91 reconstructed cases in REGRESSION_CATALOG.md. Add explicit context-ID regression for all four entries, stale and invalid IDs; do not substitute timestamp/value matching as proof. Retain the three legacy data risks and reassess with actual measurements. This is a requirements inventory, not evidence that these paths pass.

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
