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
