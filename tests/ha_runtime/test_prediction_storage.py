"""P18: HA private storage lifecycle with isolated room entities."""
from pytest_homeassistant.common import MockConfigEntry

DOMAIN='advanced_tado'

async def test_p18_06_room_forecast_storage_isolation_and_reload(hass):
    entries=[]
    for index in (1,2):
        source=f'climate.forecast_source_{index}'
        hass.states.async_set(source,'heat',{'temperature':20,'current_temperature':18})
        entry=MockConfigEntry(domain=DOMAIN,title=f'Forecast {index}',data={'kind':'room','name':f'Forecast {index}','thermostat':source})
        entry.add_to_hass(hass)
        assert await hass.config_entries.async_setup(entry.entry_id)
        entries.append(entry)
    await hass.async_block_till_done()
    first,second=entries
    first_ledger=hass.data[DOMAIN][first.entry_id].predictions
    second_ledger=hass.data[DOMAIN][second.entry_id].predictions
    assert await first_ledger.record(1000,18,20,60)
    assert second_ledger.pending is None
    assert await second_ledger.record(2000,17,20,90)
    assert await hass.config_entries.async_unload(first.entry_id)
    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()
    restored=hass.data[DOMAIN][first.entry_id].predictions
    assert restored is not first_ledger
    assert restored.pending['predicted_minutes']==60
    assert await restored.observe(4300,20,continuous=True)
    assert second_ledger.pending['predicted_minutes']==90
    assert await hass.config_entries.async_unload(first.entry_id)
    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()
    restored=hass.data[DOMAIN][first.entry_id].predictions
    assert restored.pending is None
    assert restored.completed[0]['actual_minutes']==55
    for entry in entries:
        assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
