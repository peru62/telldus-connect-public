"""Allowlisted diagnostics: no credentials, identifiers, names, IPs or raw payloads."""
from datetime import datetime, timezone
import time
from .discovery import summarize, safe_type

async def async_get_config_entry_diagnostics(hass, entry):
    coordinators = entry.runtime_data
    api = coordinators['client'].api
    now = time.monotonic()
    result = {'api':api.metrics.snapshot(), 'cooldown_remaining_seconds':round(max(0,api.cooldown_until-now),1), 'polling':{}, 'measurements':[]}
    for key, coordinator in coordinators.items():
        result['polling'][key] = {'count':len(coordinator.data or {}),'last_update_success':coordinator.last_update_success,'cache_available':coordinator.cache_available,'cache_age_seconds':round(now-coordinator.last_success,1) if coordinator.last_success is not None else None}
        result['polling'][key]['adaptive'] = coordinator.adaptive.snapshot()
    result['discovery'] = summarize(*(coordinators[key].data or {} for key in ('client','device','sensor')))
    result['discovery']['last_refresh_validation'] = {key: dict(coordinator.discovery) for key, coordinator in coordinators.items()}
    for index,row in enumerate((coordinators['sensor'].data or {}).values(),1):
        for item in row.get('data',[]):
            try:
                stamp = datetime.fromtimestamp(float(item.get('lastUpdated',row.get('lastUpdated'))),timezone.utc)
                age = round((datetime.now(timezone.utc)-stamp).total_seconds())
            except (ValueError,TypeError,OverflowError,OSError): stamp = None; age = None
            result['measurements'].append({'sensor_number':index,'type':safe_type(item.get('name')),'last_reported':stamp.isoformat() if stamp else None,'age_seconds':age})
    return result
