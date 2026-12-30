"""Light surfaces and small vector decorations for the Star Lantern windows."""
import tkinter as tk
from tkinter import ttk
from tkinter.font import Font
FONT='Microsoft YaHei UI'
BG='#f3f1e9'
PAPER='#fffefb'
IVORY='#fcf8ef'
INK='#303d39'
DIM='#636b63'
TEAL='#315f50'
LEAF='#4f7863'
MINT='#e1ebde'
MIST='#f1f4eb'
ICE='#f3f1e9'
SKY='#dce9eb'
GOLD='#945421'
HONEY='#f6dfac'
CREAM='#faf1de'
RULE='#e4dfd2'
EDGE='#c8c5b3'
WARN='#b24330'
LILAC='#f1edf6'
ELEMENTS=dict(zip('水火冰风草雷岩',('#186da9','#bd4c38','#197791','#13816e','#587828','#7655aa','#99610c')))
WASH=dict(zip('水火冰风草雷岩',('#e5f2fd','#ffece6','#e2f5fc','#dff6ef','#edf5de',LILAC,CREAM)))
def font(n=14,strong=False):
    return (FONT,-n,'bold' if strong else 'normal')
def box(c,x,y,w,h,bg,r=10,edge=''):
    r=min(r,w/2,h/2)
    return c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=bg,outline=edge,smooth=True,splinesteps=24)
def sparkle(c,x,y,r,col):
    a=r*.27
    c.create_polygon(x,y-r,x+a,y-a,x+r,y,x+a,y+a,x,y+r,x-a,y+a,x-r,y,x-a,y-a,fill=col)
def seal(c,x,y,r=15):
    import folio
    return folio.icon(c,'book',x,y,int(2*r))
def hills(c,x,y,w,h):
    import folio
    folio.landscape(c,x,y,w,h,fade=c['bg'])
def configure(w):
    style=ttk.Style(w)
    style.theme_use('clam')
    style.configure('TCombobox',padding=5,background=IVORY,fieldbackground=PAPER,foreground=INK,arrowcolor=TEAL,bordercolor=EDGE,lightcolor=PAPER,darkcolor=PAPER,arrowsize=13)
    style.map('TCombobox',fieldbackground=[('readonly',PAPER)],foreground=[('readonly',INK)],
        selectbackground=[('readonly',PAPER)],selectforeground=[('readonly',INK)],
        bordercolor=[('focus',LEAF),('active',LEAF)],background=[('active',MINT)])
    style.configure('Vertical.TScrollbar',troughcolor=MIST,background='#d8d8c8',bordercolor=MIST,arrowcolor=DIM,lightcolor=MIST,darkcolor=MIST,arrowsize=9)
    style.map('Vertical.TScrollbar',background=[('active','#b8c2ae')])
    for attr,val in [('background',PAPER),('foreground',INK),('selectBackground',MINT),('selectForeground',TEAL),('font','{Microsoft YaHei UI} -14')]:
        w.option_add('*TCombobox*Listbox.'+attr,val)
def colors(kind,hover=False):
    if kind=='sun':return ('#284d40' if hover else '#365f50','#fffdf7')
    if kind=='selected':return ('#cfdfce' if hover else MINT,TEAL)
    if kind=='tab':return (MIST if hover else PAPER,TEAL if hover else DIM)
    if kind=='ghost':return (MIST if hover else PAPER,INK)
    if kind=='off':return ('#f5f4ee','#868b80')
    return ('#e6e7dc' if hover else ICE,INK)
class Action(tk.Canvas):
    """A small, keyboard accessible button that blends into its containing surface."""
    def __init__(self,parent,text,command,kind='soft',pad=13,height=35,size=14):
        super().__init__(parent,bd=0,highlightthickness=0,bg=parent['bg'],height=height,takefocus=1,cursor='hand2')
        self.kind=kind;self.title=text;self.command=command;self.navigation=False
        self.pad=pad;self.f=Font(self,font=font(size,True))
        self.hover=False;self.down=False
        self.bind('<Configure>',self.paint)
        self.bind('<Enter>',lambda e:self.over(True))
        self.bind('<Leave>',lambda e:self.over(False))
        self.bind('<FocusIn>',self.paint);self.bind('<FocusOut>',self.paint)
        self.bind('<ButtonPress-1>',self.press)
        self.bind('<ButtonRelease-1>',self.release)
        self.bind('<Return>',lambda e:self.invoke())
        self.bind('<space>',lambda e:self.invoke())
        self.configure(text=text)
    def over(self,v):
        self.hover=v
        if not v:self.down=False
        self.paint()
    def press(self,e):
        self.down=True;self.paint()
    def release(self,e):
        click=self.down and 0<=e.x<self.winfo_width() and 0<=e.y<self.winfo_height()
        self.down=False;self.paint()
        if click:self.invoke()
    def invoke(self):
        if self['state']!='disabled':return self.command()
    def configure(self,cnf=None,**kw):
        if 'text' in kw:
            self.title=kw.pop('text')
            kw['width']=self.f.measure(self.title)+2*self.pad
        if 'kind' in kw:self.kind=kw.pop('kind')
        if 'state' in kw:
            off=kw['state']=='disabled'
            kw['cursor']='arrow' if off else 'hand2'
            kw['takefocus']=0 if off else 1
        if cnf or kw:super().configure(cnf,**kw)
        self.paint()
    config=configure
    def cget(self,k):
        if k=='text':return self.title
        return super().cget(k)
    __getitem__=cget
    def paint(self,*args):
        w,h=self.winfo_width(),self.winfo_height()
        if w<3 or h<3:return
        disabled=self['state']=='disabled'
        bg,ink=colors('off' if disabled else self.kind,self.hover or self.down)
        self.delete('all')
        focus=str(self.tk.call('focus'))==str(self) and not disabled
        if self.navigation:
            selected=self.kind=='selected'
            if selected or self.hover:
                self.create_rectangle(7,h-4,w-7,h-1,fill=TEAL if selected else EDGE,outline='')
            if focus:box(self,1,6,w-2,h-12,'',6,EDGE)
            ink=TEAL if selected or self.hover else DIM
        else:box(self,1,1,w-2,h-2,bg,7,LEAF if focus else EDGE if self.kind=='ghost' else '')
        self.create_text(w/2,h/2+int(self.down and not disabled),text=self.title,fill=ink,font=self.f)
