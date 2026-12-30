"""Editable view of a single item. Shares the art and ratings of the character sheet."""
import tkinter as tk
from PIL import ImageTk
import artwork,daylight as ui,growth as db,relic,relic_board as board
from relic_sheet import rules
from atelier import block,row,label,entry,combo,font

def render(a):
    item=a.item or dict(group='',slot='生之花',main='生命值',level='0',subs=[])
    a.page.config(bg=board.SHEET)
    a.result=block(a.page,board.SHEET)
    a.result.place(relx=0,rely=0,relwidth=.36,relheight=1,width=-6)
    panel=block(a.page,board.WHITE)
    panel.place(relx=.36,x=6,relwidth=.64,width=-6,relheight=1)
    header=block(panel,board.WHITE)
    header.pack(fill='x',padx=16,pady=(10,5))
    ui.Action(header,'五件总览',lambda:a.show(5),'selected',11,30,13).pack(side='right')
    ui.Action(header,'评分规则',lambda:rules(a.w),'soft',10,30,13).pack(side='right',padx=7)
    label(header,'单件鉴定',board.INK,17,True).pack(side='left')
    a.card_head=block(panel,board.WHITE,height=78)
    a.card_head.pack(fill='x',padx=16)
    a.card_head.pack_propagate(False)
    f=block(panel,board.WHITE);f.pack(fill='both',expand=True,padx=16,pady=(5,9))
    meta=block(f,board.WHITE)
    meta.pack(fill='x')
    for j,weight in enumerate((32,20,30,18)):
        meta.grid_columnconfigure(j,weight=weight,uniform='line')
    a.group=combo(meta,['未选套装',*db.SETS],1)
    a.group.set(item['group'] or '未选套装')
    a.slot=combo(meta,relic.SLOTS,1);a.slot.set(item['slot'] or '生之花')
    a.main=combo(meta,relic.MAIN[a.slot.get()],1);a.main.set(item.get('main',''))
    a.level=combo(meta,['+'+str(i) for i in range(21)],1)
    a.level.set('+'+item['level'] if item['level'] else '')
    def change(e):
        a.main['values']=relic.MAIN[a.slot.get()]
        a.main.current(0)
    a.slot.bind('<<ComboboxSelected>>',change)
    for j,(k,cb) in enumerate(zip(('套装','部位','主词条','等级'),(a.group,a.slot,a.main,a.level))):
        inset=(0 if j==0 else 4,0 if j==3 else 4)
        label(meta,k,board.NOTE,12).grid(row=0,column=j,sticky='w',padx=inset,pady=(2,3))
        cb.grid(row=1,column=j,sticky='ew',padx=inset)
    actions=block(f,board.WHITE);actions.pack(side='bottom',fill='x',pady=(6,0))
    ui.Action(actions,'清空本件',a.reset_item,'soft',10,32,13).pack(side='left')
    a.confirm_btn=ui.Action(actions,'确认并评分',lambda:a.analyse(True),'sun',12,32,14)
    a.confirm_btn.pack(side='right')
    a.tips=block(f,board.WHITE)
    a.tips.pack(side='bottom',fill='x')
    a.totals=block(f,board.WHITE)
    a.totals.pack(side='bottom',fill='x',pady=(5,3))
    rows=block(f,board.WHITE)
    rows.pack(fill='both',expand=True,pady=(5,0))
    rows.grid_columnconfigure(0,weight=1)
    a.fields=[];a.bands=[]
    def confirm(e):
        a.analyse(True)
        return 'break'
    def pending(e=None):
        if getattr(a,'modified',False):return
        a.modified=True
        a.confirm_btn.config(text='更新评分')
        a.message.config(text='词条已修改，按 Enter 或点「更新评分」重新计算。',fg=ui.GOLD)
        for parent in (a.totals,a.tips):
            for child in parent.winfo_children():child.destroy()
        for line,lab,unit,flag in a.bands:
            for obj in (line,lab,unit,flag):obj.config(bg=board.SHEET)
            lab.config(fg=board.NOTE);flag.config(text='')
        a.badge.config(text='待更新',fg=board.NOTE,font=font(15,True))
        a.subhead.config(text='尚未确认修改')
        for w in a.prevgrade.winfo_children():w.destroy()
    for cb in (a.group,a.slot,a.main,a.level):cb.bind('<<ComboboxSelected>>',pending,add='+')
    a.traces=[]
    for i in range(4):
        k,x=item['subs'][i] if i<len(item['subs']) else ('',None)
        rows.grid_rowconfigure(i,weight=1,uniform='subs')
        band=block(rows,board.SHEET)
        band.grid(row=i,column=0,sticky='nsew',pady=2)
        lab=label(band,'副词条 '+str(i+1),board.NOTE,13,True)
        lab.pack(side='left',padx=(10,12))
        key=combo(band,['未选',*relic.SUBS],12);key.set(k or '未选')
        key.pack(side='left')
        value=tk.StringVar(a.w,value=f'{x:g}' if x is not None else '')
        val=entry(band,6);val.configure(bg=board.WHITE,highlightbackground=board.LINE,textvariable=value,justify='right',font=('Consolas',-16,'bold'))
        flag=label(band,'',board.NOTE,12,True,width=6)
        flag.pack(side='right',padx=5)
        unit=label(band,'%' if k in relic.PERCENT else '',board.NOTE,13,True,width=2)
        unit.pack(side='right')
        val.pack(side='left',fill='x',expand=True,padx=(12,5),ipady=5)
        val.bind('<Return>',confirm)
        def adjust(e,key=key,unit=unit):
            unit.config(text='%' if key.get() in relic.PERCENT else '')
            pending()
        key.bind('<<ComboboxSelected>>',adjust)
        value.trace_add('write',lambda *_:pending())
        a.traces.append(value)
        a.fields.append((key,val))
        a.bands.append((band,lab,unit,flag))
    a.calendar.config(text='百分比填数字即可     ·     按 Enter 评分     ·     游戏内按 F7 识别')
    a.message.config(text=('砂糖示例装备    ·    ' if item.get('example') else '')+'切换左侧角色，可比较同一件圣遗物的适配分。',fg=board.NOTE)
    draw(a,a.item)

