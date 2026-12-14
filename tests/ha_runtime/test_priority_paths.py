"""P10/P11: real HA events, virtual decisions only."""
import pytest
from pytest_homeassistant.common import MockConfigEntry

DOMAIN='advanced_tado'
SOURCE='climate.priority_source'
FLAGS={k:'binary_sensor.priority_'+k for k in ('window','away','vacation','boost')}

@pytest.fixture
async def priority_room(hass):
    hass.states.async_set(SOURCE,'heat',{'temperature':19,'current_temperature':18})
    for entity in FLAGS.values():
        hass.states.async_set(entity,'off')
    entry=MockConfigEntry(domain=DOMAIN,title='Priority room',data={'kind':'room','name':'Priority room','thermostat':SOURCE,**FLAGS})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity=next(s.entity_id for s in hass.states.async_all('climate') if s.attributes.get('advanced_tado_virtual'))
    yield entity
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

async def set_flag(hass,key,state):
    hass.states.async_set(FLAGS[key],state)
    await hass.async_block_till_done()

def planned(hass,entity):
    s=hass.states.get(entity)
    return s.attributes['planned_action'],s.attributes.get('temperature')

async def test_p10_03_priority_sequence(hass,priority_room):
    entity=priority_room
    assert planned(hass,entity)==('heat',15)
    for key,state,expected in [
        ('boost','on',('heat',21)),('away','on',('heat',10)),
        ('vacation','on',('heat',12)),('window','on',('off',None)),
        ('window','unavailable',('hold',None)),('window','off',('heat',12)),
        ('vacation','off',('heat',10)),('away','off',('heat',21)),
        ('boost','off',('heat',15))]:
        await set_flag(hass,key,state)
        assert planned(hass,entity)==expected
    assert hass.states.get(SOURCE).attributes['temperature']==19

async def test_p10_04_unavailable_advisory_flags(hass,priority_room):
    for key in ('away','vacation','boost'):
        await set_flag(hass,key,'on')
        await set_flag(hass,key,'unavailable')
        assert planned(hass,priority_room)==('heat',15)
    hass.states.async_remove(FLAGS['boost'])
    await hass.async_block_till_done()
    assert planned(hass,priority_room)==('heat',15)

async def test_p11_01_external_override_blocked_by_priority(hass,priority_room):
    for index,key in enumerate(('away','vacation','boost','window')):
        await set_flag(hass,key,'on')
        hass.states.async_set(SOURCE,'heat',{'temperature':20+index})
        await hass.async_block_till_done()
        assert hass.states.get(priority_room).attributes['preset_mode']=='schedule'
        await set_flag(hass,key,'off')
    hass.states.async_set(SOURCE,'heat',{'temperature':24})
    await hass.async_block_till_done()
    assert hass.states.get(priority_room).attributes['preset_mode']=='manual'
    assert planned(hass,priority_room)==('heat',24)
