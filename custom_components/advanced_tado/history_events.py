"""Observed room-state transitions; no inferred events across unknown data."""
from math import isfinite
from .history import reading

def observed_events(rows,start,end):
    previous={}
    events=[]
    ordered={}
    for stamp,attrs in rows:
        if isfinite(stamp) and stamp<=end:
            ordered[stamp]=attrs
    for stamp,attrs in sorted(ordered.items()):
        for key in ('window','away','vacation','boost'):
            value=attrs.get(key)
            if value not in ('on','off'):
                previous.pop(key,None)
                continue
            if start<stamp and key in previous and previous[key]!=value:
                events.append({'time':stamp,'kind':key+'_'+value})
            previous[key]=value
        target=reading(attrs.get('target_temperature'),5,25)
        if target is None:
            previous.pop('target',None)
        else:
            if start<stamp and 'target' in previous and previous['target']!=target:
                events.append({'time':stamp,'kind':'target_changed','value':target})
            previous['target']=target
    return events
