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

Known gaps: original context-ID feedback is represented only by timestamp/value tests because the new controller lacks context IDs; exact blueprint mailbox/stale event and HA event semantics are not yet ported. Full HA runtime, historical chart, localization completeness, migration and real device tests remain separate gates. Do not mark the original 91 scenarios equivalent based on counts alone. Results pending until CI confirms.
