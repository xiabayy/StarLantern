"""Interactive sheet. Nothing is fetched for previews, thumbnails or exports."""
import tkinter as tk
from tkinter import filedialog,messagebox,ttk
from PIL import ImageTk
import daylight as ui, growth as db, relic, relic_board as board

RULES=(
'星灯适配分满分 100，按角色的配装建议计算。仅对信息完整的五星圣遗物评分，面板显示可评分件数与均分。\n\n'
'主词条符合推荐得 15 分，副词条最高 85 分。主词条不符时只计副词条，最高 40 分。每项按五星单次最高值折算，再按 100%、90%、75%、60% 的优先级加权。双暴同档，固定生命、攻击、防御采用对应百分比权重的 30%。\n\n'
'浅蓝底为有效词条。角标为这条属性在初始出现后又强化的次数，有效强化只累加有效词条的次数。没有完整强化明细时显示「—」。双暴分 = 副词条暴击率 × 2 + 暴击伤害。\n\n'
'等级下限为 MAX 100、SSS 80、SS 72、S 65、A 55、B 45，低于 45 记 C。均分评级沿用相同分档。'
)
def rules(parent):
    messagebox.showinfo('星灯 · 评分规则',RULES,parent=parent)

class Sheet(tk.Canvas):
    def __init__(self,master,desk,hero,player):
        super().__init__(master,width=1,height=1,bd=0,highlightthickness=0,bg=board.SHEET,takefocus=1)
        self.desk=desk;self.hero=hero;self.player=player
        self.revs=board.reviews(hero)
        self.rects=[];self.focused=None;self.redraw=None;self.cached_size=None
        self.targets=[i for i,n in enumerate(relic.SLOTS) if hero['name'] in db.PEOPLE and hero['pieces'].get(n,{}).get('stars')==5]
        self.bind('<Configure>',self.schedule)
        self.bind('<Destroy>',self.close)
        self.bind('<Motion>',lambda e:self.highlight(self.find_card(e)))
        self.bind('<Leave>',lambda e:self.highlight(None))
        self.bind('<ButtonRelease-1>',self.pick)
        self.bind('<Left>',lambda e:self.change(-1))
        self.bind('<Right>',lambda e:self.change(1))
        self.bind('<FocusIn>',lambda e:self.change(1) if self.focused is None else None)
        self.bind('<FocusOut>',lambda e:self.highlight(None))
        for key in ('<Return>','<space>'):self.bind(key,lambda e:self.invoke())
    def close(self,e):
        if self.redraw is not None:self.after_cancel(self.redraw)
        self.redraw=None
    def schedule(self,e):
        self.close(None)
        self.redraw=self.after(50 if self.rects else 1,self.paint)
    def paint(self):
        self.redraw=None
        width=self.winfo_width();height=self.winfo_height()
        if width<100 or height<100 or (width,height)==self.cached_size:return
        self.cached_size=width,height
        w=min(width,round(height*2.11))
        h=min(height,round(w*.652))
        image,boxes=board.render(self.hero,self.player,w,h,self.revs)
        self.photo=ImageTk.PhotoImage(image,master=self)
        x=(width-w)//2;y=(height-h)//2
        self.delete('all')
        self.create_image(x,y,image=self.photo,anchor='nw')
        self.rects=[(x+a,y+b,c,d) for a,b,c,d in boxes]
        self.highlight(self.focused,True)
    def find_card(self,e):
        for i,(x,y,w,h) in enumerate(self.rects):
            if i in self.targets and x<=e.x<x+w and y<=e.y<y+h:return i
        return None
    def highlight(self,i,force=False):
        if i==self.focused and not force:return
        self.focused=i
        self.delete('outline');self.config(cursor='hand2' if i is not None else '')
        if i is None or not self.rects:
            self.desk.a.calendar.config(text=self.hint)
            return
        x,y,w,h=self.rects[i]
        frame=ui.box(self,x+1,y+1,w-2,h-2,'',w*.10,board.TEAL)
        self.itemconfig(frame,tags=('outline',),width=2)
        key=relic.SLOTS[i];rev=self.revs[key]
        self.desk.a.calendar.config(text=f"{key}    {rev['verdict']}     ·     双暴 {rev['cv']}     ·     点击单件鉴定")
    def change(self,step):
        if self.targets:
            pos=self.targets.index(self.focused) if self.focused in self.targets else (-1 if step>0 else 0)
            self.highlight(self.targets[(pos+step)%len(self.targets)])
    def pick(self,e):
        i=self.find_card(e)
        if i is not None:self.invoke(i)
    def invoke(self,i=None):
        if i is None:i=self.focused
        if i in self.targets:self.desk.inspect(self.hero,self.hero['pieces'][relic.SLOTS[i]])
    def export(self):
        file=filedialog.asksaveasfilename(parent=self.desk.a.w,title='保存面板图片（隐藏昵称和 UID）',
            initialfile=self.hero['name']+'·圣遗物.png',defaultextension='.png',filetypes=[('PNG 图片','*.png')])
        if not file:return
        try:
            # Empty mapping is a private share sheet. None explicitly marks the local example.
            image,_=board.render(self.hero,{} if self.player else None,revs=self.revs)
            image.save(file,'PNG')
        except (ValueError,OSError):
            self.desk.tell('未能保存，请换个位置重试。',True);return
        self.desk.tell('已保存 2160 × 1140 面板图，图片中不含昵称或 UID。')

