"""Validate bulk payloads at the boundary, with independent record isolation."""
import math
from collections import Counter
from .classification import measurement, measurement_key, device_kind

class InvalidPayload(ValueError):
    pass

def identifier(value):
    if type(value) is int and value >= 0:
        return str(value)
    if isinstance(value, str) and value.strip() and len(value) <= 128:
        return value.strip()
    return None

def scalar_text(value):
    return value if isinstance(value, str) and len(value) <= 255 else None

def finite_number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError, OverflowError):
        return None

def online(value):
    if value is True or str(value).lower() in ('1', 'true'):
        return '1'
    if value is False or str(value).lower() in ('0', 'false'):
        return '0'
    return None

def normalize_list(payload, key, previous=None):
    """Reject invalid envelopes; retain old rows only for identifiable malformed records."""
    if not isinstance(payload, dict) or not isinstance(payload.get(key), list):
        raise InvalidPayload('Invalid bulk list response')
    rows = payload[key]
    previous = previous or {}
    result = {}
    counts = Counter()
    seen = set()
    for raw in rows:
        if not isinstance(raw, dict) or (id := identifier(raw.get('id'))) is None:
            counts['invalid_records'] += 1
            continue
        if id in seen:
            counts['duplicate_records'] += 1
            continue
        seen.add(id)
        row = {field: raw[field] for field in ('methods','state','statevalue','battery','lastUpdated') if field in raw and type(raw[field]) in (str,int,float,bool)}
        row['id'] = id
        if 'battery' in row and finite_number(row['battery']) is None:
            row.pop('battery')
        for field in ('name', 'model', 'protocol', 'type', 'version'):
            row[field] = scalar_text(raw.get(field))
        row['client'] = identifier(raw.get('client'))
        row['online'] = online(raw.get('online'))
        if key == 'sensor':
            if not isinstance(raw.get('data'), list):
                counts['invalid_records'] += 1
                if id in previous:
                    # Do not advertise a retained malformed sensor as freshly updated.
                    result[id] = dict(previous[id], _invalid=True)
                continue
            items = {}
            old_items = {measurement_key(x): x for x in previous.get(id, {}).get('data', [])}
            for raw_item in raw['data']:
                if not isinstance(raw_item, dict) or not scalar_text(raw_item.get('name')) or not raw_item['name'].strip():
                    counts['invalid_measurements'] += 1
                    continue
                item = {field: raw_item[field] for field in ('name','scale','unit','value','lastUpdated') if field in raw_item}
                scale = item.get('scale', '')
                if type(scale) not in (int, str) or len(str(scale)) > 64:
                    counts['invalid_measurements'] += 1
                    continue
                item['scale'] = str(scale)
                item['unit'] = scalar_text(item.get('unit'))
                if type(item.get('lastUpdated')) not in (str,int,float): item.pop('lastUpdated',None)
                item['value'] = finite_number(item.get('value'))
                if item['value'] is None:
                    counts['invalid_values'] += 1
                k = measurement_key(item)
                if k in items:
                    counts['duplicate_measurements'] += 1
                    continue
                items[k] = item
                counts['measurements'] += 1
                if measurement(item)[0] is None:
                    counts['unknown_measurements'] += 1
            row['data'] = list(items.values())
            # Retain identifiable old sensor when all supplied measurements are malformed.
            if raw['data'] and not items and old_items:
                row['data'] = list(old_items.values())
                row['_invalid'] = True
        elif key == 'device':
            kind = device_kind(row)
            counts[{'switch':'supported_switches','light':'supported_lights','cover':'supported_covers','binary_sensor':'supported_binary_sensors'}.get(kind,'unsupported_devices')] += 1
        result[id] = row
    if rows and not result:
        raise InvalidPayload('Bulk list contains no usable records')
    # Unidentifiable corrupt rows make absence ambiguous; retain old missing rows,
    # marked invalid rather than falsely reporting current data or deleting entities.
    if counts['invalid_records'] or counts['duplicate_records']:
        for id, row in previous.items():
            if id not in result:
                result[id] = dict(row, _invalid=True)
    return result, dict(counts)

