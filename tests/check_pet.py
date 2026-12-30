import time,traceback
from types import SimpleNamespace
from PIL import ImageGrab
import star
def verify(p,report):
    logs=[]
    def note(s):
        logs.append(s)
        report.write_text('\n'.join(logs),encoding='utf8')
    def check_error(*args):
        note('FAIL '+' '.join(traceback.format_exception(*args)))
        p.quit()
    star.r.report_callback_exception=check_error
    def snap(w,name):
        w.update_idletasks()
        ImageGrab.grab(window=int(w.wm_frame(),16)).save(report.parent/('desk-'+name+'.png'))
    start=time.monotonic()
    def first():
        assert p.window.winfo_viewable() and p.panel.winfo_viewable()
        assert p.window.attributes('-topmost') and p.panel.attributes('-topmost')
        assert star.atlas.w.state()=='withdrawn' and star.guide.root.state()=='withdrawn' and star.r.state()=='withdrawn'
        snap(p.window,'pet')
        snap(p.panel,'welcome')
        x,y=p.x,p.y
        p.press(SimpleNamespace(x_root=x,y_root=y))
        p.move(SimpleNamespace(x_root=x-55,y_root=y-23))
        p.release(SimpleNamespace(x_root=x-55,y_root=y-23))
        assert (p.x,p.y)==(x-55,y-23)
        p.canvas.event_generate('<ButtonPress-1>',x=90,y=70)
        p.canvas.event_generate('<ButtonRelease-1>',x=90,y=70)
        assert not p.opened
        p.canvas.event_generate('<ButtonPress-1>',x=90,y=70)
        p.canvas.event_generate('<ButtonRelease-1>',x=90,y=70)
        assert p.opened
        note('PASS topmost, drag, fold, reopen, map hidden')
        star.r.after(260,lambda:send('3加2等于几？'))
    def send(s):
        assert p.entry.focus_get()==p.entry,repr(p.entry.focus_get())
        p.entry.insert(0,s)
        p.entry.event_generate('<Return>')
        assert p.active
        star.r.after(70,wait)
    def wait():
        if p.active:
            assert time.monotonic()-start<95
            star.r.after(100,wait)
            return
        assert p.chat and p.answer,p.log.get('1.0','end')
        note(str(round(time.monotonic()-start,2))+' '+str(p.chat[-1]))
        if len(p.chat)==1:
            snap(p.panel,'reply')
            send('在刚才的结果上再加7呢？')
            return
        snap(p.panel,'memory')
        assert '12' in p.answer or '十二' in p.answer,p.answer
        p.fold()
        assert not p.opened
        star.vision.events.put(('summon',None))
        star.r.after(240,finish)
    def finish():
        assert p.opened
        p.clear()
        assert not p.chat
        star.atlas.open()
        star.atlas.query.set('蒙德城')
        star.atlas.filter()
        star.r.update()
        assert star.atlas.sel and '蒙德城' in p.context()
        star.atlas.w.withdraw()
        star.show_game()
        assert star.r.state()=='normal'
        star.hide_game()
        assert p.opened
        import persona
        assert persona.greet() in p.log.get('1.0','end')
        assert '向导' in persona.cue('你是谁','')
        assert '按' in persona.cue('能看见我的屏幕吗','')
        assert '保质期' in persona.cue('应急食品，出发！','')
        assert '点亮' not in persona.cue('给点提示','已选择任务：回廊灯阵。当前卡片：点亮第一盏灯。')
        assert '我听着' in persona.cue('心情不好，陪我一会','')
        note('PASS persona, conversation, shortcut dispatch, history clear, atlas context, game, exit')
        p.quit()
    star.r.after(550,first)
