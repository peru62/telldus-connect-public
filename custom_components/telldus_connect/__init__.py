from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import device_registry as dr
from .api import Api
from .const import DOMAIN
from .naming import device_name
from .const import PLATFORMS
from .coordinator import TelldusCoordinator
from .name_sync import sync_names
from functools import partial

async def async_setup_entry(hass,entry):
    api = Api(async_get_clientsession(hass),entry.data)
    coordinators = {key:TelldusCoordinator(hass,entry,api,endpoint,key,interval) for key,endpoint,interval in [('client','clients/list',300),('device','devices/list',120),('sensor','sensors/list',120)]}
    for coordinator in coordinators.values():
        await coordinator.async_config_entry_first_refresh()
    registry = dr.async_get(hass)
    for id,row in coordinators['client'].data.items():
        registry.async_get_or_create(config_entry_id=entry.entry_id,identifiers={(DOMAIN,'client:'+id)},name=device_name(row.get('name') or id),manufacturer='Telldus',model=row.get('type'),sw_version=row.get('version'))
    entry.runtime_data = coordinators
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    for coordinator in coordinators.values():
        entry.async_on_unload(coordinator.async_add_listener(partial(sync_names,hass,entry,coordinator)))
        sync_names(hass,entry,coordinator)
    return True

async def async_unload_entry(hass,entry):
    return await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
