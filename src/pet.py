import persona, subprocess, gameview, shot
"""Star Lantern floating pet, using the same local model as the map window."""
import os,sys,ctypes as ct,math,json,queue,time,threading
from ctypes import wintypes as wt
from pathlib import Path
from collections import deque
import tkinter as tk
from tkinter import messagebox
user=ct.windll.user32
kernel=ct.windll.kernel32
kernel.CreateEventW.restype=wt.HANDLE
kernel.SetEvent.argtypes=[wt.HANDLE]
kernel.WaitForSingleObject.argtypes=[wt.HANDLE,wt.DWORD]
kernel.WaitForSingleObject.restype=wt.DWORD
testing='--test-pet' in sys.argv
if testing and __file__:
    _tests=Path(__file__).resolve().parents[1]/'tests'
    if _tests.is_dir() and str(_tests) not in sys.path: sys.path.insert(0,str(_tests))
event=None
if __name__=='__main__' and not testing:
    resume=len(sys.argv)==3 and sys.argv[1]=='--resume-inventory' and sys.argv[2].isdecimal() and bool(ct.windll.shell32.IsUserAnAdmin())
    for attempt in range(100 if resume else 1):
        event=kernel.CreateEventW(None,False,False,'Local\\QuestLantern_StarPet_Show_v1')
        exists=kernel.GetLastError()==183
        if not resume or not exists:break
        kernel.CloseHandle(wt.HANDLE(event));event=None
        time.sleep(.1)
    if resume and not event:sys.exit(1)
    if event and exists:
        kernel.SetEvent(event)
        sys.exit(0)

import star
from atelier import Advisor
from star import localvl,vision,guide,atlas,r
import daylight as ui
from daylight import PAPER as BG,GOLD,TEAL as MINT,DIM as MUTED,INK,ICE as WELL
KEY='#010203'
FONT='Microsoft YaHei UI'
PW,PH=200,200
from desktop_card import WIDTH as BW,HEIGHT as BH
HOME=guide.folder/'pet-position.json'
class Monitor(ct.Structure):
    _fields_=[('cbSize',wt.DWORD),('monitor',wt.RECT),('work',wt.RECT),('flags',wt.DWORD)]
user.MonitorFromPoint.argtypes=[wt.POINT,wt.DWORD]
user.MonitorFromPoint.restype=wt.HANDLE
user.GetMonitorInfoW.argtypes=[wt.HANDLE,ct.POINTER(Monitor)]
def bounds(x,y):
    info=Monitor()
    info.cbSize=ct.sizeof(Monitor)
    m=user.MonitorFromPoint(wt.POINT(int(x),int(y)),2)
    if user.GetMonitorInfoW(m,ct.byref(info)):
        b=info.work
        return b.left,b.top,b.right,b.bottom
    return 0,0,r.winfo_screenwidth(),r.winfo_screenheight()-56

def surface(title,w,h):
    win=tk.Toplevel(r)
    win.withdraw()
    win.title(title)
    win.overrideredirect(True)
    win.configure(bg=KEY)
    win.attributes('-transparentcolor',KEY,'-topmost',True)
    c=tk.Canvas(win,width=w,height=h,highlightthickness=0,bg=KEY,bd=0)
    c.pack()
    return win,c

def roundbox(c,x,y,w,h,color,rad=12,edge=''):
    return c.create_polygon(x+rad,y,x+w-rad,y,x+w,y,x+w,y+rad,x+w,y+h-rad,x+w,y+h,x+w-rad,y+h,x+rad,y+h,x,y+h,x,y+h-rad,x,y+rad,x,y,fill=color,outline=edge,smooth=True,splinesteps=28)

