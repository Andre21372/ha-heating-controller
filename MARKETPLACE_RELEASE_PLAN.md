# Marketplace release preparation — round 145

## Proposed GitHub repository metadata (not applied)

**Description**: Advanced Tado Controller for Home Assistant — passive heating preview, schedules, room insights and local Tado v3/v3+ readouts.

**Topics**: `home-assistant`, `home-assistant-integration`, `hacs`, `tado`, `thermostat`, `heating`, `home-automation`, `home-assistant-marketplace`.

Round 144 official HACS output confirmed that the repository is public, not archived, and issues are enabled. Its current description still refers to blueprints and topics are empty. The connector does not expose repository metadata edits and the public browser is signed out. A repository administrator must apply the proposed description and topics using the About edit control, then verify the values in the next HACS output. No change to repository visibility or permissions is required.

## Candidate

- Version and proposed GitHub tag: `0.1.0-dev.5` (exact match to manifest).
- Proposed release title: Advanced Tado Controller 0.1.0-dev.5 — development preview.
- Intended prerelease only, not a stable version. [Draft release notes](RELEASE_NOTES.md).
- Minimum Home Assistant 2026.12.2. No live hardware or production authorization.
- GitHub Actions review archive includes only committed integration files, README, MIT license, Marketplace metadata and draft release notes; SHA-256 inventory and exact revision are recorded. The archive is not a published GitHub asset. Default GitHub source archive layout remains supported.
- No tag, release, draft release on GitHub, catalogue pull request or production installation is performed by CI.

## Decision gates

| Item | Status at preparation |
|---|---|
| Public repository, issues enabled, README, license, Marketplace/HA manifests and icon | Verified |
| Official HACS (five checks) and Hassfest (no invalid integrations), no ignored checks | Verified at round 144; rerun for candidate |
| Full regression and exact source coverage | Verified at round 144; rerun for candidate |
| Exact proposed tag/manifest/notes match and real Marketplace installation of unmodified review ZIP | Round 145 check |
| Accurate GitHub description and nonempty relevant topics | Pending administrator edit |
| Confirm official digest-pinned validator evidence is acceptable to catalogue maintainers | Pending |
| Isolated HA practical validation and safe removal | Pending; no live HA test performed |
| Explicit approval of candidate and public prerelease | Pending; do not publish |
| Catalogue submission | Pending; only after approval and publication prerequisites |

The official catalogue review requires the relevant repository metadata, passing HACS and Hassfest checks without ignored rules, and a published GitHub release. The catalogue is managed through the `integration` list in `hacs/default`. Do not open a submission until prerequisites and separate permission are satisfied. If a pre-release-only repository is insufficient for catalogue eligibility, obtain a maintainer decision rather than mislabeling a still-passive development build as stable.

References: [catalogue](https://contributors.home-assistant.io/marketplace/guides/catalog/), [releases](https://contributors.home-assistant.io/marketplace/guides/releases/), [repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/).

## Round 146 lab preparation
The [isolated practice plan](ISOLATED_PRACTICE_PLAN.md) defines prerequisites and an automated synthetic nine-room rehearsal, not proof of physical Tado interoperability. Repository metadata is still pending administrator action; no published release or catalogue submission.
