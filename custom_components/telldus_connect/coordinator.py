from datetime import timedelta
import logging
import time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed
from .api import ApiError, AuthError
from .adaptive import AdaptivePolling
from .normalization import normalize_list, InvalidPayload

_LOG = logging.getLogger(__name__)
class TelldusCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,api,endpoint,key,interval,learning=None):
        super().__init__(hass,_LOG,config_entry=entry,name='Telldus '+endpoint,update_interval=timedelta(seconds=interval),always_update=True)
        self.api,self.endpoint,self.key = api,endpoint,key
        self.adaptive = AdaptivePolling(endpoint,interval,api.metrics)
        self.learning = learning
        if learning is not None:
            self.adaptive.restore_state(learning.get(endpoint))
            self.update_interval = timedelta(seconds=self.adaptive.interval)
        self.last_success = None
        self.pending = {}
        self.discovery = {}

    def _observe_poll(self, success):
        before = self.adaptive.export_state()
        old = self.adaptive.interval
        interval = self.adaptive.observe(success)
        self.update_interval = timedelta(seconds=interval)
        if self.learning is not None and self.adaptive.export_state() != before:
            self.learning.update(self.endpoint, self.adaptive.export_state())
        if old != interval:
            _LOG.info("Telldus %s adaptive polling: %s -> %s seconds", self.endpoint, old, interval)

    async def _async_update_data(self):
        try:
            payload = await self.api.request(self.endpoint)
            result, self.discovery = normalize_list(payload, self.key, self.data)
        except AuthError as exc:
            self._observe_poll(False)
            raise ConfigEntryAuthFailed(str(exc)) from exc
        except (ApiError, InvalidPayload) as exc:
            self._observe_poll(False)
            raise UpdateFailed(str(exc)) from exc
        self._observe_poll(not any(self.discovery.get(k, 0) for k in ('invalid_records', 'invalid_measurements')))
        self.last_success = time.monotonic()
        for id,expected in list(self.pending.items()):
            if result.get(id, {}).get('_invalid'):
                self.pending.pop(id,None)
                continue
            actual = str(result.get(id,{}).get('state'))
            if isinstance(expected, tuple):
                actual = (actual, str(result.get(id,{}).get('statevalue')))
            if actual != expected: _LOG.warning('Telldus commanded device state differs from cloud state')
            self.pending.pop(id,None)
        return result

    @property
    def cache_available(self):
        # Short failures retain data; after a failed refresh with an old cache mark unavailable.
        return self.last_success is not None and (self.last_update_success or time.monotonic()-self.last_success <= 300)

