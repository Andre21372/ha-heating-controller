"""Read battery measurements on linked and explicitly approved Tado devices."""
from .history import reading

LOW_BATTERY = 10

def battery_status(records,threshold=LOW_BATTERY):
    devices=[]
    for entity_id,name,serial,value in records:
        percentage=reading(value,0,100)
        devices.append({'entity_id':entity_id,'name':name,'serial':serial,
                        'percentage':percentage,'low':percentage is not None and percentage<=threshold})
    return devices


def tado_battery_device_ids(device_ids, get_device):
    """Fail closed for missing devices or unknown/non-Tado manufacturers."""
    approved=set()
    for device_id in device_ids:
        device=get_device(device_id)
        if device is not None and 'tado' in (device.manufacturer or '').casefold():
            approved.add(device_id)
    return approved
