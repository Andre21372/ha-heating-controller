# Mandatory comprehensive regression policy

Release objective: 100% traceability of supported functionality and process paths, including success, rejection, boundaries, timeout, failure, recovery, cancellation, restart, concurrency and safety. Measure statement and branch coverage independently; 100% code coverage alone does not demonstrate functional completeness. Infinite input combinations cannot be exhaustively enumerated: use equivalence classes, boundary analysis and state transitions. No test-count target substitutes for coverage.

## Gates
1. Every requirement and historical defect maps to stable executable scenario IDs, with expected outcome, environment and evidence. A missing feature or test remains NOT VERIFIED, not PASS.
2. Python statement and branch coverage measured in CI, including unimported production modules. No exclusion of HA lifecycle modules simply because fixtures are missing. Report actual coverage before enabling a blocking 100% target; require explicit documented justification for genuinely unreachable branches.
3. Frontend coverage must include interaction and branch evidence, not just syntax and screenshots. Test Chromium desktop/mobile first, then other supported browser engines and HA frontend integration.
4. Integration tests run against a pinned supported HA Core environment with synthetic registry, events, services and storage. No production credentials, devices or requests. Test setup/unload, config flow, entity lifecycle, permissions, service schemas, failed initialization and recovery.
5. State-transition paths include schedule/manual/off, finite/unlimited overrides, expired deadline, external change, window, absence, vacation, restart, failed persistence and simultaneous events. Test ordering and idempotence.
6. Tado transport paths include authentication pending/denied/expired, refresh rotation/failure, rate limit/cooldown/reset, cache and concurrency, invalid payloads, unavailable devices and authorization. Hardware smoke tests only with separately authorized isolated equipment.
7. For planned features not yet implemented (graphs, analytics, preheating, complete localization, migration wizard, notifications, HACS lifecycle), keep requirements and acceptance scenarios open; do not simulate success with placeholders.
8. All functional failures block release. Insufficient measurement history is a tracked risk, not a defect solely because data is absent. Synthetic datasets must still verify algorithm behavior and partial/empty display. Real data risks remain open until sufficient observations.
9. On every fix, add a reproducer and rerun full suite. Record run URL, commit, test counts, branch/statement metrics and residual gaps. Existing legacy dashboard validation and new preview validation are separate.

Current implementation: Python coverage measurement added to CI; enforcement and frontend coverage measurement pending actual baseline. Full release gate remains open. See PROCESS_PATHS.md and REGRESSION_MATRIX.md. No claim of full coverage yet.
