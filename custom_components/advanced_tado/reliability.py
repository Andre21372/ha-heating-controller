"""Descriptive evidence from completed, previously frozen forecasts."""
from math import ceil
from .history import reading

MAX_EVIDENCE_AGE = 30*86400
MIN_VALIDATIONS = 5
TOLERANCE_MINUTES = 10

def reliability(records, now):
    """Report observed accuracy, not a calibrated probability.

    Positive error means overprediction. A safety margin uses the empirical
    80th percentile of nonnegative underprediction magnitudes.
    """
    errors = []
    for row in records:
        observed = reading(row.get('observed'),0,10**12)
        error = reading(row.get('error_minutes'),-1440,1440)
        if observed is None or error is None or not 0 <= now-observed <= MAX_EVIDENCE_AGE:
            continue
        errors.append((observed,error))
    recent = [error for stamp,error in sorted(errors)[-20:]]
    count = len(recent)
    result = {'count':count,'status':'insufficient_data','mae_minutes':None,
              'bias_minutes':None,'within_tolerance_percent':None,
              'tolerance_minutes':TOLERANCE_MINUTES,'margin_minutes':None}
    if count < MIN_VALIDATIONS:
        return result
    under = sorted(max(0,-error) for error in recent)
    result.update(status='measured',
                  mae_minutes=round(sum(abs(e) for e in recent)/count,1),
                  bias_minutes=round(sum(recent)/count,1),
                  within_tolerance_percent=round(100*sum(abs(e)<=TOLERANCE_MINUTES for e in recent)/count,1),
                  margin_minutes=under[ceil(.8*count)-1])
    return result