def attach(desk,p):
    from atelier import block,label,entry,combo,font
    a=desk.a
    profile=desk.profile
    heroes=profile['heroes'] if profile else []
    example=not profile and not desk.pending and not desk.problem
    desk.sheet=None
    cap='游戏里按 Ctrl + Alt + U 识别 UID，或在这里填写。确认查询后只向 Enka.Network 发送 UID。'
    desk.tell('当前展示砂糖示例。'+cap if example else cap)
    outer=block(p,board.SHEET)
    outer.pack(fill='both',expand=True)
    line=block(outer,board.SHEET);line.pack(fill='x',padx=9,pady=(0,3))
    def button(title,fn,kind='soft',side='right'):
        b=ui.Action(line,title,fn,kind,10,34,13)
        b.pack(side=side,padx=3)
        return b
    label(line,'游戏 UID',board.INK,14,True).pack(side='left',padx=(0,9))
    field=entry(line,13)
    field.config(textvariable=desk.key,highlightbackground='#cfdadf',bg='white',highlightcolor=board.TEAL)
    field.pack(side='left',ipady=6,padx=(0,5))
    field.bind('<Return>',lambda _:desk.fetch())
    query=button('查询中…' if desk.pending else '查询展柜',desk.fetch,'sun','left')
    if desk.pending:query.config(state='disabled');field.config(state='disabled')
    def manual():
        a.item=None
        a.show(0,manual=True)
    if heroes:
        sel=combo(line,[f"{h['name']}   Lv.{h['level']}" for h in heroes],18)
        sel.current(desk.index);sel.pack(side='left',ipady=2,padx=(13,4))
        def choose(_):
            desk.index=sel.current()
            desk.render()
        sel.bind('<<ComboboxSelected>>',choose)
    if example or heroes:
        h=heroes[desk.index] if heroes else board.sample()
        s=Sheet(outer,desk,h,profile)
        desk.sheet=s
        s.hint='点击五星圣遗物可单件鉴定     ·     蓝色为有效词条，角标为强化次数'
        a.calendar.config(text=s.hint)
        s.pack(fill='both',expand=True)
        button('保存图片',s.export,'selected')
        button('评分规则',lambda:rules(a.w))
        if h['name'] in db.PEOPLE:button('养成攻略',lambda:desk.inspect(h))
        button('手动录入',manual)
        if profile:
            desk.tell(f"冒险等阶 {profile['rank']}     /     {len(heroes)} 位角色                         保存图片时隐藏昵称和 UID")
    else:
        a.calendar.config(text='公开展柜   /   Enka.Network')
        button('手动录入',manual)
        from companion_ui import picture
        b=block(outer,board.SHEET);b.pack(expand=True)
        icons=block(b,board.SHEET);icons.pack(pady=15)
        for slot in relic.SLOTS:picture(icons,'翠绿之影/'+slot,65)
        title='正在读取公开展柜…' if desk.pending else desk.problem or '展柜中没有公开的角色详情'
        label(b,title,ui.WARN if desk.problem else board.TEAL,18,True,wraplength=710).pack(pady=10)
        if not desk.pending:label(b,'在游戏中编辑个人资料，选择展柜角色，开启「显示角色详情」后再查询。',board.NOTE).pack(pady=6)

