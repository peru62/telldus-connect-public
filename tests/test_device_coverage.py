"""Conservative capability detection and new command queue behavior, no hardware."""
import asyncio
import unittest
from test_local import load
import test_commands

c = load('classification')
normalize = load('normalization').normalize_list
summarize = load('discovery').summarize

class DeviceCoverageTests(unittest.TestCase):
    def test_device_kinds(self):
        for mask, kind in [(3,'switch'), (35,'switch'), (19,'light'), (51,'light'),
                           (384,'cover'), (896,'cover'), (928,'cover'), (0,'binary_sensor')]:
            for value in (mask,str(mask)):
                self.assertEqual(c.device_kind({'methods':value}),kind)
    def test_no_guessed_capabilities(self):
        for value in (None, True, 3.0, -1, 65536, 16, 128, 512, 3|4096, 19|128, 3|1024, 3|2048):
            self.assertIsNone(c.device_kind({'methods':value}))
        self.assertIsNone(c.device_kind({}))
    def test_state_and_brightness(self):
        self.assertIs(c.binary_state({'state':1}),True)
        self.assertIs(c.binary_state({'state':'2'}),False)
        for state in (None,0,16,128,True,'unknown'):
            self.assertIsNone(c.binary_state({'state':state}))
        for raw,level in [(0,0),('255',255),('127',127),(1,1)]:
            self.assertEqual(c.brightness_value(raw),level)
        for raw in (-1,256,1.3,True,None,'unde','1.3'):
            self.assertIsNone(c.brightness_value(raw))
    def test_battery_status_is_not_percentage(self):
        for raw,status in [(253,'ok'),(254,'unknown'),(255,'low'),('255','low')]:
            self.assertEqual(c.battery_status(raw),status)
        for raw in (70,253.4,True,None,'bogus'):
            self.assertIsNone(c.battery_status(raw))
    def test_mixed_inventory_and_privacy(self):
        data={'device':[{'id':i,'name':'Secret','methods':mask} for i,mask in enumerate((35,19,896,0,1024,3|4096))]}
        rows,counts=normalize(data,'device')
        for k in ('supported_switches','supported_lights','supported_covers','supported_binary_sensors'):
            self.assertEqual(counts[k],1)
        self.assertEqual(counts['unsupported_devices'],2)
        report=summarize({},rows,{})
        self.assertEqual(report['counts']['supported_covers'],1)
        self.assertNotIn('Secret',str(report))
    def test_additional_units(self):
        self.assertEqual(c.measurement({'name':'wavg','unit':'km/h'}),('wind_speed','km/h'))
        self.assertEqual(c.measurement({'name':'wdir','unit':'°'}),(None,'°'))
        self.assertEqual(c.measurement({'name':'uv','unit':'UV index'}),(None,'UV index'))

# Reuse simulated clock and transport without inheriting the baseline test cases.
class ExtendedCommandTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_commands.CommandTests.asyncSetUp

    async def send(self, endpoint, id='1', **params):
        return await self.client.request('device/'+endpoint, {'id':id, **params}, command=True)

    async def test_dim_supersedes_older_state(self):
        self.responses=[429,200]
        old=asyncio.create_task(self.send('dim',level='150'))
        await asyncio.sleep(0)
        new=asyncio.create_task(self.send('turnOff'))
        results=await asyncio.gather(old,new,return_exceptions=True)
        from test_local import api
        self.assertIsInstance(results[0],api.CommandSuperseded)
        self.assertEqual([x[0] for x in self.sent],['device/dim','device/turnOff'])

    async def test_dim_explicit_429_retries(self):
        self.responses=[429,200]
        await self.send('dim',level='140')
        self.assertEqual([x[0] for x in self.sent],['device/dim','device/dim'])
        self.assertGreaterEqual(self.sent[1][2]-self.sent[0][2],60)

    async def test_cover_expires_without_sending(self):
        from test_local import api
        self.client.next_request=self.clock.now+60
        with self.assertRaises(api.ApiError): await self.send('up')
        self.assertEqual(self.sent,[])

    async def test_cover_429_never_replayed(self):
        from test_local import api
        self.responses=[429,200]
        with self.assertRaises(api.RateLimited): await self.send('down')
        self.assertEqual(len(self.sent),1)

    async def test_stop_supersedes_queued_movement_and_prioritizes(self):
        from test_local import api
        self.client.next_request=self.clock.now+2
        old=asyncio.create_task(self.send('up'))
        other=asyncio.create_task(self.send('turnOn','2'))
        stop=asyncio.create_task(self.send('stop'))
        results=await asyncio.gather(old,other,stop,return_exceptions=True)
        self.assertIsInstance(results[0],api.CommandSuperseded)
        self.assertEqual([x[0] for x in self.sent],['device/stop','device/turnOn'])
        self.assertEqual(self.client.commands_waiting,0)

    async def test_stop_before_new_movement(self):
        self.client.next_request=self.clock.now+2
        stop=asyncio.create_task(self.send('stop'))
        move=asyncio.create_task(self.send('down'))
        await asyncio.gather(stop,move)
        self.assertEqual([x[0] for x in self.sent],['device/stop','device/down'])
