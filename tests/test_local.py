"""Run without Home Assistant or credentials."""
import asyncio
import importlib.util
import pathlib
import unittest
import time
import sys
import types
ROOT=pathlib.Path(__file__).resolve().parents[1]/'custom_components'/'telldus_connect'
pkg=types.ModuleType('telldus_test');pkg.__path__=[str(ROOT)];sys.modules[pkg.__name__]=pkg
def load(name):
    return __import__('telldus_test.'+name,fromlist=[name])
api=load('api'); classification=load('classification'); naming=load('naming')
class FakeResponse:
    def __init__(self,status,body,headers=None): self.status=status;self.body=body;self.headers=headers or {}
    async def __aenter__(self): return self
    async def __aexit__(self,*args): pass
    async def text(self): return self.body
class FakeSession:
    def __init__(self,responses): self.responses=iter(responses);self.calls=0
    def get(self,*args,**kwargs): self.calls+=1;return next(self.responses)
CREDS={'PublicKey':'public','PrivateKey':'private','Token':'token','TokenSecret':'secret'}
class LocalTests(unittest.IsolatedAsyncioTestCase):
    def test_naming(self):
        self.assertEqual(naming.object_id("Example Switch"), "telldus_connect_example_switch")
        self.assertEqual(naming.object_id("Exempel (Kök)", "Temperature"), "telldus_connect_exempel_kok_temperature")
        self.assertEqual(naming.object_id("api", "http_429"), "telldus_connect_api_http_429")
    def test_identifier_names(self):
        self.assertEqual(naming.switch_object_id("10001"), "telldus_connect_device10001")
        self.assertNotEqual(naming.switch_object_id("10001"), naming.switch_object_id("10002"))
        self.assertEqual(naming.sensor_object_id("20001", ("temp", "0")), "telldus_connect_sensor20001_temperature")
        self.assertNotEqual(naming.sensor_object_id("55", ("temp", "0")), naming.sensor_object_id("55", ("temp", "1")))
        self.assertEqual(naming.gateway_object_id("30001"), "telldus_connect_client30001_online")
    def test_display_names(self):
        self.assertEqual(naming.device_name("Exempel (Kök)"), "Exempel (Kök)")
        self.assertEqual(naming.device_name("Example Gateway"), "Example Gateway")
        self.assertEqual(naming.changed_device_name({"name":"Example Gateway"}, "Telldus Connect Example Gateway"), "Example Gateway")
        self.assertIsNone(naming.changed_device_name({"name":"Example Gateway"}, "Example Gateway"))
    def test_name_changes(self):
        self.assertEqual(naming.changed_device_name({"name":"New name"}, "Telldus Connect Old name"), "New name")
        self.assertIsNone(naming.changed_device_name({"name":"New name"}, "New name"))
        self.assertIsNone(naming.changed_device_name({"name":""}, "Telldus Connect Old name"))
        self.assertIsNone(naming.changed_device_name({}, "Telldus Connect Old name"))
    def test_classification(self):
        self.assertTrue(classification.is_switch({'methods':35}))
        self.assertFalse(classification.is_switch({'methods':19}))
        self.assertEqual(classification.measurement({'name':'temp','unit':'°C'}),('temperature','°C'))
        self.assertEqual(classification.measurement({'name':'humidity','unit':'%'}),('humidity','%'))
        self.assertEqual(classification.measurement({'name':'unknown','unit':'foo'}),(None,'foo'))
    def test_signing(self):
        header=api.sign('https://pa-api.telldus.com/json/devices/list',{'supportedMethods':'65535'},CREDS,nonce='abc',timestamp=123)
        self.assertIn('oauth_signature=',header);self.assertNotIn('private',header);self.assertNotIn('secret',header)
        self.assertEqual(header,api.sign('https://pa-api.telldus.com/json/devices/list',{'supportedMethods':'65535'},CREDS,nonce='abc',timestamp=123))
    async def test_success(self):
        session=FakeSession([FakeResponse(200,'{"device":[]}')]);client=api.Api(session,CREDS)
        self.assertEqual(await client.request('devices/list'),{'device':[]})
        self.assertGreater(client.next_request,time.monotonic())
    async def test_config_read_success(self):
        client=api.Api(FakeSession([FakeResponse(200,'{"client":[]}')]),CREDS)
        self.assertEqual(await client.request('clients/list',retry=False),{"client":[]})
    async def test_config_read_429_no_retry(self):
        session=FakeSession([FakeResponse(429,'')]);client=api.Api(session,CREDS)
        with self.assertRaises(api.RateLimited): await client.request('clients/list',retry=False)
        self.assertEqual(session.calls,1)
    async def test_command_429_expiry(self):
        session=FakeSession([FakeResponse(429,'',{'Retry-After':'90'})]);client=api.Api(session,CREDS)
        client.command_lifetime=30
        with self.assertRaises(api.ApiError): await client.request('device/turnOn',{'id':'1'},command=True)
        self.assertEqual(session.calls,1);self.assertGreater(client.cooldown_until-time.monotonic(),89)
        with self.assertRaises(api.ApiError): await client.request('device/turnOff',{'id':'1'},command=True)
        self.assertEqual(session.calls,1)
    async def test_command_body_validation(self):
        client=api.Api(FakeSession([FakeResponse(200,'{"status":"error"}')]),CREDS)
        with self.assertRaises(api.ApiError): await client.request('device/turnOn',{'id':'1'},command=True)
    async def test_metrics(self):
        client=api.Api(FakeSession([FakeResponse(200,'{"client":[]}'),FakeResponse(429,'')]),CREDS)
        client.spacing=0
        await client.request('clients/list',retry=False)
        with self.assertRaises(api.RateLimited): await client.request('devices/list',retry=False)
        stats=client.metrics.snapshot()
        self.assertEqual(stats['requests'],2)
        self.assertEqual(stats['http_429'],1)
        self.assertEqual(stats['success_rate'],50)
        self.assertIsNotNone(stats['last_success'])
    async def test_transport_metrics(self):
        client=api.Api(FakeSession([]),CREDS)
        with self.assertRaises(api.ApiError): await client.request('clients/list',retry=False)
        self.assertEqual(client.metrics.snapshot()['transport_errors'],1)
        self.assertEqual(client.metrics.snapshot()['success_rate'],0)
if __name__=='__main__': unittest.main()
