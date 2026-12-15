# Advanced Tado Controller 0.1.0-dev.5

**Draft for review — NOT PUBLISHED.** Proposed tag: `0.1.0-dev.5`. Mark as a pre-release if and only if publication is explicitly approved. This is a development preview, not a production heating controller.

## Before installing

- Tested Home Assistant Core: 2026.12.2; minimum advertised version: 2026.12.2. Later versions are not certified by that test alone.
- Use an isolated Home Assistant environment for evaluation; do not restore production credentials or activate a second controller for the same bridge.
- Keep existing thermostats, Tado CE, HomeKit pairings, helpers, dashboards and automations unchanged. Do not unpair a bridge.
- Physical heating control is disabled. Schedule, temperature and override operations apply to virtual preview entities. Optional cloud authorization performs real read requests and consumes quota; optional notification setup can send real notifications. Do not enable either in isolated tests with production accounts.

## What is included

- Independent virtual heating room controls with weekly schedules, grouped days, timed overrides and passive priority handling.
- Room readouts, history graphs and explicitly requested weather-history import; durable learning and paired forecasts in passive mode.
- Optional local bridge discovery and explicitly authorized read-only credential verification, with private HA storage; no automatic pairing, device commands or credential export.
- Home Assistant Marketplace package, configuration flow, EN/NL labels, responsive dashboard, original provisional integration icon, and battery monitoring options.

## Verification and limitations

Round 144: 593 distinct automated tests, nine auxiliary checks, exact combined Python and instrumented frontend coverage of 100%, and both digest-pinned official publication validators passed. See [TEST_STATUS.md](https://github.com/Andre21372/ha-heating-controller/blob/main/TEST_STATUS.md) for subsequent exact revision evidence. The latest candidate must pass both workflows before any release decision.

Physical Tado interoperability, full production bootstrap/migration, live catalogue acceptance, notification delivery to real phones and the practical predictive benefit are not established. Insufficient measurement history is not fabricated. No claim of support for Tado X or other brands.

## Removal and rollback

In a disposable HA instance, remove the preview config entries before uninstalling the integration via Marketplace; follow any required restart prompt. Keep unrelated configuration and storage untouched. Do not remove Tado CE or modify production to perform this test. If testing outside an isolated instance is ever approved, take a complete backup and document rollback before starting.