class Companion:
    bounds=staticmethod(bounds)
    def __init__(self):
        self.chat=deque(maxlen=4)
        self.events=queue.Queue()
        self.active=None
        self.answer=''
        self.job=0
        self.pose_until=0
        self.hotkey=True
        self.opened=False
        self.loading=False

        self.pending_notice=[]
        self.unread=False
        self.grab=None
        self.enabled=all(p.exists() for p in (localvl.model,localvl.projector,localvl.exe))
        self.pin=tk.BooleanVar(value=True)
        self.window,self.canvas=surface('星灯 · 桌宠',PW,PH)
        self.panel,self.card=surface('星灯 · 本地对话',BW,BH)
        import foxmotion
        c=self.canvas
        self.anim=foxmotion.Fox(self,HOME.with_name('fox-style.json'))
        self.fox=self.anim.sprite
        self.badge=roundbox(c,57,174,86,24,ui.IVORY,11,ui.EDGE)
        self.badgetext=c.create_text(100,185,font=(FONT,-12,'bold'),fill=GOLD,text='星灯')
        self.hover=False
        c.bind('<Enter>',lambda e:setattr(self,'hover',True))
        c.bind('<Leave>',lambda e:setattr(self,'hover',False))
        c.config(cursor='hand2')
        c.bind('<ButtonPress-1>',self.press)
        c.bind('<B1-Motion>',self.move)
        c.bind('<ButtonRelease-1>',self.release)
        import voice_ui
        self.voice=voice_ui.Voice(self,HOME.with_name('voice-style.json'))
        self.advisor=Advisor(self)
        self.build_card()
        self.game=gameview.InGame(self,surface,roundbox,bounds)
        from bag_ui import Scanner
        self.bag=Scanner(self)
        self.game.chat.register(False)
        self.menu=m=tk.Menu(self.window,tearoff=False,font=(FONT,-14))
        def group(title):
            sub=tk.Menu(m,tearoff=False,font=(FONT,-14))
            m.add_cascade(label=title,menu=sub)
            return sub
        m.add_command(label='和星灯聊天',command=lambda:self.open(True))
        m.add_command(label='宝箱地图',command=atlas.open)
        m.add_command(label='养成手记',command=self.advisor.open)
        m.add_command(label='材料仓库',command=lambda:self.advisor.open(7))
        m.add_command(label='UID 展柜',command=lambda:self.advisor.open(5),accelerator='Ctrl+Alt+U')
        m.add_command(label='抽卡分析',command=lambda:self.advisor.open(6))
        m.add_separator()
        self.anim.menu(group)
        info=group('探索与攻略')
        for label,fn in [('选图寻宝',self.pick),('攻略手记',star.library),('圣遗物鉴定',lambda:self.advisor.open(0)),
                         ('配队攻略',lambda:self.advisor.open(2)),('深渊实战库',lambda:self.advisor.open(3)),
                         ('技能与装备图鉴',lambda:self.advisor.open(4)),('回廊灯阵',star.show_game),('模拟识图',star.example)]:
            info.add_command(label=label,command=fn)
        settings=group('桌宠设置')
        self.voice.settings(settings)
        settings.add_command(label='快捷键自检',command=self.key_report)
        settings.add_command(label='查看星灯人设',command=lambda:subprocess.Popen([str(Path(os.environ['SystemRoot'])/'System32'/'notepad.exe'),str(persona.external if persona.external.is_file() else persona.builtin)]))
        settings.add_command(label='清空本轮对话',command=self.clear)
        settings.add_command(label='回到右下角',command=self.reset)
        m.add_checkbutton(label='始终置顶',variable=self.pin,command=self.set_pin)
        m.add_separator()
        m.add_command(label='退出星灯',command=self.quit)
        for win in [self.window,self.panel]:
            win.bind('<Button-3>',lambda e:self.popup(e.x_root,e.y_root))
            win.bind('<Escape>',self.fold)
        self.panel.protocol('WM_DELETE_WINDOW',self.fold)
        self.window.protocol('WM_DELETE_WINDOW',self.quit)
        self.reset(False)
        if HOME.exists() and not testing:
            try:
                x,y=json.loads(HOME.read_bytes())
                self.place(int(x),int(y))
            except Exception:pass
        self.window.deiconify()
        self.window.lift()
        self.welcome()
        gameview.guard(self.window)
        if not self.game.sync():self.open(False)
        self.tick()
    def key_report(self):
        if shot.target():return
        self.game.chat.register(False)
        messagebox.showinfo('星灯 · 快捷键自检',self.game.chat.keys.summary(),parent=self.window)
    def warmup(self):
        if shot.target():return 'break'
        if not self.enabled:return
        self.loading=True
        def launch():
            try:localvl.warmup()
            except Exception:pass
            finally:self.events.put((None,'ready',''))
        threading.Thread(target=launch,daemon=True).start()
    def build_card(self):
        import desktop_card
        desktop_card.paint(self)
    def welcome(self):
        self.append(persona.greet(),'fox')
    def focus(self,e=None):
        if self.placeholder:
            self.entry.delete(0,'end')
            self.entry.config(foreground=INK)
            self.placeholder=False
        self.card.itemconfig(self.border,outline=MINT)
    def blur(self,e):
        if not self.entry.get():
            self.placeholder=True
            self.entry.config(foreground=MUTED)
            self.entry.insert(0,self.prompt)
        self.card.itemconfig(self.border,outline=ui.RULE)
    def popup(self,x,y):
        if shot.target() or self.game.chat.owns():
            self.game.toggle()
            return
        self.menu.entryconfig(0,accelerator='Ctrl+Alt+Space' if self.hotkey else '')
        try:self.menu.tk_popup(x,y)
        finally:self.menu.grab_release()
    def set_pin(self):
        for w in (self.window,self.panel):w.attributes('-topmost',self.pin.get())
        gameview.guard(self.window)
    def pick(self):
        if shot.target():self.game.request()
        else:star.pick(True)
    def press(self,e):
        self.grab=(e.x_root,e.y_root,self.x,self.y)
        self.anim.press(getattr(e,'x',90),getattr(e,'y',88))
    def move(self,e):
        if self.grab:
            if self.anim.hit is not None:return
            x,y,u,v=self.grab
            self.anim.motion.move(e.x_root-x,e.y_root-y,time.monotonic())
            if self.anim.motion.down and not self.anim.motion.drag:return
            self.place(u+e.x_root-x,v+e.y_root-y)
    def release(self,e):
        if not self.grab:return
        x,y,*_=self.grab
        self.grab=None
        game=bool(shot.target() or self.game.chat.owns())
        result=self.anim.release(getattr(e,'x',90),getattr(e,'y',88),game)
        if result=='move':self.remember();return
        if result!='chat' or abs(e.x_root-x)+abs(e.y_root-y)>=5:return
        if game:self.game.toggle_chat()
        elif self.opened:self.fold()
        else:self.open(True)
    def remember(self):
        if not testing:
            try:HOME.write_text(json.dumps([self.x,self.y]),encoding='utf8')
            except OSError:pass
    def reset(self,save=True):
        l,t,b,d=bounds(0,0)
        self.place(b-PW-32,d-PH-28)
        if save:self.remember()
    def place(self,x,y):
        l,t,b,d=bounds(x+PW//2,y+PH//2)
        self.x=max(l,min(b-PW,x))
        self.y=max(t,min(d-PH,y))
        self.window.geometry(f'{PW}x{PH}+{self.x}+{self.y}')
        left=self.x-l>=BW-8
        px=self.x-BW+12 if left else self.x+PW-12
        px=max(l,min(b-BW,px))
        ph=BH+self.card_extra
        py=max(t,min(d-ph,self.y+95-215-self.card_extra))
        ty=max(142,min(ph-30,self.y+95-py))
        self.card.coords(self.tail,*([BW-13,ty-10,BW-2,ty,BW-13,ty+10] if left else [13,ty-10,2,ty,13,ty+10]))
        self.panel.geometry(f'{BW}x{ph}+{px}+{py}')
        game_x=self.x-378+12 if self.x-l>=370 else self.x+PW-12
        self.game.position(max(l,min(b-378,game_x)),max(t,min(d-202,self.y-8)))
    def open(self,focus=True):
        if shot.target() or self.game.chat.owns():
            self.game.sync()
            if self.game.chat.visible:
                if self.game.chat.typing:self.game.hide()
                else:self.game.chat.key_request()
            else:self.game.chat.open()
            return
        if r.state()!='withdrawn':r.withdraw()
        self.unread=False
        self.opened=True
        if self.chat or self.active:self.stretch(True)
        self.place(self.x,self.y)
        self.window.deiconify()
        self.window.lift()
        self.panel.deiconify()
        self.panel.lift()
        if focus:self.entry.after(45,self.activate)
    def activate(self):
        if self.opened and not shot.target():
            self.entry.focus_force()
            self.focus()
    def fold(self,*a):
        if not self.voice.game:self.voice.cancel()
        self.panel.withdraw()
        self.opened=False
    def append(self,text,tag='fox',new=True):
        self.game.chat.append(text,tag,new)
        t=self.log
        t.config(state='normal')
        if new and t.index('end-1c')!='1.0':t.insert('end','\n')
        t.insert('end',text,tag)
        if int(t.index('end-1c').split('.')[0])>140:t.delete('1.0','21.0')
        t.config(state='disabled')
        t.see('end')
    def notify(self,s):
        if self.active:
            self.pending_notice.append(s)
            return
        self.append(s,'hint')
        if not self.opened and not self.game.chat.visible:self.unread=True
    def clear(self):
        self.voice.cancel()
        self.cancel()
        self.game.chat.clear()
        self.log.config(state='normal')
        self.log.delete('1.0','end')
        self.log.config(state='disabled')
        self.chat.clear()
        self.stretch(False)
        self.welcome()
    def act(self):
        if self.voice.state:return self.voice.cancel()
        if shot.target():return self.game.request()
        if self.active:self.cancel()
        else:self.send()
    def cancel(self):
        if self.active:
            self.active.set()
            self.job+=1
            self.finish(False,'已停止。')
    def context(self):
        if self.advisor.w and self.advisor.w.state()=='normal':return self.advisor.context()
        if guide.root.state()=='normal' and guide.lib.current:
            return '已选择任务：'+guide.fields[0].get()+('。方向提示：' if guide.lib.level==1 else '。当前卡片：')+(guide.lib.card() or '')
        if atlas.w.state()=='normal' and atlas.sel:
            return '地图选中的候选点（非实际位置）：'+atlas.head.cget('text')+'。方向提示：'+atlas.body.get('1.0','end-1c').replace('\n',' ',1)
        return ''
    def send(self,*args):
        if self.active or self.placeholder:return 'break'
        if shot.target():return 'break'
        self.ask(self.entry.get().strip())
        return 'break'
    def ask(self,s,game=False,voice=False):
        if self.active or self.voice.state:return False
        if s.startswith('/聊'):s=s[2:].strip()
        if not s:return False
        if len(s)>520:
            self.notify('这次消息有点长，请分成 520 字以内的小段发送。')
            return False
        if not game and shot.target():return False
        context=self.game.chat_context() if game else self.context()
        fixed=self.advisor.reply(s,context,game)
        if not self.enabled and not fixed:
            self.notify('本机未找到模型文件，请检查 QuestLantern 下的 vision 目录。')
            return False
        if not game:
            if not voice:self.entry.delete(0,'end')
            self.stretch(True)
        self.append(s,'me')
        self.question=s
        self.answer=''
        self.job+=1
        self.card.itemconfig(self.sendtitle,text='停止')
        if not game and not voice:self.entry.focus_force()
        self.active=cancel=threading.Event()
        index=self.job
        history=list(self.chat)
        def run():
            def emit(text):self.events.put((index,'token',text))
            try:
                if fixed:emit(fixed)
                else:localvl.dialogue(s,history,context,emit,cancel)
                self.events.put((index,'end',''))
            except Exception as ex:
                self.events.put((index,'error',type(ex).__name__))
        threading.Thread(target=run,daemon=True).start()
        return True
    def finish(self,ok,reason=''):
        if ok and self.answer.strip():
            self.chat.append((self.question,self.answer.strip()))
            self.pose_until=time.monotonic()+min(3,0.6+len(self.answer)/26)
        elif reason:self.append(reason,'hint')
        else:self.append('本地模型没有返回内容，请重试。','hint')
        self.active=None
        self.card.itemconfig(self.sendtitle,text='发送')
        if not self.opened and not self.game.chat.visible:self.unread=True
        for msg in self.pending_notice:self.append(msg,'hint')
        self.pending_notice.clear()
    def tick(self):
        self.game.sync()
        self.bag.poll()
        if event and kernel.WaitForSingleObject(event,0)==0:self.open(True)
        try:
            while True:
                job,kind,s=self.events.get_nowait()
                if kind=='ready':
                    self.loading=False
                    continue
                if job!=self.job:continue
                if kind=='token':
                    self.append(s,'fox',not self.answer)
                    self.answer+=s
                    self.pose_until=time.monotonic()+.5
                elif kind=='end':self.finish(True)
                else:self.finish(False,'本地 AI 暂时没连上，请重试。'+s)
        except queue.Empty:pass
        self.voice.poll()
        self.game.chat.update()
        t=time.monotonic()
        live=localvl.proc is not None and localvl.proc.poll() is None
        talking=t<self.pose_until
        busy=bool(self.active)
        reading=self.advisor.busy or (star.pending and not star.pending.done())
        label='待命'
        color=MINT
        if busy or reading:
            label=('正在回复' if self.answer and busy else '正在思考' if busy else '正在识图')+' ·'*(1+int(t*3)%3)
            color=GOLD
        elif self.loading:label='准备中…';color=GOLD
        elif live:label='已就绪'
        elif not self.enabled:label='离线手记';color=MUTED
        if self.voice.state:
            label=self.voice.status()+('  ·  点结束或再按 Ctrl+Alt+Y' if self.voice.state=='record' and 0x520 in self.game.chat.keys.bound else '  ·  松开或点结束' if self.voice.state=='record' else '')
            color='#933b29'
        elif busy and self.voice.busy_notice>t:label='回答中，点停止后再说'
        self.card.itemconfig(self.status,text=label,fill=color)
        self.card.itemconfig(self.dot,fill=color)
        work='think' if self.voice.state else 'scan' if reading else 'talk' if talking else 'think' if busy else ''
        delay=self.anim.update(t,work,bool(self.game.active))
        badge='正在听…' if self.voice.state=='record' else '语音识别' if self.voice.state else '思考中…' if busy else '识图中…' if reading else '跟随寻宝' if self.game.following else '有新消息' if self.unread else '聊天  F9' if self.game.chat.registered else '点我聊天'
        show=self.voice.state or (self.hover and self.game.active) or self.unread or busy or reading or self.game.following
        state='normal' if show and not self.anim.show_bar else 'hidden'
        self.canvas.itemconfigure(self.badge,state=state)
        self.canvas.itemconfigure(self.badgetext,text=badge,fill=GOLD if self.unread else MINT,state=state)
        self.window.after(32 if busy else delay,self.tick)
    def quit(self):
        self.bag.stop()
        self.voice.cancel()
        self.game.chat.keys.close()
        if self.active:self.active.set()
        if star.pending:star.pending.cancel()
        localvl.close()
        r.destroy()
def main():
    global surface
    if testing and ('--field-map' in sys.argv or '--builds' in sys.argv):
        from test_fieldmap import isolate
        surface=isolate(surface)
    pet=star.pet=Companion()
    if testing:
        if '--keys' in sys.argv:from test_keys import verify
        elif '--dialog' in sys.argv:from test_dialog import verify
        elif '--field-map' in sys.argv:from test_fieldmap import verify
        elif '--builds' in sys.argv:from test_builds_ui import verify
        elif '--map' in sys.argv:from test_map import verify
        elif '--overlay' in sys.argv:from test_game import verify
        else:from check_pet import verify
        verify(pet,Path(sys.argv[-1]))
    else:
        pet.warmup()
        if resume:
            def scan_after_consent():
                if shot.target()==int(sys.argv[2]):
                    pet.game.sync()
                    pet.bag.begin()
                else:pet.notify('原神已离开前台，未自动扫描。回到背包按 Ctrl + Alt + B。')
            r.after(1100,scan_after_consent)
        if '--relics' in sys.argv:r.after(300,lambda:pet.advisor.open(5))
        if '--wish-sync' in sys.argv:
            def wish_page():
                if not shot.target():
                    pet.advisor.open(6)
                    if not pet.advisor.desk.locked:pet.advisor.desk.sync_show('start')
            r.after(300,wish_page)
    star.poll()
    try:r.mainloop()
    finally:localvl.close()
if __name__=='__main__':main()

