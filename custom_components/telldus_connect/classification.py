"""Conservative capability classification and unit-aware measurements."""
ON, OFF, BELL, TOGGLE, DIM, LEARN = 1, 2, 4, 8, 16, 32
UP, DOWN, STOP, RGBW, THERMOSTAT = 128, 256, 512, 1024, 2048

def methods(row):
    raw = row.get('methods')
    if type(raw) not in (int, str): return None
    try:
        value = int(raw)
        return value if 0 <= value <= 65535 else None
    except (ValueError, TypeError, OverflowError):
        return None

def device_kind(row):
    mask = methods(row)
    if mask is None: return None
    if mask == 0: return 'binary_sensor'
    basic = ON | OFF | BELL | TOGGLE | LEARN
    if mask & (UP | DOWN) == UP | DOWN and not mask & ~(UP | DOWN | STOP | LEARN):
        return 'cover'
    if mask & (ON | OFF | DIM) == ON | OFF | DIM and not mask & ~(basic | DIM):
        return 'light'
    if mask & (ON | OFF) == ON | OFF and not mask & ~basic:
        return 'switch'
    return None

def is_switch(row):
    return device_kind(row) == 'switch'

def binary_state(row):
    state = str(row.get('state'))
    return True if state == '1' else False if state == '2' else None

def brightness_value(value):
    # Reject fractional, out-of-range and ambiguous provider values.
    if type(value) not in (int, str): return None
    try:
        level = int(value)
        return level if 0 <= level <= 255 else None
    except (ValueError, TypeError, OverflowError):
        return None

MAPPING = {('temp','°C'):('temperature','°C'),('temp','°F'):('temperature','°F'),('temperature','°C'):('temperature','°C'),('temperature','°F'):('temperature','°F'),('humidity','%'):('humidity','%'),('power','W'):('power','W'),('power','kW'):('power','kW'),('energy','kWh'):('energy','kWh'),('energy','Wh'):('energy','Wh'),('illuminance','lx'):('illuminance','lx'),('light','lux'):('illuminance','lx'),('battery','%'):('battery','%')}

# Known provider aliases, with explicit compatible units only.
MAPPING.update({
    ('rrate','mm/h'):('precipitation_intensity','mm/h'),
    ('rtot','mm'):('precipitation','mm'),
    ('wavg','m/s'):('wind_speed','m/s'),
    ('wgust','m/s'):('wind_speed','m/s'),
    ('wavg','km/h'):('wind_speed','km/h'),
    ('wgust','km/h'):('wind_speed','km/h'),
    ('watt','W'):('power','W'),
    ('watt','kW'):('power','kW'),
    ('lum','lx'):('illuminance','lx'),
    ('dewp','°C'):('temperature','°C'),
    ('dewp','°F'):('temperature','°F'),
    ('barpress','kPa'):('pressure','kPa'),
    ('barpress','hPa'):('pressure','hPa'),
    ('barpress','Pa'):('pressure','Pa'),
})

def battery_status(value):
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
        if float(value) != number: return None
    except (ValueError, TypeError, OverflowError):
        return None
    if number in (253,254,255):
        return {253:'ok',254:'unknown',255:'low'}[number]
    return None

def measurement(row):
    name = str(row.get('name','unknown')).lower()
    unit = row.get('unit') or None
    if unit == 'lux': unit = 'lx'
    if unit is not None and not isinstance(unit,str): unit = None
    kind, unit = MAPPING.get((name,unit),(None,unit))
    if name in ('light','lux','illuminance','lum') and unit == 'lx': kind = 'illuminance'
    return kind,unit

def measurement_key(row):
    return str(row.get('name','unknown')),str(row.get('scale',''))

