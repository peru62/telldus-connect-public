"""Synchronize provider names without changing HA user overrides or IDs."""
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from .const import DOMAIN
from .naming import changed_device_name

@callback
def sync_names(hass, entry, coordinator):
    if not coordinator.last_update_success:
        return
    registry = dr.async_get(hass)
    for cloud_id, row in (coordinator.data or {}).items():
        if row.get('_invalid'):
            continue
        try:
            device_id = dr.async_get_device_id_by_identifier(
                hass, (DOMAIN, f"{coordinator.key}:{cloud_id}"),
                config_entry_id=entry.entry_id)
        except ValueError:
            # New devices are registered by the discovery listeners.
            continue
        device = registry.async_get(device_id)
        if device is None:
            continue
        name = changed_device_name(row, device.name)
        if name is not None:
            # name_by_user is a separate field; do not modify it.
            registry.async_update_device(device_id, name=name)
