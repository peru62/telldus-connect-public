# Architecture — 0.7.2

```mermaid
flowchart TD
  HA[Home Assistant] --> S[Switch commands]
  HA --> C[Three data update coordinators]
  C --> A[Adaptive policies]
  C --> R[Shared API client]
  S --> R
  R --> T[Telldus cloud API]
  R --> M[HTTP metrics]
  C --> E[Cached entity data]
  C --> N[Device name synchronization]
  M --> D[Local diagnostics and export]
  E --> D
  A --> D
```

## Cloud prerequisites

An active Telldus Premium subscription and authorized personal OAuth 1.0a credentials are required for cloud access. This integration does not use the TellStick local API. One configuration entry can discover multiple gateways on the same account.

## Modules

`config_flow.py` validates manually supplied OAuth credentials with a client-list request. `__init__.py` initializes one API client per entry, fetches the three initial lists, registers gateways and forwards platform setup. `api.py` signs GET requests using HMAC-SHA1 against `https://pa-api.telldus.com/json/`. `coordinator.py` validates list payloads, caches rows by cloud ID and reconciles commanded switch state. `adaptive.py` implements the per-endpoint policy; `metrics.py` counts HTTP attempts. `classification.py`, `switch.py`, `sensor.py`, `binary_sensor.py` and `entity.py` expose supported entities. `naming.py` and `name_sync.py` separate identifiers from names. `diagnostic_entities.py` and `diagnostics.py` expose local health information.

## Request management

One shared asynchronous lock serializes HTTP calls. Minimum spacing is two seconds after completion, with priority for waiting commands but no preemption of an in-flight call. Commands expire after 30 seconds before sending; each HTTP attempt has a 20-second timeout. Reads make up to three attempts for HTTP 429 only. Commands make one attempt and are never automatically replayed. A 429 sets a shared cooldown of 60, 120, 240 or 300 seconds, extended if Retry-After is longer. HTTP 2xx resets the backoff; payload validation occurs separately. 401/403 is treated as an authentication failure. Other errors propagate to the coordinator. No individual detail endpoints are regularly polled.

## Adaptive policy

| Endpoint | Start | Minimum | Maximum | Adaptive |
|---|---:|---:|---:|---|
| devices/list | 120 s | 60 s | 300 s | Yes |
| sensors/list | 120 s | 90 s | 300 s | Yes |
| clients/list | 300 s | 300 s | 300 s | No |

After at least 30 minutes and ten successful polls in a clean window, reduce interval by 15 seconds. Observing a new local 429 doubles the adaptive endpoint interval, bounded to 120–300 seconds. Observing any new global 429 resets the learning window and suspends reductions for two hours. Failed polls reset the clean window. The policy observes cumulative HTTP counters after each logical polling attempt, including recovered retries; it is not an immediate global event callback. The last 50 interval changes are retained per endpoint. Learning is in-memory only. Actual scheduling can differ from target intervals because of HTTP duration, queueing and cooldown.

```mermaid
flowchart TD
  P[Poll completes or fails] --> Q{New global 429 observed?}
  Q -- Yes --> H[Reset clean window; hold reductions for 2 h]
  Q -- No --> F{Poll successful?}
  H --> L{Local 429 on adaptive endpoint?}
  L -- Yes --> B[Double interval; clamp 120–300 s]
  L -- No --> K[Keep interval]
  F -- No --> Z[Reset clean window]
  F -- Yes --> W{Adaptive, hold ended, 30 min and 10 polls?}
  W -- Yes --> D[Reduce by 15 s to minimum]
  W -- No --> K
```

## Identity and availability

Default IDs: `switch.telldus_connect_device<cloud-id>`, `sensor.telldus_connect_sensor<cloud-id>_temperature`, `binary_sensor.telldus_connect_client<cloud-id>_online`. Nonzero measurement scales receive a suffix. Registry unique IDs use the provider ID and measurement key; diagnostic IDs use gateway or config-entry identity. HA may retain or customize entity IDs. Provider names are synchronized after successful polls, preserving `name_by_user`. Display names have no integration prefix except the separate Telldus Connect API diagnostic device.

Each entity uses its own coordinator cache and gateway cache. Cache availability remains true after successful updates or within 300 seconds of the last success following a failed refresh; explicit offline flags or missing rows affect availability. The grace period is evaluated when HA writes state, not by a dedicated deadline timer. Measurement age is distinct from transport availability. A successful command updates the commanded cache; a later poll reconciles it with the cloud state, not necessarily physical state.

## Diagnostics and privacy

HTTP counts include retries and transport errors. HTTP success rate is not application-level success. Connectivity reflects the latest HTTP attempt. Local diagnostic entities update every five seconds without cloud calls. The export allowlists counts, status, timing, adaptive policy and anonymous measurement ages; HA adds system metadata. Never publish credentials, raw payloads, identifiers, private dashboards or unreviewed diagnostics.
