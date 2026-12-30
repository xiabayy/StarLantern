import tkinter as tk,time,traceback
from PIL import ImageGrab
def verify(p,report):
    import star,shot,gameview,vision
    from star import r
    g=p.game
    ch=g.chat
    lines=[]
    def note(*a):
        lines.append(' '.join(map(str,a)))
        report.write_text('\n'.join(lines),encoding='utf8')
    def fail(*a):
        note('FAIL',''.join(traceback.format_exception(*a)))
        p.quit()
    r.report_callback_exception=fail
    w=tk.Toplevel(r)
    w.title('星灯 · 对话焦点测试')
    w.geometry('485x200+10+50')
    w.configure(bg='#132339')
    tk.Label(w,text='模拟游戏窗口  ·  对话焦点测试',fg='white',bg='#132339',font=('Microsoft YaHei UI',-19)).pack(pady=60)
    w.update_idletasks()
    w.lift()
    w.focus_force()
    h=gameview.hwnd(w)
    shot.game=lambda x:x==h
    def foreground():return shot.user.GetForegroundWindow()
    def passive():
        assert foreground()==h,('game lost focus',h,foreground(),ch.hwnd)
        assert shot.user.GetWindowLongW(ch.hwnd,-20)&gameview.NOACT
        assert not ch.typing
    def click(c,x,y):
        for ev in ('<Motion>','<ButtonPress-1>','<ButtonRelease-1>'):c.event_generate(ev,x=x,y=y)
    def hot():
        shot.user.SendMessageW(ch.hwnd,0x312,0x518,0x780000)
    def first():
        note('foreground',foreground(),h,'registered',ch.registered)
        passive()
        click(p.canvas,92,84)
        assert ch.visible and not g.waiting
        passive()
        g.c.clipboard_get=lambda:'你好，星灯'
        click(g.c,200,113)
        assert ch.entry.get()=='你好，星灯' and not p.active
        ch.entry.delete(0,'end')
        ch.placeholder()
        passive()
        hot()
        r.after(130,reopen)
    def reopen():
        assert not ch.visible
        passive()
        hot()
        r.after(130,enter)
    def enter():
        assert ch.visible and not g.waiting and not p.opened
        passive()
        note('PASS click, paste preview, hotkey toggle, game focus retained')
        click(g.c,110,332+ch.card_extra)
        r.after(180,write)
    def write():
        note('input',ch.typing,foreground(),ch.hwnd,ch.entry.focus_get())
        assert ch.visible and ch.owns() and ch.entry.focus_get()==ch.entry
        ch.entry.insert(0,'今天跑图有点累了，陪我歇一会儿吧。')
        ch.entry.event_generate('<Return>')
        r.after(180,reading)
    start=time.monotonic()
    def reading():
        assert time.monotonic()-start<85
        passive()
        assert ch.visible and not g.waiting
        if p.active:
            r.after(120,reading)
            return
        assert p.chat and p.answer,p.log.get('1.0','end')
        assert ch.log.get('1.0','end')==p.log.get('1.0','end')
        note('PASS actual local answer',p.answer[:160])
        r.update_idletasks()
        ImageGrab.grab(window=ch.hwnd).save(report.with_suffix('.png'))
        g.hide()
        g.complete(h,dict(mid=2,x=5.5,y=77,radius=58,angle=0,inliers=16))
        assert '2118' in g.chat_context()
        click(g.c,196,24)
        assert ch.visible
        assert '2118' in g.chat_context()
        click(g.c,135,113)
        assert p.active
        passive()
        r.after(100,guide)
    def guide():
        assert time.monotonic()-start<105
        passive()
        if p.active:
            r.after(150,guide)
            return
        assert len(p.chat)==2 and p.answer
        note('PASS contextual reply',p.answer[:180])
        r.update_idletasks()
        ImageGrab.grab(window=ch.hwnd).save(report.with_name(report.stem+'-guide.png'))
        ch.key_request()
        r.after(130,esc)
    def esc():
        assert ch.owns()
        ch.entry.event_generate('<Escape>')
        r.after(120,done)
    def done():
        passive()
        assert not ch.visible and not g.visible
        shot.game=lambda _:False
        g.sync()
        assert not ch.registered
        note('PASS input, Enter, restore, context, quick chat, Escape and F9 release')
        p.quit()
    w.after(500,first)

