# Functional requirements and use cases

| ID | Requirement | 0.9.0 status |
|---|---|---|
| R01 | Configure account via HA UI with four OAuth credentials | Working in earlier HA test |
| R02 | Discover supported switches, lamps, covers, binary sensors and numerical measurements from bulk lists | Working in earlier HA test; new device categories simulated; hardware validation pending |
| R03 | Group measurements by physical device and associate devices with gateway | Working for original installation |
| R04 | Operate on/off switches; reconcile cloud state | Cloud control verified; physical confirmation pending |
| R05 | Avoid excess API traffic with shared spacing and cooldown | C# recovery verified; adaptive HA testing ongoing |
| R06 | Preserve cache through temporary failures and report freshness | Implemented; extended HA fault tests pending |
| R07 | Stable cloud-ID-based IDs, clean synchronized names and HA overrides | Implemented; runtime regression test pending |
| R08 | Diagnostics without extra API calls | Implemented; initial export verified in 0.6.1 |
| R09 | English and Swedish setup | Implemented |
| R10 | Interactive OAuth and reauthentication | Interactive OAuth planned; manual reauthentication implemented |

## Use cases

- Install: user supplies credentials, integration validates access and discovers supported devices.
- Control: user toggles a switch; command is prioritized, sent once and reflected in commanded state on success; later polling reconciles.
- Monitor: user views current temperature/humidity and last reported time; stale values are not proof of current physical conditions.
- Rename: user changes a provider name; next successful poll updates default HA display name without changing the technical ID.
- Recover: API rejects a request with 429; all requests respect shared cooldown and reads may retry; adaptive policies react to the observed counters.
- Diagnose: user downloads redacted diagnostic data and reviews it before sharing.

