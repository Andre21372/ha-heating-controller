"""P20: existing room battery options, reload and isolation."""
from homeassistant import data_entry_flow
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
    result=await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':[device.id],'battery_threshold':15,'battery_notifications':False})
    assert result['type']==data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    preview=next(s for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview'))
    assert preview.attributes['batteries'][0]['low']
    assert entry.data['battery_threshold']==10
    assert entry.options['battery_threshold']==15
    assert hass.states.get(virtual).attributes['temperature']==22
    assert hass.states.get('climate.options_source').attributes['temperature']==19
    result=await hass.config_entries.options.async_init(entry.entry_id)
    result=await hass.config_entries.options.async_configure(result['flow_id'],{'battery_devices':[],'battery_threshold':5,'battery_notifications':False})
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
