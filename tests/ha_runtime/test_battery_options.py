"""P20: existing room battery options, reload and isolation."""
from homeassistant import data_entry_flow
import pytest
from homeassistant.helpers import device_registry, entity_registry
from pytest_homeassistant.common import MockConfigEntry

DOMAIN='advanced_tado'

async def test_p20_09_battery_options_reload(hass):
    entry=MockConfigEntry(domain=DOMAIN,title='Options room',data={'kind':'room','name':'Options room','thermostat':'climate.options_source','battery_threshold':10})
    entry.add_to_hass(hass)
    device=device_registry.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','options-knob')},manufacturer='tado°')
    battery=entity_registry.async_get(hass).async_get_or_create('sensor','synthetic','options-battery',device_id=device.id,original_device_class='battery')
    hass.states.async_set(battery.entity_id,'14')
    hass.states.async_set('climate.options_source','heat',{'temperature':19,'current_temperature':18})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    virtual=next(s.entity_id for s in hass.states.async_all('climate') if s.attributes.get('advanced_tado_virtual'))
    await hass.services.async_call('climate','set_temperature',{'entity_id':virtual,'temperature':22},blocking=True)
    await hass.async_block_till_done()
    result=await hass.config_entries.options.async_init(entry.entry_id)
    assert result['type']==data_entry_flow.FlowResultType.FORM
    result=await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':['missing'],'battery_threshold':15,'battery_notifications':False})
    assert result['errors']['battery_devices']=='invalid_battery_devices'
    assert not entry.options
    with pytest.raises(data_entry_flow.InvalidData):
        await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':[],'battery_threshold':15,'battery_notifications':False,'battery_mobile_recipients':['email']})
    assert not entry.options
    # A formerly registered recipient remains selectable in the form snapshot,
    # but must be rejected by the handler if its service has disappeared.
    async def notify(call):
        pass
    hass.services.async_register('notify','mobile_app_test',notify)
    result=await hass.config_entries.options.async_init(entry.entry_id)
    hass.services.async_remove('notify','mobile_app_test')
    result=await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':[],'battery_threshold':15,'battery_notifications':False,'battery_mobile_recipients':['mobile_app_test']})
    assert result['errors']['battery_mobile_recipients']=='invalid_mobile_recipients'
    assert not entry.options
    hass.services.async_register('notify','mobile_app_test',notify)
    result=await hass.config_entries.options.async_init(entry.entry_id)
    result=await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':[device.id],'battery_threshold':15,'battery_notifications':False,'battery_mobile_recipients':['mobile_app_test']})
    assert result['type']==data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    preview=next(s for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    assert preview.attributes['batteries'][0]['low']
    assert entry.data['battery_threshold']==10
    assert entry.options['battery_threshold']==15
    assert entry.options['battery_mobile_recipients']==['mobile_app_test']
    assert hass.states.get(virtual).attributes['temperature']==22
    assert hass.states.get('climate.options_source').attributes['temperature']==19
    result=await hass.config_entries.options.async_init(entry.entry_id)
    result=await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':[],'battery_threshold':5,'battery_notifications':False,'battery_mobile_recipients':[]})
    assert result['type']==data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    preview=next(s for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    assert preview.attributes['batteries']==[]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

async def test_p20_10_cloud_options_rejected(hass):
    entry=MockConfigEntry(domain=DOMAIN,title='Cloud',data={'kind':'cloud','home_id':'1'})
    entry.add_to_hass(hass)
    result=await hass.config_entries.options.async_init(entry.entry_id)
    assert result['type']==data_entry_flow.FlowResultType.ABORT
    assert result['reason']=='room_only'


async def test_p20_12_mobile_delivery_isolated(hass):
    from homeassistant.exceptions import HomeAssistantError
    entry=MockConfigEntry(domain=DOMAIN,title='Mobile room',data={'kind':'room','name':'Mobile room','thermostat':'climate.mobile_source'},options={'battery_mobile_recipients':['mobile_app_a','mobile_app_b','email'],'battery_notifications':True})
    entry.add_to_hass(hass)
    device=device_registry.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','mobile-knob')},manufacturer='Tado',serial_number='SN-TEST')
    battery=entity_registry.async_get(hass).async_get_or_create('sensor','synthetic','mobile-battery',device_id=device.id,original_device_class='battery')
    hass.config_entries.async_update_entry(entry,data={**entry.data,'battery_devices':[device.id]})
    calls=[]
    async def notify(call):
        calls.append((call.service,call.data))
    async def fail(call):
        raise HomeAssistantError('synthetic outage')
    hass.services.async_register('notify','mobile_app_a',notify)
    hass.services.async_register('notify','mobile_app_b',fail)
    hass.services.async_register('notify','email',notify)
    hass.services.async_register('persistent_notification','create',notify)
    hass.states.async_set(battery.entity_id,'10')
    hass.states.async_set('climate.mobile_source','heat',{'temperature':19})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert [name for name,_ in calls]==['create','mobile_app_a']
    hass.services.async_register('notify','mobile_app_b',notify)
    hass.states.async_set(battery.entity_id,'9')
    await hass.async_block_till_done()
    assert [name for name,_ in calls]==['create','mobile_app_a','mobile_app_b']
    assert 'SN-TEST' in calls[-1][1]['message']
    hass.states.async_set(battery.entity_id,'90')
    await hass.async_block_till_done()
    hass.states.async_set(battery.entity_id,'10')
    await hass.async_block_till_done()
    assert [name for name,_ in calls]==['create','mobile_app_a','mobile_app_b']*2
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_p20_13_registry_lifecycle(hass):
    """Late registration, metadata updates, rename and removal refresh subscriptions."""
    entry=MockConfigEntry(domain=DOMAIN,title='Registry room',data={'kind':'room','name':'Registry room','thermostat':'climate.registry_source'})
    entry.add_to_hass(hass)
    devices=device_registry.async_get(hass)
    registry=entity_registry.async_get(hass)
    device=devices.async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','registry-knob')},manufacturer='Tado')
    hass.config_entries.async_update_entry(entry,data={**entry.data,'battery_devices':[device.id]})
    hass.states.async_set('climate.registry_source','heat',{'temperature':19})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    preview=next(s.entity_id for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    def rows():
        return hass.states.get(preview).attributes['batteries']
    assert rows()==[]
    battery=registry.async_get_or_create('sensor','synthetic','registry-battery',device_id=device.id,original_device_class='battery',original_name='Original')
    await hass.async_block_till_done()
    hass.states.async_set(battery.entity_id,'9')
    await hass.async_block_till_done()
    assert rows()[0]['percentage']==9 and rows()[0]['low']
    registry.async_update_entity(battery.entity_id,name='Renamed knob')
    await hass.async_block_till_done()
    assert rows()[0]['name']=='Renamed knob'
    devices.async_update_device(device.id,serial_number='SN-UPDATED')
    await hass.async_block_till_done()
    assert rows()[0]['serial']=='SN-UPDATED'
    renamed=registry.async_update_entity(battery.entity_id,new_entity_id='sensor.renamed_registry_battery')
    await hass.async_block_till_done()
    hass.states.async_set(renamed.entity_id,'80')
    await hass.async_block_till_done()
    assert rows()[0]['entity_id']==renamed.entity_id and rows()[0]['percentage']==80
    devices.async_update_device(device.id,manufacturer='Foreign')
    await hass.async_block_till_done()
    assert rows()==[]
    devices.async_update_device(device.id,manufacturer='Tado')
    await hass.async_block_till_done()
    assert len(rows())==1
    registry.async_remove(renamed.entity_id)
    await hass.async_block_till_done()
    assert rows()==[]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_p20_15_rename_preserves_alert_episode(hass):
    entry=MockConfigEntry(domain=DOMAIN,title='Rename alert room',data={'kind':'room','name':'Rename alert room','thermostat':'climate.rename_source','battery_notifications':True})
    entry.add_to_hass(hass)
    device=device_registry.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,identifiers={('synthetic','rename-knob')},manufacturer='Tado')
    registry=entity_registry.async_get(hass)
    battery=registry.async_get_or_create('sensor','synthetic','rename-battery',device_id=device.id,original_device_class='battery')
    hass.config_entries.async_update_entry(entry,data={**entry.data,'battery_devices':[device.id]})
    calls=[]
    async def notify(call):
        calls.append(call.data)
    hass.services.async_register('persistent_notification','create',notify)
    hass.states.async_set(battery.entity_id,'9')
    hass.states.async_set('climate.rename_source','heat',{'temperature':19})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls)==1
    renamed=registry.async_update_entity(battery.entity_id,new_entity_id='sensor.renamed_alert_battery')
    await hass.async_block_till_done()
    hass.states.async_set(renamed.entity_id,'8')
    await hass.async_block_till_done()
    assert len(calls)==1
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(calls)==1
    hass.states.async_set(renamed.entity_id,'90')
    await hass.async_block_till_done()
    hass.states.async_set(renamed.entity_id,'10')
    await hass.async_block_till_done()
    assert len(calls)==2
    assert calls[0]['notification_id']==calls[1]['notification_id']
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
