"""Stage 7.3 scheduler regression tests, no live API."""
import asyncio
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from test_local import api, CREDS

class Clock:
    def __init__(self): self.now = 1000.0
    def monotonic(self): return self.now
    async def sleep(self, delay):
        self.now += delay
        await asyncio.sleep(0)

class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.clock = Clock()
        for name, value in [('time', SimpleNamespace(monotonic=self.clock.monotonic, time=api.time.time)), ('asyncio', SimpleNamespace(Lock=asyncio.Lock, sleep=self.clock.sleep))]:
            p = patch.object(api, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.client = api.Api(None, CREDS)
        self.sent = []
        self.responses = []
        async def send(endpoint, query):
            self.sent.append((endpoint, query.get('id'), self.clock.now))
            self.client.next_request = self.clock.now + self.client.spacing
            response = self.responses.pop(0) if self.responses else 200
            if isinstance(response, Exception): raise response
            return response, {}, '{"status":"success"}'
        self.client._send = send

    async def command(self, id, on=True):
        return await self.client.request('device/turnOn' if on else 'device/turnOff', {'id':str(id)}, command=True)

    async def test_three_and_ten_fifo(self):
        for count in (3,10):
            self.sent.clear()
            await asyncio.gather(*(self.command(i) for i in range(count)))
            self.assertEqual([x[1] for x in self.sent], [str(i) for i in range(count)])
            self.assertTrue(all(b[2]-a[2]>=5 for a,b in zip(self.sent,self.sent[1:])))
            self.assertEqual(self.client.commands_waiting,0)

    async def test_second_command_429(self):
        self.responses = [200,429,200,200]
        await asyncio.gather(*(self.command(i) for i in range(3)))
        self.assertEqual([x[1] for x in self.sent], ['0','1','1','2'])
        self.assertGreaterEqual(self.sent[2][2]-self.sent[1][2],60)

    async def test_existing_cooldown(self):
        start = self.clock.now
        self.client.next_request = self.client.cooldown_until = start+90
        await self.command(1)
        self.assertGreaterEqual(self.sent[0][2],start+90)

    async def test_retry_limit(self):
        self.responses = [429]*4
        with self.assertRaises(api.RateLimited): await self.command(1)
        self.assertEqual(len(self.sent),4)
        self.assertEqual(self.client.commands_waiting,0)

    async def test_transport_no_replay(self):
        self.responses = [api.ApiError('Telldus communication failed')]
        with self.assertRaises(api.ApiError): await self.command(1)
        self.assertEqual(len(self.sent),1)

    async def test_supersede_during_cooldown(self):
        self.responses = [429,200]
        old = asyncio.create_task(self.command(1))
        await asyncio.sleep(0)
        new = asyncio.create_task(self.command(1,False))
        results = await asyncio.gather(old,new,return_exceptions=True)
        self.assertIsInstance(results[0],api.CommandSuperseded)
        self.assertEqual([x[0] for x in self.sent],['device/turnOn','device/turnOff'])
        self.assertEqual(self.client.commands_waiting,0)

    async def test_expiry(self):
        self.client.next_request = self.clock.now+601
        with self.assertRaises(api.ApiError): await self.command(1)
        self.assertEqual(self.sent,[])
        self.assertEqual(self.client.commands_waiting,0)
