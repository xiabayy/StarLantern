import unittest,tempfile,json
from pathlib import Path
from datetime import timedelta
import stock as s
from stock_ui import recognize,parse_number

A='123456789'
B='1234567890'
P=[(0,6),(1,1),(1,1),(1,1)]
def package():
    return {'format':'BetterGI.AccountRecords','version':1,'sources':{'local':{'displayName':'手动','reference':'local'}},'itemDefinitions':{},'accounts':{A:{'inventory':{'幽光星星':[{'quantity':86,'source':'local','recordedAt':s.stamp()}]}}}}
def read(o):return s.exchange(json.dumps(o).encode())

class TestStock(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'stock.json'
        self.b=s.Book(self.path)
    def test_combined(self):
        b=self.b
        b.plan('那维莱特',P)
        b.plan('那维莱特',P)
        self.assertEqual(s.needs(b.current)['摩拉'],420000)
        b.plan('芙宁娜',P)
        self.assertEqual(s.needs(b.current)['摩拉'],840000)
        b.edit('摩拉',240000,10000)
        self.assertIn('600,000',b.answer('摩拉还差多少'))
        b.edit('摩拉',None,1000000)
        self.assertEqual(s.needs(s.Book(self.path).current)['摩拉'],1000000)
        self.assertIn('760,000',b.answer('摩拉库存'))
        self.assertIn('待核对',b.answer('幽光星星库存'))
    def test_uid_and_import(self):
        b=self.b
        b.plan('那维莱特',P)
        k,rows=read(package())
        self.assertEqual(b.merge(k,rows),(1,0))
        self.assertEqual(b.key,A)
        self.assertFalse(b.current['plans'])
        b.plan('那维莱特',P)
        self.assertIn('还差 82',b.answer('幽光星星库存还差多少'))
        self.assertEqual(b.merge(k,rows),(0,1))
        b.edit('幽光星星',100,0)
        self.assertEqual(b.merge(k,rows),(0,1))
        b.update(B)
        self.assertFalse(b.current['items'])
        b.update(s.LOCAL)
        self.assertTrue(b.current['plans'])
        self.assertFalse(b.current['items'])
    def test_roundtrip(self):
        data=package()
        r=data['accounts'][A]['inventory']['幽光星星'][0]
        r['expirations']=[{'quantity':3,'expiresAt':(s.now()+timedelta(hours=3)).isoformat()}]
        self.b.merge(*read(data))
        key,rows=s.exchange(s.export(A,self.b.current))
        self.assertEqual(key,A)
        self.assertEqual(rows['幽光星星']['quantity'],86)
        self.assertEqual(rows['幽光星星']['recordedAt'],r['recordedAt'])
        self.assertEqual(s.state(self.b.current,'幽光星星',15)[2],'即将到期')
        self.assertIsNone(s.state(self.b.current,'幽光星星',15,s.now()+timedelta(days=1))[1])
    def test_guard(self):
        for field,value in [('quantity',-1),('quantity',True),('quantity','10'),('recordedAt','2026-01-02'),('recordedAt',(s.now()+timedelta(days=1)).isoformat()),('source','a'),('expirations',[{}]),('verifiedAt',None)]:
            d=package()
            d['accounts'][A]['inventory']['幽光星星'][0][field]=value
            with self.assertRaises(ValueError):read(d)
        with self.assertRaises(ValueError):s.exchange(b'{"version":1,"version":2}')
        with self.assertRaises(ValueError):self.b.update('../tmp')
        self.assertFalse(self.path.exists())
    def test_damage(self):
        self.path.write_bytes(b'bad')
        b=s.Book(self.path)
        with self.assertRaises(ValueError):b.edit('摩拉',1,0)
        self.assertEqual(self.path.read_bytes(),b'bad')
    def test_ocr(self):
        self.assertEqual(recognize(['幽光星星','持有数量：86','UID 999999999'],s.names()),('幽光星星',86))
        self.assertEqual(parse_number('1,520'),1520)
        for lines in [['幽光星星','摩拉','持有：9'],['幽光星星','2025'],['幽光星星','持有：9','已有：12']]:
            with self.assertRaises(ValueError):recognize(lines,s.names())
    def test_empty(self):
        self.assertFalse(self.b.answer('宝箱在哪'))
        self.assertFalse(self.b.answer('今天刷什么'))
        self.assertFalse(self.b.answer('角色怎么养成'))
        self.assertFalse(self.path.exists())
