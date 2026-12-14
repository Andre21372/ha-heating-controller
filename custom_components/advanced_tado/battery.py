"""Read explicit battery measurements on the linked thermostat device only."""
from .history import reading

LOW_BATTERY = 10

def battery_status(records):
    devices=[]
    for entity_id,name,serial,value in records:
        percentage=reading(value,0,100)
        devices.append({'entity_id':entity_id,'name':name,'serial':serial,
                        'percentage':percentage,'low':percentage is not None and percentage<=LOW_BATTERY})
    return devices
