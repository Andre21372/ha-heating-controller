"""Read-only room recommendation, separate from the controller decision."""
from statistics import median
from .analytics import MIN_CYCLES
from .preheat import recommendation, MAX_RATE_AGE
from .reliability import reliability
from .model_selection import select_model
from .paired_validation import paired_validation

def room_preheat(runtime, now, actual, *, eligible, outdoor_temperature=None):
    stamp = now.timestamp()
    cycles = [(end,rate) for end,rate in runtime.forecast.learned_cycles
              if 0 <= stamp-end <= MAX_RATE_AGE]
    rate = stamp_rate = None
    if len(cycles) >= MIN_CYCLES:
        rate = median(value for end,value in cycles)
        stamp_rate = max(end for end,value in cycles)
    quality = reliability(runtime.predictions.completed,stamp)
    plan = recommendation(runtime.controller.state.blocks,now,
                          (actual or {}).get('temperature'),rate,stamp_rate,
                          quality,eligible=eligible)
    weather=getattr(runtime.forecast,'weather',None)
    evidence=weather.assess(stamp,outdoor_temperature) if weather is not None else None
    selection=select_model(plan,evidence,rate,stamp_rate,quality,stamp)
    paired=paired_validation(runtime.predictions.paired_completed,stamp)
    return {'paired_validation':paired,'model_selection':selection,'weather_evidence':evidence,'recommendation':plan,'reliability':quality,
            'learned_rate':rate,'learned_cycle_count':len(cycles),
            'outdoor_temperature':outdoor_temperature}
