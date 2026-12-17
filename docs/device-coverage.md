# Stage 7.6 — v0.9.0 device coverage

The reference behavior is the existing Home Assistant Telldus Live integration
and the public molobrakos/tellduslive Python library. No vendor firmware or
specific model list is assumed; capabilities returned by devices/list drive
classification. No new periodic requests are made.

| Class | Admission and behavior | Physical validation |
|---|---|---|
| Switch | ON + OFF, no incompatible/unknown bits; unchanged | Existing installation verified on v0.8.4 |
| Light | ON + OFF + DIM, no incompatible/unknown bits; brightness 0–255, zero = OFF, plain ON uses turnOn | Pending |
| Cover | UP + DOWN, optional STOP and LEARN, no incompatible bits; position unknown, no percentage positioning | Pending |
| Binary sensor | Explicit methods=0, state 1/2 only, unknown otherwise; generic class, not automatically labelled motion/contact | Pending |
| Numeric measurements | Existing unit-aware classifications and fallback, wind km/h, rainfall total and UV index statistics | Temperature/humidity verified previously; other types pending |
| Battery | Explicit compatible numeric battery measurements; separate low/OK diagnostic for codes 255/253, unknown for 254; diagnostic added only when known | Pending |
| Other | Bell-only, RGBW, thermostat, unknown/mixed control methods remain unsupported | Not in scope |

No physical cover position is inferred from last direction commands. Do not rely
on cloud STOP for safety: latency, cooldown, loss of connectivity or physical
radio failures may prevent immediate operation. Movement commands expire before
dispatch after 15 seconds and do not retry. Once transmitted a command cannot
be recalled. Use local controls and supervision. Stop priority does not override
shared request spacing or rate limiting. Absolute brightness commands use the
same explicit-429 retry and supersession policy as switches.

Capability changes make previously incompatible entities unavailable, not
delete or rename their registry entries. New platform IDs are in separate HA
domains. Existing switch/sensor IDs and learned polling state are preserved.
Some new diagnostics/entities may appear where previously unsupported data
becomes recognized.

## Acceptance checklist
- Install over v0.8.4 without deleting the config entry; verify version, prior
  device/entity IDs, dashboards, switch automations and sensor timestamps.
- Confirm API polling intervals and gateway/API diagnostics remain operational.
- Verify unknown/unsupported devices do not become controllable switches.
- With physical dimmer: verify ON/OFF, 1/127/255 brightness, external changes,
  command errors, no unexpected duplicate switch entity.
- With physical cover: verify open/close/stop only if supported, physical
  operation under supervision, loss of connection, command expiry, unknown
  position rather than guessed position.
- With physical binary sensor: verify both state transitions and unknown state,
  no control services, note polling latency and possible missed brief events.
- Verify battery status low/OK/unknown and applicable measurement units with
  real payloads. Do not share raw identifiers, credentials or payloads.
- Record device type and capability categories using redacted diagnostics.
  No hardware category should be described as physically verified until tested.

References:
- https://github.com/home-assistant/core/tree/dev/homeassistant/components/tellduslive
- https://github.com/molobrakos/tellduslive/blob/master/tellduslive.py
