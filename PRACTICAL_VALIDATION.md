# Practical validation — passive Tado preview

## Entry gate
- Full regression successful on the exact candidate revision; exact combined Python statement/branch and frontend coverage gates unchanged.
- Review current source and open issues. Passing tests do not establish physical compatibility or predictive effectiveness.
- Back up existing HA configuration and integration storage. Record rollback instructions. Do not remove Tado CE, existing dashboards, automations or helpers.
- Obtain explicit approval before installing or updating a preview in production. No physical service calls or activation.

## Room-by-room procedure
1. Confirm supported local Tado source, Celsius units, valid central outdoor source, and room priority inputs. Verify source freshness and timestamps.
2. Import available local history explicitly. Repeat import to verify idempotence; verify missing history is reported as missing data, not a fault.
3. Observe real heating onset, stop, target changes, interruptions and reboots without commanding devices. Verify forecasts are frozen before the measured outcome and both forecasts refer to the same target and start.
4. Check baseline and candidate errors, signed bias, tolerance and margins on the same completed outcomes. Missing or interrupted data must not contribute.
5. Check every room separately, including rooms that lack data. Require at least 20 paired outcomes in the last 30 days and at least 10% lower mean absolute error. Numerical qualification alone is not acceptance: review underprediction, safety margin, weather-band representation, source freshness and practical behavior.
6. Confirm selected validation model and active recommendation are distinct. Baseline remains active throughout this procedure.

## Exit gate
Record actual observed results per room, evidence window, counts, errors, limitations and verdict. Distinguish PASS, FAIL, BLOCKED and INSUFFICIENT DATA. Synthetic tests are not practical evidence. No automatic promotion of weather model or physical control; a separate explicit decision is required. Roll back preview if any physical interference, storage or stability issue arises.

## Current status
Not started on production. Historical recorder analysis is exploratory, not prospective paired evidence. The 10-day recorder retention cannot recover deleted detail. No claim of practical acceptance yet.

## Round 146 — isolated rehearsal preparation
See [ISOLATED_PRACTICE_PLAN.md](ISOLATED_PRACTICE_PLAN.md) for the isolated Proxmox HAOS plan, synthetic nine-room config-flow rehearsal, strict zero-physical-service audit, no-production/no-network constraints, and criteria for a future separately approved read-only feed. Actual lab creation and practical test remain unstarted.
