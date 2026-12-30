"""Interactive test hosted entirely by the QA build invocation."""
import tkinter as tk
import time
def verify(p,report):
    import star,gameview,shot
    from star import r
    g=p.game
    w=tk.Toplevel(r)
    w.title('星灯 · 快捷键验证')
    w.geometry('1024x565+64+64')
    w.configure(bg='#102438')
    for text in ('山中之物','调查奇怪的冰'):
        tk.Label(w,text=text,font=('Microsoft YaHei UI',24),bg='#102438',fg='#ffdb91').pack(anchor='nw',pady=14,padx=24)
    lab=tk.Label(w,font=('Microsoft YaHei UI',12),justify='left',bg='#102438',fg='#94eed4')
    lab.pack(anchor='nw',padx=24,pady=18)
    w.update()
    w.focus_force()
    h=gameview.hwnd(w)
    shot.game=lambda handle:handle==h
    w.protocol('WM_DELETE_WINDOW',p.quit)
    end=time.monotonic()+175
    previous=None
    def record():
        nonlocal previous
        if time.monotonic()>end:
            p.quit()
            return
        keys=g.chat.keys
        label=(keys.action,keys.result,g.chat.visible,g.waiting,shot.target()==h,g.visible,keys.registered if hasattr(keys,'registered') else keys.game)
        if previous!=label:
            previous=label
            with report.open('a',encoding='utf8') as file:print(label,keys.labels(),file=file)
            lab.configure(text='快捷键验证\n'+keys.action+'\n'+keys.result+('\n聊天已打开' if g.chat.visible else ''))
        w.after(80,record)
    record()
