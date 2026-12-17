# Changelog

## 1.0.0 — First stable release

- Promote the v0.9.0 integration to the first stable release, with no runtime behavior changes.
- Update public installation and release documentation.
- Retain manual credential authentication, adaptive polling, existing entity identities and documented device coverage limitations.
- Automated validation covers extended device categories; real-hardware verification remains pending for those categories.

## 0.9.0 — Stage 7.6 extended device coverage prerelease

- Capability-based discovery of brightness-only lights, directional covers and generic read-only binary sensors using existing bulk polling.
- Strict brightness/state validation, optional stop support, no inferred physical cover position.
- Extend explicit HTTP 429 retry/supersession to dim commands; short-lived non-replayed cover commands, prioritized STOP without bypassing cooldown.
- Decode low/OK battery diagnostics when known; do not infer percentages from battery sentinel codes.
- Rain total statistics, UV index measurement classification and compatible km/h wind units; preserve existing numeric fallback and entity identity.
- Add mixed-inventory, scheduler and Home Assistant runtime fixtures. Physical validation of new hardware is pending.
- Authentication, regular polling endpoints and adaptive learning unchanged.

## 0.8.4 — Production hardening prerelease
- FIFO switch scheduling, five-second command spacing, ten-minute deadline, bounded explicit HTTP 429 retries and supersession of pending commands.
- Persistent adaptive polling boundaries, with cautious re-probing after seven clean days.
- Bulk response normalization, malformed-record isolation, extended measurement classification and conservative device capabilities.
- Dynamic gateway relationship repair, manual credential reauthentication, cancellation on unload and privacy-safe aggregate discovery diagnostics.
- Automated standalone and Home Assistant runtime tests, synthetic normalization stress tests and initial live acceptance on HA 2026.12.0. Extended live reliability and fresh-install verification remain pending.
- Manual authorized personal credentials only; interactive OAuth and public application credentials are not included.

## 0.8.1 — Marketplace branding correction
- Add neutral Material Design cloud-sync icons (256 and 512 pixels) with license attribution.
- No Python runtime changes.

## 0.8.0 — Initial distribution candidate
- Clarify Premium subscription, adaptive polling, command behavior, migration and privacy requirements.
- Independent distribution repository with clean history, MIT license, anonymized tests and default integration branding.
- Manual OAuth credentials; runtime behavior unchanged from 0.7.2.

## 0.7.4 — Final publication preparation
- Sort manifest keys as required by hassfest.
- Remove third-party brand artwork; use Home Assistant's default integration presentation.
- Run HACS validation on public repositories only; keep hassfest and metadata checks active.
- No Python runtime changes. 

## 0.7.3 — Marketplace preparation
- Add repository metadata and conservative Home Assistant compatibility floor (2026.12.0).
- Document custom repository installation, manual credentials and reviewer testing.
- Prepare HACS/Marketplace validation and publication gates.
- No changes to Python runtime, authentication, polling, entity IDs or device behavior.

## 0.7.2 — Telldus Connect
- Rename the product, integration domain, entity prefixes, solution, workspace and documentation.
- Fresh installation required for this development rename; adaptive polling and API behavior unchanged.

## 0.7.1 — Development preview
- Adaptive polling for device and sensor lists; gateway interval unchanged.
- HTTP 429-aware learning and diagnostic interval history.
- Long-term HA testing in progress.

## 0.6.8
- Remove the integration prefix from physical device display names.

## 0.6.7
- Cloud-ID-based default entity IDs; synchronize provider names while preserving user overrides.
- Updated dashboard references.

## 0.6.6
- Integration-prefixed default entity IDs and centralized naming.

## 0.6.5 / 0.6.4 / 0.6.3
- Restore native switch icons (0.6.5), simplify icons (0.6.4), branding and dashboard (0.6.3).

## 0.6.2
- Replace deprecated via_device with via_device_id.

## 0.6.1
- Diagnostic entities, redacted export and deployment script.

## 0.5.1
- Correct config-flow read response validation.

## 0.5.0
- First Python integration: manual OAuth credentials, switches, sensors, bulk polling and cooldown.

Earlier entries describe development deliveries, not public GitHub releases.
