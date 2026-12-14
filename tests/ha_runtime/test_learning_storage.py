"""P18: private per-room learning evidence survives HA entry reload."""
from pytest_homeassistant.common import MockConfigEntry
from homeassistant.util import dt as dt_util

async def test_p18_23_learning_storage_reload(hass):
    domain='advanced_tado'
    source='climate.learning_storage_source'
    hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18})
    entry=MockConfigEntry(domain=domain,title='Learning',data={'kind':'room','name':'Learning','thermostat':source})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    observer=hass.data[domain][entry.entry_id].forecast
    base=dt_util.utcnow().timestamp()-4000
    for i in range(3):
        t=base+i*1000
        for offset,temp,heat in [(0,18,False),(60,18,True),(660,19,False)]:
            await observer.update(t+offset,{'temperature':temp,'target':20},eligible=True,heating=heat)
    assert observer.rate==6
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    restored=hass.data[domain][entry.entry_id].forecast
    assert restored is not observer
    assert restored.rate==6
    assert len(restored.learned_cycles)==3
    assert restored.previous is None
    assert restored.active_cycle is None
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
