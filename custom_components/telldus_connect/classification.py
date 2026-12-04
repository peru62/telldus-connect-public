"""Map known measurement names and compatible units without losing unknown values."""
def is_switch(row):
    try:
        methods = int(row.get('methods',0))
        return methods & 3 == 3 and not methods & (16|128|256|512)
    except (ValueError,TypeError): return False

MAPPING = {('temp','°C'):('temperature','°C'),('temp','°F'):('temperature','°F'),('temperature','°C'):('temperature','°C'),('temperature','°F'):('temperature','°F'),('humidity','%'):('humidity','%'),('power','W'):('power','W'),('power','kW'):('power','kW'),('energy','kWh'):('energy','kWh'),('energy','Wh'):('energy','Wh'),('illuminance','lx'):('illuminance','lx'),('light','lux'):('illuminance','lx'),('battery','%'):('battery','%')}

def measurement(row):
    name = str(row.get('name','unknown')).lower()
    unit = row.get('unit') or None
    if unit == 'lux': unit = 'lx'
    kind, unit = MAPPING.get((name,unit),(None,unit))
    if name in ('light','lux','illuminance') and unit == 'lx': kind = 'illuminance'
    return kind,unit

def measurement_key(row):
    return str(row.get('name','unknown')),str(row.get('scale',''))
