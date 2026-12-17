"""Direction-only covers. Telldus reports commands, not physical position."""
from homeassistant.components.cover import CoverEntity, CoverEntityFeature
from .classification import UP, DOWN, STOP, methods
from .control import ControlledDevice, discover_devices

async def async_setup_entry(hass, entry, async_add_entities):
    discover_devices(entry, async_add_entities, 'cover', TelldusCover)

class TelldusCover(ControlledDevice, CoverEntity):
    platform_kind = 'cover'

    @property
    def supported_features(self):
        features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
        if (methods(self.row) or 0) & STOP:
            features |= CoverEntityFeature.STOP
        return features

    @property
    def is_closed(self):
        # UP/DOWN/STOP only record the last command, not the physical end position.
        return None

    @property
    def extra_state_attributes(self):
        return {'last_cloud_command':{'128':'up','256':'down','512':'stop'}.get(str(self.row.get('state')))}

    async def async_open_cover(self, **kwargs):
        await self.send_command('up', UP)

    async def async_close_cover(self, **kwargs):
        await self.send_command('down', DOWN)

    async def async_stop_cover(self, **kwargs):
        await self.send_command('stop', STOP)
