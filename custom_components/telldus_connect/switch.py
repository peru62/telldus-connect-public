from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from .entity import TelldusEntity
from .classification import is_switch
from .api import ApiError
from .naming import switch_object_id

async def async_setup_entry(hass,entry,async_add_entities):
    coordinator = entry.runtime_data['device']
    known = set()
    def discover():
        new = [TelldusSwitch(entry,id) for id,row in (coordinator.data or {}).items() if id not in known and not row.get('_invalid') and is_switch(row)]
        known.update(e.id for e in new)
        if new: async_add_entities(new)
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()

class TelldusSwitch(TelldusEntity,SwitchEntity):
    _attr_name = None
    def __init__(self,entry,id):
        super().__init__(entry,'device',id)
        self._attr_unique_id = 'device:'+id
        self.entity_id = 'switch.' + switch_object_id(id)

    @property
    def available(self):
        return super().available and is_switch(self.row)

    @property
    def is_on(self):
        value = self.coordinator.pending.get(self.id,str(self.row.get('state')))
        return True if value == '1' else False if value == '2' else None
    @property
    def extra_state_attributes(self):
        return {'state_source':'commanded' if self.id in self.coordinator.pending else 'telldus_connect'}
    async def async_turn_on(self,**kwargs): await self._command(True)
    async def async_turn_off(self,**kwargs): await self._command(False)
    async def _command(self,on):
        if not self.available or not is_switch(self.row):
            raise HomeAssistantError('Telldus switch is unavailable or no longer supports on/off')
        try: await self.coordinator.api.request('device/turnOn' if on else 'device/turnOff',{'id':self.id},command=True)
        except ApiError as exc: raise HomeAssistantError(str(exc)) from exc
        self.coordinator.pending[self.id] = '1' if on else '2'
        self.async_write_ha_state()
