"""Pure conversion of HA schedule helpers; never removes or changes legacy entities."""
from .controller import temperature, validate_blocks
from .engine import Block
DAYS=('monday','tuesday','wednesday','thursday','friday','saturday','sunday')

def minute(value):
    if not isinstance(value,str):
        raise ValueError('Expected HH:MM[:00]')
    bits=value.split(':')
    if len(bits) not in (2,3) or any(len(b)!=2 or not b.isascii() or not b.isdigit() for b in bits):
        raise ValueError('Expected HH:MM[:00]')
    h,m=map(int,bits[:2])
    if m>59 or h>24 or (h==24 and m!=0) or (len(bits)==3 and bits[2]!='00'):
        raise ValueError('Invalid minute')
    return h*60+m

def convert_schedule(helper):
    """Require exact 24h coverage each day, rejecting gaps, overlaps and missing data.

    Retain every original block boundary to preserve the next-block override deadline.
    Caller must explicitly resolve gaps instead of silently inventing temperatures.
    """
    result=[]
    for i,day in enumerate(DAYS):
        entries=helper.get(day)
        if not isinstance(entries,list) or not entries:
            raise ValueError(f'{day}: no schedule')
        if any(not isinstance(row,dict) or not isinstance(row.get('data'),dict) for row in entries):
            raise ValueError(f'{day}: invalid block')
        rows=sorted((minute(row.get('from')),minute(row.get('to')),temperature(row['data'].get('temperature'))) for row in entries)
        cursor=0
        for start,end,value in rows:
            if start!=cursor or end<=start or end>1440:
                raise ValueError(f'{day}: gap, overlap or invalid block')
            result.append(Block(i,start,value));cursor=end
        if cursor!=1440:
            raise ValueError(f'{day}: incomplete day')
    return validate_blocks(result)
