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
| Existing HA dashboard outdoor-temperature references | FAIL: 10 stale references (nine room information cards and one general graph) |
| Replacement outdoor sensor history | PASS: numeric history observed, 86 changes in roughly 24 hours; alternative statistics sensor agreed |
| Existing HA dashboard correction | NOT APPLIED: recursive Python transform rejected (FunctionDef forbidden) |
| 24h / 7d / 30d chart rendering and button toggles | NOT VERIFIED |

## Required regression gates
- Static syntax, manifest, configuration, translations, CI and unit tests.
- Entity existence, availability, numeric validity, units, dependencies and stale references.
- History availability for each requested period; missing data must be shown explicitly, never fabricated.
- UI: chart series toggles must show/hide actual plotted values; 24h/7d/30d; navigation; every room; mobile and desktop.
- Scheduling, manual override duration persistence, window/away logic, read-only safety, cloud quota/cache/retry behavior, restart persistence.
- Localization: supported locale inventory, keys, placeholders, fallback, RTL, regional formats and unit conversion.
- No changes to production heating as a side effect of testing; test physical-control paths using mocks until explicitly authorized.
- On failure, record evidence, correct and rerun full suite. Separate automated checks from real browser/manual verification. Never claim a pass based solely on configuration.

## Open finding: outdoor temperature
Use the current valid outdoor-temperature source discovered in the live installation. Correct the ten exact references using a targeted patch (not a blanket substring replacement), verify no stale references remain, query historical coverage, and test rendered controls. Keep private installation details out of GitHub. Preserve all unrelated dashboard configuration and retain a rollback path.
