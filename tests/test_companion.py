"""Synthetic data used by the isolated desktop checks only."""
import json,unittest,tempfile
from pathlib import Path
import showcase,wishes,relic

def sample_panel():
    items=[dict(itemId=14514,weapon=dict(level=90,affixMap={'1':0}))]
    for i,(slot,main,val) in enumerate(zip(showcase.SLOTS,['HP','ATTACK','HP_PERCENT','WATER_ADD_HURT','CRITICAL_HURT'],[4780,311,46.6,46.6,62.2])):
        subs=[('CRITICAL', [7.8,10.5,7.0,6.6,12.4][i]),('CRITICAL_HURT', [21.0,14.0,17.1,20.2,0][i]) if i!=4 else ('HP_PERCENT',11.1),
              ('CHARGE_EFFICIENCY',5.8),('ELEMENT_MASTERY',40)]
        items.append(dict(reliquary={'level':21},flat=dict(rankLevel=5,icon='UI_RelicIcon_15031_4',equipType='EQUIP_'+slot,
            reliquaryMainstat=dict(mainPropId='FIGHT_PROP_'+main,statValue=val),
            reliquarySubstats=[dict(appendPropId='FIGHT_PROP_'+k,statValue=v) for k,v in subs])))
    skill={k:10 if v=='a' else 9 for k,v in showcase.DB['talents']['10000087'].items()}
    hero=dict(avatarId=10000087,propMap={'4001':{'val':'90'}},equipList=items,talentIdList=[1],skillLevelMap=skill,
              fightPropMap=dict(zip(['2000','2001','2002','28','20','22','23'],[37490,1242,735,200,.484,2.862,1.29])))
    return json.dumps(dict(uid='100000000',playerInfo=dict(nickname='星灯示例',level=60),avatarInfoList=[hero,dict(avatarId=10000089)]))

def sample_wishes():
    special={35:10000046,113:10000003,142:10000047,219:10000089,285:10000087}
    rows=[dict(id=str(i),gacha_type='301' if i<180 else '400',uigf_gacha_type='301',
          item_id=str(special.get(i,10000025 if i%9==0 else 11301)),time=f'2026-{1+i//32:02d}-12 14:20:00') for i in range(327,0,-1)]
    return json.dumps(dict(hk4e=[dict(uid='100000000',timezone=8,list=rows)]))

class Tests(unittest.TestCase):
    def test_gear(self):
        h=showcase.decode(sample_panel())['heroes'][0]
        self.assertEqual(h['name'],'那维莱特')
        self.assertEqual(len(h['pieces']),5)
        x=h['pieces']['生之花']
        self.assertEqual((x['level'],x['main_value'],x['group'],x['cv']),('20','4780','逐影猎人',36.6))
        self.assertEqual(relic.review(x,h['name'])['cv'],'36.6')
        self.assertEqual(h['pieces']['空之杯']['main_value'],'46.6%')
        self.assertEqual(h['stats'][4][1],'48.4%')
    def test_private(self):
        self.assertEqual(showcase.decode('{"playerInfo":{},"uid":"1000000000"}')['heroes'],[])
        for key in ['','123','123456789?','１２３４５６７８９','000000000']:
            with self.assertRaises(ValueError):showcase.endpoint(key)
        with self.assertRaises(ValueError):showcase.decode(sample_panel(),'999999999')
    def test_shared(self):
        b=wishes.parse(sample_wishes())
        data=wishes.summary(b['100000000']['301'],'301')
        self.assertEqual((data['total'],len(data['five']),data['pity'],data['avg']),(327,5,42,62.5))
        self.assertFalse(data['invalid'])
        self.assertEqual(wishes.merge(b,b),(b,0,327))
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'books.json'
            wishes.save(path,b)
            self.assertEqual(wishes.load(path),b)
            wishes.save(path,{})
            self.assertFalse(path.exists())
    def test_legacy(self):
        row=dict(id='42',time='2026-01-01 00:00:00',gacha_type=302,name='冷刃',rank_type='3')
        obj=dict(info={'uid':'100000000'},list=[row,row])
        b=wishes.parse(json.dumps(obj))
        d=wishes.summary(b['100000000']['302'],'302')
        self.assertEqual((d['pity'],d['avg']),(1,None))
        row['gacha_type']=500
        obj['info']['uid']='100000001'
        self.assertEqual(len(wishes.merge(b,wishes.parse(json.dumps(obj)))[0]),2)
        row['gacha_type']=999
        with self.assertRaises(ValueError):wishes.parse(json.dumps(obj))
        with self.assertRaises(ValueError):wishes.parse('{"hk4e":[]}')
    def test_plan(self):
        self.assertEqual(wishes.budget('301',42,False,2000,10,10,60)['short'],17880)
        self.assertEqual(wishes.budget('301',89,True,159,0)['short'],1)
        self.assertEqual(wishes.budget('302',79,False,0,0)['target'],81)
        self.assertEqual(wishes.budget('500',89,True,0,1)['short'],0)
        self.assertEqual(wishes.budget('200',0,False,0,0)['target'],90)
        with self.assertRaises(ValueError):wishes.budget('302',80,False,0,0)
        with self.assertRaises(ValueError):wishes.budget('100',1,False,0,0)
