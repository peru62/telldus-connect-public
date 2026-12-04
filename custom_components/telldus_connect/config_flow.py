import asyncio
import logging
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from .api import Api, ApiError, AuthError, RateLimited
from .const import DOMAIN,CREDENTIALS

_LOGGER = logging.getLogger(__name__)

class TelldusConfigFlow(config_entries.ConfigFlow,domain=DOMAIN):
    VERSION = 1
    async def async_step_user(self,user_input=None):
        if self._async_current_entries(): return self.async_abort(reason='single_instance_allowed')
        errors = {}
        if user_input is not None:
            user_input = {k:v.strip() for k,v in user_input.items()}
            try:
                payload = await Api(async_get_clientsession(self.hass),user_input).request('clients/list',retry=False)
                if not isinstance(payload.get('client'),list): raise ApiError('Invalid client list')
            except AuthError:
                _LOGGER.warning('Telldus configuration: authentication rejected')
                errors['base']='invalid_auth'
            except RateLimited:
                _LOGGER.warning('Telldus configuration: HTTP 429')
                errors['base']='cannot_connect'
            except ApiError as exc:
                _LOGGER.warning('Telldus configuration failed: %s (cause: %s)', exc, type(exc.__cause__).__name__ if exc.__cause__ else 'none')
                errors['base']='cannot_connect'
            else:
                await asyncio.sleep(2)
                return self.async_create_entry(title='Telldus Connect',data=user_input)
        return self.async_show_form(step_id='user',data_schema=vol.Schema({vol.Required(k):TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)) for k in CREDENTIALS}),errors=errors)
