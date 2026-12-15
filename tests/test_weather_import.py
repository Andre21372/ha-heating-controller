"""Historical import does not invent continuity or future weather observations."""
import pathlib,sys,types,unittest
from datetime import datetime,timezone
from types import SimpleNamespace as NS
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.weather_import import historical_cycles

def room(t,indoor=18,action='idle',target=20,state='heat'):
    return NS(last_updated=datetime.fromtimestamp(t,timezone.utc),state=state,
              attributes={'current_temperature':indoor,'temperature':target,'hvac_action':action})

def outside(t,value='5'):
    return NS(last_updated=datetime.fromtimestamp(t,timezone.utc),state=value,attributes={'unit_of_measurement':'°C'})

class HistoricalImportTests(unittest.TestCase):
    def test_completed_cycle_and_no_future_weather(self):
        rows=[room(1000),room(1060,action='heating'),room(1660,19)]
        self.assertEqual(historical_cycles(rows,[outside(1000),outside(1100,'20')]),
                         [{'start':1060,'end':1660,'gain':1,'outdoor_temperature':5}])
        for weather in ([],[outside(1100)],[outside(0,'unknown')],[outside(1000,'unknown')]):
            self.assertEqual(historical_cycles(rows,weather),[])
    def test_invalid_interrupted_short_low_gain_and_target_changes(self):
        for rows in ([room(1000),room(1060,action='heating'),room(2000,19)],
                     [room(1000),room(1060,action='heating'),room(1660,18.1)],
                     [room(1000),room(1060,action='heating'),room(1200,19)],
                     [room(1000),room(1060,action='heating'),room(1660,19,target=21)],
                     [room(1000),room(1060,action='heating'),room(1300,state='unavailable'),room(1660,19)]):
            self.assertEqual(historical_cycles(rows,[outside(1000)]),[])

    def test_intermediate_heating_and_idle_without_active_cycle(self):
        rows=[room(1000),room(1030),room(1060,action='heating'),
              room(1360,18.5,action='heating'),room(1660,19),room(1720,19)]
        self.assertEqual(historical_cycles(rows,[outside(1000)]),
                         [{'start':1060,'end':1660,'gain':1,'outdoor_temperature':5}])


def direct(t, indoor=18, heating=False, target=20, state='connected', mode='heat'):
    return NS(last_updated=datetime.fromtimestamp(t,timezone.utc),state=state,
              attributes={'advanced_tado_direct_readout':True,'current_temperature':indoor,
                          'target_temperature':target,'heating':heating,'mode':mode})

class DirectHistoricalImportTests(unittest.TestCase):
    def test_direct_completed_cycle_and_no_future_weather(self):
        rows=[direct(1000),direct(1060,heating=True),direct(1360,18.5,True),direct(1660,19)]
        expected=[{'start':1060,'end':1660,'gain':1,'outdoor_temperature':5}]
        self.assertEqual(historical_cycles(rows,[outside(1000),outside(1100,'20')]),expected)
        self.assertEqual(historical_cycles(rows,[outside(1100)]),[])
        self.assertEqual(historical_cycles(rows,[outside(0,'unknown')]),[])

    def test_direct_invalid_activity_outage_and_target_change(self):
        for broken in (direct(1360,18.5,None),direct(1360,18.5,1),
                       direct(1360,18.5,True,state='disconnected'),
                       direct(1360,18.5,True,mode='off'),
                       direct(1360,18.5,True,target=22)):
            rows=[direct(1000),direct(1060,heating=True),broken,direct(1660,19)]
            self.assertEqual(historical_cycles(rows,[outside(1000)]),[])
