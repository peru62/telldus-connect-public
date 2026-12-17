# Telldus Connect for Home Assistant

An independent custom integration developed and maintained by Peter Rundberg for Telldus Live cloud devices and sensors, with automatic discovery, shared API rate limiting and adaptive polling.

**Version 0.9.0 — public prerelease for extended device coverage.** New device categories have automated test coverage; physical validation is pending.

## Features

- Discover TellStick gateways, on/off switches, brightness-only dimmers, directional covers, read-only binary sensors and numerical measurements using bulk cloud requests.
- Temperature, humidity and other recognized numerical measurement classes; generic fallback for unknown measurements.
- Stable identifier-based default entity IDs, with display names synchronized from Telldus.
- Prioritized device commands, shared HTTP 429 cooldown and automatic read recovery.
- Adaptive device and sensor polling, independent cached data and measurement timestamps.
- Gateway and API diagnostics, downloadable diagnostic JSON, English and Swedish setup translations.

## Requirements and installation

- Home Assistant Core 2026.12.0 or later (minimum declared version; tested on 2026.12.0).
- An active [Telldus Premium subscription](https://telldus.com/en/pages/telldus-live) and working cloud API access. Premium is required for the cloud API; the integration itself is free and open source.
- Internet connectivity.
- Four personal OAuth 1.0a credentials: public key, private key, token and token secret. Use only credentials you are authorized to use. Interactive account authorization is not yet available.
- One Telldus account/configuration entry per Home Assistant instance; multiple gateways associated with that account can be discovered.

Marketplace installation is available through the public custom repository, not a catalog listing. See [Marketplace installation and credential setup](docs/installation.md).

For manual installation:

1. Copy `custom_components/telldus_connect` into the Home Assistant configuration directory under `custom_components`.
2. Restart Home Assistant. Open Settings → Devices & services → Add integration → Telldus Connect.
3. Enter the four credentials. No configuration.yaml changes are necessary.
4. Verify devices, entities and diagnostics. Stop any competing API diagnostic clients during reliability tests.

See [installation and troubleshooting](docs/installation.md) for updates, dashboard setup and common errors. An upgrade from Telldus Connect 0.7.2 does not require deleting the configuration entry; the earlier Telldus Cloud domain rename required a fresh installation.

## Polling and responsiveness

| Data | Initial interval | Adaptive range |
|---|---:|---:|
| Switch/device states | 120 s | 60–300 s |
| Sensor measurements | 120 s | 90–300 s |
| Gateway status | 300 s | Fixed |

These are scheduling targets, not guaranteed maximum update delays. Changes made outside Home Assistant are detected by polling; the cloud may itself hold older sensor readings. Rate limiting, request duration and outages can delay updates further. Switch commands from Home Assistant receive priority without waiting for the next scheduled poll, but remain subject to API availability and cooldown. Switch and dimmer commands are FIFO, with five seconds between command completion and the next command and a ten-minute send/retry deadline. Explicit ON/OFF and brightness commands retry HTTP 429 up to three times, respecting shared cooldown and Retry-After. Cover movements and STOP have a 15-second admission-to-dispatch limit and are not replayed. STOP takes priority over queued commands and supersedes older unsent movements for that device, but cannot preempt in-flight requests or bypass cooldown and spacing. A cloud STOP is not a safety mechanism; use local controls and physical supervision. Newer requests for the same device supersede older unsent or retrying requests; superseded requests report an error. Ambiguous transport failures are not replayed. Pending commands are not persisted across restarts.

Adaptive polling and shared cooldown are automatic; learned minimum and current intervals are saved per configuration entry and restored on restart. A local 429 raises the learned minimum one 15-second step above the failed interval (capped at 300 seconds); a cautious lower-bound probe requires seven uninterrupted clean days at the learned floor. A restart resets the clean-day timer and applies a two-hour learning hold for learned boundaries. A successful cloud command is not proof of physical device operation. This is a cloud-only integration, not a local or real-time control system.

## Robust discovery

Bulk responses are normalized independently; invalid envelopes fail the refresh and identifiable malformed rows are isolated. Missing devices become unavailable rather than being automatically deleted. Known weather and power measurement aliases are classified only with compatible units; unknown measurements remain generic. Unsupported control capabilities are not exposed as switches. Ignored-device retrieval is unchanged. Diagnostics contain aggregate discovery counts, known capability categories and allowlisted measurement types/units, not raw records or arbitrary provider strings. Replace revoked credentials using Home Assistant reauthentication for the same Telldus account. Never use reauthentication to migrate to a different account.

## Before migrating

Avoid running Telldus Connect alongside the built-in Telldus Live cloud integration or other polling clients using the same account where possible, as competing requests can contribute to rate limiting. Back up Home Assistant first. The integrations use different domains and entity IDs; existing dashboards and automations may need updating. Disable the previous integration during evaluation rather than deleting it immediately.

## Documentation

- [Device coverage and validation](docs/device-coverage.md)
- [Architecture and API scheduling](docs/architecture.md)
- [Functional requirements and use cases](docs/requirements.md)
- [Changelog](CHANGELOG.md)

## Current limitations

Supported controls are on/off switches, dimmable lights with explicit on/off/dim capabilities, and covers with up/down and optional stop; binary sensors require an explicit zero-method record and recognize states 1/2 only. Covers have no physical position feedback. RGBW, thermostats, bell-only and ambiguous capabilities are not exposed as controls. Manual credential reauthentication is supported; no interactive OAuth authorization, local API, cloud push or arbitrary nonnumeric measurement support. A cloud-accepted switch command does not prove physical reception. Old sensor measurements may remain available; use the `last_reported` attribute to assess freshness. HTTP statistics and clean learning windows reset on restart; learned boundaries and current intervals persist.

## Support and privacy

Use the [distribution repository issues](https://github.com/peru62/telldus-connect-public/issues) for bug reports. Review diagnostics and logs before sharing; never include credentials, raw API payloads, device identifiers or private configuration. Credentials are stored in the Home Assistant configuration entry; protect backups and configuration access. No guarantee of uninterrupted service or suitability for safety-critical control is made.

## Status and rights

This release candidate uses manual credentials. Project-owned software is licensed under [MIT](LICENSE). The neutral cloud-sync icon is adapted from Pictogrammers Material Design Icons under Apache-2.0. See [RIGHTS.md](RIGHTS.md). No public application keys are included. Telldus and Home Assistant names identify the compatible services; no endorsement is implied.
