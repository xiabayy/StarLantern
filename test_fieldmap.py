"""Isolated game-card test. No game input, desktop screenshot or progress writes."""
import math,traceback,time
from PIL import ImageGrab

def isolate(factory):
    """This fixture never binds global keys, captures the game, or needs foreground."""
    import shortcuts,shot
    shot.target=lambda:None
    shortcuts.Shortcuts.configure=lambda self,*a,**kw:None
    def transparent(*args,**kw):
        win,c=factory(*args,**kw)
        win.attributes('-alpha',0.)
        return win,c
    return transparent

def verify(pet,report):
    import star,gameview,shot,nearby
    r=star.r
    a=star.atlas
    g=pet.game
    card=g.map
    records=[]
    def log(*args):
        records.append(' '.join(map(str,args)))
        report.write_text('\n'.join(records),encoding='utf8')
    def fail(*args):
        log('FAIL',''.join(traceback.format_exception(*args)))
        pet.quit()
    r.report_callback_exception=fail
    if shot.target():
        log('DEFER game active')
        r.after(60,pet.quit)
        return
    # The target is a local Tk test surface. The real game stays untouched.
    h=gameview.hwnd(pet.window)
    own=gameview.hwnd(g.w)
    shot.game=lambda x:x==h
    shot.target=lambda:h
    a.done=set()
    by_id={q['key']:q for q in a.rows}
    def fix(key,d,degrees,rotation=0,radius=176.7):
        q=by_id[key]
        dx,dy=d*math.cos(math.radians(degrees)),d*math.sin(math.radians(degrees))
        import regions
        return dict(mid=q['mid'],floor_id=regions.floor_id(q),floor=q['floor'],x=q['x']-dx,y=q['y']-dy,angle=math.radians(rotation),inliers=48,radius=radius)
    def click(x,y):
        for seq in ('<Motion>','<ButtonPress-1>','<ButtonRelease-1>'):
            g.c.event_generate(seq,x=round(x),y=round(y))
    def exercise():
        # The fake game handle alone doesn't change the native desktop focus.
        # Leave our own startup chat before simulating entry, as in test_builds_ui.
        front=shot.user.GetForegroundWindow()
        if front in (gameview.hwnd(pet.panel),own):
            log('startup', 'overlay' if front==own else 'chat')
            shot.user.SetForegroundWindow(h)
            log('native fixture',shot.user.GetForegroundWindow()==h)
        assert shot.user.GetForegroundWindow()!=own,'overlay active before fixture'
        g.sync()
        shot_fixture=fix('2-86156',40,-30)
        g.complete(h,shot_fixture)
        assert g.targets[0]['key']=='2-86156' and len(g.targets)==2
        assert '2 点方向' in g.items[0][1]
        yield 'challenge'
        click(132,140)
        assert card.large
        yield 'large'
        original=card.view
        click(card.size()[0]-369,24)
        assert card.area
        yield 'area'
        assert card.view.z<original.z
        click(card.size()[0]-369,24)
        assert not card.area and card.view==original
        g.next()
        assert card.large and card.key=='2-86157' and card.view!=original
        yield 'next'
        g.next()
        assert card.key=='2-86156'
        g.fix=dict(shot_fixture,angle=math.radians(62))
        g.draw()
        yield 'rotated'
        assert abs(card.view.angle-math.radians(62))<.01
        click(card.size()[0]-260,24)
        assert card.north and not card.view.angle
        yield 'north'
        click(153,177)
        assert not card.large and not card.north
        g.complete(h,fix('2-2118',16.6,64,radius=58))
        assert card.key=='2-2118'
        yield 'box'
        g.complete(h,dict(shot_fixture,x=300,y=-100,radius=55))
        assert g.selection.reach==120
        yield 'outer'
        g.complete(h,dict(shot_fixture,x=-12701.24,y=5961.58))
        assert g.selection.remote and len(g.targets)==1
        yield 'remote'
        g.complete(h,fix('2-2118',0,0))
        yield 'arrival'
        g.complete(h,shot_fixture)
        g.following=True
        g.follow_limit=60
        g.visible=True
        g.tracked(g.ticket,h,fix('2-86156',33,-30,4))
        assert card.key=='2-86156' and g.following
        g.stop()
        yield 'follow'
        g.open_guide()
        assert g.field.active and card.item is None
        card.redraw()
        assert g.field.active and card.item is None
        g.back_guide()
        yield 'return'
        click(193,24)
        assert g.chat.visible and card.item is None
        g.chat.back()
        yield 'chatback'
        for k in ('7-21694','9-25283','34-68677','36-84053','37-96569','40-99431'):
            import regions
            g.complete(h,fix(k,1,30,25))
            assert g.targets and g.targets[0]['key']==k
            assert card.view.floor_id==regions.floor_id(by_id[k])
            assert all(regions.same_zone(row,g.fix) for row in g.targets)
            yield 'realm-'+k
        click(314,82)
        assert g.fix['floor_id']==0 and g.fix['manual']
        assert all(not row['floor'] and row['mid']==40 for row in g.targets)
        yield 'manual'
        click(314,82)
        assert not g.fix['manual'] and card.key=='40-99431'
        click(149,185)
        assert card.large
        yield 'frost-large'
        log('PASS six realm cards, per-floor markers, manual switch and recovery')
        import sys
        if '--realm-cases' in sys.argv:
            # Optional normalized HUD crops for a frozen-build smoke test.
            from pathlib import Path
            from PIL import Image
            import miniloc,regions
            import numpy as np
            fixture=Path(sys.argv[sys.argv.index('--realm-cases')+1])
            card.reset()
            local=miniloc.LocalIndex()
            for k in ('7-21694','9-25283','34-68677','36-84143','37-96599','40-99431','40-99439'):
                frame=Image.new('RGB',(1920,1080),'#496580')
                with np.load(fixture/(k+'.npz'),allow_pickle=False) as data:
                    frame.paste(Image.fromarray(data['g']))
                f=miniloc.find(frame)
                assert f and 'x' in f and f['mid']==by_id[k]['mid'],(k,f)
                second=miniloc.find(frame,local,f)
                assert miniloc.agreed(f,second),(k,f,second)
                assert nearby.distance(f,by_id[k])<36
                g.complete(h,f)
                if not regions.same_zone(f,by_id[k]):
                    assert g.fix.get('suggested_floor')==regions.floor_id(by_id[k])
                    click(314,82)
                assert g.targets and all(regions.same_zone(q,by_id[k]) for q in g.targets)
                yield 'read-'+k
            log('PASS HUD fixtures and cross-floor suggestion')
        g.hide()
        card.redraw()
        assert not g.visible and card.item is None and not g.c.find_all()
        log('PASS fixture 86156, expansion, rotation, north-up, next, direct chest, off-screen, arrival, follow, guide, chat, hide')
    flow=exercise()
    def advance():
        try:stage=next(flow)
        except StopIteration:
            pet.quit()
            return
        started=time.monotonic()
        def check():
            assert time.monotonic()-started<28,(stage,card.status)
            if card.status or card.tiles.busy:
                r.after(120,check)
                return
            if not getattr(check,'settled',False):
                check.settled=True
                r.after(95,check)
                return
            assert shot.user.GetWindowLongW(own,-20)&gameview.NOACT
            assert shot.user.GetForegroundWindow()!=own
            assert g.visible and not g.field.active and not g.chat.visible
            assert g.targets[g.index]['key']==card.key
            assert card.item and g.c.type(card.item)=='image'
            assert a.w.state()=='withdrawn'
            v=card.view
            x,y=v.project(g.fix)
            q=g.targets[g.index]
            u,t=v.project(q)
            assert abs(math.hypot(u-x,t-y)/v.z-nearby.distance(g.fix,q))<.001
            assert 0<=x<v.w and 0<=u<v.w and 0<=y<v.h and 0<=t<v.h
            assert (g.c.winfo_width(),g.c.winfo_height())==card.size()
            log(stage,card.key,card.size(),card.tiles.total,round(v.z,2),round(x),round(y),round(u),round(t))
            r.update_idletasks()
            if stage not in ('return','chatback'):
                ImageGrab.grab(window=own).save(report.with_name(report.stem+'-'+stage+'.png'))
            r.after(50,advance)
        r.after(290,check)
    r.after(350,advance)

