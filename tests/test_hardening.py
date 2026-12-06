"""Pure Python production-hardening tests; no credentials or network."""
import unittest
import asyncio
import time
import tracemalloc
from test_local import load, api, CREDS
normalization = load('normalization')
classification = load('classification')
naming = load('naming')
normalize = normalization.normalize_list

class NormalizationTests(unittest.TestCase):
    def test_bad_envelope(self):
        for payload in (None, [], {}, {'sensor':None}, {'sensor':{}}, {'sensor':[None]}):
            with self.assertRaises(normalization.InvalidPayload):
                normalize(payload,'sensor')

    def test_empty_is_valid(self):
        self.assertEqual(normalize({'device':[]},'device',{'1':{'id':'1'}})[0],{})

    def test_isolate_bad_rows(self):
        result, counts = normalize({'device':[None, {'id':2,'methods':35}, {'id':[]}]},'device')
        self.assertEqual(list(result),['2'])
        self.assertEqual(counts['invalid_records'],2)
        self.assertEqual(counts['supported_switches'],1)

    def test_duplicate_ids(self):
        result, counts = normalize({'device':[{'id':1,'name':'first'}, {'id':'1','name':'second'}]},'device')
        self.assertEqual(result['1']['name'],'first')
        self.assertEqual(counts['duplicate_records'],1)

    def test_preserve_normalized_metadata(self):
        rows, _ = normalize({'device':[{'id':1,'name':'Example','model':'Plug','protocol':'433','type':'switch','version':'1.2','client':42,'online':False,'methods':35}]},'device')
        row = rows['1']
        self.assertEqual({key:row[key] for key in ('name','model','protocol','type','version','client','online')}, {'name':'Example','model':'Plug','protocol':'433','type':'switch','version':'1.2','client':'42','online':'0'})

    def test_null_sensor_retains_invalid_old(self):
        previous,_ = normalize({'sensor':[{'id':1,'data':[{'name':'temp','value':12,'unit':'°C'}]}]},'sensor')
        result, counts = normalize({'sensor':[{'id':1,'data':None},{'id':2,'data':[]}]},'sensor',previous)
        self.assertTrue(result['1']['_invalid'])
        self.assertEqual(result['1']['data'][0]['value'],12)
        self.assertEqual(counts['invalid_records'],1)

    def test_measurement_isolation(self):
        rows, counts = normalize({'sensor':[{'id':1,'data':[None, {'name':'temp','scale':0,'value':'12.5','unit':'°C'}, {'name':'temp','scale':'0','value':15}, {'name':'rain','value':'NaN','unit':[]}, {'name':'bad','scale':{}}]}]},'sensor')
        self.assertEqual(len(rows['1']['data']),2)
        self.assertEqual(rows['1']['data'][0]['value'],12.5)
        self.assertIsNone(rows['1']['data'][1]['value'])
        self.assertEqual(counts['duplicate_measurements'],1)
        self.assertEqual(counts['invalid_measurements'],2)

    def test_missing_row_with_corruption(self):
        rows,_ = normalize({'device':[None, {'id':2}]},'device',{'1':{'id':'1'}})
        self.assertTrue(rows['1']['_invalid'])

    def test_numeric_values(self):
        for value in (True, 'NaN','inf',None,{},10**1000):
            self.assertIsNone(normalization.finite_number(value))

    def test_online(self):
        for value in (0,'0',False,'false'):
            self.assertEqual(normalization.online(value),'0')
        for value in (1,'1',True,'TRUE'):
            self.assertEqual(normalization.online(value),'1')

    def test_capabilities(self):
        self.assertTrue(classification.is_switch({'methods':35}))
        for methods in (3|16,3|128,3|1024,3|2048,-1,0,3.7,True,{}):
            self.assertFalse(classification.is_switch({'methods':methods}))

    def test_weather_aliases(self):
        for name,unit,kind in [('rrate','mm/h','precipitation_intensity'),('rtot','mm','precipitation'),('wavg','m/s','wind_speed'),('wgust','m/s','wind_speed'),('watt','W','power'),('lum','lux','illuminance'),('dewp','°C','temperature'),('barpress','kPa','pressure')]:
            self.assertEqual(classification.measurement({'name':name,'unit':unit})[0],kind)
        self.assertEqual(classification.measurement({'name':'barpress','unit':'foo'}),(None,'foo'))

    def test_battery_codes(self):
        self.assertEqual([classification.battery_status(x) for x in (253,'254',255)],['ok','unknown','low'])
        self.assertIsNone(classification.battery_status(70))

    def test_namespaces(self):
        self.assertNotEqual(naming.switch_object_id('1'),naming.sensor_object_id('1',('temp','0')))
        self.assertNotEqual(naming.gateway_object_id('1'),naming.switch_object_id('1'))

    def test_synthetic_scale(self):
        for gateways,devices,sensors in ((0,0,0),(1,10,3),(3,50,25),(5,200,100),(10,1000,500)):
            payloads={'client':[{'id':i} for i in range(gateways)],'device':[{'id':i,'client':i%max(gateways,1),'methods':35} for i in range(devices)],'sensor':[{'id':i,'client':i%max(gateways,1),'data':[{'name':name,'scale':0,'unit':unit,'value':10} for name,unit in [('temp','°C'),('humidity','%'),('watt','W')]]} for i in range(sensors)]}
            tracemalloc.start()
            start=time.perf_counter()
            try:
                results={key:normalize({key:rows},key) for key,rows in payloads.items()}
                elapsed=time.perf_counter()-start
                _,peak=tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            self.assertEqual([len(results[k][0]) for k in ('client','device','sensor')],[gateways,devices,sensors])
            self.assertEqual(results['sensor'][1].get('measurements',0),sensors*3)
            print(f'Normalization benchmark: {gateways}/{devices}/{sensors}, {elapsed:.3f}s, peak {peak/1024:.0f} KiB')

