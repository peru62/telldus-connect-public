"""Per-entry persistent adaptive polling state, without credentials or raw data."""
import logging
from homeassistant.helpers.storage import Store
from .const import DOMAIN

_LOG = logging.getLogger(__name__)

class PollingLearning:
    def __init__(self, hass, entry_id):
        self.store = Store(hass, 1, f"{DOMAIN}.{entry_id}.polling")
        self.data = {}
        self.dirty = False

    async def async_load(self):
        try:
            data = await self.store.async_load()
        except Exception:
            _LOG.warning("Telldus polling state could not be loaded; using defaults", exc_info=True)
            return
        if isinstance(data, dict):
            self.data = {key: data[key] for key in ('devices/list', 'sensors/list') if isinstance(data.get(key), dict)}

    def get(self, endpoint):
        return self.data.get(endpoint)

    def update(self, endpoint, state):
        if endpoint not in ('devices/list', 'sensors/list'):
            return
        self.data[endpoint] = dict(state)
        self.dirty = True
        self.store.async_delay_save(self._snapshot, 10)

    def _snapshot(self):
        return {key: dict(value) for key, value in self.data.items()}

    async def async_flush(self):
        if self.dirty:
            try:
                await self.store.async_save(self._snapshot())
            except Exception:
                _LOG.warning("Telldus polling state could not be saved", exc_info=True)
