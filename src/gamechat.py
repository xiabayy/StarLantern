"""Game chat stays non-activating until the user explicitly requests keyboard input."""
import tkinter as tk
from ctypes import wintypes as wt
import shot,gameview,shortcuts,sys
from shot import user
from guideview import panel
user.SetForegroundWindow.argtypes=(wt.HWND,)
user.SetForegroundWindow.restype=wt.BOOL
user.RegisterHotKey.argtypes=(wt.HWND,wt.INT,wt.UINT,wt.UINT)
user.UnregisterHotKey.argtypes=(wt.HWND,wt.INT)
import daylight as ui
from daylight import PAPER as BG,GOLD,INK,TEAL as MINT,DIM
FONT='Microsoft YaHei UI'
from desktop_card import WIDTH as W,HEIGHT as H
HOT=0x518

class GameChat:
    def __init__(self,g):
        self.g=g
        self.p=g.pet
        self.c=g.c
        self.hwnd=gameview.hwnd(g.w)
        self.keys=shortcuts.Shortcuts(self.hwnd,'--test-pet' in sys.argv)
        self.visible=self.typing=self.registered=False
        self.bindings=[]
        self.card_extra=0
        self.game=None
        self.activating=False
        self.return_requested=False
        self.entry=e=tk.Entry(g.c,fg=INK,bg='#f1f6fa',bd=0,highlightthickness=0,insertbackground=GOLD,
                              font=(FONT,-15),selectbackground=ui.SKY,selectforeground=INK,exportselection=False)
        e.bind('<ButtonPress-1>',self.key_request)
        e.bind('<Return>',self.send)
        e.bind('<KP_Enter>',self.send)
        e.bind('<Control-a>',lambda ev:(e.selection_range(0,'end'),'break')[1])
        e.bind('<KeyRelease>',lambda ev:self.placeholder())
        g.w.bind('<Escape>',lambda ev:g.hide() if self.visible else None)
        self.log=t=tk.Text(g.c,state='disabled',fg=INK,bg=BG,selectbackground=ui.SKY,selectforeground=INK,bd=0,highlightthickness=0,wrap='char',
                           font=(FONT,-15),spacing2=4,spacing3=7,exportselection=False,cursor='arrow',takefocus=False)
        t.tag_configure('me',background='#e3f5ee',foreground='#126452',justify='right',lmargin1=29,lmargin2=29)
        t.tag_configure('hint',foreground='#55708b',background='#f1f6fb',font=(FONT,-13),spacing1=3,spacing3=6)
        t.tag_configure('fox',foreground=INK,rmargin=8)
        t.bind('<Button-1>',lambda e:'break')
        t.bind('<MouseWheel>',lambda e:(t.yview_scroll(-2 if e.delta>0 else 2,'units'),'break')[1])
        self.c.bind('<MouseWheel>',self.scroll,add='+')
    def register(self,on):
        self.hwnd=gameview.hwnd(self.g.w)
        self.keys.configure(on,self.hwnd)
        self.registered=HOT in self.keys.bound
        self.p.hotkey=0x51a in self.keys.bound
        self.g.shortcut=self.keys.first('scan','点识图')
    def key_event(self,i):
        import vision
        self.g.sync()
        action=self.keys.record(i)
        if action=='bag' and self.g.active:
            if self.typing:self.release()
            self.p.bag.hotkey()
            return
        if action and self.p.bag.running:
            self.p.bag.stop()
            return
        if action=='voice':self.p.voice.toggle()
        elif action=='chat' and self.g.active:self.g.toggle_chat()
        elif action=='uid' and self.g.active:self.p.advisor.scan_uid()
        elif action=='growth' and self.g.active:self.build_scan()
        elif action=='summon':self.p.open(True)
        elif action=='scan':vision.events.put(('capture',shot.target()))
    def owns(self):
        return self.visible and self.typing and user.GetForegroundWindow()==self.hwnd
    def scroll(self,e):
        if self.visible:self.log.yview_scroll(-2 if e.delta>0 else 2,'units')
    def append(self,s,tag,new):
        t=self.log
        t.configure(state='normal')
        if new and t.index('end-1c')!='1.0':t.insert('end','\n')
        t.insert('end',s,tag)
        if int(t.index('end-1c').split('.')[0])>140:t.delete('1.0','21.0')
        t.configure(state='disabled')
        if self.visible:
            if tag=='me' and not self.card_extra:self.expand(True)
            t.see('end')
    def clear(self):
        self.log.configure(state='normal')
        self.log.delete('1.0','end')
        self.log.configure(state='disabled')
    def word(self,x,y,msg,fill=INK,size=14,bold=False,anchor='w'):
        return self.c.create_text(x,y,text=msg,fill=fill,anchor=anchor,font=(FONT,-size,'bold' if bold else 'normal'))
    def bind(self,item,fn):
        self.bindings.append((item,self.c.tag_bind(item,'<Button-1>',lambda e:fn())))
    def button(self,x,y,w,title,fn,gold=False,h=32):
        kind='sun' if gold else 'selected' if title in ('问攻略','养成 F7','看装备') else 'soft'
        fill,fg=('#187565','white') if gold else ('#d8eee9','#136858') if title in ('扫背包','问攻略') else ('#eaf1fa','#2a5574') if y>100 else ('#ffffff','#405568')
        item=panel(self.c,x,y,w,h,fill,11)
        label=self.word(x+w/2,y+h/2,title,fg,13,True,'center')
        for i in (item,label):self.bind(i,fn)
        return label
    def open(self):
        g=self.g
        if self.visible or not g.active or g.active!=shot.target():return
        if g.waiting:g.dismissed=True
        g.stop()
        g.collapse()
        g.release_items()
        g.hide_at=0
        g.visible=self.visible=True
        self.return_requested=False
        self.game=g.active
        g.foreground()
        self.keys.status('对话框已展开')
        gameview.editors[self.hwnd]=self
        self.p.unread=False
        g.layout(W,H)
        c=self.c
        c.delete('all')
        import desktop_card
        desktop_card.paint(self,True)
        self.expand(bool(self.p.chat or self.p.active))
        self.log.see('end')
        self.placeholder()
        self.update()
    def expand(self,large):
        c=self.c
        _,t,_,b=self.g.screen or self.p.bounds(self.p.x,self.p.y)
        extra=max(0,min(140,b-t-H-10)) if large else 0
        c.move('bottom',0,extra-self.card_extra)
        self.card_extra=extra
        c.itemconfigure(self.log_window,height=77+extra)
        for item,original in self.base_coordinates.items():
            c.coords(item,*[v+extra if i%2 and v>300 else v for i,v in enumerate(original)])
        self.g.layout(W,H+extra)
        self.log.see('end')
    def advice(self):self.quick('请结合刚才的识别结果，告诉我下一步怎么做。')
    def talk(self):self.quick('星灯，陪我聊两句吧，你今天想跟我分享什么？')
    def more(self):self.hint('F7 鉴定    ·    F8 寻宝    ·    Ctrl+Alt+U 展柜    ·    Ctrl+Alt+B 背包')
    def actions(self):
        a=self.p.advisor
        def safe(fn):
            def run():
                if self.typing:self.release()
                if self.game==shot.target():fn()
            return run
        def panel():
            d=getattr(a,'desk',None)
            if d and d.profile and d.profile['heroes']:d.full()
            else:a.scan_uid()
        def area():
            if self.g.fix and self.g.targets:
                self.g.map.large=True
                self.back()
            else:self.scan()
        def wishes():
            import companion_ui,wishes
            if a.w is None:a.build()
            if not hasattr(a,'desk'):a.desk=companion_ui.Desk(a)
            d=a.desk
            d.open_game_wishes()
        return [(k,n,safe(fn)) for k,n,fn in (
            ('hunt','寻宝',self.scan),('map','地图',area),
            ('relic','圣遗物',self.build_scan),('book','养成',lambda:a.present(1)),
            ('party','配队',lambda:a.present(2)),('profile','展柜',panel),('wish','抽卡',wishes))]
    def voice_hint(self):
        return '按住语音说话     ·     Ctrl + Alt + Y 开始或结束' if 0x520 in self.keys.bound else '按住语音说话，松开发送。Ctrl+Alt+Y 暂不可用。'
    def placeholder(self):
        if not self.visible:return
        hide=not self.typing and not self.entry.get()
        self.c.itemconfigure(self.field,state='hidden' if hide else 'normal')
        self.c.itemconfigure(self.empty,state='normal' if hide else 'hidden')
        self.c.itemconfigure(self.border,outline=MINT if self.typing else ui.RULE)
        self.hint('回车发送并回到游戏    ·    Esc 收起' if self.typing else
                  self.voice_hint())
    def hint(self,s):
        if self.visible:self.c.itemconfig(self.footer,text=s)
    def update(self):
        if not self.visible:return
        busy=bool(self.p.active)
        live=self.p.enabled
        text=('正在回答…' if self.p.answer else '正在思考…') if busy else ('本地对话' if live else '离线资料')
        if self.p.voice.state:text=self.p.voice.status()
        self.c.itemconfig(self.voice_plate,state='normal' if self.p.voice.state else 'hidden')
        self.c.itemconfig(self.status,text=text,fill=GOLD if busy or self.p.voice.state else MINT)
        self.c.itemconfig(self.send_btn,text='取消' if self.p.voice.state else '停止' if busy else '发送')
    def key_request(self,event=None):
        if self.typing:
            self.activating=False
            return
        if not self.visible or (self.game!=shot.target() and user.GetForegroundWindow()!=self.hwnd):return 'break'
        self.activating=False
        self.typing=True
        self.placeholder()
        self.c.update_idletasks()
        gameview.guard(self.g.w,False)
        if user.GetForegroundWindow()!=self.hwnd:user.SetForegroundWindow(self.hwnd)
        if user.GetForegroundWindow()!=self.hwnd:
            self.release(False)
            self.hint('没有取得键盘焦点。请用快捷提问、粘贴或窗口模式。')
            return 'break'
        self.entry.focus_force()
        self.entry.icursor('end')
        return 'break'
    def release(self,restore=True):
        if not self.typing and not self.activating:return
        self.activating=False
        return_game=restore and self.owns() and shot.game(self.game)
        self.typing=False
        gameview.guard(self.g.w)
        if return_game:
            user.SetForegroundWindow(self.game)
        self.placeholder()
    def paste(self):
        if not self.visible:return
        try:data=self.c.clipboard_get()
        except tk.TclError:
            self.hint('剪贴板中没有可用的文字。')
            return
        if len(data)>520:
            self.hint('文字超过 520 字，请缩短后再粘贴。')
            return
        self.entry.delete(0,'end')
        self.entry.insert(0,' '.join(data.splitlines()))
        self.placeholder()
        self.hint('已粘贴，核对后点发送。')
    def quick(self,text):
        if self.p.voice.state:return
        if self.p.active:
            self.hint('星灯正在回答，稍等或点停止。')
            return
        if '识别结果' in text and not self.g.chat_context():
            self.hint('先按 F7 看装备或 F8 寻宝，再点「问攻略」。')
            return
        self.release()
        self.p.ask(text,game=True)
        self.update()
    def send(self,event=None):
        if self.p.voice.state:
            if event is None:self.p.voice.cancel()
            return 'break'
        if not self.visible:return 'break'
        if self.p.active:
            if event is None:self.p.cancel()
            self.update()
            return 'break'
        s=self.entry.get().strip()
        if not s:
            self.key_request()
            return 'break'
        if self.p.ask(s,game=True):
            self.entry.delete(0,'end')
            self.release()
            self.placeholder()
        self.update()
        return 'break'
    def close(self,restore=True):
        if not self.visible:return
        if self.p.voice.game:self.p.voice.cancel()
        self.release(restore)
        self.visible=False
        gameview.editors.pop(self.hwnd,None)
        for item,cb,*seq in self.bindings:self.c.tag_unbind(item,seq[0] if seq else '<Button-1>',cb)
        self.bindings.clear()
        self.log.config(yscrollcommand='')
        self.c.delete('all')
        self.c.config(cursor='')
        self.g.layout(378,202)
    def back(self):
        self.close()
        if self.g.items and not self.g.dismissed:self.g.draw()
        else:self.g.hide()
    def bag(self):
        if self.typing:self.release()
        self.p.bag.hotkey()
    def build_scan(self):
        if self.g.waiting or self.p.advisor.busy:
            self.hint('上一次识图还在进行中，请稍等。')
            return
        self.close()
        if self.g.active:self.p.advisor.read(h=self.g.active)
    def scan(self):
        if self.g.waiting:
            self.hint('上一次识图还在进行中，请稍等。')
            return
        self.close()
        self.g.request()

