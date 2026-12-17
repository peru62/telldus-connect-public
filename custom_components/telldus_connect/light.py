"""Brightness-only Telldus dimmers; no colour or transition assumptions."""
from homeassistant.components.light import LightEntity, ColorMode, ATTR_BRIGHTNESS
from homeassistant.exceptions import HomeAssistantError
from .classification import ON, OFF, DIM, brightness_value
from .control import ControlledDevice, discover_devices

async def async_setup_entry(hass, entry, async_add_entities):
    discover_devices(entry, async_add_entities, 'light', TelldusLight)

class TelldusLight(ControlledDevice, LightEntity):
    platform_kind = 'light'
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    @property
    def is_on(self):
        return True if self.reported_state in ('1','16') else False if self.reported_state == '2' else None

    @property
    def brightness(self):
        pending = self.coordinator.pending.get(self.id)
        return brightness_value(pending[1] if isinstance(pending, tuple) else self.row.get('statevalue'))

    @property
    def extra_state_attributes(self):
        return {'state_source':'commanded' if self.id in self.coordinator.pending else 'telldus_connect'}

    async def async_turn_on(self, **kwargs):
        if ATTR_BRIGHTNESS not in kwargs:
            await self.send_command('turnOn', ON, '1')
            return
        level = brightness_value(kwargs[ATTR_BRIGHTNESS])
        if level is None:
            raise HomeAssistantError('Invalid Telldus brightness')
        if level == 0:
            await self.async_turn_off()
        else:
            await self.send_command('dim', DIM, ('16',str(level)), level=str(level))

    async def async_turn_off(self, **kwargs):
        await self.send_command('turnOff', OFF, '2')
