"""OAuth signing and shared asynchronous request scheduling (no HA imports)."""
import asyncio
import base64
import hashlib
import hmac
import json
import logging
import time
import uuid
from .metrics import Metrics
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlencode

_LOG = logging.getLogger(__name__)
BASE = 'https://pa-api.telldus.com/json/'
QUERIES = {'clients/list': {}, 'devices/list': {'supportedMethods':'65535','includeIgnored':'1'}, 'sensors/list': {'includeIgnored':'1','includeValues':'1','includeScale':'1','includeUnit':'1'}}

class ApiError(Exception): pass
class AuthError(ApiError): pass
class RateLimited(ApiError): pass

def sign(url, query, credentials, nonce=None, timestamp=None):
    enc = lambda x: quote(str(x), safe='~')
    oauth = {'oauth_consumer_key':credentials['PublicKey'], 'oauth_token':credentials['Token'], 'oauth_nonce':nonce or uuid.uuid4().hex, 'oauth_timestamp':str(int(time.time()) if timestamp is None else timestamp), 'oauth_signature_method':'HMAC-SHA1','oauth_version':'1.0'}
    normalized = '&'.join(f'{k}={v}' for k,v in sorted((enc(k),enc(v)) for k,v in list(oauth.items())+list(query.items())))
    raw = '&'.join(('GET',enc(url),enc(normalized)))
    key = enc(credentials['PrivateKey'])+'&'+enc(credentials['TokenSecret'])
    oauth['oauth_signature'] = base64.b64encode(hmac.new(key.encode(),raw.encode(),hashlib.sha1).digest()).decode()
    return 'OAuth '+', '.join(f'{enc(k)}="{enc(v)}"' for k,v in oauth.items())

def retry_after(value):
    try: return max(0,float(value))
    except (TypeError, ValueError):
        try: return max(0,parsedate_to_datetime(value).timestamp()-time.time())
        except (TypeError, ValueError, OverflowError): return 0

class Api:
    def __init__(self, session, credentials):
        self.session, self.credentials = session, credentials
        self.lock = asyncio.Lock()
        self.next_request = 0.0
        self.cooldown_until = 0.0
        self.failures = 0
        self.commands_waiting = 0
        self.spacing = 2
        self.metrics = Metrics()

    async def request(self, endpoint, query=None, *, command=False, retry=True):
        query = QUERIES.get(endpoint,{}) if query is None else query
        deadline = time.monotonic()+30 if command else float('inf')
        if command: self.commands_waiting += 1
        try:
            attempts = 1 if command or not retry else 3
            for attempt in range(attempts):
                while True:
                    now = time.monotonic()
                    if now >= deadline or (command and self.next_request >= deadline):
                        raise ApiError('Command expired before sending')
                    if not command and self.commands_waiting:
                        await asyncio.sleep(.1); continue
                    async with self.lock:
                        now = time.monotonic()
                        if now >= deadline: raise ApiError('Command expired before sending')
                        delay = self.next_request-now
                        if delay <= 0 and (command or not self.commands_waiting):
                            status, headers, body = await self._send(endpoint,query)
                            if status == 429:
                                self.failures += 1
                                cooldown = max(min(300,60*2**min(3,self.failures-1)),retry_after(headers.get('Retry-After')))
                                self.cooldown_until = time.monotonic()+cooldown
                                self.next_request = self.cooldown_until
                                _LOG.warning('Telldus %s rate limited; cooldown %.0f seconds',endpoint,cooldown)
                            elif 200 <= status < 300:
                                self.failures = 0
                                self.cooldown_until = 0
                            break
                    await asyncio.sleep(min(.25,max(.05,delay)))
                if status == 429:
                    if attempt == attempts - 1: raise RateLimited('Telldus rate limited the request')
                    continue
                if status in (401,403): raise AuthError('Telldus rejected credentials or access')
                if not 200 <= status < 300: raise ApiError(f'Telldus {endpoint}: HTTP {status}')
                try: data = json.loads(body)
                except ValueError as exc: raise ApiError('Invalid Telldus JSON') from exc
                if not isinstance(data,dict) or data.get('error') or data.get('status') == 'error': raise ApiError('Telldus returned an API error')
                if command and data.get('status') != 'success': raise ApiError('Command not confirmed by Telldus')
                return data
        finally:
            if command: self.commands_waiting -= 1

    async def _send(self, endpoint, query):
        url = BASE+endpoint
        headers = {'Authorization':sign(url,query,self.credentials),'Accept':'application/json'}
        started = time.monotonic()
        status = None
        try:
            async with asyncio.timeout(20):
                async with self.session.get(url,params=query,headers=headers,allow_redirects=False) as response:
                    body = await response.text()
                    status = response.status
                    _LOG.debug('Telldus %s HTTP %s %.0f ms',endpoint,response.status,(time.monotonic()-started)*1000)
                    return response.status,response.headers,body
        except Exception as exc: raise ApiError('Telldus communication failed') from exc
        finally:
            self.metrics.record(endpoint,status,(time.monotonic()-started)*1000)
            self.next_request = time.monotonic()+self.spacing
