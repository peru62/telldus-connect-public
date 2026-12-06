"""Map known measurement names and compatible units without losing unknown values."""
def is_switch(row):
    try:
        raw = row.get('methods',0)
        if type(raw) not in (int,str): return False
        methods = int(raw)
        return methods & 3 == 3 and methods >= 0 and not methods & ~(1|2|4|8|32)
    except (ValueError,TypeError,OverflowError): return False

MAPPING = {('temp','°C'):('temperature','°C'),('temp','°F'):('temperature','°F'),('temperature','°C'):('temperature','°C'),('temperature','°F'):('temperature','°F'),('humidity','%'):('humidity','%'),('power','W'):('power','W'),('power','kW'):('power','kW'),('energy','kWh'):('energy','kWh'),('energy','Wh'):('energy','Wh'),('illuminance','lx'):('illuminance','lx'),('light','lux'):('illuminance','lx'),('battery','%'):('battery','%')}

# Known provider aliases, with explicit compatible units only.
MAPPING.update({
    ('rrate','mm/h'):('precipitation_intensity','mm/h'),
    ('rtot','mm'):('precipitation','mm'),
    ('wavg','m/s'):('wind_speed','m/s'),
    ('wgust','m/s'):('wind_speed','m/s'),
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
