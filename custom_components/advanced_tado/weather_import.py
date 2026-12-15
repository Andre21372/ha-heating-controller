"""Bounded historical import from configured local entities, with no cloud calls."""
from bisect import bisect_right
from datetime import datetime,timezone
from .analytics import MIN_GAIN,MIN_DURATION,MAX_GAP
from .history import reading
from .household import outdoor_celsius

IMPORT_DAYS=30
MAX_OUTDOOR_AGE=1800

def historical_cycles(room_rows,outdoor_rows):
    """Use the same observed HVAC-action definition as the live learner."""
    weather={s.last_updated.timestamp():outdoor_celsius(s.state,s.attributes.get('unit_of_measurement')) for s in outdoor_rows}
    times=sorted(weather)
    previous=active=None
    result=[]
    for state in sorted(room_rows,key=lambda s:s.last_updated):
        stamp=state.last_updated.timestamp()
        attrs=state.attributes
        indoor=reading(attrs.get('current_temperature'),-50,80)
        if attrs.get('advanced_tado_direct_readout') is True:
            target=reading(attrs.get('target_temperature'),5,25)
            heating=attrs.get('heating')
            valid_mode=state.state=='connected' and attrs.get('mode')=='heat'
        else:
            target=reading(attrs.get('temperature'),5,25)
            heating={'heating':True,'idle':False,'off':False}.get(attrs.get('hvac_action'))
            valid_mode=state.state=='heat'
        if not valid_mode or indoor is None or target is None or type(heating) is not bool:
            previous=active=None
            continue
        if previous is None or not 0<stamp-previous[0]<=MAX_GAP or target!=previous[1]:
            active=None
        elif heating and not previous[2]:
            index=bisect_right(times,stamp)-1
            outdoor=weather[times[index]] if index>=0 and stamp-times[index]<=MAX_OUTDOOR_AGE else None
            active=(stamp,indoor,outdoor)
        elif not heating and active is not None:
            start,initial,outdoor=active
            active=None
            if stamp-start>=MIN_DURATION and indoor-initial>=MIN_GAIN and outdoor is not None:
                result.append({'start':start,'end':stamp,'gain':indoor-initial,'outdoor_temperature':outdoor})
        previous=(stamp,target,heating)
    return result

async def import_weather(hass,archive,room_source,outdoor_source,stamp):
    """One bounded local recorder query, explicitly invoked by administrator."""
    from homeassistant.components.recorder import get_instance,history
    rows=await get_instance(hass).async_add_executor_job(
        history.get_significant_states,hass,
        datetime.fromtimestamp(stamp-IMPORT_DAYS*86400,timezone.utc),
        datetime.fromtimestamp(stamp,timezone.utc),
        [room_source,outdoor_source],None,False,False,False)
    cycles=historical_cycles(rows.get(room_source,[]),rows.get(outdoor_source,[]))
    before=len(archive.cycles)
    await archive.merge(stamp,cycles)
    return {'observed_cycles':len(cycles),'archive_cycles':len(archive.cycles),
            'net_added':len(archive.cycles)-before}
