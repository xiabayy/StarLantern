"""Shared push-to-talk UI. All Tk and conversation changes run on Tk's thread."""
import json,time
import tkinter as tk
import daylight as ui
import shot
from speech_input import Engine,LIMIT

class Voice:
    def __init__(self,p,path):
        self.p=p
        self.path=path
        self.engine=Engine()
        self.state=''
        self.game=False
        self.pressed=None
        self.start_time=0
        self.last_view=None
        self.busy_notice=0
        try:confirm=json.loads(path.read_text('utf8')).get('review') is True
        except (OSError,ValueError,AttributeError):confirm=False
        self.review=tk.BooleanVar(p.window,value=confirm)
    def settings(self,menu):
        menu.add_command(label='语音提问',accelerator='Ctrl+Alt+Y',command=self.toggle)
        menu.add_checkbutton(label='语音转文字后先确认',variable=self.review,command=self.save)
    def save(self):
        try:self.path.write_text(json.dumps(dict(review=self.review.get())),'utf8')
        except OSError:self.p.notify('这次语音设置只在本轮有效。')
    def button(self,c,x,y,w,game=False):
        box=ui.box(c,x,y,w,37,ui.MINT,11)
        title=c.create_text(x+w/2,y+18.5,text='语音',font=ui.font(13,True),fill=ui.TEAL)
        if game:self.overlay=(c,box,title)
        else:self.desk=(c,box,title)
        tag='voice'+str(box)
        for i in (box,title):c.addtag_withtag(tag,i)
        def press(e):
            if self.state:
                self.pressed=None
                self.stop()
            else:
                self.toggle()
                if self.state:self.pressed=time.monotonic()
        def release(e):
            t,self.pressed=self.pressed,None
            if t is not None and time.monotonic()-t>.46:self.stop()
        for seq,fn in (('<ButtonPress-1>',press),('<ButtonRelease-1>',release)):
            token=c.tag_bind(tag,seq,fn)
            if game:self.p.game.chat.bindings.append((tag,token,seq))
        self.last_view=None
    def toggle(self):
        if self.state:
            self.stop()
            return
        p=self.p
        g=p.game
        self.game=bool(shot.target() or g.chat.owns())
        if self.game:
            if not g.chat.visible:
                g.sync()
                g.chat.open()
            if not g.chat.visible:return
        elif not p.opened:p.open(False)
        if p.active:
            if self.game:g.chat.hint('星灯正在回答，稍等或点停止后再说。')
            else:self.busy_notice=time.monotonic()+1.6
            return
        self.state='open'
        self.start_time=time.monotonic()
        self.pressed=None
        if not self.engine.start():
            self.state=''
            p.notify('上一段录音还在释放，请稍后再试。')
        self.draw()
    def stop(self):
        if self.state in ('open','record'):
            self.engine.end.set()
            self.state='decode'
            self.draw()
    def cancel(self):
        if self.state:
            self.engine.cancel()
            self.pressed=None
            self.state=''
            self.draw()
    def valid(self):
        p=self.p
        if self.game:return p.game.chat.visible and (shot.target()==p.game.chat.game or p.game.chat.owns())
        return p.opened and not shot.target()
    def deliver(self,text):
        p=self.p
        ch=p.game.chat
        field=ch.entry if self.game else p.entry
        draft=field.get() if self.game or not p.placeholder else ''
        if not draft and not self.review.get() and not p.active and len(text)<=520:
            if self.game:ch.release()
            if p.ask(text,game=self.game,voice=True):return
        if not self.game and p.placeholder:p.focus()
        field.insert('end',(' ' if draft else '')+text)
        field.xview_moveto(1)
        if self.game:
            ch.placeholder()
            ch.hint('语音已填入，核对后点发送。')
        elif not draft:p.stretch(True)
    def poll(self):
        if self.state and not self.valid():self.cancel()
        for key,s in self.engine.poll():
            if not self.state:continue
            if key=='record':
                if self.state=='open':
                    self.start_time=time.monotonic()
                    self.state='record'
            elif key=='decode':self.state='decode'
            else:
                self.state=''
                self.pressed=None
                self.draw()
                if key=='error':
                    if not self.game:self.p.stretch(True)
                    self.p.notify(s)
                elif key=='text':self.deliver(s)
        self.draw()
    def status(self):
        if self.state=='open':return '开启麦克风…'
        if self.state=='decode':return '语音识别中…'
        if self.state=='record':
            seconds=min(LIMIT,int(time.monotonic()-self.start_time))
            level=min(4,int((self.engine.volume/90)**.5))
            return f'录音 {seconds:02d}s '+('▁▂▄▆█'[:1+level])
        return ''
    def draw(self):
        p=self.p
        ch=p.game.chat
        view=(self.state,ch.visible,bool(p.active))
        if view==self.last_view:return
        self.last_view=view
        for c,b,t in [self.desk]+([self.overlay] if ch.visible and hasattr(self,'overlay') else []):
            c.itemconfig(b,fill='#fde6da' if self.state else ui.MINT)
            c.itemconfig(t,text='结束' if self.state in ('open','record') else '识别中' if self.state else '语音',
                         fill='#a34128' if self.state else ui.TEAL)
        p.card.itemconfig(p.voice_plate,state='normal' if self.state else 'hidden')
        p.card.itemconfig(p.sendtitle,text='取消' if self.state else '停止' if p.active else '发送')
        if ch.visible:
            if self.state:ch.hint('点结束或再按 Ctrl+Alt+Y，点取消丢弃录音。' if 0x520 in ch.keys.bound else '松开或点结束，点取消丢弃录音。')
            elif ch.typing:ch.hint('回车发送并回到游戏    ·    Esc 收起')
            else:ch.hint(ch.voice_hint())
