import asyncio
import copy
import pathlib
import sys
import types
import unittest
from datetime import datetime, timezone, timedelta

package=types.ModuleType('advanced_tado')
package.__path__=[str(pathlib.Path(__file__).parents[1]/'custom_components'/'advanced_tado')]
sys.modules.setdefault('advanced_tado',package)
from advanced_tado.engine import Block, target, retry_allowed, next_deadline, schedule_target
from advanced_tado.controller import RoomController, RoomState

class Store:
    def __init__(self): self.data=None; self.fail=False
    async def async_load(self): return copy.deepcopy(self.data)
    async def async_save(self,data):
        if self.fail: raise OSError('simulated storage failure')
        self.data=copy.deepcopy(data)

class LegacyRegression(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now=datetime(2026,12,14,7,tzinfo=timezone.utc)
        self.store=Store(); self.calls=[]
        async def send(a,v): self.calls.append((a,v))
        self.send=send
        self.c=RoomController(self.store,send,enabled=True)
        await self.c.load()
        self.blocks=[Block(0,360,19),Block(0,540,18),Block(6,1320,16)]
        await self.c.schedule(self.blocks,self.now)
    def at(self,seconds): return self.now+timedelta(seconds=seconds)
    async def run_case(self,group,index):
        c=self.c; n=self.now; actual={'mode':'heat','target':10}
        if group=='priority':
            args,expected=[
                ({},('heat',15)),({'mode':'off','vacation':True},('off',None)),
                ({'vacation':True,'away':True,'boost':True},('heat',12)),
                ({'away':True,'boost':True},('heat',10)),({'boost':True,'mode':'manual'},('heat',21)),
                ({'mode':'manual'},('heat',20)),({'scheduled':None},('heat',15)),
                ({'scheduled':99},('heat',25)),({'scheduled':-1},('heat',5))][index]
            self.assertEqual(target(**args),expected)
        elif group=='retry_validation':
            count,elapsed,expected=[(0,0,True),(1,29,False),(1,30,True),(2,59,False),(2,60,True),(3,119,False),(3,120,True),(4,9999,False)][index]
            self.assertEqual(retry_allowed(count,elapsed),expected)
        elif group=='deadline_storage':
            duration,seconds=[('next',7200),('today',61199),('30m',1800),('1h',3600),('2h',7200),('unlimited',None)][index]
            await c.manual(21,n,duration)
            expected=None if seconds is None else n.timestamp()+seconds
            self.assertEqual(self.store.data['deadline'],expected)
            await c.manual(22,self.at(60))
            self.assertEqual(self.store.data['deadline'],expected)
        elif group=='external_history':
            age,delta,expected=[(0,0,False),(180,0,False),(181,0,True),(60,.05,False),(60,.2,True),(-1,0,True),(120,0,False),(1,.09,False),(1,.11,True)][index]
            c.state.history=[[21+delta,self.at(-age).timestamp()]]
            self.assertEqual(await c.external(21,n,n),expected)
        elif group=='deadline_math':
            if index<5:
                hour,minute,expected=[(0,0,(6,0)),(6,0,(9,0)),(7,0,(9,0)),(9,0,(23,59)),(22,0,(23,59))][index]
                d=next_deadline(self.blocks,n.replace(hour=hour,minute=minute))
                self.assertEqual((d.hour,d.minute),expected)
            elif index==5:
                self.assertEqual(next_deadline([],n).second,59)
            elif index==6:
                self.assertEqual(schedule_target(self.blocks,n.replace(hour=1)),16)
            elif index==7:
                with self.assertRaises(ValueError): await c.manual(21,n,'custom',n)
            else:
                await c.manual(21,n,'custom',self.at(300)); self.assertEqual(c.state.deadline,n.timestamp()+300)
        elif group=='window':
            w,mode,expected=[(True,'schedule',('off',None)),(None,'schedule',('hold',None)),(False,'schedule',('heat',15)),(None,'off',('off',None))][index]
            self.assertEqual(target(window=w,mode=mode),expected)
        elif group=='feedback':
            # Timestamp/value feedback history is implemented; original context-ID semantics are not.
            if index<6:
                c.state.history=[[21,self.at(-j).timestamp()] for j in range(1,9)]
                c.state.history[index]=[22,self.at(-10).timestamp()]
                self.assertFalse(await c.external(22,n,n))
            elif index==6:
                await c.reconcile(n,actual); self.assertFalse(await c.external(19,n,n))
            else:
                await c.reconcile(n,actual); self.assertTrue(await c.external(22,n,n))
        elif group=='api_interval':
            if index<8:
                seconds,expected=[(0,1),(29,1),(30,2),(89,2),(90,3),(209,3),(210,4),(999,4)][index]
                for t in [0,30,90,210]:
                    if t<=seconds: await c.reconcile(self.at(t),actual)
                await c.reconcile(self.at(seconds),actual)
                self.assertEqual(len(self.calls),expected)
            elif index==8:
                await c.reconcile(n,actual); await c.reconcile(n,{'mode':'heat','target':19}); self.assertIsNone(c.state.pending)
            else:
                self.store.fail=True
                with self.assertRaises(OSError): await c.reconcile(n,actual)
                self.assertEqual(self.calls,[])
        elif group=='external_concurrency':
            if index<5:
                kw=[{'window':True},{'window':None},{'away':True},{'vacation':True},{'boost':True}][index]
                self.assertFalse(await c.external(21,n,n,**kw))
            elif index<9:
                stamp,expected=[(-121,False),(-1,False),(0,True),(1,False)][index-5]
                self.assertEqual(await c.external(21,self.at(stamp),n),expected)
            elif index==9:
                await c.mode('off',n); self.assertFalse(await c.external(21,n,n))
            elif index==10:
                self.assertFalse(await c.external(19.1,n,n))
            elif index==11:
                self.assertTrue(await c.external(19.5,n,n))
            elif index==12:
                await c.manual(21,n,'1h'); self.assertFalse(await c.external(21.1,n,n))
            elif index==13:
                await c.manual(21,n,'1h'); self.assertTrue(await c.external(22,n,n))
            elif index==14:
                await c.manual(21,self.at(10),'1h'); self.assertFalse(await c.external(22,n,self.at(10)))
            elif index==15:
                await asyncio.gather(*[c.reconcile(n,actual) for _ in range(10)]); self.assertEqual(len(self.calls),1)
            elif index==16:
                await asyncio.gather(*[c.external(22,n,n) for _ in range(10)]); self.assertEqual(c.state.manual,22)
            elif index==17:
                await c.schedule([Block(0,0,20)],self.at(1)); self.assertFalse(await c.external(22,n,self.at(1)))
            elif index==18:
                with self.assertRaises(ValueError): await c.external(100,n,n)
            else:
                c.enabled=False; await c.reconcile(n,actual); self.assertEqual(self.calls,[])
        elif group=='restart':
            if index<3:
                duration=['30m','1h','unlimited'][index]; await c.manual(21,n,duration)
                restored=RoomController(self.store,self.send); await restored.load()
                self.assertEqual(restored.state.deadline,c.state.deadline); self.assertEqual(restored.state.manual,21)
            elif index==3:
                await c.manual(21,n,'30m'); await c.load(); await c.reconcile(self.at(1800),actual); self.assertEqual(c.state.mode,'schedule')
            elif index==4:
                await c.reconcile(n,actual); await c.load(); await c.reconcile(self.at(29),actual); self.assertEqual(len(self.calls),1)
            elif index==5:
                await c.reconcile(n,actual); await c.load(); self.assertFalse(await c.external(19,n,n))
            else:
                await c.manual(21,n,'1h'); await c.mode('schedule',n); await c.load(); self.assertIsNone(c.state.deadline)
        elif group=='invalid_counter':
            for value in (True,1.5,-1,None,'1'):
                self.assertFalse(retry_allowed(value,999))
        else: self.fail('Unknown scenario')

GROUPS=[('priority',9),('retry_validation',8),('deadline_storage',6),('external_history',9),('deadline_math',9),('window',4),('feedback',8),('api_interval',10),('external_concurrency',20),('restart',7),('invalid_counter',1)]
def make_case(group,index):
    async def scenario(self): await self.run_case(group,index)
    return scenario
number=0
for group,count in GROUPS:
    for index in range(count):
        number+=1
        setattr(LegacyRegression,f'test_reg_{number:03d}_{group}',make_case(group,index))
assert number==91
