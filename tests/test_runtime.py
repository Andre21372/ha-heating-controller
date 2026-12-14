import sys, pathlib, unittest, copy, types
# Import the pure runtime package without importing HA-specific package initialization.
package=types.ModuleType('advanced_tado');package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')];sys.modules.setdefault('advanced_tado',package)
from advanced_tado.runtime import CloudRuntime
from advanced_tado.tado.auth import Tokens, AuthError
from advanced_tado.mapping import homes,zones,zone_snapshot
class Store:
    def __init__(self,data=None): self.data=data;self.saves=[]
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data): self.data=copy.deepcopy(data);self.saves.append(copy.deepcopy(data))
class Response:
    def __init__(self,status,data,headers=None): self.status=status;self.data=data;self.headers=headers or {}
    async def __aenter__(self): return self
    async def __aexit__(self,*args): pass
    async def json(self,**kwargs): return self.data
class Session:
    def __init__(self,store): self.store=store;self.debits=[]
    def get(self,*args,**kwargs): self.debits.append(self.store.data['quota']['remaining']);return Response(200,{'zoneStates':{}},{'RateLimit':'"perday";r=50'})
    def post(self,*args,**kwargs): return Response(200,{'access_token':'a','refresh_token':'new','expires_in':3600})
class TestRuntime(unittest.IsolatedAsyncioTestCase):
    async def test_persistent_debit(self):
        st=Store();r=CloudRuntime(st,Session(st),lambda:100);r.auth.tokens=Tokens('a','r',500);await r.read('/me');self.assertEqual(r.session.debits,[99]);self.assertEqual(st.data['quota']['remaining'],50);r2=CloudRuntime(st,Session(st),lambda:200);await r2.load();self.assertEqual(r2.cloud.remaining,50)
    async def test_refresh_restored(self):
        st=Store({'refresh':'r'});r=CloudRuntime(st,Session(st),lambda:100);await r.load();self.assertEqual(await r.auth.access(),'a');self.assertTrue(any(x.get('refresh_uncertain') for x in st.saves));self.assertEqual(st.data['refresh'],'new');self.assertFalse(st.data['refresh_uncertain'])
    async def test_uncertain_refresh(self):
        st=Store({'refresh':'r','refresh_uncertain':True});r=CloudRuntime(st,Session(st),lambda:100);await r.load();with_error=False
        with self.assertRaises(AuthError): await r.auth.access()
    async def test_cache(self):
        st=Store();r=CloudRuntime(st,Session(st),lambda:100);r.auth.tokens=Tokens('a','r',500);await r.read('/homes/1/zoneStates');await r.read('/homes/1/zoneStates');self.assertEqual(len(r.session.debits),1)
    async def test_storage_failure_prevents_request(self):
        class Broken(Store):
            async def async_save(self,data): raise OSError('disk')
        st=Broken();r=CloudRuntime(st,Session(st),lambda:100);r.auth.tokens=Tokens('a','r',500)
        with self.assertRaises(OSError): await r.read('/me')
        self.assertEqual(r.session.debits,[])
    def test_mapping(self):
        self.assertEqual(homes({'homes':[{'id':1,'name':'Home'}]}),{'1':'Home'});self.assertEqual(zones([{'id':3,'name':'Room','type':'HEATING'},{'id':4,'name':'Water','type':'HOT_WATER'}]),{'3':'Room'})
    def test_zone_snapshot(self):
        p={'zoneStates':{'3':{'activityDataPoints':{'heatingPower':{'percentage':40}},'openWindow':None}}};self.assertEqual(zone_snapshot(p,'3'),{'heat_percentage':40,'open_window':False});self.assertIsNone(zone_snapshot(p,'4'));self.assertIsNone(zone_snapshot({'zoneStates':None},'3'))
