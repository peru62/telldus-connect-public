from datetime import datetime,timezone
import math
from homeassistant.components.sensor import SensorEntity,SensorDeviceClass,SensorStateClass
from .entity import TelldusEntity
from .classification import measurement,measurement_key,battery_status
from .naming import object_id, sensor_object_id

async def async_setup_entry(hass,entry,async_add_entities):
    coordinator = entry.runtime_data['sensor']
    known = set()
    def discover():
        new = []
        for id,row in (coordinator.data or {}).items():
            if row.get('_invalid'):
                continue
            for item in row.get('data',[]):
                key = (id,*measurement_key(item))
                if key not in known:
                    known.add(key); new.append(TelldusSensor(entry,id,item))
        if new: async_add_entities(new)
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()
    async_add_entities([CloudMetric(entry,key,name,unit) for key,name,unit in [("requests","API requests",None),("http_429","HTTP 429 responses",None),("success_rate","API HTTP success rate","%"),("average_response_ms","API average response time","ms"),("last_success","Last successful HTTP communication",None)]])

class TelldusSensor(TelldusEntity,SensorEntity):
    def __init__(self,entry,id,item):
        super().__init__(entry,'sensor',id)
        self.key = measurement_key(item)
        kind,unit = measurement(item)
        self._attr_unique_id = f'sensor:{id}:{self.key[0]}:{self.key[1]}'
        self._attr_name = {'temp':'Temperature','humidity':'Humidity'}.get(self.key[0],self.key[0].capitalize())
        self.entity_id = 'sensor.' + sensor_object_id(id, self.key)
        self._attr_native_unit_of_measurement = unit
        if kind:
            self._attr_device_class = SensorDeviceClass(kind)
            if kind == 'precipitation' and self.key[0].lower() == 'rtot':
                self._attr_state_class = SensorStateClass.TOTAL_INCREASING
            elif kind not in ('energy','precipitation'): self._attr_state_class = SensorStateClass.MEASUREMENT
        elif self.key[0].lower() == 'uv' and unit == 'UV index':
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def icon(self):
        if getattr(self, '_attr_device_class', None):
            return None
        name = str(self.key[0]).lower()
        return {
            'power': 'mdi:flash',
            'energy': 'mdi:lightning-bolt',
            'battery': 'mdi:battery',
            'lux': 'mdi:brightness-6',
            'light': 'mdi:brightness-6',
            'illuminance': 'mdi:brightness-6',
        }.get(name, 'mdi:chart-line')

    @property
    def item(self): return next((r for r in self.row.get('data',[]) if measurement_key(r)==self.key),{})
    @property
    def available(self): return super().available and bool(self.item)
    @property
    def native_value(self):
        # Never label a changed provider unit with the original entity unit.
        if measurement(self.item)[1] != self._attr_native_unit_of_measurement:
            return None
        value = self.item.get('value')
        try:
            number = float(value)
            return number if math.isfinite(number) else None
        except (ValueError,TypeError,OverflowError): return None
    @property
    def extra_state_attributes(self):
        raw = self.item.get('lastUpdated',self.row.get('lastUpdated'))
        try: stamp = datetime.fromtimestamp(float(raw),timezone.utc).isoformat()
        except (ValueError,TypeError,OverflowError,OSError): stamp = None
        return {'last_reported':stamp,'telldus_scale':self.key[1],'battery_raw':self.row.get('battery'),'battery_status':battery_status(self.row.get('battery'))}

# Cloud-level diagnostics are separate from physical measurement entities.
from .diagnostic_entities import DiagnosticEntity

class CloudMetric(DiagnosticEntity,SensorEntity):
    def __init__(self,entry,key,name,unit=None):
        super().__init__(entry,key,name)
        self.key = key
        self.entity_id = 'sensor.' + object_id('api', key)
        self._attr_native_unit_of_measurement = unit
        if key == 'last_success': self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def icon(self):
        return {
            'requests': 'mdi:counter',
            'http_429': 'mdi:alert-outline',
            'success_rate': 'mdi:check-decagram-outline',
            'average_response_ms': 'mdi:speedometer',
            'last_success': 'mdi:clock-check-outline',
        }.get(self.key)

    @property
    def native_value(self):
        if self.key == 'last_success': return self.api.metrics.last_success
        return self.api.metrics.snapshot()[self.key]

