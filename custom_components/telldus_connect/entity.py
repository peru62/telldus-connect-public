from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN
from .naming import device_name

class TelldusEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    def __init__(self,entry,kind,id):
        super().__init__(entry.runtime_data[kind])
        self.entry,self.kind,self.id = entry,kind,id
        self.gateway = entry.runtime_data['client']
        try:
            gateway_id = dr.async_get_device_id_by_identifier(
                self.coordinator.hass, (DOMAIN, 'client:' + str(self.row.get('client'))),
                config_entry_id=entry.entry_id)
        except ValueError:
            gateway_id = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f'{kind}:{id}')},
            name=device_name(self.row.get('name') or id),
            manufacturer='Telldus',
            model=self.row.get('model') or self.row.get('protocol'),
            via_device_id=gateway_id,
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self.gateway.async_add_listener(self.async_write_ha_state))

    @property
    def row(self): return (self.coordinator.data or {}).get(self.id,{})

    @property
    def available(self):
        gateway = (self.gateway.data or {}).get(str(self.row.get('client')), {})
        return bool(self.row) and not self.row.get('_invalid') and not gateway.get('_invalid') and self.coordinator.cache_available and self.gateway.cache_available and (not self.row.get('client') or bool(gateway)) and str(gateway.get('online','1')) != '0' and str(self.row.get('online','1')) != '0'
