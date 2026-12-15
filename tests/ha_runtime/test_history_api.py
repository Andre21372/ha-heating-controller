"""P16: isolated websocket authorization and recorder read contract."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import pytest
from homeassistant.helpers import entity_registry
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

DOMAIN='advanced_tado'

@pytest.fixture
async def history_room(hass):
    hass.states.async_set('climate.history_source','heat',{'temperature':19,'current_temperature':18})
    entry=MockConfigEntry(domain=DOMAIN,title='History room',data={'kind':'room','name':'History room','thermostat':'climate.history_source'})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    yield entity
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

@pytest.mark.parametrize('period', ['24h','7d','30d'])
async def test_p16_06_recorder_contract(hass, hass_ws_client, history_room, period):
    client=await hass_ws_client(hass)
    sample=SimpleNamespace(last_updated=dt_util.utcnow()-timedelta(minutes=1),attributes={'current_temperature':18,'cloud':{'heat_percentage':0}})
    executor=AsyncMock(return_value={history_room:[sample]})
    with patch('custom_components.advanced_tado.history_api.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        await client.send_json({'id':1,'type':'advanced_tado/history','entity_id':history_room,'period':period})
        result=await client.receive_json()
    assert result['success']
    assert result['result']['end']-result['result']['start']=={'24h':86400,'7d':604800,'30d':2592000}[period]
    assert result['result']['samples'][0]['heat_percentage']==0
    assert result['result']['samples'][0]['current_temperature']==18
    assert executor.await_args.args[4]==[history_room]

async def test_p16_07_empty_and_failed_recorder(hass,hass_ws_client,history_room):
    client=await hass_ws_client(hass)
    executor=AsyncMock(side_effect=[{},RuntimeError('synthetic outage')])
    with patch('custom_components.advanced_tado.history_api.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        for request_id in (1,2):
            await client.send_json({'id':request_id,'type':'advanced_tado/history','entity_id':history_room,'period':'24h'})
            result=await client.receive_json()
            if request_id==1:
                assert result['success'] and result['result']['samples']==[]
            else:
                assert not result['success'] and result['error']['code']=='history_unavailable'

async def test_p16_08_reject_unregistered_and_foreign_entities(hass,hass_ws_client,history_room):
    registry=entity_registry.async_get(hass)
    foreign=registry.async_get_or_create('sensor','synthetic','foreign')
    wrong_domain=registry.async_get_or_create('climate',DOMAIN,'not_a_sensor')
    no_marker=registry.async_get_or_create('sensor',DOMAIN,'no_marker')
    for entity in ('sensor.unregistered',foreign.entity_id,wrong_domain.entity_id):
        hass.states.async_set(entity,'heat',{'advanced_tado_preview':True})
    hass.states.async_set(no_marker.entity_id,'heat')
    client=await hass_ws_client(hass)
    with patch('custom_components.advanced_tado.history_api.get_instance') as recorder:
        for i,entity in enumerate(('sensor.missing','sensor.unregistered',foreign.entity_id,wrong_domain.entity_id,no_marker.entity_id),1):
            await client.send_json({'id':i,'type':'advanced_tado/history','entity_id':entity,'period':'24h'})
            result=await client.receive_json()
            assert not result['success'] and result['error']['code']=='invalid_entity'
        recorder.assert_not_called()


async def test_p17_10_history_includes_analysis_without_second_query(hass,hass_ws_client,history_room):
    client=await hass_ws_client(hass)
    base=dt_util.utcnow()-timedelta(hours=3)
    samples=[]
    for i in range(6):
        for seconds,temp,power in [(0,18,0),(60,18,50),(360,18.5,50),(660,19,0)]:
            samples.append(SimpleNamespace(last_updated=base+timedelta(seconds=i*1000+seconds),
                attributes={'current_temperature':temp,'target_temperature':21,'cloud':{'heat_percentage':power}}))
    executor=AsyncMock(return_value={history_room:samples})
    with patch('custom_components.advanced_tado.history_api.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        await client.send_json({'id':1,'type':'advanced_tado/history','entity_id':history_room,'period':'24h'})
        result=await client.receive_json()
    assert result['success']
    analysis=result['result']['analysis']
    assert analysis['cycle_count']==6
    assert analysis['rate']==6
    assert analysis['estimated_minutes']==10
    assert analysis['quality']=={'count':3,'mae_minutes':0,'bias_minutes':0,'status':'measured'}
    assert len(analysis['validations'])==3
    executor.assert_awaited_once()

async def test_p16_11_history_events_share_recorder_query(hass,hass_ws_client,history_room):
    client=await hass_ws_client(hass)
    base=dt_util.utcnow()-timedelta(minutes=10)
    rows=[SimpleNamespace(last_updated=base,attributes={'window':'off','target_temperature':18}),
          SimpleNamespace(last_updated=base+timedelta(minutes=1),attributes={'window':'on','target_temperature':20})]
    executor=AsyncMock(return_value={history_room:rows})
    with patch('custom_components.advanced_tado.history_api.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        await client.send_json({'id':1,'type':'advanced_tado/history','entity_id':history_room,'period':'24h'})
        result=await client.receive_json()
    assert result['success']
    assert [row['kind'] for row in result['result']['events']]==['window_on','target_changed']
    executor.assert_awaited_once()

async def test_p20_02_battery_is_bound_to_linked_device(hass):
    from homeassistant.helpers import device_registry
    registry=entity_registry.async_get(hass)
    devices=device_registry.async_get(hass)
    entry=MockConfigEntry(domain=DOMAIN,title='Battery room',data={'kind':'room','name':'Battery room','thermostat':'climate.battery_source'})
    entry.add_to_hass(hass)
    device=devices.async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','battery-device')},serial_number='SN-TEST')
    registry.async_get_or_create('climate','synthetic','battery-source',suggested_object_id='battery_source',device_id=device.id)
    battery=registry.async_get_or_create('sensor','synthetic','battery-level',device_id=device.id,original_device_class='battery',original_name='Knob')
    other=registry.async_get_or_create('sensor','synthetic','other-value',device_id=device.id,original_device_class='temperature')
    unrelated=registry.async_get_or_create('sensor','synthetic','unrelated-battery',original_device_class='battery')
    hass.states.async_set('climate.battery_source','heat',{'temperature':19,'current_temperature':18})
    hass.states.async_set(battery.entity_id,'10',{'unit_of_measurement':'%'})
    hass.states.async_set(other.entity_id,'5')
    hass.states.async_set(unrelated.entity_id,'1')
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    attrs=hass.states.get(entity).attributes
    assert attrs['device_available']
    assert len(attrs['batteries'])==1
    assert attrs['batteries'][0]['serial']=='SN-TEST'
    assert attrs['batteries'][0]['low']
    hass.states.async_set(battery.entity_id,'50')
    await hass.async_block_till_done()
    assert not hass.states.get(entity).attributes['batteries'][0]['low']
    hass.states.async_remove(battery.entity_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity).attributes['batteries'][0]['percentage'] is None
    hass.states.async_set('climate.battery_source','unavailable')
    await hass.async_block_till_done()
    assert not hass.states.get(entity).attributes['device_available']
    assert await hass.config_entries.async_unload(entry.entry_id)

async def test_p20_06_explicit_extra_device_and_opt_in_notification(hass):
    from homeassistant.helpers import device_registry
    from homeassistant.exceptions import HomeAssistantError
    registry=entity_registry.async_get(hass)
    devices=device_registry.async_get(hass)
    entry=MockConfigEntry(domain=DOMAIN,title='Alerts room',data={'kind':'room','name':'Alerts room','thermostat':'climate.alert_source'})
    entry.add_to_hass(hass)
    device=devices.async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','extra-knob')},manufacturer='tado°')
    battery=registry.async_get_or_create('sensor','synthetic','extra-level',device_id=device.id,original_device_class='battery',original_name='Extra knob')
    foreign=devices.async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','foreign-knob')},manufacturer='Other')
    foreign_battery=registry.async_get_or_create('sensor','synthetic','foreign-level',device_id=foreign.id,original_device_class='battery')
    hass.states.async_set(foreign_battery.entity_id,'1')
    hass.config_entries.async_update_entry(entry,data={**entry.data,'battery_devices':[device.id,foreign.id,'missing'],'battery_threshold':15,'battery_notifications':True})
    hass.states.async_set('climate.alert_source','heat',{'temperature':19,'current_temperature':18})
    hass.states.async_set(battery.entity_id,'14')
    calls=[]
    async def notify(call):
        calls.append(call.data)
    hass.services.async_register('persistent_notification','create',notify)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls)==1 and '14%' in calls[0]['message']
    preview=next(s for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    assert [row['entity_id'] for row in preview.attributes['batteries']]==[battery.entity_id]
    hass.states.async_set(battery.entity_id,'13')
    await hass.async_block_till_done()
    assert len(calls)==1
    hass.states.async_set(battery.entity_id,'90')
    await hass.async_block_till_done()
    async def fail(call):
        raise HomeAssistantError('synthetic outage')
    hass.services.async_register('persistent_notification','create',fail)
    hass.states.async_set(battery.entity_id,'15')
    await hass.async_block_till_done()
    hass.services.async_register('persistent_notification','create',notify)
    hass.states.async_set(battery.entity_id,'14')
    await hass.async_block_till_done()
    assert len(calls)==2
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_weather_import_is_bounded_idempotent_and_requires_source(hass,hass_ws_client,history_room):
    client=await hass_ws_client(hass)
    async def request(i,entity=history_room):
        await client.send_json({'id':i,'type':'advanced_tado/import_weather','entity_id':entity})
        return await client.receive_json()
    assert (await request(1,'sensor.missing'))['error']['code']=='invalid_entity'
    assert (await request(2))['error']['code']=='missing_source'
    household=MockConfigEntry(domain=DOMAIN,title='Household',data={'kind':'household'},options={'outdoor_temperature':'sensor.synthetic_outdoor'})
    household.add_to_hass(hass)
    base=dt_util.utcnow()-timedelta(hours=1)
    rows=[SimpleNamespace(last_updated=base+timedelta(seconds=t),state='heat',
          attributes={'current_temperature':temp,'temperature':20,'hvac_action':action})
          for t,temp,action in [(0,18,'idle'),(60,18,'heating'),(660,19,'idle')]]
    outside=SimpleNamespace(last_updated=base,state='5',attributes={'unit_of_measurement':'°C'})
    executor=AsyncMock(return_value={'climate.history_source':rows,'sensor.synthetic_outdoor':[outside]})
    with patch('homeassistant.components.recorder.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        first=await request(3)
        second=await request(4)
        assert first['result']=={'observed_cycles':1,'archive_cycles':1,'net_added':1}
        assert second['result']['net_added']==0
        assert executor.await_args.args[4]==['climate.history_source','sensor.synthetic_outdoor']
        assert executor.await_args.args[3]-executor.await_args.args[2]==timedelta(days=30)
        executor.side_effect=RuntimeError('synthetic unavailable')
        assert (await request(5))['error']['code']=='history_unavailable'


async def test_direct_room_history_preserves_unknown_power_and_outage(hass,hass_ws_client,history_room):
    registry=entity_registry.async_get(hass)
    direct=registry.async_get_or_create('sensor',DOMAIN,'synthetic_direct_readout')
    hass.states.async_set(direct.entity_id,'disconnected',{'advanced_tado_direct_readout':True,'device_available':False})
    base=dt_util.utcnow()-timedelta(minutes=10)
    rows=[SimpleNamespace(last_updated=base,attributes={'current_temperature':19,'target_temperature':21,'humidity':45,'heating':True}),
          SimpleNamespace(last_updated=base+timedelta(minutes=1),attributes={'device_available':False}),
          SimpleNamespace(last_updated=base+timedelta(minutes=2),attributes={'current_temperature':20,'target_temperature':21,'humidity':46,'heating':False})]
    executor=AsyncMock(return_value={direct.entity_id:rows})
    client=await hass_ws_client(hass)
    with patch('custom_components.advanced_tado.history_api.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        await client.send_json({'id':1,'type':'advanced_tado/history','entity_id':direct.entity_id,'period':'24h'})
        result=await client.receive_json()
        assert result['success']
        samples=result['result']['samples']
        assert [s['current_temperature'] for s in samples]==[19,None,20]
        assert [s['humidity'] for s in samples]==[45,None,46]
        assert all(s['heat_percentage'] is None for s in samples)
        assert samples[0]['heating'] is True and samples[2]['heating'] is False
        assert result['result']['analysis']['cycle_count']==0
        await client.send_json({'id':2,'type':'advanced_tado/import_weather','entity_id':direct.entity_id})
        result=await client.receive_json()
        assert result['error']['code']=='missing_source'
        executor.assert_awaited_once()


async def test_direct_room_binary_history_analysis(hass,hass_ws_client,history_room):
    registry=entity_registry.async_get(hass)
    direct=registry.async_get_or_create('sensor',DOMAIN,'synthetic_binary_readout')
    hass.states.async_set(direct.entity_id,'connected',{'advanced_tado_direct_readout':True,'current_temperature':18,'target_temperature':21})
    base=dt_util.utcnow()-timedelta(hours=3)
    rows=[]
    for i in range(6):
        for seconds,temp,heating in [(0,18,False),(60,18,True),(360,18.5,True),(660,19,False)]:
            rows.append(SimpleNamespace(last_updated=base+timedelta(seconds=i*1000+seconds),
                attributes={'current_temperature':temp,'target_temperature':21,'heating':heating}))
    rows.append(SimpleNamespace(last_updated=base+timedelta(seconds=6660),attributes={'heating':'unknown'}))
    executor=AsyncMock(return_value={direct.entity_id:rows})
    client=await hass_ws_client(hass)
    with patch('custom_components.advanced_tado.history_api.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        await client.send_json({'id':1,'type':'advanced_tado/history','entity_id':direct.entity_id,'period':'24h'})
        result=await client.receive_json()
    assert result['success']
    samples=result['result']['samples']
    assert all(s['heat_percentage'] is None for s in samples)
    assert samples[-1]['heating'] is None
    analysis=result['result']['analysis']
    assert analysis['cycle_count']==6
    assert analysis['rate']==6
    assert analysis['estimated_minutes']==30
    assert analysis['quality']['status']=='measured'
    assert analysis['quality']['mae_minutes']==0
    executor.assert_awaited_once()


async def test_direct_weather_import_idempotent_and_isolated(hass,hass_ws_client,history_room):
    from homeassistant.helpers.storage import Store
    from custom_components.advanced_tado.weather_learning import WeatherLearning
    direct_entry=MockConfigEntry(domain=DOMAIN,title='Direct import',data={'kind':'direct_room'})
    direct_entry.add_to_hass(hass)
    registry=entity_registry.async_get(hass)
    direct=registry.async_get_or_create('sensor',DOMAIN,'direct_import_readout',config_entry=direct_entry)
    hass.states.async_set(direct.entity_id,'connected',{'advanced_tado_direct_readout':True})
    archive=WeatherLearning(Store(hass,1,'synthetic.direct.import',private=True))
    hass.data[DOMAIN][direct_entry.entry_id]=SimpleNamespace(forecast=SimpleNamespace(weather=archive))
    household=MockConfigEntry(domain=DOMAIN,title='Household',data={'kind':'household'},options={'outdoor_temperature':'sensor.synthetic_outdoor'})
    household.add_to_hass(hass)
    base=dt_util.utcnow()-timedelta(hours=1)
    rows=[SimpleNamespace(last_updated=base+timedelta(seconds=t),state='connected',
          attributes={'advanced_tado_direct_readout':True,'current_temperature':temp,'target_temperature':20,'heating':heating,'mode':'heat'})
          for t,temp,heating in [(0,18,False),(60,18,True),(660,19,False)]]
    outside=SimpleNamespace(last_updated=base,state='5',attributes={'unit_of_measurement':'°C'})
    executor=AsyncMock(return_value={direct.entity_id:rows,'sensor.synthetic_outdoor':[outside]})
    client=await hass_ws_client(hass)
    with patch('homeassistant.components.recorder.get_instance',return_value=SimpleNamespace(async_add_executor_job=executor)):
        for request_id,added in [(1,1),(2,0)]:
            await client.send_json({'id':request_id,'type':'advanced_tado/import_weather','entity_id':direct.entity_id})
            result=await client.receive_json()
            assert result['success']
            assert result['result']=={'observed_cycles':1,'archive_cycles':1,'net_added':added}
        assert executor.await_args.args[4]==[direct.entity_id,'sensor.synthetic_outdoor']
        assert executor.await_args.args[3]-executor.await_args.args[2]==timedelta(days=30)
        assert len(archive.cycles)==1
        assert archive.cycles[0]['outdoor_temperature']==5
