import asyncio
import logging
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from .api import Api, ApiError, AuthError
from .const import DOMAIN, CREDENTIALS
from .normalization import normalize_list, InvalidPayload

_LOGGER = logging.getLogger(__name__)

class TelldusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if self._async_current_entries():
            return self.async_abort(reason='single_instance_allowed')
        return await self._credentials_form('user', user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._credentials_form('reauth_confirm', user_input)

    async def _credentials_form(self, step, user_input):
        errors = {}
        if user_input is not None:
            credentials = {k: user_input[k].strip() for k in CREDENTIALS}
            try:
                if not all(credentials.values()):
                    raise AuthError('Empty credentials')
                payload = await Api(async_get_clientsession(self.hass), credentials).request('clients/list', retry=False)
                normalize_list(payload, 'client')
            except AuthError:
                errors['base'] = 'invalid_auth'
            except (ApiError, InvalidPayload):
                errors['base'] = 'cannot_connect'
            else:
                await asyncio.sleep(2)
                if step == 'reauth_confirm':
                    return self.async_update_reload_and_abort(self._get_reauth_entry(), data_updates=credentials)
                return self.async_create_entry(title='Telldus Connect', data=credentials)
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({vol.Required(k): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)) for k in CREDENTIALS}),
            errors=errors,
        )
