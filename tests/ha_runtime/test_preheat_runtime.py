"""P19: passive HA room recommendation and priority guards."""
from datetime import timedelta
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry
from custom_components.advanced_tado.engine import Block

async def test_p19_08_room_preheat_is_read_only_and_respects_window(hass):
    domain='advanced_tado'
    source='climate.preheat_source'
    window='binary_sensor.preheat_window'
    hass.states.async_set(source,'heat',{'temperature':16,'current_temperature':18})
    hass.states.async_set(window,'off')
    entry=MockConfigEntry(domain=domain,title='Preheat',data={'kind':'room','name':'Preheat','thermostat':source,'window':window})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    runtime=hass.data[domain][entry.entry_id]
    now=dt_util.now()
    upcoming=now+timedelta(hours=2)
    runtime.controller.state.blocks=[Block(now.weekday(),now.hour*60+now.minute,16),Block(upcoming.weekday(),upcoming.hour*60+upcoming.minute,20)]
    stamp=now.timestamp()
    runtime.forecast.learned_cycles=[(stamp-100*i-1,2) for i in range(3)]
    runtime.predictions.completed=[{'observed':stamp-i-1,'error_minutes':-10} for i in range(5)]
    hass.states.async_set(source,'heat',{'temperature':16,'current_temperature':18.1})
    await hass.async_block_till_done()
    virtual=next(s for s in hass.states.async_all('climate') if s.attributes.get('advanced_tado_virtual'))
    assert virtual.attributes['preheat']['recommendation']['status']=='planned'
    assert virtual.attributes['preheat']['learned_rate']==2
    assert hass.states.get(source).attributes['temperature']==16
    hass.states.async_set(window,'on')
    await hass.async_block_till_done()
    assert hass.states.get(virtual.entity_id).attributes['preheat']['recommendation']['status']=='ineligible'
    assert hass.states.get(source).attributes['temperature']==16
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
