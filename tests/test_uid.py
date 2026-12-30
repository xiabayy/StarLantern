from PIL import Image,ImageDraw,ImageFont
def hud(w,h,uid='100000000',color='#637979',font='arialbd.ttf'):
    im=Image.new('RGB',(w,h),color)
    d=ImageDraw.Draw(im)
    f=ImageFont.truetype(font,max(11,int(h*.017)))
    d.text((w-round(.014*w),h-round(.012*h)),'UID: '+uid,font=f,anchor='rs',fill='white',stroke_width=max(1,h//820),stroke_fill='#393731')
    return im

import unittest
from unittest.mock import patch
import uid_scan,relic,rating,growth,showcase,test_companion

class UID(unittest.TestCase):
    def test_format(self):
        for s in ('UID: 123456789','UID：123 456 789','uid123456789'):
            self.assertEqual(uid_scan.candidate(s),'123456789')
        for s in ('123456789','UID: 12345678','UID: 12345678901','UID: 12345678O','ID: 123456789','UID: 012345678'):
            self.assertIsNone(uid_scan.candidate(s))
        self.assertEqual(uid_scan.candidate('UID:1234567890'),'1234567890')
    def test_bounds(self):
        crop=uid_scan.corner(hud(1920,1080))
        self.assertLess(crop.width*crop.height,1920*1080*.034)
        self.assertNotEqual(crop.convert('L').getextrema()[0],crop.convert('L').getextrema()[1])
    def test_conflict(self):
        import numpy as np
        from collections import Counter
        with patch('uid_scan.line_guess',return_value=Counter(['123456789','123456788'])):
            self.assertIsNone(uid_scan.identify(uid_scan.corner(hud(1920,1080))))
    def test_split(self):
        a=[[4,2],[50,2],[50,24],[4,24]]
        b=[[52,2],[200,2],[200,24],[52,24]]
        self.assertEqual(uid_scan.extract([(a,'UID:',.97),(b,'123456789',.93)]),{'123456789'})
        self.assertFalse(uid_scan.extract([(a,'UID:',.97),(b,'123456789',.35)]))

class Ratings(unittest.TestCase):
    def setUp(self):
        self.h=showcase.decode(test_companion.sample_panel())['heroes'][0]
        self.x=self.h['pieces']['生之花']
    def test_roles(self):
        alt=dict(self.x,subs=[('元素精通',84),('生命值%',11.1),('攻击力',16),('防御力',21)])
        for who,better,worse in [('久岐忍',alt,self.x),('那维莱特',self.x,alt)]:
            self.assertGreater(relic.review(better,who)['total'],relic.review(worse,who)['total'])
        self.assertEqual(rating.priority('双生充')['暴击率'],rating.priority('双生充')['暴击伤害'])
        self.assertLess(rating.priority('充生')['生命值'],rating.priority('充生')['生命值%'])
    def test_guard(self):
        self.assertIsNone(relic.review(dict(self.x,stars=4),'胡桃')['total'])
        self.assertIsNone(relic.review(dict(self.x,level='0'),'胡桃')['total'])
        self.assertEqual(relic.review(dict(self.x,group='其他套装'),'那维莱特')['score'],relic.review(self.x,'那维莱特')['score'])
        cup=self.h['pieces']['空之杯']
        self.assertLessEqual(relic.review(dict(cup,main='岩元素伤害加成'),'那维莱特')['total'],40)
        self.assertGreater(relic.review(cup,'那维莱特')['total'],40)
    def test_bounds(self):
        for build in growth.BUILDS.values():
            for piece in self.h['pieces'].values():
                score,rolls=rating.evaluate(piece,build)
                self.assertTrue(0<=score<=100)
                self.assertTrue(all(x>=0 for x in rolls.values()))
