"""Model selection never promotes a candidate before practical acceptance."""
import pathlib,sys,types,unittest
package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.model_selection import select_model

class SelectionTests(unittest.TestCase):
    def test_select_and_fallback(self):
        plan={'status':'planned'}
        recent={'validation_count':20,'baseline_mae':20,'weather_mae':10}
        evidence={'qualified':True,'candidate_rate':2,'recent_validation':recent}
        def select(e=evidence,p=plan,rate=2,stamp=999,quality={'status':'measured'}):
            return select_model(p,e,rate,stamp,quality,1000)
        self.assertEqual(select()['selected_model'],'weather')
        self.assertEqual(select()['active_model'],'baseline')
        self.assertEqual(select(None)['reason'],'insufficient_evidence')
        self.assertEqual(select({'qualified':False})['reason'],'insufficient_evidence')
        self.assertEqual(select({**evidence,'candidate_rate':None})['reason'],'no_matching_weather')
        self.assertEqual(select(p={'status':'ineligible'})['reason'],'baseline_not_ready')
        for rate,stamp,quality in [(None,999,{'status':'measured'}),(2,None,{'status':'measured'}),(2,1001,{'status':'measured'}),(2,999,{'status':'insufficient_data'})]:
            self.assertEqual(select(rate=rate,stamp=stamp,quality=quality)['reason'],'baseline_not_ready')
        for bad in [{'validation_count':19},{'baseline_mae':None},{'baseline_mae':0},{'weather_mae':None},{'weather_mae':19}]:
            self.assertEqual(select({**evidence,'recent_validation':{**recent,**bad}})['reason'],'recent_validation_required')