class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_close_cancels_waiting_command(self):
        client=api.Api(None,CREDS)
        client.next_request=time.monotonic()+60
        task=asyncio.create_task(client.request('device/turnOn',{'id':'1'},command=True))
        await asyncio.sleep(0)
        await client.async_close()
        self.assertTrue(task.cancelled())
        self.assertEqual(client.commands_waiting,0)
        self.assertEqual(len(client.active_tasks),0)
        with self.assertRaises(api.ApiError):
            await client.request('devices/list')

    async def test_close_cancels_pending_read(self):
        client=api.Api(None,CREDS)
        client.next_request=time.monotonic()+60
        task=asyncio.create_task(client.request('sensors/list'))
        await asyncio.sleep(0)
        await client.async_close()
        self.assertTrue(task.cancelled())

class DiscoveryPrivacyTests(unittest.TestCase):
    def test_summary_never_exports_provider_free_text(self):
        import json
        discovery=load('discovery')
        marker='PRIVATE-MARKER-987654'
        clients={'100':{'name':marker}}
        devices={'101':{'name':marker,'methods':35,'client':'100'},'102':{'methods':2048}}
        sensors={'103':{'name':marker,'client':'missing','data':[{'name':marker,'unit':marker,'value':1},{'name':'watt','unit':'W','value':2}]}}
        report=discovery.summarize(clients,devices,sensors)
        self.assertNotIn(marker,json.dumps(report))
        self.assertNotIn('103',json.dumps(report))
        self.assertEqual(report['counts']['supported_switches'],1)
        self.assertEqual(report['counts']['unsupported_devices'],1)
        self.assertEqual(report['counts']['missing_gateway_links'],1)
        self.assertEqual(report['unclassified_measurements']['other / other'],1)
        self.assertEqual(report['measurement_types']['watt'],1)

    def test_unrecognized_control_flag_is_not_switch(self):
        self.assertFalse(classification.is_switch({'methods':3|4096}))

    def test_nonfinite_battery_not_retained(self):
        rows,_=normalize({'sensor':[{'id':1,'battery':float('nan'),'data':[]}]},'sensor')
        self.assertNotIn('battery',rows['1'])
