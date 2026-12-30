"""The desktop companion window. All controls route through the existing pet actions."""
import tkinter as tk
from tkinter import ttk
import daylight as ui
from folio import PAPER,INK,SOFT,GREEN,RULE,LINE,icon,landscape,heading

WIDTH,HEIGHT=424,382
def paint(p,game=False):
    import star,shot
    c=p.c if game else p.card
    p.card_extra=0
    # Stretch the middle of the stationery, leaving the edges and controls intact.
    ui.box(c,11,5,402,375,'#cac6b7',19)
    ui.box(c,11,2,402,375,PAPER,19,LINE)
    p.card_base=c.find_all()
    p.tail=c.create_polygon(411,207,422,217,411,227,fill=PAPER)
    landscape(c,12,3,400,130,18)
    def word(x,y,text,size=14,color=INK,bold=False,anchor='w'):
        return c.create_text(x,y,text=text,fill=color,font=ui.font(size,bold),anchor=anchor)
    heading(c,'星灯',35,47)
    p.voice_plate=ui.box(c,28,67,296,29,PAPER,13,'#e5cfaa')
    c.itemconfig(p.voice_plate,state='hidden')
    p.dot=c.create_oval(39,78,46,85,outline='',fill=GREEN)
    p.status=word(53,81,'待命',12,GREEN)
    def bind(items,bg,callback,normal,active):
        tag='control'+str(bg)
        for item in items:c.addtag_withtag(tag,item)
        def over(v):
            c.configure(cursor='hand2' if v else '')
            c.itemconfigure(bg,fill=active if v else normal)
        def hook(seq,fn):
            token=c.tag_bind(tag,seq,fn)
            if game:p.bindings.append((tag,token,seq))
        hook('<Enter>',lambda e:over(True))
        hook('<Leave>',lambda e:over(False))
        def run(e):
            over(False);callback()
        hook('<Button-1>',run)
    more=p.more if game else lambda:p.popup(p.panel.winfo_rootx()+237,p.panel.winfo_rooty()+51)
    for x,fn in [(349,more),(384,p.g.hide if game else p.fold)]:
        b=c.create_oval(x-13,17,x+13,43,fill=PAPER,outline='')
        ids=[b]
        if x==349:
            for j in (-5,0,5):ids.append(c.create_oval(x+j-1,29,x+j+1,31,outline=INK,fill=INK))
        else:ids.append(c.create_line(x-6,30,x+6,30,fill=INK,width=2))
        bind(ids,b,fn,PAPER,'#f4e7cc')
    p.log=t=p.log if game else tk.Text(p.panel,bg=PAPER,fg=INK,font=ui.font(16),wrap='char',spacing1=3,spacing2=4,spacing3=7,
                    highlightthickness=0,relief='flat',bd=0,selectbackground=ui.SKY,selectforeground=INK,
                    cursor='arrow',state='disabled',exportselection=False)
    if game:
        t.config(bg=PAPER,fg=INK,font=ui.font(16),spacing1=3)
        t.tag_configure('me',background=PAPER)
        t.tag_configure('hint',background=PAPER)
    t.tag_configure('me',foreground=GREEN,justify='right',lmargin1=32,lmargin2=32,font=ui.font(15,True))
    t.tag_configure('hint',foreground=SOFT,font=ui.font(13))
    t.tag_configure('fox',foreground=INK,rmargin=5)
    p.log_window=c.create_window(37,148,anchor='nw',window=t,width=351,height=77)
    p.thumb=c.create_line(399,149,399,222,fill='#c7c1af',width=3,capstyle='round')
    def scroll(lo,hi):
        a,b=float(lo),float(hi)
        c.itemconfig(p.thumb,state='hidden' if b-a>.999 else 'normal')
        y=149+int((72+p.card_extra)*a)
        c.coords(p.thumb,399,y,399,max(y+4,149+int((72+p.card_extra)*b)))
    t.configure(yscrollcommand=scroll)
    if not game:c.bind('<MouseWheel>',lambda e:t.yview_scroll(-2 if e.delta>0 else 2,'units'))
    first=c.create_line(34,230,390,230,fill=RULE)
    p.tools={}
    actions=p.actions() if game else [
        ('hunt','寻宝',p.pick),('map','地图',star.atlas.open),
        ('relic','圣遗物',lambda:p.advisor.open(0)),('book','养成',p.advisor.open),
        ('party','配队',lambda:p.advisor.open(2)),
        ('profile','展柜',lambda:p.advisor.open(5)),('wish','抽卡',lambda:p.advisor.open(6))]
    for i,(key,label,fn) in enumerate(actions):
        x=53+i*53
        b=ui.box(c,x-25,238,50,61,PAPER,10)
        ids=[b,icon(c,key,x,257,29),word(x,285,label,13,INK,False,'center')]
        bind(ids,b,fn,PAPER,'#efeede')
        p.tools[key]=ids
    quick_start=max(c.find_all())+1
    # Quick actions stay in the landscape, clear of the editor and the message log.
    def paste():
        try:txt=c.clipboard_get()
        except tk.TclError:return p.notify('剪贴板里没有文字。')
        if len(txt)>520:return p.notify('文字超过 520 字，请缩短后再粘贴。')
        p.focus();p.entry.delete(0,'end');p.entry.insert(0,' '.join(txt.splitlines()))
        p.entry.focus_force()
    def quick(text):
        if not p.active and not p.voice.state:p.ask(text,voice=True)
    funcs=(p.bag,p.advice,p.paste,p.back,p.talk) if game else (
        lambda:p.advisor.open(7),lambda:quick('请结合刚才的识别结果，告诉我下一步怎么做。'),
        paste,p.fold,lambda:quick('星灯，陪我聊两句吧，你今天想跟我分享什么？'))
    for i,(name,fn) in enumerate(zip(('扫背包' if game else '材料库','问攻略','粘贴','返回','聊一聊'),funcs)):
        x=29+74*i
        b=ui.box(c,x,100,68,26,PAPER,10)
        bind([b,word(x+34,113,name,12,GREEN,True,'center')],b,fn,PAPER,'#e3ecde')
    p.border=ui.box(c,29,309,366,51,'#f6f3ea',15,RULE)
    if game:
        p.entry.config(bg='#f6f3ea')
        p.bind(p.border,p.key_request)
        p.field=c.create_window(46,335,anchor='w',window=p.entry,width=196,height=29)
        p.p.voice.button(c,248,316,61,True)
        p.empty=word(46,335,'打字或按住语音，松开发送',15,SOFT)
        p.bind(p.empty,p.key_request)
        b=ui.box(c,316,316,72,37,GREEN,11)
        p.send_btn=word(352,334,'发送',14,PAPER,True,'center')
        bind([b,p.send_btn],b,p.send,GREEN,'#25483c')
        p.footer=word(34,368,'',11,SOFT)
        for i in c.find_all():
            if first<=i<=p.footer and not quick_start<=i<p.border:c.addtag_withtag('bottom',i)
        p.base_coordinates={item:c.coords(item) for item in p.card_base}
        return
    style=ttk.Style(p.panel)
    style.configure('Letter.TEntry',fieldbackground='#f6f3ea',foreground=INK,
                    bordercolor='#f6f3ea',lightcolor='#f6f3ea',darkcolor='#f6f3ea',
                    insertcolor=GREEN,padding=0,borderwidth=0)
    style.map('Letter.TEntry',bordercolor=[('focus','#f6f3ea')],lightcolor=[('focus','#f6f3ea')],darkcolor=[('focus','#f6f3ea')])
    e=p.entry=ttk.Entry(p.panel,font=ui.font(15),style='Letter.TEntry')
    p.prompt='打字或按住语音，松开发送'
    p.placeholder=True
    e.insert(0,p.prompt)
    e.config(foreground=SOFT)
    c.create_window(46,335,anchor='w',window=e,width=196,height=29)
    p.voice.button(c,248,316,61)
    b=ui.box(c,316,316,72,37,GREEN,11)
    p.sendtitle=word(352,334,'发送',14,PAPER,True,'center')
    bind([b,p.sendtitle],b,p.act,GREEN,'#25483c')
    for item in c.find_all():
        if item>=first and not quick_start<=item<p.border:c.addtag_withtag('bottom',item)
    def stretch(enable):
        x,y=p.x,p.y
        _,top,_,bottom=p.bounds(x+100,y+100)
        extra=max(0,min(140,bottom-top-HEIGHT-10)) if enable else 0
        if p.card_extra==extra:return
        c.move('bottom',0,extra-p.card_extra)
        p.card_extra=extra
        c.itemconfigure(p.log_window,height=77+extra)
        c.configure(height=HEIGHT+extra)
        for item in p.card_base:
            # Move just the bottom vertices of the two nested paper outlines.
            coords=c.coords(item)
            for i in range(1,len(coords),2):
                if coords[i]>300:coords[i]=p.base_coordinates[item][i]+extra
            c.coords(item,*coords)
        p.place(x,y)
        t.see('end')
    p.base_coordinates={item:c.coords(item) for item in p.card_base}
    p.stretch=stretch
    e.bind('<FocusIn>',p.focus)
    e.bind('<FocusOut>',p.blur)
    e.bind('<Button-1>',lambda e:'break' if shot.target() else p.entry.focus_force())
    e.bind('<Return>',p.send)
    e.bind('<KP_Enter>',p.send)
    e.bind('<Control-a>',lambda e:(p.entry.selection_range(0,'end'),'break')[1])
    # Dragging the landscape moves the card and its companion together.
    def start(event):
        if event.y<99 and event.x<329:p.grab=(event.x_root,event.y_root,p.x,p.y)
    c.bind('<ButtonPress-1>',start)
    c.bind('<B1-Motion>',p.move)
    def end(event):
        if p.grab:
            p.grab=None;p.remember()
    c.bind('<ButtonRelease-1>',end)
