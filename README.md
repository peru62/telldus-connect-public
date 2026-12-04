# Telldus Connect for Home Assistant

An independent custom integration developed and maintained by Peter Rundberg for Telldus Live cloud devices and sensors, with automatic discovery, shared API rate limiting and adaptive polling.

**Version 0.8.0 — initial distribution candidate.** Independent community integration; not an official Telldus product.

## Features

- Discover TellStick gateways, on/off switches and numerical sensor measurements using bulk cloud requests.
- Temperature, humidity and other recognized numerical measurement classes; generic fallback for unknown measurements.
- Stable identifier-based default entity IDs, with display names synchronized from Telldus.
- Prioritized switch commands, shared HTTP 429 cooldown and automatic read recovery.
- Adaptive device and sensor polling, independent cached data and measurement timestamps.
- Gateway and API diagnostics, downloadable diagnostic JSON, English and Swedish setup translations.

## Requirements and installation

- Home Assistant Core 2026.12.0 or later (minimum declared version; tested on 2026.12.0).
- An active [Telldus Premium subscription](https://telldus.com/en/pages/telldus-live) and working cloud API access. Premium is required for the cloud API; the integration itself is free and open source.
- Internet connectivity.
- Four personal OAuth 1.0a credentials: public key, private key, token and token secret. Use only credentials you are authorized to use. Interactive account authorization is not yet available.
- One Telldus account/configuration entry per Home Assistant instance; multiple gateways associated with that account can be discovered.

Marketplace installation via the custom repository is available after the repository and release are public. See [installation and credential setup](docs/installation.md).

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

These are scheduling targets, not guaranteed maximum update delays. Changes made outside Home Assistant are detected by polling; the cloud may itself hold older sensor readings. Rate limiting, request duration and outages can delay updates further. Switch commands from Home Assistant receive priority without waiting for the next scheduled poll, but remain subject to API availability and cooldown. Commands expire if not sent within 30 seconds and are not automatically replayed.

Adaptive polling and shared cooldown are automatic; learned intervals reset on restart. A successful cloud command is not proof of physical device operation. This is a cloud-only integration, not a local or real-time control system.

## Before migrating

Avoid running Telldus Connect alongside the built-in Telldus Live cloud integration or other polling clients using the same account where possible, as competing requests can contribute to rate limiting. Back up Home Assistant first. The integrations use different domains and entity IDs; existing dashboards and automations may need updating. Disable the previous integration during evaluation rather than deleting it immediately.

## Documentation

- [Architecture and API scheduling](docs/architecture.md)
- [Functional requirements and use cases](docs/requirements.md)
- [Changelog](CHANGELOG.md)

## Current limitations

Supported controls are on/off switches and supported numeric sensor measurements. Discovery depends on capabilities reported by Telldus; not every Telldus device is supported. No interactive OAuth authorization, dedicated reauthentication UI, local API, cloud push, dimmer/cover controls or nonnumeric sensor support. A cloud-accepted switch command does not prove physical reception. Old sensor measurements may remain available; use the `last_reported` attribute to assess freshness. Adaptive intervals and statistics reset on restart. 

## Support and privacy

Use the [distribution repository issues](https://github.com/peru62/telldus-connect-public/issues) for bug reports once it is public. Review diagnostics and logs before sharing; never include credentials, raw API payloads, device identifiers or private configuration. Credentials are stored in the Home Assistant configuration entry; protect backups and configuration access. No guarantee of uninterrupted service or suitability for safety-critical control is made.

## Status and rights

This release candidate uses manual credentials. Project-owned software is licensed under [MIT](LICENSE). No custom brand artwork is included in this version; Home Assistant supplies its default integration presentation. See [RIGHTS.md](RIGHTS.md). No public application keys are included. Telldus and Home Assistant names identify the compatible services; no endorsement is implied.
