"""Transient desktop gestures. Only the coat and reduced-motion setting persist."""
import json,time,math
import tkinter as tk
from PIL import ImageTk
import foxart
import daylight as ui

def load_style(path):
    try:
        value=json.loads(path.read_bytes())
        if isinstance(value,dict):
            return ('ember' if value.get('coat')=='ember' else 'snow',value.get('quiet') is True)
    except (OSError,ValueError,RecursionError):pass
    return 'snow',False

def save_style(path,coat,quiet):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(coat=coat,quiet=bool(quiet))),encoding='utf8')
    tmp.replace(path)

class Motion:
    def __init__(self,now):
        self.start=now
        self.last=now
        self.action=''
        self.until=now
        self.gaze=(0.,0.)
        self.down=None
        self.drag=False
        self.held=False
        self.last_point=None
        self.strokes=0
        self.asleep=0
        self.last_wave=now
        self.prev=now
        self.near=False
        self.sleep_start=now
    def play(self,act,now):
        self.start=self.last=now
        self.action=act
        self.until=now+{'wave':1.55,'eat':2.7,'hop':1.05,'pat':1.65,'tickle':1.3,'land':.62,'sleep':1800}.get(act,0)
    def stroke(self,x,y,now):
        if not (34<x<140 and 27<y<76):
            self.last_point=None
            self.strokes=0
            return
        if self.last_point:
            lx,ly,then=self.last_point
            if now-then<.38:
                self.strokes+=min(36,math.hypot(x-lx,y-ly))
            else:self.strokes=0
            if self.strokes>72:
                self.strokes=0
                if self.action=='pat' and self.until>now:self.until=now+1.4
                elif self.action!='eat' or now>self.until:self.play('pat',now)
        self.last_point=x,y,now
    def press(self,x,y,now):
        self.down=x,y,now
        self.held=self.drag=False
        self.last=now
    def move(self,dx,dy,now):
        if self.down and not self.drag and abs(dx)+abs(dy)>=5:
            self.drag=True
            self.play('drag',now)
    def release(self,now,game=False):
        down=self.down
        self.down=None
        self.last=now
        if self.drag:
            self.drag=False
            self.play('land',now)
            return 'move'
        if down and not game:
            x,y,when=down
            if self.held or (now-when>.5 and y<88):
                self.play('pat',now)
                return 'pat'
            if x>146 and 75<y<165:
                self.play('tickle',now)
                return 'tickle'
            if self.asleep>.5 or self.action=='sleep' and now<self.until:
                self.play('wave',now)
                return 'wake'
        self.play('hop',now)
        return 'chat'
    def step(self,now,point=None,quiet=False,game=False,work=''):
        dt=min(.14,max(0.,now-self.prev))
        self.prev=now
        dx=dy=0.
        near=False
        if point is not None and not game and not quiet:
            x,y=point;d=math.hypot(x-87,y-88)
            near=d<123
            if d<465:
                dx=(x-87)/max(66,d)
                dy=(y-88)/max(62,d)
            if near and not self.near and now-self.last_wave>32 and now>=self.until and not self.down:
                self.play('wave',now);self.last_wave=now
            if near:self.last=now
        self.near=near
        k=1-math.exp(-dt*13)
        self.gaze=tuple(a+(b-a)*k for a,b in zip(self.gaze,(dx,dy)))
        if self.down and not game and not self.drag and self.down[1]<88 and now-self.down[2]>=.5:
            if not self.held:self.play('pat',now)
            self.held=True
            self.until=now+1
        if work or game:self.last=now
        action=self.action if now<self.until and not game else ''
        if self.drag and not game:action='drag'
        elif work:action=work
        elif not action and not quiet and not game and now-self.last>85:action='sleep'
        if action=='sleep':
            if not self.asleep:self.sleep_start=now
            self.asleep=min(1.,self.asleep+dt*2)
        else:self.asleep=max(0.,self.asleep-dt*4.5)
        if self.asleep and action not in ('drag','pat','scan','talk','think'):
            return 'sleep',now-self.sleep_start,(0,0),self.asleep
        if not action:action='idle'
        elapsed=now-self.start if action==self.action else now
        if action=='idle' and quiet:elapsed=0
        return action,elapsed,self.gaze,1

