"""P18: isolated HA event registration and observation evidence."""
from pytest_homeassistant.common import MockConfigEntry

DOMAIN='advanced_tado'

async def test_p18_13_source_events_freeze_and_complete_forecast(hass):
    source='climate.forecast_event_source'
    window='binary_sensor.forecast_window'
    hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18,'hvac_action':'idle'})
    hass.states.async_set(window,'off')
    entry=MockConfigEntry(domain=DOMAIN,title='Forecast event',data={'kind':'room','name':'Forecast event','thermostat':source,'window':window})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    runtime=hass.data[DOMAIN][entry.entry_id]
    from homeassistant.util import dt as dt_util
    runtime.forecast.learn(2,dt_util.utcnow().timestamp()-1)
    assert runtime.forecast.previous is None
    hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18.1,'hvac_action':'idle'})
    await hass.async_block_till_done()
    assert runtime.predictions.pending is None
    hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18,'hvac_action':'heating'})
    await hass.async_block_till_done()
    assert runtime.predictions.pending['predicted_minutes']==60
    hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':20,'hvac_action':'idle'})
    await hass.async_block_till_done()
    assert runtime.predictions.pending is None
    assert len(runtime.predictions.completed)==1
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

async def test_p18_14_window_and_unavailable_source_break_continuity(hass):
    from homeassistant.util import dt as dt_util
    source='climate.forecast_break_source'
    window='binary_sensor.forecast_break_window'
    hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18,'hvac_action':'idle'})
    hass.states.async_set(window,'off')
    entry=MockConfigEntry(domain=DOMAIN,title='Forecast break',data={'kind':'room','name':'Forecast break','thermostat':source,'window':window})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    runtime=hass.data[DOMAIN][entry.entry_id]
    runtime.forecast.learn(2,dt_util.utcnow().timestamp()-1)
    async def start():
        hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18.1,'hvac_action':'idle'})
        await hass.async_block_till_done()
        hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18,'hvac_action':'heating'})
        await hass.async_block_till_done()
        assert runtime.predictions.pending is not None
    await start()
    hass.states.async_set(window,'on')
    await hass.async_block_till_done()
    assert runtime.predictions.pending is None
    hass.states.async_set(window,'off')
    await hass.async_block_till_done()
    await start()
    hass.states.async_set(source,'unavailable')
    await hass.async_block_till_done()
    assert runtime.predictions.pending is None
    assert runtime.predictions.completed==[]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
