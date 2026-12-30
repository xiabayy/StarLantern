"""Region regressions. Requires neither the game nor a live user database."""
from collections import OrderedDict
import json,math,unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageDraw
import maptiles,miniloc,nearby,regions
from fieldmap import View

rows=json.loads((regions.BASE/'atlas.json').read_bytes())['rows']
by_key={p['key']:p for p in rows}

def fix(p):
    return dict(mid=p['mid'],x=p['x'],y=p['y'],radius=106,angle=0.,floor_id=regions.floor_id(p))

class RegionTests(unittest.TestCase):
    def test_all_chests(self):
        # A point must be reachable on its own layer even if two layers share a name.
        for mid in regions.REALMS:
            points=[p for p in rows if p['mid']==mid]
            self.assertTrue(points)
            for p in points:
                expected='解谜要素' not in p['loot'] and (nearby.direct(p) or bool(nearby.reward(p)))
                self.assertEqual(nearby.matches(fix(p),p),expected,p['key'])
                if p['floor']:
                    self.assertIn((mid,regions.floor_id(p)),regions.LAYERS)
                    self.assertIn(regions.floor_id(p),regions.options(dict(fix(p),floor_id=0)))
    def test_collection_and_cross_map(self):
        for mid in regions.REALMS:
            p=next(p for p in rows if p['mid']==mid and nearby.direct(p) and nearby.matches(fix(p),p))
            f=fix(p)
            foreign=dict(p,mid=2,key='2-other',layer='地表/未标',floor='')
            remote=dict(p,key='remote',x=p['x']+240)
            atlas=SimpleNamespace(rows=[foreign,p,remote],done=set())
            self.assertEqual(nearby.nearest(atlas,f),[p])
            atlas.done.add(p['key'])
            result=nearby.search(atlas,f,pin=foreign)
            self.assertTrue(result.remote)
            self.assertEqual(result.rows,[remote])
            self.assertFalse(nearby.eligible(f,foreign))
            self.assertFalse(miniloc.agreed(f,dict(f,mid=2)))
    def test_switch_and_layers(self):
        p=by_key['36-84053']
        f=fix(p)
        self.assertTrue(nearby.eligible(f,p))
        self.assertFalse(nearby.eligible(f,p,boxes_only=True))
        base=regions.cycle(f)
        self.assertTrue(base['manual'])
        self.assertFalse(miniloc.agreed(f,base))
        self.assertFalse(nearby.eligible(base,p))
        self.assertTrue(miniloc.agreed(f,regions.cycle(base)))
        with self.assertRaises(ValueError):View.fit(f,base,332,164,False)
        self.assertTrue(nearby.eligible(fix(by_key['34-68669']),by_key['34-68669']))
        a,b=[next(p for p in rows if p['mid']==40 and regions.floor_id(p)==k) for k in (310,311)]
        self.assertEqual(a['floor'],b['floor'])
        self.assertFalse(nearby.matches(fix(a),b))
        self.assertNotEqual(regions.title(a),regions.title(b))
    def test_label_integrity(self):
        xy,mean,axes,tree,z,labels=miniloc.regions_db()
        self.assertEqual(len(z),len(xy))
        self.assertEqual({divmod(int(tag),4096) for tag in np.unique(labels)},
                         {(m,0) for m in regions.REALMS}|set(regions.LAYERS))
        self.assertEqual(axes.shape[0],z.shape[1])
    def test_nearby_alternative_requires_explicit_switch(self):
        atlas=SimpleNamespace(rows=rows,done=set())
        for key,other in [('37-96577',0),('40-99439',0),('40-100285',299)]:
            p=by_key[key]
            f=dict(fix(p),floor_id=other)
            result=nearby.search(atlas,f)
            hint=nearby.suggest_floor(atlas,f,result)
            self.assertEqual(regions.floor_id(hint),other)
            self.assertNotIn(p,result.rows)
            alternate=regions.cycle(hint)
            self.assertTrue(alternate['manual'])
            self.assertEqual(nearby.nearest(atlas,alternate)[0],p)
    def test_tracker_rebuild(self):
        t=miniloc.LocalIndex()
        x=np.zeros((240,2),'f')
        z=np.random.default_rng(3).standard_normal((240,48)).astype('f')
        tags=np.repeat([7*4096,9*4096,36*4096+221],80)
        for mid,fid in ((7,0),(9,0),(36,221)):
            f=dict(x=0,y=0,mid=mid,floor_id=fid)
            self.assertTrue(t.around(f,x,z,tags))
            self.assertEqual(t.region,mid*4096+fid)
            self.assertEqual(len(t.points),80)
    def test_ambiguous_map(self):
        theta=np.arange(30)*np.pi/15
        a=np.float32(np.column_stack((np.sin(theta),np.cos(theta)))*70)
        b=a*(176.7/105)+np.float32([515,-50])
        zones=np.repeat([7*4096,9*4096],30)
        self.assertIsNone(miniloc.solve(np.tile(a,(2,1)),np.tile(b,(2,1)),105,zones=zones))
    def test_two_frame_guard(self):
        import pipeline
        frame=Image.new('RGB',(1280,720))
        a=fix(by_key['36-84053'])
        for b in (dict(a,mid=7,floor_id=0),dict(a,floor_id=0),dict(a,x=a['x']+80)):
            with patch.object(pipeline.shot,'capture',return_value=(frame,'test')),patch.object(miniloc,'find',side_effect=[a,b]):
                self.assertIn('error',pipeline.dispatcher.locate_live(1,frame,None))
    def test_overlay_geometry(self):
        # Off-centre marker and non-integer bounds exercise both independent scales.
        mid,fid=40,306
        x0,y0,x1,y1=regions.LAYERS[mid,fid]['bounds']
        marker=Image.new('RGBA',(440,340))
        ImageDraw.Draw(marker).ellipse((189,167,195,173),fill='white')
        q=dict(x=x0+(x1-x0)*192.5/440,y=y0+(y1-y0)*170.5/340,mid=mid,floor_id=fid)
        layer=maptiles.TileLayer.__new__(maptiles.TileLayer)
        layer.ready=OrderedDict()
        layer.busy=set()
        for i in range(28,36):
            for j in range(14,22):layer.ready[mid,0,i,j]=Image.new('RGB',(256,256),'black')
        layer.ready[mid,'floor',fid,0]=marker
        for angle in (0.,.76,-1.3,2.6):
            f=dict(q,angle=angle,x=q['x']+29,y=q['y']-22)
            view=View.fit(f,q,332,164,False)
            img,status=view.crop(layer)
            self.assertFalse(status)
            x,y=view.project(q)
            yy,xx=np.where(np.asarray(img)[:,:,0]>190)
            self.assertAlmostEqual(x,xx.mean()+.5,delta=.6)
            self.assertAlmostEqual(y,yy.mean()+.5,delta=.6)

if __name__=='__main__':unittest.main()
