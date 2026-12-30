"""Exercise the bundled map and local index against an explicit HUD fixture."""
import sys,time,traceback
import numpy as np
from PIL import Image,ImageGrab

def verify(pet,report):
    import star,shot,gameview,nearby,miniloc
    from star import r
    a=star.atlas
    chart=a.chart
    records=[]
    def log(*args):
        records.append(' '.join(map(str,args)))
        report.write_text('\n'.join(records),encoding='utf8')
    def fail(*args):
        log('FAIL',''.join(traceback.format_exception(*args)))
        pet.quit()
    r.report_callback_exception=fail
    def flow():
        assert not shot.target(),'test deferred while the game is in front'
        with np.load(sys.argv[sys.argv.index('--near-case')+1]) as data:
            im=Image.new('RGB',tuple(data['wh']),'#324a67')
            im.paste(Image.fromarray(data['tl'][:,:,::-1]))
        fix=miniloc.find(im)
        assert fix and 'x' in fix
        a.open()
        yield 'normal'
        assert a.wide and not a.left.winfo_ismapped()
        a.openpic()
        yield 'guide'
        a.close_guide()
        a.toggle_layout()
        yield 'list'
        assert a.left.winfo_ismapped() and a.body.winfo_ismapped()
        a.toggle_layout()
        a.remember_fix(fix)
        a.open()
        yield 'player'
        expected=nearby.nearest(a,fix)
        assert a.player_mode and not a.wide and a.view[:8]==expected and expected
        assert max(nearby.distance(fix,row) for row in a.view)<=60
        log('PASS nearest',[(row['key'],round(nearby.distance(fix,row),1)) for row in expected])
        a.remember_fix(dict(fix,x=300,y=-100))
        a.go_player()
        yield 'expand'
        assert a.sel['key']=='2-3640' and a.selection.reach==120
        assert a.view[:8]==nearby.nearest(a,a.fix)
        a.remember_fix(dict(fix,x=-12701.24,y=5961.58))
        a.go_player()
        yield 'far'
        assert a.selection.remote and len(a.view)==1 and a.sel['key'] in chart.last_projected
        for xy in [(a.sel['x'],a.sel['y']),(a.fix['x'],a.fix['y'])]:
            _,x,y,z=chart.last_origin
            assert 0<(xy[0]-x)*z<a.c.winfo_width() and 0<(xy[1]-y)*z<a.c.winfo_height()
        a.done={'2-86039','2-86065','2-86075','2-86076'}
        pos=next(q for q in a.rows if q['key']=='2-86075')
        a.remember_fix(dict(fix,x=pos['x'],y=pos['y'],radius=176.7))
        a.go_player()
        yield 'reward'
        assert a.sel['key']=='2-86100' and a.view[:8]==nearby.nearest(a,a.fix)
        a.box_btn.invoke()
        yield 'boxes'
        assert a.boxes_only.get() and a.selection.remote
        a.box_btn.invoke()
        yield 'restored'
        assert not a.boxes_only.get() and a.sel['key']=='2-86100'
        a.remember_fix(dict(fix,mid=7,x=12,y=22))
        a.go_player()
        yield 'enkanomiya'
        assert a.sel and a.view and all(q['mid']==7 for q in a.view)
        a.remember_fix(dict(fix,mid=36,x=-289.23,y=-163.88,floor_id=221))
        a.go_player()
        yield 'mountain'
        assert a.sel['key']=='36-84053'
        a.floor_btn.invoke()
        yield 'switch'
        assert a.fix.get('manual') and all(q['floor']!='远古圣山的龙居地' for q in a.view)
        a.remember_fix(dict(fix,mid=40,x=4000,y=-700,floor_id=9999))
        a.go_player()
        yield 'empty'
        assert not a.sel and not a.view and not chart.last_projected
        log('PASS expand, remote framing, reward filter and reset')
        a.reset()
        chart.scale(.62,147,111)
        yield 'zoom'
        chart.dx+=100
        chart.dy-=45
        chart.schedule()
        yield 'pan'
        a.near()
        yield 'vicinity'
        assert all(nearby.distance(a.sel,row)<=60.001 for row in a.view)
    seq=flow()
    def step():
        try:stage=next(seq)
        except StopIteration:
            log('PASS map: tiles, guide, player, empty, zoom, pan, vicinity')
            return pet.quit()
        start=time.monotonic()
        def check():
            assert time.monotonic()-start<25,stage
            if chart.tiles.busy or chart.pending or not chart.last_origin:
                r.after(100,check)
                return
            log(stage,len(a.view),a.sel and a.sel['key'],chart.tiles.total,chart.tile_status)
            assert not chart.tile_status and chart.tiles.total
            mid,x,y,z=chart.last_origin
            d={p['key']:p for p in a.view}
            for key,(px,py) in chart.last_projected.items():
                m=d[key]
                assert m['mid']==mid and abs(x+px/z-m['x'])<.001 and abs(y+py/z-m['y'])<.001
            if a.sel:assert a.sel['key'] in chart.last_projected
            if stage in ('normal','guide','list','player','empty','expand','far','reward','boxes'):
                ImageGrab.grab(window=gameview.hwnd(a.w)).save(report.with_name(report.stem+'-'+stage+'.png'))
            r.after(60,step)
        r.after(760 if stage=='guide' else 410,check)
    r.after(160,step)
