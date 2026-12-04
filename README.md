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

A Telldus account with working cloud API access and four OAuth 1.0a credentials (public key, private key, token and token secret). Home Assistant Core 2026.12.0 is the development test environment; broader compatibility has not been established. Internet access is required. Only one integration entry is currently supported.

Marketplace installation via the custom repository is available after the repository and release are public. See [installation and credential setup](docs/installation.md).

For private/manual testing:

1. Copy `custom_components/telldus_connect` into the Home Assistant configuration directory under `custom_components`.
2. Restart Home Assistant. Open Settings → Devices & services → Add integration → Telldus Connect.
3. Enter the four credentials. No configuration.yaml changes are necessary.
4. Verify devices, entities and diagnostics. Stop any competing API diagnostic clients during reliability tests.

See [installation and troubleshooting](docs/installation.md) for updates, dashboard setup and common errors. An upgrade from Telldus Connect 0.7.2 does not require deleting the configuration entry; the earlier Telldus Cloud domain rename required a fresh installation.

## Documentation

- [Architecture and API scheduling](docs/architecture.md)
- [Functional requirements and use cases](docs/requirements.md)
- [Changelog](CHANGELOG.md)

## Current limitations

No interactive OAuth authorization, dedicated reauthentication UI, local API, cloud push, dimmer/cover controls or nonnumeric sensor support. A cloud-accepted switch command does not prove physical reception. Old sensor measurements may remain available; use the `last_reported` attribute to assess freshness. Adaptive intervals and statistics reset on restart. 

## Status and rights

This release candidate uses manual credentials. Project-owned software is licensed under [MIT](LICENSE). No custom brand artwork is included in this version; Home Assistant supplies its default integration presentation. md](RIGHTS.md). No public application keys are included. Telldus and Home Assistant names identify the compatible services; no endorsement is implied.
