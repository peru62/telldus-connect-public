import time
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .diagnostic_entities import DiagnosticEntity
from .naming import object_id, gateway_object_id, sensor_object_id
from .classification import binary_state, device_kind, battery_status
from .control import ControlledDevice, discover_devices
from .entity import TelldusEntity
from homeassistant.const import EntityCategory

async def async_setup_entry(hass, entry, async_add_entities):
    gateway = entry.runtime_data['client']
    known = set()
    def discover():
        new = [GatewayOnline(entry,id) for id in (gateway.data or {}) if id not in known]
        known.update(e.gateway_id for e in new)
        if new: async_add_entities(new)
    entry.async_on_unload(gateway.async_add_listener(discover))
    async_add_entities([CloudStatus(entry,'connectivity','API connectivity'),CloudStatus(entry,'cooldown','API cooldown')])
    discover()
    discover_devices(entry, async_add_entities, 'binary_sensor', TelldusPhysicalBinarySensor)
    sensor = entry.runtime_data['sensor']
    battery_known = set()
    def discover_batteries():
        new = [SensorBattery(entry,id) for id,row in (sensor.data or {}).items()
               if id not in battery_known and not row.get('_invalid') and battery_status(row.get('battery')) in ('ok','low')]
        battery_known.update(e.id for e in new)
        if new: async_add_entities(new)
    entry.async_on_unload(sensor.async_add_listener(discover_batteries))
    discover_batteries()

class GatewayOnline(DiagnosticEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    def __init__(self,entry,id):
        super().__init__(entry,'online','Gateway online',id)
        self.entity_id = 'binary_sensor.' + gateway_object_id(id)

    @property
    def icon(self):
        return 'mdi:router-wireless' if self.is_on else 'mdi:router-wireless-off'

    @property
    def available(self):
        return self.gateway.cache_available and self.gateway_id in (self.gateway.data or {}) and not (self.gateway.data or {}).get(self.gateway_id,{}).get('_invalid')
    @property
    def is_on(self):
        value = str((self.gateway.data or {}).get(self.gateway_id,{}).get('online','')).lower()
        return True if value in ('1','true') else False if value in ('0','false') else None

class CloudStatus(DiagnosticEntity, BinarySensorEntity):
    def __init__(self,entry,key,name):
        super().__init__(entry,key,name)
        self.key = key
        self.entity_id = 'binary_sensor.' + object_id('api', key)
        if key == 'connectivity': self._attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def icon(self):
        if self.key == 'cooldown':
            return 'mdi:timer-sand' if self.is_on else 'mdi:timer-sand-empty'
        return 'mdi:cloud-check-outline' if self.is_on else 'mdi:cloud-alert-outline'

    @property
    def is_on(self):
        if self.key == 'cooldown': return time.monotonic() < self.api.cooldown_until
        status = self.api.metrics.last_status
        return None if not self.api.metrics.requests else status is not None and 200 <= status < 300


class TelldusPhysicalBinarySensor(ControlledDevice, BinarySensorEntity):
    platform_kind = 'binary_sensor'
    @property
    def is_on(self): return binary_state(self.row)

class SensorBattery(TelldusEntity, BinarySensorEntity):
    _attr_name = 'Battery low'
    _attr_device_class = BinarySensorDeviceClass.BATTERY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry, id):
        super().__init__(entry, 'sensor', id)
        self._attr_unique_id = f'battery_status:{id}'
        self.entity_id = 'binary_sensor.' + sensor_object_id(id, ('battery_low','0'))

    @property
    def is_on(self):
        status = battery_status(self.row.get('battery'))
        return True if status == 'low' else False if status == 'ok' else None
