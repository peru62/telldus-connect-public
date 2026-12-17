"""OAuth signing and shared asynchronous request scheduling (no HA imports)."""
import asyncio
from asyncio import current_task, gather
import base64
import hashlib
import hmac
import json
import logging
import time
import uuid
from .metrics import Metrics
from collections import deque
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urlencode

_LOG = logging.getLogger(__name__)
BASE = 'https://pa-api.telldus.com/json/'
QUERIES = {'clients/list': {}, 'devices/list': {'supportedMethods':'65535','includeIgnored':'1'}, 'sensors/list': {'includeIgnored':'1','includeValues':'1','includeScale':'1','includeUnit':'1'}}

class ApiError(Exception): pass
class AuthError(ApiError): pass
class RateLimited(ApiError): pass
class CommandSuperseded(ApiError): pass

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
        self.command_spacing = 5
        self.command_lifetime = 600
        self.movement_lifetime = 15
        self.command_queue = deque()
        self.latest_commands = {}
        self.command_next_request = 0.0
        self.metrics = Metrics()
        self.closed = False
        self.active_tasks = set()

    async def async_close(self):
        self.closed = True
        current = current_task()
        tasks = [task for task in self.active_tasks if task is not current and not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await gather(*tasks, return_exceptions=True)

    async def request(self, endpoint, query=None, *, command=False, retry=True):
        if self.closed:
            raise ApiError('Telldus integration is unloaded')
        task = current_task()
        self.active_tasks.add(task)
        try:
            return await self._request(endpoint, query, command=command, retry=retry)
        finally:
            self.active_tasks.discard(task)

    async def _request(self, endpoint, query=None, *, command=False, retry=True):
        query = QUERIES.get(endpoint,{}) if query is None else query
        movement = command and endpoint in ('device/up', 'device/down', 'device/stop')
        urgent = movement and endpoint == 'device/stop'
        lifetime = self.movement_lifetime if movement else self.command_lifetime
        deadline = time.monotonic()+lifetime if command else float('inf')
        state_command = command and endpoint in ('device/turnOn', 'device/turnOff', 'device/dim') and 'id' in query
        device = str(query['id']) if (state_command or movement) and 'id' in query else None
        ticket = object()
        if command:
            self.commands_waiting += 1
            if urgent: self.command_queue.appendleft(ticket)
            else: self.command_queue.append(ticket)
            if device is not None:
                self.latest_commands[device] = ticket

        def check_command():
            if device is not None and not urgent and self.latest_commands.get(device) is not ticket:
                raise CommandSuperseded('Command superseded by a newer request for this device')
            if command and max(time.monotonic(), self.next_request, self.command_next_request) >= deadline:
                raise ApiError('Command expired before sending or retrying')

        try:
            attempts = (4 if state_command else 1) if command and retry else (1 if not retry else 3)
            for attempt in range(attempts):
                while True:
                    check_command()
                    if command and self.command_queue[0] is not ticket:
                        await asyncio.sleep(.1); continue
                    if not command and self.commands_waiting:
                        await asyncio.sleep(.1); continue
                    async with self.lock:
                        now = time.monotonic()
                        check_command()
                        delay = max(self.next_request, self.command_next_request if command else 0)-now
                        if delay <= 0 and ((command and self.command_queue[0] is ticket) or (not command and not self.commands_waiting)):
                            try:
                                status, headers, body = await self._send(endpoint,query)
                            finally:
                                if command:
                                    self.command_next_request = time.monotonic()+self.command_spacing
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
            if command:
                self.commands_waiting -= 1
                self.command_queue.remove(ticket)
                if device is not None and self.latest_commands.get(device) is ticket:
                    del self.latest_commands[device]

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

