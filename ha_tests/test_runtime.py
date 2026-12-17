"""Home Assistant runtime acceptance tests using mocked cloud responses only."""
from copy import deepcopy
from unittest.mock import patch, AsyncMock
import json
import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.config_entries import ConfigEntryState, SOURCE_REAUTH
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from custom_components.telldus_connect.api import ApiError, AuthError
from custom_components.telldus_connect.diagnostics import async_get_config_entry_diagnostics

DOMAIN = 'telldus_connect'
CREDS = {'PublicKey':'public-test','PrivateKey':'private-test','Token':'token-test','TokenSecret':'secret-test'}
SWITCH = 'switch.telldus_connect_device10001'
TEMP = 'sensor.telldus_connect_sensor10001_temperature'
HUMIDITY = 'sensor.telldus_connect_sensor10001_humidity'

@pytest.fixture
def cloud():
    return {
        'clients/list':{'client':[{'id':30001,'name':'Example gateway','online':1,'type':'TellStick'}]},
        'devices/list':{'device':[{'id':10001,'client':30001,'name':'Example switch','methods':35,'state':2}]},
        'sensors/list':{'sensor':[{'id':10001,'client':30001,'name':'Example sensor','data':[{'name':'temp','scale':0,'unit':'°C','value':21}]}]},
    }

@pytest.fixture
async def configured(hass, enable_custom_integrations, cloud):
    entry = MockConfigEntry(domain=DOMAIN,title='Telldus Connect',data=CREDS)
    entry.add_to_hass(hass)
    async def request(endpoint, query=None, **kwargs):
        response = cloud.get(endpoint, {'status':'success'})
        if isinstance(response, Exception):
            raise response
        return deepcopy(response)
    with patch('custom_components.telldus_connect.Api.request',new=AsyncMock(side_effect=request)) as mocked:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        yield entry,mocked
        if entry.state is ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()

@pytest.mark.asyncio
async def test_setup_registry_collision_and_command(hass, configured):
    entry, mocked = configured
    assert hass.states.get(SWITCH).state == 'off'
    assert float(hass.states.get(TEMP).state) == 21
    registry = dr.async_get(hass)
    switch = registry.async_get_device_by_identifier((DOMAIN,'device:10001'), entry.entry_id)
    sensor = registry.async_get_device_by_identifier((DOMAIN,'sensor:10001'), entry.entry_id)
    gateway = registry.async_get_device_by_identifier((DOMAIN,'client:30001'), entry.entry_id)
    assert switch.id != sensor.id
    assert switch.via_device_id == sensor.via_device_id == gateway.id
    await hass.services.async_call('switch','turn_on',{'entity_id':SWITCH},blocking=True)
    assert hass.states.get(SWITCH).state == 'on'
    mocked.assert_any_await('device/turnOn',{'id':'10001'},command=True)

@pytest.mark.asyncio
async def test_dynamic_measurement_and_missing_device(hass, configured, cloud):
    entry,_ = configured
    cloud['sensors/list']['sensor'][0]['data'].append({'name':'humidity','scale':0,'unit':'%','value':43})
    await entry.runtime_data['sensor'].async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get(HUMIDITY).state) == 43
    cloud['devices/list']['device']=[]
    await entry.runtime_data['device'].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == STATE_UNAVAILABLE
    assert er.async_get(hass).async_get(SWITCH) is not None

@pytest.mark.asyncio
async def test_independent_outage_recovery(hass, configured, cloud):
    entry,_=configured
    saved=cloud['sensors/list']
    cloud['sensors/list']=ApiError('Simulated outage')
    await entry.runtime_data['sensor'].async_refresh()
    assert not entry.runtime_data['sensor'].last_update_success
    assert entry.runtime_data['sensor'].cache_available
    assert hass.states.get(SWITCH).state == 'off'
    cloud['sensors/list']=saved
    await entry.runtime_data['sensor'].async_refresh()
    assert entry.runtime_data['sensor'].last_update_success
    assert float(hass.states.get(TEMP).state)==21

@pytest.mark.asyncio
async def test_gateway_offline_and_recovery(hass, configured, cloud):
    entry,_=configured
    cloud['clients/list']['client'][0]['online']=False
    await entry.runtime_data['client'].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == STATE_UNAVAILABLE
    cloud['clients/list']['client'][0]['online']=True
    await entry.runtime_data['client'].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == 'off'

