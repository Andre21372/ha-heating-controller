# Reconstructed legacy regression catalog

Historical baseline: Heating Zone Controller v0.2.3 and External Override Controller v0.2.1, 2026-12-13, reported 91/91 passive scenarios. Exact original inputs were not retained in retrieved chat evidence. The following 91 executable cases are a reconstruction using the recorded category counts and actual controller APIs, not a verbatim recovery or proof of equivalence.

| IDs | Category | Count |
|---|---|---:|
| 001–009 | Priority | 9 |
| 010–017 | Retry validation | 8 |
| 018–023 | Deadline storage | 6 |
| 024–032 | External command history | 9 |
| 033–041 | Deadline calculation | 9 |
| 042–045 | Window safety | 4 |
| 046–053 | Feedback history | 8 |
| 054–063 | API interval | 10 |
| 064–083 | External commands and concurrency | 20 |
| 084–090 | Restart | 7 |
| 091 | Invalid counter | 1 |

Run with python -m unittest discover -s tests -v. Every ID is a separate unittest, uses fake storage and transport, and is included in existing CI. Some cases intentionally overlap existing tests. No production data or devices.

Known gaps: the original legacy context-ID behavior is not proven equivalent; later controller context-ID support and passive HA event ingestion have isolated test evidence; exact blueprint mailbox/stale event and HA event semantics are not yet ported. Full HA runtime, historical chart, localization completeness, migration and real device tests remain separate gates. Do not mark the original 91 scenarios equivalent based on counts alone. Reconstructed tests are included in the verified regression baseline; exact legacy equivalence remains unverified.

## Current verified baseline and pre-practical review (2026-12-14)
Run 49386732379 at 3f6612d6d4e74ae8ded959e995c3929d82002a53: all four jobs including full regression gate PASS; 510 distinct tests (304 Python unit, 11 Node, 67 isolated HA integration, 128 desktop/mobile browser). Combined Python 1620/1620 statements, 522/522 branches; exact frontend quality gates passed. Instrumented repeats not counted twice. 63 HA test warnings originate in dependencies; do not suppress. F24: commit 6edc184 adds real browser screenshot capture for populated historical charts and paired forecast comparison (missing evidence, measured EN and NL); review new artifacts after CI, not yet verified. F25: reconcile historical status with this baseline; older sections are snapshots, not current acceptance claims. Existing context-ID adapter and passive HA event ingestion, historical graphs, local learning archive/import and paired prediction now have isolated test evidence. Exact legacy equivalence, full localization (issue #1), live device compatibility, complete functional acceptance and practical model effectiveness remain open. No production modification, no physical commands or model activation. Next: verify full regression on updated revision, review screenshots, audit passive transport/API behavior and functional acceptance gaps before requesting any production validation.

## Current verified baseline — regression 92 (2026-12-14)
Run [49394075079](https://github.com/Andre21372/ha-heating-controller/actions/runs/49394075079), code revision 8a080ba5f4aeb17906850021d5595e4f7fffe9cc: all four jobs passed. 513 distinct tests: 307 Python, 11 Node, 67 isolated HA, 128 Chromium desktop/mobile. Combined Python 1633/1633 statements, 528/528 branches; frontend all four metrics exactly 100%. 63 HA dependency warnings retained. F26–F29 paired retention and fixture corrections passed; F24 responsive chart/table and F30 navigation in normal document flow passed automated and reported screenshot review. F32 technical battery delivery acceptance P20-09/11/12/13/14/15 passed (real phone receipt remains practical). Open: F31 independent local communication without native HomeKit Device pairing; F33 full non-destructive migration; F34 HACS install/update/remove; issue #1 localization; exact legacy equivalence. Prior sections are historical snapshots, not current status. No production changes, no physical commands, no model activation. Baseline remains active. Functional acceptance and practical release not yet granted.
