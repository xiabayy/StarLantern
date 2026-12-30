"""Optional integration test. Load public tiles through the application, create
a rotated HUD in memory, then pass it through the real crop and two-frame check.
No live game or account access. The Teyvat case needs surface-v1 installed.
"""
from unittest.mock import patch
from PIL import Image,ImageDraw
import cv2 as cv
from test_regions import by_key,fix
from collections import OrderedDict
from fieldmap import View
import regions,nearby,maptiles,miniloc,pipeline,math
from types import SimpleNamespace

def make_frame(p,radius,angle):
    tiles=maptiles.TileLayer.__new__(maptiles.TileLayer)
    tiles.ready=OrderedDict()
    tiles.busy=set()
    mid=p['mid']
    fid=regions.floor_id(p)
    z=106/radius
    view=View(mid,226,226,p['x'],p['y'],z,angle,fid)
    level=min(0,max(regions.META[mid]['minZoom'],math.ceil(math.log2(z)-.16)))
    span=161/z
    for k in tiles.keys(mid,level,p['x']-span,p['y']-span,z,322,322):
        tiles.ready[k]=maptiles.fetch(k)
    if fid:tiles.ready[mid,'floor',fid,0]=maptiles.fetch((mid,'floor',fid,0))
    tile,status=view.crop(tiles)
    assert not status
    frame=Image.new('RGB',(1920,1080),'#426c82')
    mask=Image.new('L',(226,226))
    ImageDraw.Draw(mask).ellipse((7,7,219,219),fill=255)
    frame.paste(tile,(55,11),mask)
    g=ImageDraw.Draw(frame)
    g.ellipse((61,17,275,231),outline='#ead8c2',width=2)
    g.polygon([(169,111),(158,135),(168,130),(177,135)],fill='white')
    g.ellipse((114,91,128,105),fill='#f6e958',outline='#222534')
    return frame

if __name__=='__main__':
    cv.setNumThreads(3)
    app=SimpleNamespace(rows=list(by_key.values()),done=set())
    scenarios=[('2-2118',88),('7-21694',178),('9-25283',178),('34-68677',89),
               ('36-84053',88),('37-96599',168),('40-99431',51),('40-99433',102)]
    for key,radius in scenarios:
        p=by_key[key]
        first=make_frame(p,radius,.65)
        second=make_frame(p,radius,-.38)
        with patch.object(pipeline.shot,'capture',return_value=(second,'simulated')):
            result=pipeline.dispatcher.locate_live(1,first,None)
        assert result and result.get('verified'),(key,result)
        assert regions.same_zone(result,p),(key,result)
        assert nearby.distance(result,p)<3,(key,result)
        assert any(q['key']==key for q in nearby.nearest(app,result)),key
        assert abs(result['angle']+.38)<.06,(key,result)
        print('PASS',key,regions.title(result),round(nearby.distance(result,p),2),result['inliers'])
