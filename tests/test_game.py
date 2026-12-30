import tkinter as tk,time,ctypes as ct
from pathlib import Path
from PIL import ImageGrab
import traceback
def verify(p,report):
    import star,gameview,shot,vision
    from star import r
    logs=[]
    def note(*args):
        logs.append(' '.join(map(str,args)))
        report.write_text('\n'.join(logs),encoding='utf8')
    def fail(*args):
        note('FAIL',''.join(traceback.format_exception(*args)))
        p.quit()
    r.report_callback_exception=fail
    window=tk.Toplevel(r)
    window.title('星灯 · 游戏前台测试')
    window.geometry('596x270+40+60')
    window.configure(bg='#112847')
    for s in ('山中之物','调查奇怪的冰'):
        tk.Label(window,text=s,font=('Microsoft YaHei UI',28),bg='#112847',fg='#fdebc9').pack(pady=14)
    window.update_idletasks()
    window.lift()
    import sys
    background='--test-background' in sys.argv
    if not background:window.focus_force()
    else:window.update()
    h=gameview.hwnd(window)
    test=lambda:shot.user.GetForegroundWindow()==h
    shot.game=lambda a:a==h
    if background:
        # Background fixture only. Verify no focus was transferred to a companion surface.
        shot.target=lambda:h
        own=[gameview.hwnd(x) for x in (p.window,p.panel,p.game.w,star.atlas.w,star.guide.root)]
        test=lambda:shot.user.GetForegroundWindow() not in own
        note('BACKGROUND TEST: simulated target, real window capture and focus monitoring')
    watch=[]
    overlay=p.game
    def check():
        if not test():watch.append(shot.user.GetForegroundWindow())
        r.after(15,check)
    def click():
        assert test(),'fixture not foreground'
        assert overlay.active==h
        check()
        for w in (p.window,overlay.w):
            wh=gameview.hwnd(w)
            assert shot.user.GetWindowLongW(wh,-20)&gameview.NOACT
            assert shot.user.SendMessageW(wh,0x21,h,0x02010001)==3
        note('PASS WM_MOUSEACTIVATE, both windows NOACTIVATE')
        p.canvas.event_generate('<ButtonPress-1>',x=80,y=90)
        p.canvas.event_generate('<ButtonRelease-1>',x=80,y=90)
        assert overlay.chat.visible and test() and not overlay.waiting
        overlay.chat.scan()
        assert overlay.waiting
        r.after(75,wait)
    start=time.monotonic()
    def wait():
        assert time.monotonic()-start<70
        if overlay.waiting:r.after(100,wait);return
        note('RESULT',overlay.items,overlay.footer)
        assert overlay.items and '山中之物' in overlay.items[0][0] and 'WGC' in overlay.footer
        assert not p.opened and star.atlas.w.state()=='withdrawn' and star.guide.root.state()=='withdrawn'
        assert test() and not watch,watch
        assert overlay.visible
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_suffix('.png'))
        overlay.more()
        assert overlay.detail and test()
        overlay.hide()
        vision.events.put(('capture',h))
        r.after(120,nextcheck)
    def nextcheck():
        if overlay.waiting:
            assert time.monotonic()-start<75
            r.after(100,nextcheck);return
        note('SECOND',overlay.footer)
        assert overlay.visible and '山中之物' in overlay.items[0][0] and test() and not watch
        assert gameview.cards(star.atlas,overlay.lib,['蒙德城','华丽的宝箱'],{})[0][0].startswith('蒙德城')
        assert '未匹配' in gameview.cards(star.atlas,overlay.lib,[],{'scene':'草地'})[0][0]
        assert '线索不足' in gameview.cards(star.atlas,overlay.lib,[],None)[0][0]
        note('PASS click, window capture, OCR, hints, hotkey dispatch, passive overlay, chest, unknown')
        import sys
        if '--near-case' not in sys.argv:return p.quit()
        import sqlite3,numpy as np
        from PIL import Image
        with np.load(sys.argv[sys.argv.index('--near-case')+1]) as a:
            frame=Image.new('RGB',tuple(a['wh']),'#26314d')
            frame.paste(Image.fromarray(a['tl'][:,:,::-1]))
        atlas=star.atlas
        atlas.db=sqlite3.connect(':memory:')
        atlas.db.execute('create table collected(id text primary key)')
        atlas.db.execute('create table notes(id text primary key,data text)')
        atlas.done=set()
        shot.capture=lambda _: (frame,'TEST')
        vision.events.put(('capture',h))
        r.after(140,near)
    def near():
        if overlay.waiting:
            assert time.monotonic()-start<76
            r.after(90,near)
            return
        note('NEAR',overlay.items[0],overlay.footer)
        assert overlay.fix and overlay.targets and overlay.visible and test()
        import nearby
        assert overlay.fix['verified'] and all(nearby.eligible(overlay.fix,row) for row in overlay.targets)
        note('PASS dual frame, radius check',overlay.selection.reach)
        assert star.atlas.w.state()=='withdrawn' and not p.opened
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_name(report.stem+'-near.png'))
        overlay.open_guide()
        assert overlay.field.active
        r.after(180,check_photo)
    def check_photo():
        field=overlay.field
        if field.page.busy:
            assert time.monotonic()-start<80
            r.after(120,check_photo)
            return
        assert field.tk and field.page.key=='2-2118',field.page
        assert field.page.text and test() and not watch
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_name(report.stem+'-photo.png'))
        field.expand()
        field.zoom(2)
        assert field.large and field.scale==2
        field.expand()
        overlay.next_guide()
        assert field.page.key==overlay.targets[1]['key']
        overlay.back_guide()
        assert not field.active and not overlay.following
        overlay.index=0
        overlay.draw()
        assert shot.user.GetWindowLongW(gameview.hwnd(overlay.w),-20)&gameview.NOACT
        note('PASS photo, zoom, next page, dismiss, overlay')
        first=overlay.targets[0]['key']
        assert first==min((x for x in star.atlas.rows if x['mid']==2 and x['layer']=='地表/未标' and not x['floor'] and '宝箱' in x['kind']),key=lambda p:(p['x']-overlay.fix['x'])**2+(p['y']-overlay.fix['y'])**2)['key']
        overlay.mark()
        assert first in star.atlas.done and first!=overlay.targets[0]['key']
        assert (first,) in list(star.atlas.db.execute('select id from collected'))
        overlay.undo()
        assert not star.atlas.done and overlay.targets[0]['key']==first
        overlay.next()
        assert overlay.index==1
        overlay.toggle_follow()
        assert overlay.following
        r.after(1100,tracked)
    def tracked():
        assert overlay.following and overlay.index==1
        assert 0<overlay.refresh_at<float('inf') and test() and not watch
        overlay.tracked(overlay.ticket,h,dict(overlay.fix,x=300,y=-100))
        assert not overlay.following and not overlay.targets and overlay.fix is None
        assert '已离开' in overlay.items[0][0]
        overlay.load_near(star.atlas.last_fix)
        assert overlay.selection.reach==120 and overlay.targets[0]['key']=='2-3640'
        assert '小地图外' in overlay.items[0][1]
        overlay.draw()
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_name(report.stem+'-expanded.png'))
        note('PASS stale target dropped, auto-expand after empty radius')
        overlay.load_near(dict(overlay.fix,x=-12701.24,y=5961.58))
        assert overlay.selection.remote and len(overlay.targets)==1
        assert '小地图外' in overlay.items[0][1]
        overlay.draw()
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_name(report.stem+'-far.png'))
        note('PASS isolated distant reference')
        star.atlas.done={'2-86039','2-86065','2-86075','2-86076'}
        pos=next(q for q in star.atlas.rows if q['key']=='2-86075')
        overlay.load_near(dict(overlay.fix,x=pos['x'],y=pos['y'],radius=176.7))
        assert overlay.targets[0]['key']=='2-86100' and '普通宝箱' in overlay.items[0][0]
        assert '到解谜点' in overlay.items[0][1]
        overlay.draw()
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_name(report.stem+'-puzzle.png'))
        overlay.switch_targets()
        assert star.atlas.boxes_only.get() and overlay.selection.remote
        overlay.switch_targets()
        assert not star.atlas.boxes_only.get() and overlay.targets[0]['key']=='2-86100'
        overlay.mark()
        assert overlay.targets[0]['key']=='2-86146'
        overlay.undo()
        assert overlay.targets[0]['key']=='2-86100'
        overlay.open_guide()
        r.after(180,check_reward)
    def check_reward():
        field=overlay.field
        if field.page.busy:
            assert time.monotonic()-start<100
            r.after(120,check_reward)
            return
        assert field.page.key=='2-86100' and field.tk and field.page.text
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(overlay.w)).save(report.with_name(report.stem+'-puzzle-guide.png'))
        overlay.back_guide()
        note('PASS reward label, guide, direct only, mark and undo')
        overlay.hide()
        assert not overlay.following
        overlay.begin(h)
        overlay.hide()
        overlay.complete(h,{'error':'delayed result'})
        assert not overlay.visible and not overlay.items
        note('PASS minimap, nearest, mark, undo, next, follow, focus, stop, dismiss while waiting')
        p.quit()
    window.after(480,click)