def hero_card(a,report,item):
    n=a.hero
    build=db.BUILDS.get(n)
    c=tk.Canvas(a.result,bg=board.SHEET,bd=0,highlightthickness=0,width=1,height=1)
    c.pack(fill='both',expand=True)
    picks=report['alt'].split('、') if report and report['alt'] else []
    def paint(e):
        w=e.width;h=e.height
        if w<60 or h<60:return
        c.delete('all');c.pictures=[];c.choices=[]
        el,color,tint=board.colors(n)
        p=board.Pen(w,h,units=w,aa=False)
        p.panels([(1,1,w-2,h-2,15)])
        board.hero_bg(p,dict(name=n),1,1,w-2,h-2,15)
        p.image(board.packed(el+'.png'),26,30,21,color=color)
        p.text(45,29,n,21,board.INK,True,limit=w-53)
        p.text(18,55,db.who(n),13,board.NOTE,limit=w-34)
        bottom=108 if picks else 69
        p.box(2,h-bottom-7,w-4,bottom+5,board.WHITE,15)
        p.text(17,h-bottom+11,'优先属性',12,board.NOTE)
        p.text(17,h-bottom+34,build.priority if build else '暂无角色配装',14,color,True,limit=w-33)
        if not picks and item and db.SETS.get(item.get('group')):
            p.text(17,h-15,'获取  '+db.SETS[item['group']][0],12,board.NOTE,limit=w-34)
        c.image=ImageTk.PhotoImage(p.finish(),master=c)
        c.create_image(0,0,anchor='nw',image=c.image)
        if picks:
            s=min(38,(w-28)//len(picks))
            for i,hero in enumerate(picks):
                x=15+i*(s+2)+s/2
                c.create_oval(x-s/2,h-53,x+s/2,h-53+s,fill=ui.WASH.get(db.PEOPLE[hero]['element'],ui.MIST),outline='')
                artwork.draw(c,x,h-53+s/2,hero,s)
                c.choices.append((x,hero))
    def locate(e):
        return next((name for x,name in getattr(c,'choices',[]) if abs(e.x-x)<=19 and abs(c.winfo_height()-e.y-34)<=20),None)
    def hover(e):
        who=locate(e)
        c.config(cursor='hand2' if who else '')
        c.delete('hint')
        if who:
            c.create_rectangle(6,c.winfo_height()-96,c.winfo_width()-7,c.winfo_height()-62,fill=board.WHITE,outline='',tags='hint')
            c.create_text(16,c.winfo_height()-78,text='比较  '+who,fill=board.TEAL,anchor='w',font=font(14,True),tags='hint')
    def select(e):
        who=locate(e)
        if who:
            a.search.delete(0,'end');a.choose(who);a.refresh_list()
    c.bind('<Motion>',hover)
    c.bind('<Leave>',lambda _:c.delete('hint'))
    c.bind('<ButtonRelease-1>',select)
    c.bind('<Configure>',paint)

def draw(a,item):
    for parent in (a.result,a.card_head,a.totals,a.tips):
        for child in parent.winfo_children():child.destroy()
    a.modified=False
    a.confirm_btn.config(text='确认并评分')
    r=relic.review(item,a.hero) if item else None
    hero_card(a,r,item)
    h=a.card_head
    icon=tk.Canvas(h,bg=board.WHITE,width=76,height=75,bd=0,highlightthickness=0)
    icon.pack(side='left')
    ui.box(icon,0,4,65,65,'#f9ebd1',12)
    group=item.get('group','') if item else ''
    slot=item.get('slot','') if item else ''
    key=group+'/'+slot
    if not artwork.draw(icon,32,36,key,63):
        for j,s in enumerate(relic.SLOTS[:2]):
            artwork.draw(icon,24+19*j,26+16*j,'翠绿之影/'+s,42)
    if item:
        ui.box(icon,37,51,33,20,'#29323d',6)
        icon.create_text(53,61,text='+'+(item['level'] or '?'),fill='white',font=('Consolas',-13,'bold'))
    a.prevgrade=block(h,board.WHITE)
    a.prevgrade.pack(side='right',padx=(9,1))
    a.badge=label(h,r['score'] if r else '—',board.INK,22,True)
    a.badge.pack(side='right')
    if r and r['total'] is not None:
        a.badge.config(font=('Consolas',-29,'bold'))
        tag,ink,bg=board.grade(r['total'])
        badge=label(a.prevgrade,tag,ink,14,True)
        badge.config(bg=bg);badge.pack(ipadx=8,ipady=4)
    col=block(h,board.WHITE);col.pack(side='left',fill='x',expand=True)
    title=(item.get('name') or showcase_title(group,slot)) if item else '录入圣遗物'
    label(col,title,board.INK,18,True).pack(anchor='w')
    desc=board.short(item['main'])+'  '+board.fmt(item.get('main_value','')) if item else '选择部位和主副词条'
    a.subhead=label(col,desc,board.NOTE,13,True);a.subhead.pack(anchor='w',pady=(4,0))
    for i,(band,lab,unit,flag) in enumerate(a.bands):
        k=a.fields[i][0].get()
        useful=r and not r['issues'] and k in r['hits']
        count=item.get('upgrades',{}).get(k) if item else None
        tint='#e8f1fa' if useful else '#f5f6f8'
        for w in (band,lab,unit,flag):w.config(bg=tint)
        lab.config(fg=board.ACTIVE if useful else board.NOTE)
        flag.config(text=(f'强化 {count}' if count else '有效' if useful else ''),fg=board.ACTIVE if useful else board.DIM)
        unit.config(text='%' if k in relic.PERCENT else '')
    if r:
        ok=r['total'] is not None
        label(a.totals,r['verdict'],board.TEAL if ok else ui.WARN,15,True).pack(side='left')
        if ok:
            amount=board.counted(item,r)
            more=f'有效强化 {amount} 次' if amount is not None else f"加权 {sum(r['rolls'].values()):.2f} 条"
            label(a.totals,more+'    ·    双暴 '+r['cv'],board.ACTIVE,13,True).pack(side='right')
        summary=r['why']+'。'+r['next']
        if ok and item.get('group') and db.SETS.get(group):
            summary+='  获取于'+db.SETS[group][0]+'。'
    else:
        label(a.totals,'手动填写或导入截图',board.TEAL,14,True).pack(side='left')
        summary='填入强化等级和副词条，百分比只填数字。也可以在游戏内打开单件详情，按 F7 识别。'
    tip=label(a.tips,summary,ui.WARN if r and r['issues'] else board.NOTE,13,wraplength=510)
    tip.pack(fill='x')
    tip.bind('<Configure>',lambda e:tip.config(wraplength=max(130,e.width-4)) if abs(e.width-int(tip.cget('wraplength'))-4)>2 else None)
def showcase_title(group,slot):
    return (group or '')+'  '+slot

