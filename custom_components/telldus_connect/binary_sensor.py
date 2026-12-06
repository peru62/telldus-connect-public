import time
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from .diagnostic_entities import DiagnosticEntity
from .naming import object_id, gateway_object_id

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
