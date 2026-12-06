from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import device_registry as dr
from .api import Api
from .const import DOMAIN
from .naming import device_name
from .const import PLATFORMS
from .coordinator import TelldusCoordinator
from .name_sync import sync_names
from .learning import PollingLearning
from functools import partial
from homeassistant.core import callback

async def async_setup_entry(hass,entry):
    api = Api(async_get_clientsession(hass),entry.data)
    learning = PollingLearning(hass, entry.entry_id)
    await learning.async_load()
    coordinators = {key:TelldusCoordinator(hass,entry,api,endpoint,key,interval,learning) for key,endpoint,interval in [('client','clients/list',300),('device','devices/list',120),('sensor','sensors/list',120)]}
    try:
        for coordinator in coordinators.values():
            await coordinator.async_config_entry_first_refresh()
    except BaseException:
        await api.async_close()
        await learning.async_flush()
        raise
    registry = dr.async_get(hass)
    @callback
    def sync_gateways():
        for id,row in (coordinators['client'].data or {}).items():
            if row.get('_invalid'):
                continue
            registry.async_get_or_create(config_entry_id=entry.entry_id,identifiers={(DOMAIN,'client:'+id)},name=device_name(row.get('name') or id),manufacturer='Telldus',model=row.get('type'),sw_version=row.get('version'))
        for key in ('device','sensor'):
            for id,row in (coordinators[key].data or {}).items():
                if row.get('_invalid'):
                    continue
                device = registry.async_get_device_by_identifier((DOMAIN, key+':'+id), entry.entry_id)
                parent = registry.async_get_device_by_identifier((DOMAIN, 'client:'+str(row.get('client'))), entry.entry_id)
                if device and parent and device.via_device_id != parent.id:
                    registry.async_update_device(device.id, via_device_id=parent.id)
    sync_gateways()
    entry.async_on_unload(coordinators['client'].async_add_listener(sync_gateways))
    entry.runtime_data = coordinators
    try:
        await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    except BaseException:
        await api.async_close()
        await learning.async_flush()
        raise
    for coordinator in coordinators.values():
        entry.async_on_unload(coordinator.async_add_listener(partial(sync_names,hass,entry,coordinator)))
        sync_names(hass,entry,coordinator)
        if coordinator.key != 'client':
            entry.async_on_unload(coordinator.async_add_listener(sync_gateways))
    return True

async def async_unload_entry(hass,entry):
    unloaded = await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
    if unloaded:
        await entry.runtime_data['device'].api.async_close()
        await entry.runtime_data['device'].learning.async_flush()
    return unloaded

async def async_remove_entry(hass, entry):
    learning = PollingLearning(hass, entry.entry_id)
    await learning.store.async_remove()
