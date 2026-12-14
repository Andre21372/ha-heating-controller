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
