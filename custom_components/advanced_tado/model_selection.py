"""Automatic shadow model selection; never replaces the live baseline advice."""
from .history import reading
from .preheat import MAX_RATE_AGE
from .weather_learning import MIN_VALIDATIONS,MIN_IMPROVEMENT

def select_model(plan,evidence,baseline_rate,baseline_stamp,quality,stamp):
    """Select a candidate for practical validation, not physical actuation.

    Historical full-archive comparisons are exploratory, not proof against
    the current short-window baseline. Require recent independent evidence
    before promoting a weather candidate to a recommendation.
    """
    result={'selected_model':'baseline','active_model':'baseline','reason':'insufficient_evidence',
            'candidate_rate':None}
    if plan['status'] not in ('planned','start_due'):
        result['reason']='baseline_not_ready'
        return result
    if evidence is None or evidence.get('qualified') is not True:
        return result
    rate=reading(evidence.get('candidate_rate'),0.000001,100)
    if rate is None:
        result['reason']='no_matching_weather'
        return result
    if (baseline_rate is None or baseline_stamp is None
            or not 0<=stamp-baseline_stamp<=MAX_RATE_AGE
            or quality.get('status')!='measured'):
        result['reason']='baseline_not_ready'
        return result
    recent=evidence.get('recent_validation',{})
    baseline=reading(recent.get('baseline_mae'),0,1440)
    candidate=reading(recent.get('weather_mae'),0,1440)
    if (recent.get('validation_count',0)<MIN_VALIDATIONS or baseline is None
            or baseline<=0 or candidate is None or candidate>baseline*(1-MIN_IMPROVEMENT)):
        result['reason']='recent_validation_required'
        return result
    result.update(selected_model='weather',reason='qualified_shadow',candidate_rate=rate)
    return result
