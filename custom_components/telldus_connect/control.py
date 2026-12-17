"""Common capability discovery and guarded commands for additional platforms."""
from homeassistant.exceptions import HomeAssistantError
from .api import ApiError
from .classification import device_kind, methods
from .entity import TelldusEntity
from .naming import switch_object_id

def discover_devices(entry, async_add_entities, kind, entity_class):
    coordinator = entry.runtime_data['device']
    known = set()
    def discover():
        new = [entity_class(entry, id) for id, row in (coordinator.data or {}).items()
               if id not in known and not row.get('_invalid') and device_kind(row) == kind]
        known.update(entity.id for entity in new)
        if new:
            async_add_entities(new)
    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()

class ControlledDevice(TelldusEntity):
    _attr_name = None
    platform_kind = None

    def __init__(self, entry, id):
        super().__init__(entry, 'device', id)
        self._attr_unique_id = 'device:' + id
        self.entity_id = self.platform_kind + '.' + switch_object_id(id)

    @property
    def available(self):
        return super().available and device_kind(self.row) == self.platform_kind

    @property
    def reported_state(self):
        pending = self.coordinator.pending.get(self.id)
        return pending[0] if isinstance(pending, tuple) else pending if pending is not None else str(self.row.get('state'))

    async def send_command(self, endpoint, capability, expected=None, **params):
        if not self.available or not (methods(self.row) or 0) & capability:
            raise HomeAssistantError('Telldus device is unavailable or does not support this command')
        try:
            await self.coordinator.api.request('device/' + endpoint, {'id':self.id, **params}, command=True)
        except ApiError as exc:
            raise HomeAssistantError(str(exc)) from exc
        if expected is not None:
            self.coordinator.pending[self.id] = expected
        self.async_write_ha_state()
