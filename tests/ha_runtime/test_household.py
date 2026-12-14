"""Central household sources, configuration lifecycle and read-only isolation."""
from homeassistant import data_entry_flow
from homeassistant.const import UnitOfTemperature
from pytest_homeassistant.common import MockConfigEntry

DOMAIN='advanced_tado'

async def test_household_flow_sources_and_clear(hass):
    result=await hass.config_entries.flow.async_init(DOMAIN,context={'source':'user'})
    result=await hass.config_entries.flow.async_configure(result['flow_id'],{'next_step_id':'household'})
    assert result['type']==data_entry_flow.FlowResultType.FORM
    hass.states.async_set('sensor.outdoor','8',{'device_class':'temperature','unit_of_measurement':UnitOfTemperature.CELSIUS})
    hass.states.async_set('binary_sensor.presence','on')
    sources={'outdoor_temperature':'sensor.outdoor','presence':'binary_sensor.presence'}
    result=await hass.config_entries.flow.async_configure(result['flow_id'],sources)
    assert result['type']==data_entry_flow.FlowResultType.CREATE_ENTRY
    entry=result['result']
    await hass.async_block_till_done()
    def attrs():
        return next(s.attributes for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_household'))
    assert attrs()['outdoor_temperature']=='8'
    assert attrs()['presence']=='on'
    hass.states.async_set('sensor.outdoor','9',{'unit_of_measurement':'°C'})
    hass.states.async_set('binary_sensor.presence','off')
    await hass.async_block_till_done()
    assert attrs()['outdoor_temperature']=='9'
    assert attrs()['presence']=='off'
    result=await hass.config_entries.flow.async_init(DOMAIN,context={'source':'user'})
    result=await hass.config_entries.flow.async_configure(result['flow_id'],{'next_step_id':'household'})
    assert result['reason']=='already_configured'
    result=await hass.config_entries.options.async_init(entry.entry_id)
    assert result['type']==data_entry_flow.FlowResultType.FORM
    result=await hass.config_entries.options.async_configure(result['flow_id'],{})
    assert result['type']==data_entry_flow.FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert attrs()['outdoor_temperature'] is None
    assert attrs()['presence'] is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert not [s for s in hass.states.async_all('climate') if s.attributes.get('advanced_tado_virtual')]


async def test_shared_outdoor_context_updates_all_rooms(hass):
    household=MockConfigEntry(domain=DOMAIN,title='Household',data={'kind':'household'},options={'outdoor_temperature':'sensor.outdoor_shared'})
    household.add_to_hass(hass)
    hass.states.async_set('sensor.outdoor_shared','50',{'unit_of_measurement':'°F'})
    assert await hass.config_entries.async_setup(household.entry_id)
    for i in range(2):
        source=f'climate.shared_room_{i}'
        hass.states.async_set(source,'heat',{'temperature':19,'current_temperature':18})
        room=MockConfigEntry(domain=DOMAIN,title=f'Room {i}',data={'kind':'room','name':f'Room {i}','thermostat':source})
        room.add_to_hass(hass)
        assert await hass.config_entries.async_setup(room.entry_id)
    await hass.async_block_till_done()
    def readings():
        return [s.attributes['outdoor_temperature'] for s in hass.states.async_all('sensor') if s.attributes.get('advanced_tado_preview')]
    assert readings()==[10,10]
    hass.states.async_set('sensor.outdoor_shared','7',{'unit_of_measurement':'°C'})
    await hass.async_block_till_done()
    assert readings()==[7,7]
    hass.states.async_set('sensor.outdoor_shared','unavailable',{'unit_of_measurement':'°C'})
    await hass.async_block_till_done()
    assert readings()==[None,None]
    assert await hass.config_entries.async_unload(household.entry_id)
    await hass.async_block_till_done()
    assert readings()==[None,None]
