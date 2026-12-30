"""Offline fixtures for the inventory scanner. These tests never control a game window."""
from PIL import Image,ImageDraw,ImageFont
import time,unittest,random
import numpy as np
import bag_vision as bv,artwork
from pathlib import Path
from functools import lru_cache

@lru_cache(1)
def catalog():
    names=bv.templates()[0].copy()
    random.Random(88).shuffle(names)
    return names
def fixture(tab=2,offset=0,scale=1.,mini=False):
    im=Image.new('RGB',(1920,1080),'#313d50')
    d=ImageDraw.Draw(im)
    f=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',24)
    d.text((98,36),'背包 / '+{2:'养成道具',4:'材料',0:'武器'}[tab],font=f,fill='white')
    for i in range(9):
        x=960+(i-4)*98
        if i==tab:d.ellipse((x-34,18,x+34,86),fill='#faf8e5')
        d.rounded_rectangle((x-19,34,x+19,67),8,fill='#465260' if i==tab else '#d5d6d7')
    d.rounded_rectangle((1320,120,1810,946),9,fill='#ede6db')
    d.text((1350,160),'库存测试',font=f,fill='#413f36')
    nums=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',22)
    items={}
    for row in range(7):
        for col in range(8):
            i=8*row+col
            index=offset*8+i+(85 if tab==4 else 0)
            name=catalog()[index%len(catalog())]
            n=[1,7,19,116,87,349,2024,9999,134,32,707,8,3,901,1122,892][index%16]
            x=119+col*145;y=122+row*170
            if y>=945:continue
            d.rounded_rectangle((x,y,x+124,y+152),7,fill='#efe9de')
            color=['#8264aa','#4a87ae','#609281','#c18340'][index%4]
            d.rounded_rectangle((x,y,x+124,y+124),7,fill=color)
            pic=artwork.thumb(name,[73,86,99,111,120,94][i%6])
            im.paste(pic,(x+(125-pic.width)//2+(i%4-2),y+(125-pic.height)//2+(i%5-3)),pic)
            d.text((x+62,y+136),str(n),font=nums,fill='#474e59',anchor='mm')
            if y+152<958:items[name]=n
    d.rectangle((0,953,1280,1079),fill='#313d50')
    if scale!=1:im=im.resize((int(1920*scale),int(1080*scale)),Image.Resampling.LANCZOS)
    return im,items

def report():
    for scale in (1,2/3,4/3):
        im,truth=fixture(scale=scale)
        a=bv.normalize(im)
        print('header',bv.heading(a),bv.header(a) is not None)
        start=time.monotonic()
        boxes=bv.cards(a)
        hits,ignored=bv.page(a,boxes)
        print(scale,len(boxes),boxes[:2],round(time.monotonic()-start,2),'correct',sum(h.name in truth and truth[h.name]==h.value for h in hits),'sure',sum(h.sure for h in hits),'ignored',ignored)
        print('errors',[(h.name,truth.get(h.name),h.value,round(h.score,2),h.sure) for h in hits if h.value!=truth.get(h.name) or h.value is None][:10])
        print('missing',list(set(truth)-{h.name for h in hits})[:10])
        print('Sample scores',[(h.name,round(h.score,2),h.value,h.sure) for h in hits[:4]])


import bag_scan as scan,stock,tempfile
from unittest.mock import patch

class FakePort:
    def __init__(self,h=None,event=None):
        self.tab=2;self.offset=2
        self.actions=[];self.stopped=False;self.restored=False
        self.memo={};self.truth={};self.event=event
    def guard(self):
        if self.stopped or (self.event and self.event.is_set()):raise scan.Stop('stopped')
    def wait(self,d):self.guard()
    def capture(self):
        self.guard()
        key=self.tab,self.offset
        if key not in self.memo:
            img,truth=fixture(self.tab,self.offset,2/3)
            self.truth.update(truth)
            self.memo[key]=bv.normalize(img)
        return self.memo[key]
    def input(self,img,action,point):
        self.guard()
        self.actions.append(action)
        if action=='tab':
            assert abs(point[0]-960)<5
            self.tab=4
            self.offset=2
        else:self.offset=0 if action=='up' else min(3,self.offset+3)
    def restore(self):self.restored=True

class TestScan(unittest.TestCase):
    def test_resolutions(self):
        for scale in (1,2/3,4/3):
            im,truth=fixture(scale=scale)
            a=bv.normalize(im)
            self.assertEqual(bv.heading(a),2)
            self.assertEqual(scan.selected(bv.header(a)),2)
            boxes=bv.cards(a)
            self.assertEqual(40,len(boxes))
            hits,ignored=bv.page(a,boxes)
            self.assertGreaterEqual(len(hits),35)
            self.assertGreaterEqual(sum(h.sure for h in hits),20)
            for h in hits:
                if h.sure:self.assertEqual(h.value,truth[h.name])
    def test_scroll_and_commit(self):
        p=FakePort()
        r=scan.Scan(p,scan.Report(stock.LOCAL),lambda s:None).run()
        self.assertTrue(r.complete,r.reason)
        self.assertEqual(r.pages,4)
        self.assertTrue(p.restored)
        self.assertEqual(p.actions.count('tab'),1)
        self.assertLessEqual(len(r.hits),len(p.truth))
        selected={name for name,h in r.hits.items() if h.sure}
        self.assertGreater(len(selected),72)
        for n in selected:self.assertEqual(p.truth.get(n),r.hits[n].value,n)
        with tempfile.TemporaryDirectory() as tmp:
            book=stock.Book(Path(tmp)/'stock.json')
            book.edit('摩拉',881,10)
            self.assertEqual(len(book.current['items']),1)
            self.assertEqual(r.commit(book,selected),(len(selected),0))
            self.assertEqual(book.current['items']['摩拉']['quantity'],881)
            self.assertEqual(r.commit(book,selected),(0,len(selected)))
    def test_partially_hidden_toolbar(self):
        p=FakePort()
        img=p.capture().copy()
        img[:103,1005:1350]=255
        row=bv.header(img)
        self.assertEqual(scan.selected(row),2)
        self.assertLess(abs(row[4,0]-960),5)
    def test_interrupt(self):
        p=FakePort()
        def stop(s):
            if '第 1' in s:p.stopped=True
        r=scan.Scan(p,scan.Report(stock.LOCAL),stop).run()
        self.assertFalse(r.complete)
        self.assertTrue(p.restored)
        self.assertEqual(p.actions,['up','up'])
    def test_foreign(self):
        p=FakePort()
        with patch.object(bv,'heading',return_value=None):
            r=scan.Scan(p,scan.Report(stock.LOCAL),lambda s:None).run()
            self.assertFalse(r.complete)
            self.assertFalse(p.actions)
        with patch.object(scan.uid_scan,'identify',return_value='100000002'):
            r=scan.Scan(p,scan.Report('100000001'),lambda s:None).run()
            self.assertTrue(r.mismatch)
            self.assertFalse(p.actions)
    def test_ambiguity(self):
        hits={}
        bv.combine(hits,[bv.Hit('果实',n,True,.8,None) for n in (7,7,9,7)])
        self.assertTrue(hits['果实'].conflict)
        self.assertFalse(hits['果实'].sure)
    def test_account_changed(self):
        with tempfile.TemporaryDirectory() as d:
            b=stock.Book(Path(d)/'s.json')
            r=scan.Report(stock.LOCAL)
            b.update('100000002')
            with self.assertRaises(ValueError):r.commit(b,{'摩拉'})
            self.assertFalse(b.current['items'])

