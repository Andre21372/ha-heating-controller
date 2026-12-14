"""Shared household temperature evidence, without actuator or network access."""
from .history import reading

def outdoor_celsius(value, unit):
    """Normalize a measured value; never substitute an unknown value."""
    if unit == '°F':
        value = reading(value, -148, 212)
        return None if value is None else reading((value-32)*5/9, -60, 60)
    if unit == '°C':
        return reading(value, -60, 60)
    return None

def household_outdoor(states):
    """Use only the integration's singleton read-only context sensor."""
    context = next((state for state in states.async_all('sensor')
                    if state.attributes.get('advanced_tado_household') is True), None)
    if context is None:
        return None
    attrs = context.attributes
    return outdoor_celsius(attrs.get('outdoor_temperature'), attrs.get('outdoor_unit'))
