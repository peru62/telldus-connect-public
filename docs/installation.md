# Installation and troubleshooting

## Marketplace installation

Add the public custom repository and select the v0.9.0 prerelease when available; prereleases may require explicit selection. On Home Assistant Core 2026.12.0 or later:

1. Open Settings → Marketplace and connect GitHub when prompted.
2. Open the custom repositories menu, add `https://github.com/peru62/telldus-connect-public` as an integration, and install the selected prerelease.
3. Follow any restart prompt, then open Settings → Devices & services → Add integration → Telldus Connect.
4. Enter your own four Telldus credentials as described below. Do not reuse someone else's development credentials.

Official instructions: https://www.home-assistant.io/integrations/marketplace/#custom-repositories

## Manual credentials

An active [Telldus Premium subscription](https://telldus.com/en/pages/telldus-live) and working cloud API access are required. The integration itself is free. Sign in to the [Telldus API key portal](https://pa-api.telldus.com/keys/showToken) and follow its instructions for generating credentials for your own user if permitted. Copy Public key, Private key, Token and Token secret into the matching integration fields. Do not paste credentials into GitHub, support tickets or diagnostics. If the portal does not offer personal tokens, contact Telldus rather than using shared development keys. Public distribution using this setup is conditional on Telldus confirming the permitted credential model.

## Expected responsiveness and migration

Device and sensor polling begins at 120 seconds; adaptive target ranges are 60–300 seconds for devices and 90–300 seconds for sensors. Gateway polling targets 300 seconds. External changes may take longer during cloud outages, queues or API cooldown. Switch and dimmer commands are prioritized; explicit HTTP 429 responses may retry under shared cooldown, but ambiguous transport failures are not replayed. Cover commands expire after 15 seconds before dispatch and are not replayed. STOP is prioritized but cannot bypass cooldown or in-flight traffic. Use local controls for safe physical stopping. See [device coverage](device-coverage.md). Sensor timestamps reflect reported measurements, not guaranteed fresh readings.

Only one Telldus account entry is supported. Back up Home Assistant and disable competing cloud polling integrations during evaluation. Telldus Connect has its own entity IDs; update affected automations and dashboards before removing the old integration. No local API or interactive OAuth is provided in this version.

## Manual installation and upgrades

See the root README for initial setup. For an update, back up HA, copy only the integration directory, restart HA and verify the version. Do not delete the entry unless necessary. Existing registry IDs may remain unchanged after an upgrade. For a deliberate naming migration, use HA's Recreate entity IDs action per device and update dashboard/automation references.

## Reauthentication

If credentials are rejected, use the Home Assistant reauthentication prompt to enter replacement credentials for the same Telldus account. Do not use this flow to migrate to a different account. Existing configuration and registry identities are retained.

## Dashboard

Create a dashboard from Settings → Dashboards, edit its raw configuration, and add cards with your own entity IDs. Use Developer tools → Template to list them:

```jinja
{% for id in integration_entities('telldus_connect') | sort %}
{{ id }}
{% endfor %}
```

## Troubleshooting

| Symptom | Action |
|---|---|
| Setup cannot connect | Inspect HA logs; verify credentials, cloud access and rate limiting; stop competing API clients. |
| 429 | Allow shared cooldown; do not repeatedly restart or refresh. Export diagnostics. |
| Old temperature | Inspect last_reported; polling the cloud cannot force a physical sensor transmission. |
| Switch state mismatch | Compare Telldus Live and HA after a poll; verify physical device if safe and possible. |
| Missing entities | Check Telldus inventory, supported capability types, registry and logs. |
| Wrong display names | Check explicit HA name overrides; wait for successful poll. |

Protect credentials and HA backups. Do not share `.storage` files. Export diagnostics from the integration menu; review before sharing.
