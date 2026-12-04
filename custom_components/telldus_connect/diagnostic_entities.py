"""Diagnostic entities use existing caches and a local timer only."""
from datetime import timedelta
import time
from homeassistant.helpers.entity import Entity, EntityCategory
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.core import callback
from .const import DOMAIN

class DiagnosticEntity(Entity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_should_poll = False

    def __init__(self, entry, key, name, gateway_id=None):
        self.entry = entry
        self.gateway = entry.runtime_data['client']
        self.api = self.gateway.api
        self.gateway_id = gateway_id
        self._attr_name = name
        if gateway_id is None:
            self._attr_unique_id = f'{entry.entry_id}:diagnostic:{key}'
            self._attr_device_info = DeviceInfo(identifiers={(DOMAIN,'cloud:'+entry.entry_id)},name='Telldus Connect API',manufacturer='Telldus')
        else:
            self._attr_unique_id = f'client:{gateway_id}:diagnostic:{key}'
            self._attr_device_info = DeviceInfo(identifiers={(DOMAIN,'client:'+gateway_id)})

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(async_track_time_interval(self.hass,self._tick,timedelta(seconds=5)))
        self.async_on_remove(self.gateway.async_add_listener(self.async_write_ha_state))

    @callback
    def _tick(self, now):
        self.async_write_ha_state()
