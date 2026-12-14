"""Compare two forecasts frozen before the same observed outcome."""
from .reliability import reliability,MAX_EVIDENCE_AGE
from .history import reading
from .weather_learning import MIN_VALIDATIONS,MIN_IMPROVEMENT

def paired_validation(records,stamp):
    baseline=[]
    weather=[]
    for row in records:
        observed=reading(row.get('observed'),0,10**12)
        a=reading(row.get('error_minutes'),-1440,1440)
        b=reading(row.get('candidate_error_minutes'),-1440,1440)
        if observed is None or a is None or b is None or not 0<=stamp-observed<=MAX_EVIDENCE_AGE:
            continue
        baseline.append({'observed':observed,'error_minutes':a})
        weather.append({'observed':observed,'error_minutes':b})
    base=reliability(baseline,stamp)
    candidate=reliability(weather,stamp)
    qualified=(base['count']>=MIN_VALIDATIONS and base['mae_minutes']>0
               and candidate['mae_minutes']<=base['mae_minutes']*(1-MIN_IMPROVEMENT))
    return {'count':base['count'],'baseline':base,'weather':candidate,'qualified':qualified}
