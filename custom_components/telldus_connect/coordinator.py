from datetime import timedelta
import logging
import time
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed
from .api import ApiError, AuthError
from .adaptive import AdaptivePolling

_LOG = logging.getLogger(__name__)
class TelldusCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,api,endpoint,key,interval):
        super().__init__(hass,_LOG,config_entry=entry,name='Telldus '+endpoint,update_interval=timedelta(seconds=interval),always_update=True)
        self.api,self.endpoint,self.key = api,endpoint,key
        self.adaptive = AdaptivePolling(endpoint,interval,api.metrics)
        self.last_success = None
        self.pending = {}

    def _observe_poll(self, success):
        old = self.adaptive.interval
        interval = self.adaptive.observe(success)
        self.update_interval = timedelta(seconds=interval)
        if old != interval:
            _LOG.info("Telldus %s adaptive polling: %s -> %s seconds", self.endpoint, old, interval)

    async def _async_update_data(self):
        try:
            payload = await self.api.request(self.endpoint)
            rows = payload.get(self.key)
            if not isinstance(rows,list) or any(not isinstance(r,dict) or 'id' not in r for r in rows):
                raise ApiError('Invalid list response')
            result = {str(r['id']):r for r in rows}
        except AuthError as exc:
            self._observe_poll(False)
            raise ConfigEntryAuthFailed(str(exc)) from exc
        except ApiError as exc:
            self._observe_poll(False)
            raise UpdateFailed(str(exc)) from exc
        self._observe_poll(True)
        self.last_success = time.monotonic()
        for id,expected in list(self.pending.items()):
            actual = str(result.get(id,{}).get('state'))
            if actual != expected: _LOG.warning('Telldus device %s commanded state %s differs from cloud state %s',id,expected,actual)
            self.pending.pop(id,None)
        return result

    @property
    def cache_available(self):
        # Short failures retain data; after a failed refresh with an old cache mark unavailable.
        return self.last_success is not None and (self.last_update_success or time.monotonic()-self.last_success <= 300)