class Fox:
    def __init__(self,p,path):
        self.p=p
        self.path=path
        self.motion=Motion(time.monotonic())
        self.cache={}
        self.next=0.
        self.bar_until=0.
        self.hit=None
        self.show_bar=False
        coat,quiet=load_style(path)
        self.coat=tk.StringVar(p.window,value=coat)
        self.quiet=tk.BooleanVar(p.window,value=quiet)
        self.sprite=p.canvas.create_image(0,0,anchor='nw')
        self.paint('idle',0,(0,0),1)
        c=p.canvas
        self.buttons=[]
        for i,(title,fn) in enumerate([('喂饼',lambda:self.play('eat')),('换毛色',self.switch),('打盹',self.rest)]):
            x=22+52*i
            box=ui.box(c,x,175,49,23,ui.IVORY,9,ui.EDGE)
            label=c.create_text(x+24.5,186,text=title,font=ui.font(12,True),fill=ui.TEAL)
            for item in (box,label):c.itemconfig(item,state='hidden')
            self.buttons.append((box,label,fn))
        c.bind('<Motion>',self.motion_event)
        if not quiet:self.play('wave')
    def play(self,name):
        self.motion.play(name,time.monotonic())
        self.next=0
    def rest(self):
        self.play('wave' if self.motion.asleep>.1 or self.motion.action=='sleep' and self.motion.until>time.monotonic() else 'sleep')
    def switch(self):
        self.coat.set('snow' if self.coat.get()=='ember' else 'ember')
        self.change()
    def change(self,appearance=True):
        self.cache.clear()
        self.play('hop' if appearance else 'idle')
        try:save_style(self.path,self.coat.get(),self.quiet.get())
        except OSError:self.p.notify('这次外观已切换，但没能保存到本机。')
    def menu(self,group):
        styles=group('外观与互动')
        for name,k in [('奶油白狐','snow'),('枫叶赤狐','ember')]:
            styles.add_radiobutton(label=name,variable=self.coat,value=k,command=self.change)
        styles.add_separator()
        for name,k in [('喂一块烤饼','eat'),('摸摸脑袋','pat'),('挥挥爪','wave'),('逗逗尾巴','tickle')]:
            styles.add_command(label=name,command=lambda k=k:self.play(k))
        styles.add_command(label='打盹 / 叫醒',command=self.rest)
        styles.add_separator()
        styles.add_checkbutton(label='减少待机动作',variable=self.quiet,command=lambda:self.change(False))
    def index(self,x,y):
        if self.show_bar and 175<=y<=198 and 22<=x<178:
            i=int((x-22)//52)
            if x-22-i*52<=49:return i
    def motion_event(self,e):
        if getattr(self.p,'game',None) and not self.p.game.active and not self.p.grab:self.motion.stroke(e.x,e.y,time.monotonic())
    def press(self,x,y):
        self.hit=self.index(x,y)
        if self.hit is None:self.motion.press(x,y,time.monotonic())
    def release(self,x,y,game):
        if self.hit is not None:
            i,self.hit=self.hit,None
            if not game and self.index(x,y)==i:self.buttons[i][2]()
            return 'tool'
        return self.motion.release(time.monotonic(),game)
    def controls(self,t,x,y,game,busy):
        if not game and not self.motion.drag and 3<=x<197 and 5<=y<199:
            self.bar_until=t+.35
        show=not game and not busy and not self.motion.drag and (t<self.bar_until or self.hit is not None)
        c=self.p.canvas
        if self.show_bar!=show:
            self.show_bar=show
            for box,label,fn in self.buttons:
                for item in (box,label):c.itemconfigure(item,state='normal' if show else 'hidden')
        if show:
            hot=self.index(x,y)
            for i,(box,label,fn) in enumerate(self.buttons):
                c.itemconfigure(box,fill=ui.MINT if hot==i else ui.IVORY)
            c.itemconfigure(self.buttons[2][1],text='叫醒' if self.motion.asleep>.1 else '打盹')
    def paint(self,act,t,gaze,weight):
        still=abs(gaze[0])+abs(gaze[1])<.045
        # Only stationary looping states are cached. Moving expressions are transient.
        key=None
        if act=='idle' and still:
            key=('idle',int(t*12)%58)
            t=key[1]/12;gaze=(0,0)
        elif act=='sleep' and weight==1:
            key=('sleep',int(t*7)%34)
            t=key[1]/7
        photo=self.cache.get(key)
        if photo is None:
            im=foxart.frame(self.coat.get(),act,t,gaze,weight)
            # Tk uses a color key on Windows. Avoid the dark halo of partially transparent pixels.
            im.putalpha(im.getchannel('A').point(lambda a:255 if a>=118 else 0))
            photo=ImageTk.PhotoImage(im,master=self.p.window)
            if key:self.cache[key]=photo
        if getattr(self,'current',None) is not photo:
            self.p.canvas.itemconfig(self.sprite,image=photo)
            self.current=photo
    def update(self,t,work,game):
        p=self.p
        x,y=(-999,-999)
        if not game:
            a,b=p.window.winfo_pointerxy()
            x,y=a-p.x,b-p.y
        self.controls(t,x,y,game,bool(work))
        act,tm,gaze,weight=self.motion.step(t,(x,y),self.quiet.get(),game,work)
        if t>=self.next or act!=getattr(self,'pose',None):
            self.pose=act
            self.paint(act,tm,gaze,weight)
            rate=7 if game or act=='sleep' and weight==1 else 12 if act=='idle' and not self.motion.near else 24
            self.next=t+1/rate-.010
        return 42 if act!='idle' or self.motion.near else 78
