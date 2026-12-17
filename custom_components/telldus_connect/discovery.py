"""Privacy-safe aggregate discovery summaries. No provider-supplied free text."""
from collections import Counter
from .classification import measurement, device_kind, battery_status

KNOWN_TYPES = frozenset(('temp','temperature','humidity','rrate','rtot','wdir','wavg','wgust','uv','watt','lum','dewp','barpress','power','energy','battery','lux','light','illuminance'))
KNOWN_UNITS = frozenset(('°C','°F','%','mm/h','mm','m/s','km/h','°','UV index','W','kW','lx','lux','kPa','hPa','Pa','Wh','kWh'))
CAPABILITIES = {1:'on',2:'off',4:'bell',8:'toggle',16:'dim',32:'learn',128:'up',256:'down',512:'stop',1024:'rgbw',2048:'thermostat'}
KNOWN_MASK = sum(CAPABILITIES)

def safe_type(value):
    return value if isinstance(value,str) and value in KNOWN_TYPES else 'other'

def safe_unit(value):
    if value is None:
        return 'missing'
    return value if isinstance(value,str) and value in KNOWN_UNITS else 'other'

def summarize(clients, devices, sensors):
    capabilities, types, units, combinations, batteries = (Counter() for _ in range(5))
    counts = Counter(gateways=len(clients), devices=len(devices), physical_sensors=len(sensors))
    for row in devices.values():
        if row.get('_invalid'):
            counts['invalid_cached_devices'] += 1
            continue
        counts[{'switch':'supported_switches','light':'supported_lights','cover':'supported_covers','binary_sensor':'supported_binary_sensors'}.get(device_kind(row),'unsupported_devices')] += 1
        raw = row.get('methods')
        try:
            if type(raw) not in (str,int):
                raise ValueError
            mask = int(raw)
            if not 0 <= mask <= 65535:
                raise ValueError
        except (ValueError,TypeError):
            capabilities['invalid'] += 1
        else:
            if not mask: capabilities['none'] += 1
            for bit,label in CAPABILITIES.items():
                if mask & bit: capabilities[label] += 1
            if mask & ~KNOWN_MASK: capabilities['other_bits'] += 1
    for row in sensors.values():
        if row.get('_invalid'):
            counts['invalid_cached_sensors'] += 1
            continue
        status = battery_status(row.get('battery'))
        if status: batteries[status] += 1
        for item in row.get('data',[]):
            counts['measurements'] += 1
            kind,unit = measurement(item)
            name = safe_type(item.get('name'))
            types[name] += 1
            units[safe_unit(unit)] += 1
            if kind is None:
                counts['unclassified_measurements'] += 1
                combinations[name + ' / ' + safe_unit(unit)] += 1
            if item.get('value') is None: counts['invalid_values'] += 1
    for rows in (devices,sensors):
        counts['missing_gateway_links'] += sum(bool(r.get('client')) and r['client'] not in clients for r in rows.values())
    return {'counts':dict(counts),'capabilities':dict(capabilities),'measurement_types':dict(types),'measurement_units':dict(units),'unclassified_measurements':dict(combinations),'battery_statuses':dict(batteries)}

