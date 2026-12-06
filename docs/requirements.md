# Functional requirements and use cases

| ID | Requirement | 0.8.4 status |
|---|---|---|
| R01 | Configure account via HA UI with four OAuth credentials | Initial live acceptance passed |
| R02 | Discover all supported switches and numerical measurements from bulk lists | Working in earlier HA test; broader device coverage pending |
| R03 | Group measurements by physical device and associate devices with gateway | Initial live acceptance passed; mocked multi-device registry tests |
| R04 | Operate on/off switches; reconcile cloud state | Cloud control verified; physical confirmation pending |
| R05 | Avoid excess API traffic with shared spacing and cooldown | Shared scheduler and persistent adaptive boundaries; extended live testing ongoing |
| R06 | Preserve cache through temporary failures and report freshness | Mocked HA outage recovery passed |
| R07 | Stable cloud-ID-based IDs, clean synchronized names and HA overrides | Initial live upgrade and runtime tests passed |
| R08 | Diagnostics without extra API calls | Aggregate diagnostics verified in initial live test |
| R09 | English and Swedish setup | Implemented |
| R10 | Interactive OAuth and reauthentication | Manual reauthentication implemented and mocked runtime-tested; interactive OAuth pending |

## Use cases

- Install: user supplies credentials, integration validates access and discovers supported devices.
- Control: user toggles a switch; command is prioritized, sent with bounded explicit 429 retries and reflected in commanded state on success; later polling reconciles.
- Monitor: user views current temperature/humidity and last reported time; stale values are not proof of current physical conditions.
- Rename: user changes a provider name; next successful poll updates default HA display name without changing the technical ID.
- Recover: API rejects a request with 429; all requests respect shared cooldown and reads and explicit ON/OFF commands may retry; adaptive policies react to the observed counters.
- Diagnose: user downloads redacted diagnostic data and reviews it before sharing.
