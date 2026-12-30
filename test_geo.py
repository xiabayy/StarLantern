"""Local geometry regression tests. No game window or network required."""
import math,unittest
from types import SimpleNamespace
import numpy as np
import nearby,miniloc,maptiles

class Geometry(unittest.TestCase):
    def setUp(self):
        self.fix=dict(x=0,y=0,mid=2,angle=0,radius=176.7)
        self.p=dict(mid=2,layer='地表/未标',floor='',kind='华丽的宝箱',loot=[],x=30.,y=40.,key='a')
    def test_limits(self):
        f,p=self.fix,self.p
        self.assertEqual(nearby.distance(f,p),50)
        self.assertTrue(nearby.eligible(f,p))
        self.assertTrue(nearby.eligible(dict(f,radius=58.8),p))
        self.assertTrue(nearby.eligible(f,dict(p,x=60.,y=0.)))
        self.assertFalse(nearby.eligible(f,dict(p,x=60.01,y=0.)))
    def test_empty(self):
        other=[dict(mid=7),dict(floor='1F'),dict(layer='地下'),dict(layer='水下'),dict(kind='解谜'),dict(kind='机关',loot=[],x=160),dict(loot=['解谜要素'])]
        a=SimpleNamespace(done={'a'},rows=[self.p]+[dict(self.p,**s,key=str(i)) for i,s in enumerate(other)])
        self.assertEqual(nearby.nearest(a,self.fix),[])
        a.done.clear()
        self.assertEqual(nearby.nearest(a,self.fix),[self.p])
    def test_order(self):
        a=SimpleNamespace(done=set(),rows=[dict(self.p,key=str(q),x=q,y=0) for q in range(90,0,-1)])
        self.assertEqual([p['x'] for p in nearby.nearest(a,self.fix)],list(range(1,9)))
    def test_clock(self):
        east=dict(self.p,x=20,y=0)
        self.assertIn('3 点',nearby.bearing(self.fix,east)[0])
        self.assertIn('12 点',nearby.bearing(dict(self.fix,angle=math.pi/2),east)[0])
        self.assertEqual(nearby.bearing(self.fix,dict(east,x=1))[2:],(0.,0.))
    def test_jumps(self):
        f=self.fix
        self.assertTrue(miniloc.agreed(f,dict(f,x=5,y=5)))
        for second in (None,dict(error=''),dict(f,x=30),dict(f,mid=7)):
            self.assertFalse(miniloc.agreed(f,second))
    def test_dynamic_range(self):
        for dist,reach,remote in [(20,60,False),(60,60,False),(60.1,120,False),(120,120,False),(121,180,False),(180,180,False),(185,180,True),(601,180,True)]:
            rows=[dict(self.p,x=dist,y=0),dict(self.p,key='b',x=dist+80,y=0)]
            s=nearby.select(self.fix,rows[::-1])
            self.assertEqual((s.reach,s.remote),(reach,remote))
            self.assertEqual(s.rows,[rows[0]])
            for rad in (35,58,177):
                where,span,x,y=nearby.bearing(dict(self.fix,radius=rad),s.rows[0])
                self.assertLessEqual(math.hypot(x,y),.83)
                self.assertEqual('小地图外' in span,dist>rad)
    def test_puzzle_and_collection(self):
        p=dict(self.p,x=80,y=0)
        q=dict(self.p,key='b',x=3,y=0,kind='限时挑战',loot=['普通的宝箱'])
        atlas=SimpleNamespace(done=set(),rows=[p,q])
        self.assertEqual(nearby.nearest(atlas,self.fix),[q])
        self.assertEqual(nearby.nearest(atlas,self.fix,boxes_only=True),[p])
        self.assertEqual(nearby.search(atlas,self.fix,pin=p).rows,[q,p])
        atlas.done.add('b')
        self.assertEqual(nearby.search(atlas,self.fix,pin=q).rows,[p])
        atlas.done.add('a')
        self.assertEqual(nearby.nearest(atlas,self.fix),[])
        self.assertEqual(nearby.select(dict(self.fix,mid=7),[q,p]).rows,[])
    def test_rewards(self):
        from atlas_data import rewards
        for note in ('完成后出现普通宝箱','获得普通的宝箱'):
            self.assertEqual(rewards('限时挑战',888,note),['普通的宝箱'])
        self.assertEqual(rewards('机关',888,'完成匹配后可以获取宝箱'),['宝箱'])
        for note in ('无宝箱','此处没有宝箱','不会出现普通宝箱','不提供额外宝箱'):
            self.assertEqual(rewards('机关',888,note),['解谜要素'])
        for note in ('仅提供线索','见【解谜宝箱】','获得宝箱的位置',''):
            self.assertEqual(rewards('机关',888,note),[])
    def test_regression(self):
        import json
        from pathlib import Path
        rows=json.loads(Path(__file__).with_name('atlas.json').read_bytes())['rows']
        atlas=SimpleNamespace(done={'2-86039','2-86065','2-86075','2-86076'},rows=rows)
        expected={'2-86039':('2-87748',43),'2-86065':('2-87746',49),'2-86075':('2-86100',17),'2-86076':('2-86148',83)}
        for row in rows:
            if row['key'] not in expected:continue
            target=nearby.nearest(atlas,row,1)[0]
            self.assertEqual((target['key'],round(nearby.distance(row,target))),expected[row['key']])
            self.assertNotIn(target['key'],atlas.done)
    def test_rotation(self):
        r=105.
        for theta,scale in ((.77,58.8/r),(-1.32,88.4/r),(2.98,176.7/r)):
            q=np.arange(30)*math.pi/15
            src=np.float32(np.column_stack((np.cos(q),np.sin(q)))*65)
            dst=np.float32(np.column_stack((np.cos(q+theta),np.sin(q+theta)))*65*scale+[100.,500.])
            match=miniloc.solve(src,dst,r)
            self.assertIsNotNone(match)
            self.assertAlmostEqual(match['x'],100.,places=3)
            self.assertAlmostEqual(match['y'],500.,places=3)
            self.assertAlmostEqual(match['angle'],theta,places=3)
            self.assertIsNone(miniloc.solve(src*.05,dst*.05,r))
            self.assertIsNone(miniloc.solve(src[:14],dst[:14],r))
            self.assertIsNone(miniloc.solve(src,dst*np.float32([1.,2.]),r))
    def test_crop_bounds(self):
        from fieldmap import View
        for d in (0,3,40,60,180,999,1575):
            for deg in (-90,-20,0,30,90,180):
                angle=math.radians(deg)
                fix=dict(self.fix,angle=angle)
                for dx,dy in ((0,d),(d,0),(-d*.8,-d*.6)):
                    point=dict(self.p,x=dx,y=dy)
                    for large,north,area in ((False,False,False),(True,False,False),(True,True,True)):
                        w,h=(576,320) if large else (332,164)
                        v=View.fit(fix,point,w,h,large,north,area)
                        x,y=v.project(fix)
                        u,t=v.project(point)
                        self.assertAlmostEqual(math.hypot(u-x,t-y)/v.z,d,places=5)
                        for i,j in ((x,y),(u,t)):
                            self.assertTrue(45<=i<=w-45 and 45<=j<=h-45)
                        if d:
                            expected=math.atan2(dy,dx)-(0 if north else angle)
                            self.assertAlmostEqual(math.cos(expected),(u-x)/(d*v.z))
                            self.assertAlmostEqual(math.sin(expected),(t-y)/(d*v.z))
    def test_tile_and_marker_agree(self):
        from fieldmap import View
        from PIL import Image,ImageDraw
        from collections import OrderedDict
        # Draw a reference mark just across a four-tile seam, then rotate and
        # crop through the real atlas code. Compare with the HUD projection.
        ox,oy=maptiles.META[2]['origin']
        tx,ty=94*256-ox+4.5,64*256-oy-4.5
        p=dict(self.p,x=tx,y=ty)
        tiles=maptiles.TileLayer.__new__(maptiles.TileLayer)
        tiles.ready=OrderedDict()
        tiles.busy=set()
        for i in range(91,98):
            for j in range(61,68):
                im=Image.new('RGB',(256,256))
                if (i,j)==(94,63):ImageDraw.Draw(im).ellipse((2,249,6,253),'white')
                tiles.ready[2,0,i,j]=im
        for deg in (0,27,90,137,-45,-178):
            f=dict(self.fix,x=tx-36,y=ty+18,angle=math.radians(deg))
            v=View.fit(f,p,332,164,False)
            frame,status=v.crop(tiles)
            self.assertEqual(status,'')
            px,py=v.project(p)
            yy,xx=np.where(np.asarray(frame)[:,:,0]>150)
            self.assertGreater(len(xx),4)
            self.assertAlmostEqual(px,xx.mean()+.5,delta=.65)
            self.assertAlmostEqual(py,yy.mean()+.5,delta=.65)
        # North-up desktop rendering must retain its original tile coordinates.
        frame,status=tiles.render(2,80,80,tx-40.5,ty-40.5,1.)
        self.assertFalse(status)
        self.assertEqual(frame.getpixel((40,40)),(255,255,255))
    def test_world(self):
        for mid,meta in maptiles.META.items():
            for level in range(meta['minZoom'],1):
                x,y=maptiles.world_pixel(mid,-35.,91.25,level)
                self.assertEqual((x*2.**(-level)-meta['origin'][0],y*2.**(-level)-meta['origin'][1]),(-35.,91.25))

if __name__=='__main__':unittest.main()