@pytest.mark.asyncio
async def test_diagnostics_and_reload(hass, configured):
    entry,_=configured
    result=await async_get_config_entry_diagnostics(hass,entry)
    serialized=json.dumps(result)
    for value in (*CREDS.values(),'Example gateway','Example switch','Example sensor','10001','30001'):
        assert value not in serialized
    assert result['discovery']['counts']['supported_switches']==1
    registry=er.async_get(hass)
    old_id=registry.async_get(SWITCH).id
    old_api=entry.runtime_data['device'].api
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert old_api.closed
    assert registry.async_get(SWITCH).id==old_id
    assert hass.states.get(SWITCH).state=='off'

@pytest.mark.asyncio
async def test_manual_reauth(hass, configured):
    entry,_=configured
    result=await hass.config_entries.flow.async_init(DOMAIN,context={'source':SOURCE_REAUTH,'entry_id':entry.entry_id},data=entry.data)
    assert result['type']==FlowResultType.FORM
    assert result['step_id']=='reauth_confirm'
    replacement=dict(CREDS,Token='replacement-token')
    result=await hass.config_entries.flow.async_configure(result['flow_id'],replacement)
    await hass.async_block_till_done()
    assert result['type']==FlowResultType.ABORT
    assert result['reason']=='reauth_successful'
    assert entry.data['Token']=='replacement-token'
    assert hass.states.get(SWITCH).state=='off'


@pytest.mark.asyncio
async def test_extended_device_platforms_and_commands(hass, configured, cloud):
    entry,mocked = configured
    cloud['devices/list']['device'] += [
        {'id':10002,'client':30001,'name':'Dimmer','methods':51,'state':16,'statevalue':120},
        {'id':10003,'client':30001,'name':'Cover','methods':896,'state':256},
        {'id':10004,'client':30001,'name':'Contact','methods':0,'state':1},
        {'id':10005,'client':30001,'name':'Unsupported','methods':1027,'state':1},
    ]
    await entry.runtime_data['device'].async_refresh()
    await hass.async_block_till_done()
    light='light.telldus_connect_device10002'
    cover='cover.telldus_connect_device10003'
    contact='binary_sensor.telldus_connect_device10004'
    assert hass.states.get(light).state == 'on'
    assert hass.states.get(light).attributes['brightness'] == 120
    assert hass.states.get(cover).state == 'unknown'
    assert hass.states.get(contact).state == 'on'
    assert hass.states.get('switch.telldus_connect_device10005') is None
    await hass.services.async_call('light','turn_on',{'entity_id':light,'brightness':180},blocking=True)
    mocked.assert_any_await('device/dim',{'id':'10002','level':'180'},command=True)
    assert hass.states.get(light).attributes['brightness'] == 180
    await hass.services.async_call('cover','open_cover',{'entity_id':cover},blocking=True)
    mocked.assert_any_await('device/up',{'id':'10003'},command=True)
    await hass.services.async_call('cover','stop_cover',{'entity_id':cover},blocking=True)
    mocked.assert_any_await('device/stop',{'id':'10003'},command=True)
    cloud['devices/list']['device'][1].update(state=16,statevalue=85)
    cloud['devices/list']['device'][3]['state']=2
    await entry.runtime_data['device'].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(light).attributes['brightness']==85
    assert hass.states.get(contact).state=='off'

@pytest.mark.asyncio
async def test_cover_capabilities_and_sensor_battery(hass, configured, cloud):
    entry,mocked=configured
    cloud['devices/list']['device'].append({'id':10003,'client':30001,'name':'Cover','methods':384,'state':128})
    cloud['sensors/list']['sensor'][0]['battery']=255
    cloud['sensors/list']['sensor'][0]['data'].append({'name':'rtot','scale':0,'unit':'mm','value':12})
    await entry.runtime_data['device'].async_refresh()
    await entry.runtime_data['sensor'].async_refresh()
    await hass.async_block_till_done()
    cover='cover.telldus_connect_device10003'
    battery='binary_sensor.telldus_connect_sensor10001_battery_low'
    assert hass.states.get(cover).attributes['supported_features']==3
    assert hass.states.get(battery).state=='on'
    assert hass.states.get('sensor.telldus_connect_sensor10001_rtot').attributes['state_class']=='total_increasing'
    cloud['sensors/list']['sensor'][0]['battery']=253
    await entry.runtime_data['sensor'].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(battery).state=='off'
    cloud['sensors/list']['sensor'][0]['battery']=254
    await entry.runtime_data['sensor'].async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(battery).state=='unknown'
