"""Local build desk. The desktop owns the editable forms, never the game window."""
import tkinter as tk
from tkinter import ttk,filedialog
import growth as db, relic, winter, archive_ui, archive_data
from pathlib import Path
import os,json
import re
import shot
import daylight as ui
import artwork as art
from daylight import BG,PAPER as PANEL,MIST as WELL,GOLD,TEAL as MINT,DIM,INK as TEXT,WARN,FONT,ELEMENTS
def font(size=14,bold=False):return (FONT,-size,'bold' if bold else 'normal')
def block(p,bg=PANEL,**kw):
    return tk.Frame(p,bg=bg,**kw)
def label(p,s='',color=TEXT,size=14,bold=False,**kw):
    return tk.Label(p,text=s,bg=p['bg'],fg=color,font=font(size,bold),anchor='w',justify='left',bd=0,**kw)
def button(p,s,fn,on=False):
    return ui.Action(p,s,fn,'sun' if on else 'soft')
def combo(p,choices,width):
    return ttk.Combobox(p,values=list(choices),width=width,state='readonly',font=font(13))
def entry(p,width=12):
    return tk.Entry(p,width=width,bg=WELL,fg=TEXT,insertbackground=GOLD,bd=0,relief='flat',font=font(14),highlightthickness=1,highlightbackground=ui.EDGE,highlightcolor=MINT)
def note(p,s,color=DIM,wrap=300):
    t=label(p,s,color,13,False,wraplength=wrap)
    t.pack(fill='x',pady=4)
    def reflow(e):
        if e.width>100 and int(t.cget('wraplength'))!=e.width-5:t.config(wraplength=e.width-5)
    t.bind('<Configure>',reflow)
def row(p,pady=4):
    f=block(p,p['bg']);f.pack(fill='x',pady=pady)
    return f
def divider(p):
    block(p,ui.RULE,height=1).pack(fill='x',pady=9)

class Roster(tk.Canvas):
    """Keep the selectable names neutral. Separate chips carry the element color."""
    step=36
    def __init__(self,parent,advisor):
        super().__init__(parent,bg=PANEL,bd=0,highlightthickness=0,cursor='hand2',takefocus=True,yscrollincrement=self.step)
        self.a=advisor
        self.rows=[]
        self.bind('<Configure>',lambda e:self.render())
        self.bind('<Button-1>',self.click)
        self.bind('<Double-Button-1>',lambda e:self.click(e,True))
        self.bind('<MouseWheel>',lambda e:self.yview_scroll(-3 if e.delta>0 else 3,'units'))
        self.bind('<Up>',lambda e:self.move_selection(-1))
        self.bind('<Down>',lambda e:self.move_selection(1))
        self.bind('<space>',lambda e:advisor.toggle() if advisor.hero in self.rows else None)
    def move_selection(self,delta):
        if not self.rows:return
        i=self.rows.index(self.a.hero)+delta if self.a.hero in self.rows else 0
        self.a.choose(self.rows[max(0,min(i,len(self.rows)-1))])
        self.render()
    def click(self,e,double=False):
        idx=int(self.canvasy(e.y)//self.step)
        if not 0<=idx<len(self.rows):return
        if self.focus_displayof() is not None:self.focus_set()
        name=self.rows[idx]
        if name!=self.a.hero:self.a.choose(name)
        if double:self.a.toggle()
        else:self.render()
    def render(self):
        self.delete('all');self.pictures=[]
        self.rows=getattr(self.a,'visible',[])
        h=self.step
        w=max(self.winfo_width()-4,100)
        total=max(1,len(self.rows)*h)
        self.config(scrollregion=(0,0,w,total))
        if not self.rows:
            self.create_text(w/2,32,text='没有匹配的角色',fill=DIM,font=font(13))
        for i,n in enumerate(self.rows):
            y=i*h
            active=n==self.a.hero
            el=db.PEOPLE[n]['element']
            if active:
                ui.box(self,0,y+1,w,34,ui.MINT,6)
                self.create_line(1,y+7,1,y+29,fill=MINT,width=3)
            self.create_oval(5,y+2,37,y+34,outline='',fill=PANEL if active else ui.WASH.get(el,WELL))
            art.draw(self,21,y+18,n,32)
            self.create_text(w-44,y+18,text=el,fill=ELEMENTS.get(el,MINT),font=font(12,True))
            self.create_text(44,y+18,text=n,fill=MINT if active else TEXT,anchor='w',font=font(14,active))
            if n in self.a.owned:
                self.create_oval(w-25,y+10,w-9,y+26,outline='',fill=ui.LEAF)
                self.create_line(w-21,y+18,w-18,y+21,w-13,y+15,fill=PANEL,width=2)
        if self.a.hero not in self.rows:
            self.yview_moveto(0)
        else:
            y=self.rows.index(self.a.hero)*h
            height=max(h,self.winfo_height())
            if y<self.canvasy(0):self.yview_moveto(y/total)
            elif y+h>self.canvasy(height):self.yview_moveto(max(0,y+h-(height//h)*h)/total)

class Advisor:
    size=(454,410)
    def __init__(self,pet):
        self.pet=pet
        self.file=Path(os.environ['LOCALAPPDATA'])/'QuestLantern'/'build-roster.json'
        import stock
        self.stock=stock.Book(self.file.with_name('stock-v1.json'))
        self.owned=set()
        self.hero=db.ORDER[0]
        try:
            data=json.loads(self.file.read_bytes())
            self.owned=set(data['owned'])&set(db.PEOPLE)
            if data.get('hero') in db.PEOPLE:self.hero=data['hero']
        except (ValueError,KeyError,TypeError,AttributeError,OSError):pass
        self.w=None
        self.item=None
        self.busy=False
        self.tab=1
        self.board_view=False
        self.only=False
        self.bench_text=''
        self.bench_side=0
        self.bench_short=self.bench_only=self.bench_winter=False
        self.book=0
        self.live_list=False
        self.live_idx=0
        self.anyone=False
        self.route=''
        self.selected_team=None
        self.swap=''
        self.game_winter=False
        self.game_notes=False
        self.pick_winter=False
        self.team_idx=0
        self.game_idx=0
        self.current=False
        self.last_name=''
        self.error=''
        self.pick_page=0
        self.return_page=1
        self.plan=self.stock.current['plans'].get(self.hero,[(0,6),(1,1),(1,1),(1,1)])
    def save(self):
        try:
            tmp=self.file.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(owned=sorted(self.owned),hero=self.hero),ensure_ascii=False),encoding='utf8')
            tmp.replace(self.file)
        except OSError:
            if self.w:self.message.configure(text='队伍名单未能保存，本次仍可使用。',fg=WARN)
    def open(self,tab=1):
        if tab not in (5,6,7) and shot.target():return self.read(h=shot.target())
        self.pet.fold()
        if self.w is None:self.build()
        self.current=True
        self.last_name=''
        self.search.delete(0,'end')
        self.refresh_list()
        self.show(tab)
        self.w.deiconify()
        self.w.lift()
    def build(self):
        import star
        self.w=w=tk.Toplevel(star.r)
        w.withdraw()
        w.title('星灯  ·  养成手记')
        w.configure(bg=BG)
        width=min(1280,w.winfo_screenwidth()-24);height=min(844,w.winfo_screenheight()-65)
        w.geometry(f'{width}x{height}+{max(0,(w.winfo_screenwidth()-width)//2)}+16')
        w.minsize(min(940,width),min(646,height))
        w.protocol('WM_DELETE_WINDOW',w.withdraw)
        w.bind('<Escape>',lambda e:w.withdraw())
        bar=block(w);bar.pack(fill='x')
        logo=tk.Canvas(bar,width=48,height=60,bg=PANEL,bd=0,highlightthickness=0)
        logo.pack(side='left',padx=(12,0))
        import folio
        logo.create_oval(8,14,40,46,fill='#e4f4ee',outline='')
        ui.sparkle(logo,23,31,12,'#167d70')
        ui.sparkle(logo,34,20,5,'#d29947')
        heading=label(bar,'星灯', '#203742',19,True)
        heading.config(font=font(19,True))
        heading.pack(side='left',padx=(0,15))
        block(bar,'#dde5e9',width=1,height=20).pack(side='left',padx=(0,9))
        self.tabs=[]
        for i,s in enumerate(['圣遗物鉴定','角色养成','配队攻略','实战库','图鉴','UID 展柜','抽卡分析','材料仓库']):
            b=ui.Action(bar,s,lambda i=i:self.show(i),'tab',6,59,14)
            b.navigation=True
            b.pack(side='left',padx=2);self.tabs.append(b)
        self.pick_button=button(bar,'导入截图',self.pick,True)
        self.pick_button.pack(side='right',padx=(0,20))
        self.ident_label=label(bar,'F7  识别',MINT,13)
        self.ident_label.pack(side='right',padx=7)
        block(w,ui.RULE,height=1).pack(fill='x')
        self.message=label(w,'双击角色可标记为已有，名单保存在本机。',DIM,13)
        self.message.pack(fill='x',padx=22,pady=(10,10))
        footer=row(w,0);footer.pack_configure(side='bottom',padx=21,pady=(9,12))
        label(footer,'星灯    /    养成手记',DIM,12).pack(side='left')
        self.calendar=label(footer,'材料日历按国服 04:00 换日',DIM,12)
        self.calendar.pack(side='right')
        self.tools=block(w,BG)
        self.base=base=block(w,BG);base.pack(fill='both',expand=True,padx=18)
        left=block(base,width=210);left.pack(side='left',fill='y',padx=(0,12));left.pack_propagate(False)
        t=row(left,12)
        self.count=label(t,'',MINT,14,True)
        self.count.pack(side='left',padx=12)
        label(left,'搜索角色、昵称、元素或至冬',DIM,12).pack(anchor='w',padx=12)
        self.search=entry(left)
        self.search.pack(fill='x',ipady=6,padx=11,pady=(6,10))
        self.search.bind('<KeyRelease>',lambda e:self.refresh_list())
        self.search.bind('<Return>',lambda e:self.select_first())
        self.own=ui.Action(left,'加入已有角色',self.toggle,'selected')
        self.own.pack(side='bottom',fill='x',padx=10,pady=11)
        self.list=lb=Roster(left,self)
        sb=ttk.Scrollbar(left,command=lb.yview);sb.pack(side='right',fill='y')
        lb.config(yscrollcommand=sb.set)
        lb.pack(fill='both',expand=True,padx=(9,0))
        self.body=block(base,BG);self.body.pack(side='left',fill='both',expand=True)
        self.head=block(self.body,ui.IVORY);self.head.pack(fill='x',pady=(0,10))
        self.head_icon=tk.Label(self.head,bg=ui.IVORY,bd=0)
        self.head_icon.pack(side='left',padx=(9,0))
        self.title=label(self.head,'',TEXT,22,True)
        self.title.pack(side='left',padx=11,pady=11)
        self.detail=label(self.head,'',DIM,14)
        self.detail.pack(side='left')
        ui.Action(self.head,'问星灯',self.ask,'ghost').pack(side='right',padx=13)
        scene=tk.Canvas(self.head,width=190,height=59,bd=0,highlightthickness=0,bg=ui.IVORY)
        scene.pack(side='right',anchor='s')
        ui.hills(scene,0,0,190,59)
        self.page=block(self.body);self.page.pack(fill='both',expand=True)
    def refresh_list(self):
        query=self.search.get().strip()
        keys=db.names(query) if query else []
        if query in ('至冬','星超导','星扩散'):keys=winter.featured(query)
        self.visible=[n for n in db.ORDER if not query or query in n or n in keys or query in db.who(n) or any(query in k and v==n for k,v in db.ALIASES.items())]
        if query in ('至冬',*winter.ROUTES):
            self.visible=keys
        self.list.render()
        self.count.config(text=f'角色  {len(self.visible)}   ·   已有 {len(self.owned)}')
        self.own.config(text='移出已有角色' if self.hero in self.owned else '加入已有角色')
    def select_first(self):
        if self.search.get().strip() in ('至冬','星超导','星扩散'):
            self.scope(self.search.get().strip())
        elif self.visible:self.choose(self.visible[0]);self.refresh_list()
        return 'break'
    def choose(self,n):
        if n not in db.PEOPLE:return
        if n!=self.hero:
            self.plan=self.stock.current['plans'].get(n,[(0,6),(1,1),(1,1),(1,1)])
        self.hero=n;self.team_idx=0;self.current=True
        if self.tab==3:self.bench_text=n
        self.last_name=''
        self.route='';self.anyone=False;self.swap='';self.game_winter=False
        self.own.config(text='移出已有角色' if n in self.owned else '加入已有角色')
        self.save()
        self.show(self.tab,keep=True)
    def toggle(self):
        if self.hero in self.owned:self.owned.remove(self.hero)
        else:self.owned.add(self.hero)
        self.refresh_list();self.save()
        self.swap='';self.team_idx=0
        if self.tab in (2,3):self.show(self.tab)
    def show(self,tab,keep=False,manual=False):
        prior=self.board_view
        self.board_view=tab==5 or (tab==0 and self.item is None and not manual and not (keep and self.tab==0 and not prior))
        self.tools.config(bg='#f4f6f9' if self.board_view else BG)
        self.w.config(bg='#f4f6f9' if self.board_view else BG)
        self.message.config(bg=self.w['bg'])
        self.calendar.master.config(bg=self.w['bg'])
        for w in self.calendar.master.winfo_children():w.config(bg=self.w['bg'])
        self.calendar.config(text='祈愿记录仅保存在本机' if tab==6 else '公开展柜   /   Enka.Network' if tab==5 else '材料日历按国服 04:00 换日')
        if tab in (5,6,7):
            self.pick_button.pack_forget()
            self.ident_label.pack_forget()
        elif self.tab in (5,6,7):
            self.pick_button.pack(side='right',padx=(0,20))
            self.ident_label.pack(side='right',padx=7)
        if self.board_view or tab in (6,7):
            import companion_ui
            self.tab=tab
            for i,b in enumerate(self.tabs):b.config(kind='selected' if i==tab else 'tab')
            self.base.pack_forget()
            self.tools.pack(fill='both',expand=True,padx=18)
            if tab==7:
                import stock_ui
                self.store_view=stock_ui.Warehouse(self)
                return
            if not hasattr(self,'desk'):self.desk=companion_ui.Desk(self)
            self.desk.render()
            return
        if self.tab in (5,6,7) or prior:
            self.tools.pack_forget()
            for w in self.tools.winfo_children():w.destroy()
            self.base.pack(fill='both',expand=True,padx=18)
            self.message.config(text='双击角色可标记为已有，名单保存在本机。',fg=DIM)
        pic=art.get(self.head_icon,self.hero,55) if tab in (0,1) or (tab==2 and not self.anyone) or (tab==4 and self.book<2) else None
        self.head_icon.configure(image=pic or '');self.head_icon.image=pic
        self.title.config(text=self.hero,fg=ELEMENTS.get(db.PEOPLE[self.hero]['element'],TEXT))
        self.detail.config(text=db.who(self.hero))
        if tab==1 and (self.tab!=1 or getattr(self,'plan_for',None)!=self.hero) and self.hero in self.stock.current['plans']:
            self.plan=self.stock.current['plans'][self.hero]
        if tab==1:self.plan_for=self.hero
        if not prior and tab==self.tab==0 and keep and hasattr(self,'result') and self.result.winfo_exists():
            self.analyse()
            return
        self.tab=tab
        for i,b in enumerate(self.tabs):b.config(kind='selected' if i==tab else 'tab')
        for w in self.page.winfo_children():w.destroy()
        if tab==0:self.head.pack_forget()
        else:
            self.head.pack(fill='x',pady=(0,10),before=self.page)
            self.page.config(bg=PANEL)
        if tab in (3,4):archive_ui.render(self)
        else:(self.relic_page,self.character_page,self.team_page)[tab]()
    def ask(self):
        self.pet.open(True)
        if self.tab==3:
            if not self.pet.active:self.pet.ask(('至冬' if self.bench_winter else '')+self.bench_text+'深渊配队'+('只看已有' if self.bench_only else '')+('','上半','下半')[self.bench_side])
            return
        if self.tab==2 and self.selected_team and self.selected_team.route:
            if not self.pet.active:self.pet.ask(self.selected_team.title+' 的手法 '+'、'.join(self.selected_team.members))
            return
        if not self.pet.active:self.pet.ask(('这件圣遗物适合'+self.hero+'吗' if self.tab==0 and self.item else self.hero+('怎么配队' if self.tab==2 else '怎么培养')))
    def pick(self):
        file=filedialog.askopenfilename(parent=self.w,title='选一张圣遗物详情或角色属性截图',filetypes=[('游戏截图','*.jpg *.png *.webp *.jpeg *.bmp')])
        if file:self.read(path=file)
    def scan_uid(self):
        import companion_ui
        h=shot.target()
        if not h or self.busy or self.pet.game.waiting:return
        if self.w is None:self.build()
        if not hasattr(self,'desk'):self.desk=companion_ui.Desk(self)
        self.desk.scan(h)
    def read(self,h=None,path=None):
        from pipeline import dispatcher,Frame
        import star
        g=self.pet.game
        self.from_panel=False
        if self.busy or g.waiting:
            self.pet.notify('上一次识图还在处理，请稍等。')
            return
        if h:
            if h!=shot.target():return
            g.sync()
            g.has_result=False
            marker=[('正在读取装备与角色','正在本机识别右侧详情，请稍候。','')]
            g.present(marker,'F7  ·  圣遗物与养成',advice=5)
            g.chat.keys.status('养成识图中')
        else:
            self.message.config(text='正在本机识别，无需上传截图…',fg=MINT)
        if self.w:self.pick_button.config(state='disabled')
        self.busy=True
        def job():
            im=Frame.read(h,path,False).image
            return relic.scan(im)
        task=dispatcher.submit(job)
        def finish():
            if not task.done():
                star.r.after(75,finish)
                return
            self.busy=False
            if self.w:self.pick_button.config(state='normal')
            if h and (g.items is not marker or shot.target()!=h or not g.visible or g.chat.visible):
                if g.items is marker:
                    g.items=[];g.advice=None
                    if not g.chat.visible:g.hide()
                return
            try:data=task.result()
            except Exception:data={'error':'无法读取画面。请保持游戏前台，或选择清晰的本地截图。'}
            if data.get('error'):
                if h:
                    self.item=None
                    self.error=data['error']
                    self.present(4)
                    if self.w and self.tab==0:self.show(0)
                    g.chat.keys.status('未读到明确的圣遗物或角色')
                else:self.message.config(text=data['error']+'  未更改原有结果。',fg=WARN)
                return
            self.item=data.get('item')
            if data.get('hero'):self.hero=data['hero']
            self.current=True
            self.last_name=''
            self.team_idx=self.game_idx=0
            self.route='';self.anyone=False;self.swap='';self.game_notes=False;self.game_winter=False
            msg='已读取圣遗物，请核对数值。' if self.item else '已读取角色。'
            if self.item and not data.get('hero'):msg+='未识别佩戴者，按当前选择的角色分析。'
            if self.w:
                self.message.config(text=msg,fg=MINT)
                self.search.delete(0,'end');self.refresh_list()
                self.show(0 if self.item else 1)
            if h:
                g.chat.keys.status(msg)
                self.present(0 if self.item else 1)
                self.pet.notify('养成识图 · '+self.hero+'  '+(self.item['slot'] if self.item else db.who(self.hero)))
        star.r.after(75,finish)
    def relic_page(self):
        import relic_single
        relic_single.render(self)
    def reset_item(self):
        self.item=None;self.show(0,manual=True)
        self.message.config(text='已清空当前圣遗物，已有角色和游戏进度不变。',fg=DIM)
    def analyse(self,confirm=False):
        if not confirm and not self.item:return
        try:
            group=self.group.get().replace('未选套装','')
            slot=self.slot.get()
            subs=[]
            for key,val in self.fields:
                k=key.get()
                raw=val.get().strip()
                if raw.endswith(('%','％')) and k not in relic.PERCENT:raise ValueError
                v=raw.rstrip('%％')
                if k=='未选' and not v:continue
                if k=='未选' or not v:raise ValueError
                subs.append((k,float(v)))
            old=self.item or {}
            same=slot==old.get('slot') and group==old.get('group')
            self.item=dict(name=old.get('name','') if same else '',group=group,slot=slot,level=self.level.get().lstrip('+'),
                main=self.main.get(),main_value=old.get('main_value','') if same and self.main.get()==old.get('main') else '',
                subs=subs,wearer=old.get('wearer',''),warn=[] if confirm else old.get('warn',[]))
        except ValueError:
            self.message.config(text='请将副词条、单位和数字成对填写，空行选「未选」。',fg=WARN)
            return
        if old.get('example'):self.item['example']=True
        if same and old.get('subs')==subs and self.item['level']==old.get('level') and self.item['main']==old.get('main'):
            for attr in ('upgrades','stars'):
                if attr in old:self.item[attr]=old[attr]
        elif self.item['level']!=old.get('level'):self.item['main_value']=''
        self.draw_result(self.item)
        issue=relic.review(self.item,self.hero)['issues']
        self.message.config(text='请核对词条。' if issue else ('示例装备    ·    ' if self.item.get('example') else '')+'已按当前角色重新计算。切换左侧角色可对比适配情况。',fg=WARN if issue else MINT)
    def draw_result(self,item):
        import relic_single
        relic_single.draw(self,item)
    def character_page(self):
        n=self.hero;b=db.BUILDS.get(n)
        f=block(self.page);f.pack(fill='both',expand=True,padx=16,pady=12)
        if b:
            line=row(f,1)
            # Match each alternative with its own icon. Clicking it opens the corresponding book entry.
            for i,(caption,value,book) in enumerate((('圣遗物',b.sets,3),('武器',b.weapon,2))):
                group=block(line,ui.IVORY if i else ui.MIST)
                group.grid(row=0,column=i,padx=(0,5),sticky='nsew')
                line.columnconfigure(i,weight=6 if not i else 5,uniform='loadout')
                opts=[k.strip() for k in re.split('[/+]',value)]
                for opt in opts:
                    def open_item(e=None,key=opt,page=book):
                        self.book=page;self.show(4)
                        self.archive_search.insert(0,key)
                    image=art.icon(group,opt,42 if len(opts)<3 else 32,open_item)
                    if image:image.pack(side='left',padx=(2,0),pady=3)
                info=block(group,group['bg'])
                info.pack(fill='both',expand=True,padx=(5,2),pady=4)
                label(info,caption,MINT if not i else GOLD,12,True).pack(anchor='w')
                label(info,value,TEXT,13,True,wraplength=215 if not i else 179).pack(anchor='w')
            line=row(f,5)
            for i,(key,s) in enumerate([('时之沙',b.sands),('空之杯',b.goblet),('理之冠',b.crown)]):
                box=block(line,ui.MIST)
                box.grid(row=0,column=i,padx=(0,5),sticky='ew')
                line.columnconfigure(i,weight=1,uniform='stat')
                setname=next((q for q in re.split('[/+]',b.sets) if q+'/'+key in art.INDEX),'')
                glyph=art.icon(box,setname+'/'+key,35)
                if glyph:glyph.pack(side='left',padx=(5,0))
                label(box,key+'   '+db.brief(s),MINT,13,True).pack(side='left',padx=5,pady=6)
            note(f,'副词条    '+b.priority,TEXT,710)
            note(f,'天赋        '+b.talents+'    '+b.tip,DIM,710)
        else:
            label(f,'此角色已收录材料，暂无专属配装。',GOLD,15,True).pack(fill='x')
            note(f,'技能  '+'  /  '.join(db.PEOPLE[n]['skills']),TEXT,685)
        divider(f)
        line=row(f,0)
        label(line,'材料计算',TEXT,17,True).pack(side='left')
        ui.Action(line,'更新备料' if n in self.stock.current['plans'] else '加入备料',self.add_plan,'sun',11,29,13).pack(side='right')
        label(line,'当前 → 目标    ·    账本 '+self.stock.key,DIM,12).pack(side='right',padx=10)
        line=row(f,4)
        self.boxes=[]
        for i,name in enumerate(('突破','普攻','战技','爆发')):
            group=block(line);group.pack(side='left',expand=True,fill='x')
            label(group,name,MINT,12,True).pack(anchor='w',pady=2)
            inp=row(group,0)
            pair=[]
            for j in range(2):
                if j:label(inp,' → ',DIM,11).pack(side='left')
                c=combo(inp,range(1,11) if i else range(7),3)
                c.set(self.plan[i][j]);c.pack(side='left')
                c.bind('<<ComboboxSelected>>',self.calculate)
                pair.append(c)
            self.boxes.append(pair)
        self.total=label(f,'',GOLD,13,True);self.total.pack(fill='x',pady=4)
        self.total.image=art.get(self.total,'摩拉',21)
        self.total.configure(image=self.total.image or '',compound='left')
        frame=block(f,WELL);frame.pack(fill='both',expand=True)
        self.cost=tk.Text(frame,bg='#f7faf9',fg=TEXT,font=font(14),bd=0,highlightthickness=0,height=3,tabs=(221,305),spacing3=6,padx=10,pady=8,wrap='word',cursor='arrow')
        self.cost.tag_configure('num',foreground=GOLD,font=font(14,True))
        self.cost.tag_configure('dim',foreground=DIM)
        self.cost.tag_configure('open',foreground=MINT)
        sb=ttk.Scrollbar(frame,command=self.cost.yview);sb.pack(side='right',fill='y')
        self.cost.configure(yscrollcommand=sb.set)
        self.cost.pack(fill='both',expand=True)
        note(f,'仅计突破与天赋，不含升级经验、升级摩拉和命座。加入备料后可合并计算多人的材料缺口。',DIM,720)
        self.calculate()
    def add_plan(self):
        try:self.stock.plan(self.hero,self.plan)
        except (ValueError,OSError) as e:
            self.message.config(text=str(e),fg=WARN);return
        self.show(7)
        self.message.config(text=f'已将{self.hero}的计划保存到「{self.stock.key}」。同一角色只保留最新目标。',fg=MINT)
    def calculate(self,*args):
        self.plan=[tuple(int(s.get()) for s in pair) for pair in self.boxes]
        self.cost.config(state='normal')
        self.cost.delete('1.0','end');self.cost.pictures=[]
        try:
            count=db.materials(self.hero,*self.plan[0],self.plan[1:])
            mora=count.pop('摩拉',0)
            self.total.config(text=f'{len(count)} 种素材      /      摩拉  {mora:,}      /      今天{db.today()}')
            for k,x in count.items():
                art.inline(self.cost,k,26)
                self.cost.insert('end',' '+k+'\t')
                self.cost.insert('end',f'× {x}\t','num')
                src=db.origin(k)
                self.cost.insert('end',(src or '—')+'\n','open' if db.today() in src else 'dim')
            if not count:self.cost.insert('end','当前和目标相同，无需额外材料。')
        except ValueError as ex:self.total.config(text=str(ex))
        self.cost.config(state='disabled')
    def scope(self,route='',anyone=True):
        self.route=route
        self.anyone=anyone
        self.team_idx=0
        self.swap=''
        query=self.search.get().strip()
        if route or query in ('至冬',*winter.ROUTES):
            self.search.delete(0,'end')
            if route:self.search.insert(0,'至冬' if route=='至冬低配' else route)
            self.refresh_list()
        self.show(2)
    def team_page(self):
        self.selected_team=None
        if self.anyone:
            self.title.config(text='至冬配队' if self.route else '全部队伍',fg=MINT)
            self.detail.config(text='7.3   /   星烁反应' if self.route else '按已有角色优先推荐')
        f=block(self.page);f.pack(fill='both',expand=True,padx=16,pady=10)
        line=row(f,0)
        def filter_btn(title,fn,on,side='left'):
            ui.Action(line,title,fn,'selected' if on else 'soft',11,33,13).pack(side=side,padx=3)
        def toggle_only():
            self.only=not self.only
            self.team_idx=0;self.swap='';self.show(2)
        filter_btn('包含 '+self.hero,lambda:self.scope('',False),not self.anyone)
        for key in ('','至冬',*winter.ROUTES,'至冬低配'):
            filter_btn(key or '全部',lambda key=key:self.scope(key),self.anyone and self.route==key)
        filter_btn('✓ 只看已凑齐' if self.only else '只看已凑齐',toggle_only,self.only,'right')
        route='至冬' if self.route=='至冬低配' else self.route
        choices=db.teams([] if self.anyone else [self.hero],self.owned,self.only,route)
        if self.route=='至冬低配':choices=[t for t in choices if t.budget]
        if not choices:
            msg='先在左侧双击添加你的角色。' if self.only and not self.owned else '没有匹配队伍。可切换到全部队伍，或关闭「只看已凑齐」。'
            note(f,msg,GOLD,630)
            return
        self.team_idx%=len(choices)
        line=row(f,7)
        def move(i):
            self.swap=''
            self.team_idx=(self.team_idx+i)%len(choices);self.show(2)
        t=choices[self.team_idx]
        if self.swap and t.route:
            t=next((other for other in db.teams([self.swap],self.owned,self.only,t.route) if other.title==t.title),t)
        self.selected_team=t
        label(line,t.title,TEXT,19,True).pack(side='left')
        label(line,f'   {self.team_idx+1} / {len(choices)}',DIM,13).pack(side='left')
        if t.budget:label(line,'   低配参考',GOLD,13,True).pack(side='left')
        button(line,'下一队',lambda:move(1)).pack(side='right')
        button(line,'上一队',lambda:move(-1)).pack(side='right',padx=6)
        members=row(f,0);tiles=[]
        for i,n in enumerate(t.members):
            m=block(members,ui.WASH[db.PEOPLE[n]['element']]);m.grid(row=0,column=i,padx=3,sticky='nsew')
            members.columnconfigure(i,weight=1,uniform='hero')
            def view(n=n):
                self.hero=n;self.search.delete(0,'end');self.refresh_list();self.show(1)
            tag=db.PEOPLE[n]['element']
            state='缺少' if n in t.missing else '已有' if self.owned else ''
            tiles.append(art.party_tile(m,n,tag,state,t.role(n),view))
        art.party_height(f,tiles)
        if t.route:
            sub=row(f,4)
            label(sub,'  '+t.summary+('' if self.owned else '   ·   双击左侧角色标记已有'),WARN if t.missing else MINT,13).pack(side='left')
            plan=winter.BY_TITLE[t.title]
            def swap_to(name):
                self.swap=name;self.show(2)
            for slot in plan.slots:
                for name in slot:
                    if name in t.members:continue
                    if (self.only and name not in self.owned) or (not self.anyone and self.hero in slot):
                        label(sub,'可替换  '+name,DIM,13).pack(side='right',padx=5)
                    else:
                        ui.Action(sub,'换成 '+name,lambda name=name:swap_to(name),'sun',10,28,13).pack(side='right',padx=3)
            # Repeat entries for return swaps. The original skill text remains available on every size.
            moves=[db.names(x) for x in t.tip.split(' → ')]
            if len(moves)>1 and all(names and names[0] in t.members for names in moves):
                path=tk.Canvas(sub,width=1,height=31,bg=PANEL,bd=0,highlightthickness=0)
                self.order_icons=path
                path.pack(side='left',fill='x',expand=True,padx=(4,7))
                def draw_path(e):
                    path.delete('all');path.pictures=[]
                    gap=min(50,(e.width-30)//(len(moves)-1))
                    if gap<34:return
                    start=e.width-16-gap*(len(moves)-1)
                    if start>=74:path.create_text(start-24,15,text='切人顺序',font=font(12,True),fill=MINT,anchor='e')
                    for i,(name,*_) in enumerate(moves):
                        x=start+i*gap
                        if i:path.create_line(x-gap+14,15,x-14,15,fill=MINT,width=1.5,arrow='last',arrowshape=(5,6,3))
                        art.draw(path,x,15,name,27)
                path.bind('<Configure>',draw_path)
            fields=block(f);fields.pack(fill='both',expand=True,padx=3,pady=(3,0))
            banner=block(fields,ui.MIST)
            label(banner,'反应要点',MINT,14,True).pack(side='left',padx=(11,13),pady=9)
            label(banner,winter.INTRO[t.route],TEXT,13,wraplength=530).pack(side='left',pady=8)
            banner.grid(row=4,column=0,columnspan=2,sticky='ew',pady=(0,4))
            fields.columnconfigure(1,weight=1)
            self.guide_labels=[]
            for i,(title,info) in enumerate([('出手顺序',t.tip),('按键说明',winter.KEYS),('装备分配',t.gear),('实战提醒',t.advice)]):
                fields.rowconfigure(i,weight=0 if i==0 else 1)
                label(fields,title,MINT if i<2 else GOLD,14,True).grid(row=i,column=0,sticky='nw',padx=(0,17),pady=3)
                item=label(fields,info,DIM if i==1 else TEXT,13 if i==1 else 14,wraplength=555)
                item.grid(row=i,column=1,sticky='new',pady=3)
                self.guide_labels.append(item)
            def reflow(event):
                if event.height<256:banner.grid_remove()
                elif not banner.winfo_manager():banner.grid()
                width=max(180,event.width-86)
                for w in self.guide_labels:
                    if w.winfo_exists() and int(w['wraplength'])!=width:w.config(wraplength=width)
            fields.bind('<Configure>',reflow)
            return
        note(f,(t.summary if self.owned else '双击左侧角色标记已有，正在展示示例阵容')+'    ·    点角色名查看养成。',WARN if t.missing else MINT,715)
        divider(f)
        label(f,'出手顺序',GOLD,15,True).pack(fill='x')
        note(f,t.tip,TEXT,675)
        if t.alternatives:
            label(f,'可替换位置',GOLD,15,True).pack(fill='x',pady=(8,0))
            note(f,t.alternatives+'。替换后按新角色技能调整。',TEXT,665)

    def context(self):
        info='养成参考 · '+db.compact(self.hero)
        if self.item:
            r=relic.review(self.item,self.hero)
            info+='\n上次单件 '+self.item['slot']+' '+self.item['main']+' '+relic.pretty(self.item)+'\n'+r['metric']+'。'+r['why']+'。'+r['next']
        return info
    def reply(self,s,context,game=False):
        result=self.stock.answer(s)
        if result:return result
        # A named question may change the conversation subject, never the item or the selected character.
        names=db.names(s)
        here=context.startswith('养成参考')
        if re.search('宝箱|机关|谜题|解谜|任务|地图|怎么走|打怪|秘境攻略',s):return ''
        lookup=db.archive_question(s) or re.search('效果|精炼|命座|技能介绍|图鉴',s)
        if not lookup and not names and not db.route_of(s) and context and not here:return ''
        if not lookup and not names and not db.route_of(s) and not here and not re.search('养成|培养|天赋|材料|配队|组队|队友|阵容|圣遗物|这件|强化|属性|词条|武器|双暴|技能|突破|怎么养|怎么练|队伍|适合谁|留不留|给谁用|能用吗|能带吗',s):return ''
        focus=self.last_name or (self.hero if self.current or here else '')
        if here and '刚才的识别结果' in s:
            focus=self.hero
            s='这件圣遗物怎么用' if self.item else '怎么培养'
        fixed=db.answer(s,focus,self.owned,self.item if not game or here else None)
        if fixed and names:
            positive,_=db.party_names(s)
            if positive:self.last_name=positive[0]
        return fixed
    def present(self,page):
        g=self.pet.game
        if not g.active or g.active!=shot.target():return
        if page!=2:self.game_notes=False;self.live_list=False;self.live_idx=0
        if page==0 and not self.item:return self.read(h=g.active)
        g.has_result=page in (0,1,2,3)
        if g.has_result:self.current=True;self.last_name=''
        g.present([(self.hero,'养成手记','')],advice=page)
    def draw_game(self,page,text,btn):
        g=self.pet.game
        n=self.hero
        b=db.BUILDS.get(n)
        def scan():self.read(h=g.active)
        def switch():
            self.pick_page=0
            self.pick_winter=False
            self.return_page=page if page in (0,1,2,3) else 1
            self.present(6)
        c=g.c;c.pictures=[]
        def section(y,title,body='',color=TEXT):
            ui.box(c,26,y+3,4,16,ui.LEAF,2)
            text(39,y,title,color,16,382,True)
            if body:text(39,y+29,body,TEXT,14,378)
        def line(y):
            c.create_line(27,y,426,y,fill=ui.RULE)
        if page==10:return self.desk.game_wishes(g,text,btn)
        if page==9:return self.desk.full_draw(g,text,btn)
        if page==8:return self.pet.bag.redraw(g,text,btn)
        if page==7:return self.desk.overlay(g,text,btn)
        if page not in (5,6):
            line(88)
            line(353)
        if page==5:
            text(26,18,'✦  正在识别装备与角色',MINT,16,350,True)
            btn(367,12,59,'收起',g.hide)
            section(115,'正在读取游戏窗口','图片在本机处理，不保存截图。\n请保持单件圣遗物详情或角色属性页可见。')
            return
        if page in (4,6) or not art.draw(c,38,25,n,38):ui.seal(c,38,25,13)
        heading='选择分析角色' if page==6 else '养成手记' if page==4 else n+'   ·   '+db.PEOPLE[n]['element']+' '+(b.role if b else '材料速查')
        text(58,14,heading,TEXT,15,235,True)
        btn(296,11,64,'聊天',g.toggle_chat)
        btn(367,11,59,'收起',g.hide)
        if page==6:
            alt=relic.review(self.item,n)['alt'] if self.item else ''
            pool=list(dict.fromkeys([*([self.item['wearer']] if self.item and self.item.get('wearer') else []),*sorted(self.owned),*filter(None,alt.split('、')),*db.ORDER]))
            if self.pick_winter:
                pool=sorted(winter.featured('至冬'),key=lambda k:k not in self.owned)
            def special():
                self.pick_page=0
                self.pick_winter=not self.pick_winter
                g.draw()
            pages=(len(pool)+23)//24
            self.pick_page%=pages
            def flip(delta):
                self.pick_page+=delta
                g.draw()
            def choose(hero):
                self.hero=hero;self.game_idx=self.team_idx=0
                self.game_winter=self.pick_winter
                self.route='';self.anyone=False;self.swap=''
                self.present(2 if self.game_winter else self.return_page)
            title='至冬配队角色' if self.pick_winter else '佩戴者、已有和适配角色优先'
            text(26,53,title+'    ·    '+str(self.pick_page+1)+' / '+str(pages),DIM,13,284)
            btn(321,47,105,'全部角色' if self.pick_winter else '至冬配队',special,self.pick_winter)
            for i,name in enumerate(pool[24*self.pick_page:24*self.pick_page+24]):
                btn(25+i%4*102,88+i//4*43,96,name,lambda name=name:choose(name),name==n)
            btn(26,365,124,'上一页',lambda:flip(-1))
            btn(161,365,124,'下一页',lambda:flip(1))
            btn(296,365,130,'返回',lambda:self.present(self.return_page))
            return
        for i,title in enumerate(['圣遗物','配装','配队','材料']):
            btn(26+102*i,53,95,title,lambda i=i:self.present(i),i==page)
        if page==0:
            item=self.item
            report=relic.review(item,n)
            main=item['main'].rstrip('%')+' '+item['main_value']
            title=(item['name'] or item['group'] or item['slot'] or '圣遗物')+'   +'+(item['level'] or '?')
            ui.box(c,25,98,402,67,ui.WASH.get(db.PEOPLE[n]['element'],'#edf5fc'),16)
            offset=53 if art.draw(c,56,132,(item.get('group') or '')+'/'+item['slot'],56) else 0
            text(38+offset,105,title,GOLD,16,275-offset,True)
            text(38+offset,135,item['slot']+'    '+(main.strip() or '主词条待确认'),TEXT,13,270-offset)
            c.create_line(319,110,319,153,fill='#cedee8')
            import relic_board
            rank,ink,bg=relic_board.grade(report['total'])
            ui.box(c,388,106,34,19,bg,6)
            c.create_text(405,115,text=rank,font=('Consolas',-13,'bold'),fill=ink)
            c.create_text(355,121,text=report['score'],fill='#203344',font=font(15 if report['issues'] else 21,True))
            c.create_text(371,147,text='适配分 / 100',fill='#78582b',font=font(12))
            for i,(k,value) in enumerate(item['subs']):
                x=26+(i%2)*204;y=172+i//2*29
                hit=k in report['hits'] and not report['issues']
                ui.box(c,x,y,196,25,'#e6effb' if hit else '#f5f6f8',8)
                text(x+10,y+3,db.short(k).rstrip('%'),'#20577b' if hit else DIM,13,80)
                count=item.get('upgrades',{}).get(k)
                if count:
                    ui.box(c,x+87,y+4,18,17,'#285775' if hit else '#75818d',5)
                    c.create_text(x+96,y+12,text=str(count),fill='white',font=font(12,True))
                c.create_text(x+185,y+12,text='+'+relic.value(k,value),fill=MINT if hit else TEXT,font=font(14,True),anchor='e')
            if not item['subs']:text(28,183,'未读到副词条，请核对详情。',WARN,14)
            advice=report['verdict']+('  ·  双暴 '+report['cv'] if report['total'] is not None else '')
            text(27,232,advice,WARN if report['issues'] else MINT,16,195,True)
            wearer=item['wearer']
            what=('已装备  '+wearer if wearer else '未读到佩戴者') if not wearer or wearer==n else '按 '+n+' 分析'
            c.create_text(425,244,text=what,fill=DIM,font=font(12),anchor='e')
            body=text(27,260,report['why']+'\n'+report['next'],TEXT,13,400)
            if c.bbox(body)[3]>325:c.itemconfig(body,font=font(12))
            if report['alt'] and c.bbox(body)[3]<=330:text(27,330,'也可比较   '+report['alt'],DIM,12,399)
        elif page==1 and b:
            section(100,b.sets)
            for i,key in enumerate(b.weapon.split('/')):
                art.draw(c,406-i*37,246,key.strip(),36)
            for i,(key,options) in enumerate([('时之沙',b.sands),('空之杯',b.goblet),('理之冠',b.crown)]):
                x=26+136*i
                ui.box(c,x,132,129,57,ui.MIST,10)
                mainset=re.split('[/+]',b.sets)[0]
                art.draw(c,x+106,149,mainset+'/'+key,33)
                text(x+10,139,key,DIM,12,110)
                text(x+10,160,db.brief(options),MINT,14,116,True)
            text(27,198,'副词条    '+b.priority,TEXT,14,395)
            line(227)
            section(238,'天赋    '+b.talents,'武器    '+b.weapon+'\n'+b.tip)
        elif page in (1,3):
            a,t,d=db.requirements(n)
            section(106,'角色突破',a[4:])
            line(175)
            section(190,'高阶天赋',t[4:]+'\n'+d,MINT)
            text(26,308,('暂未收录专属配装。' if not b else '')+'桌面打开「养成配队」可按阶段、等级计算用量。',DIM,13,400)
        elif page==2:
            def history():
                self.live_list=not self.live_list
                self.live_idx=0
                self.game_notes=False
                g.draw()
            if self.live_list:
                rows=archive_data.find([n])
                count=max(1,(len(rows)+3)//4)
                self.live_idx%=count
                section(99,'深渊实战库  ·  '+archive_data.PERIOD)
                text(357,103,f'{self.live_idx+1} / {count}',DIM,13,70)
                for j,rec in enumerate(rows[self.live_idx*4:self.live_idx*4+4]):
                    y=130+49*j
                    for jn,name in enumerate(rec.names):art.draw(c,40+jn*30,y+18,name,30)
                    text(151,y,' / '.join(rec.names),TEXT,12,278,True)
                    text(151,y+21,rec.stats,MINT,12,278)
                if not rows:text(30,150,'本期公开榜单未收录该角色的四人队。',DIM,14,385)
                text(28,330,'YSHelper  ·  '+archive_data.DAY+'  ·  旅行者未区分元素',DIM,12,397)
                def flip(step):
                    self.live_idx+=step
                    g.draw()
                btn(26,365,125,'回到攻略',history,True)
                btn(160,365,125,'上一页',lambda:flip(-1))
                btn(295,365,131,'下一页',lambda:flip(1))
                return
            choices=db.teams([n],self.owned,route='至冬' if self.game_winter else '')
            if choices:
                self.game_idx%=len(choices)
                team=choices[self.game_idx]
                section(100,team.title)
                c.create_text(425,112,text=f'{self.game_idx+1} / {len(choices)}',font=font(13,True),fill=DIM,anchor='e')
                if self.game_winter:
                    def show_all():
                        self.game_winter=False
                        self.game_idx=0
                        self.game_notes=False
                        g.draw()
                    if len(choices)==1:btn(295,365,131,'全部队伍',show_all)
                if team.route:
                    def notes():
                        self.game_notes=not self.game_notes
                        g.draw()
                    btn(280,95,85,'看手法' if self.game_notes else '看配装',notes,self.game_notes)
                for i,name in enumerate(team.members):
                    x=26+i*102;el=db.PEOPLE[name]['element']
                    ui.box(c,x,130,95,61,ui.WASH[el],10)
                    art.draw(c,x+17,149,name,34)
                    c.create_text(x+63,149,text=name,font=font(11 if len(name)>4 else 13,True),fill=ELEMENTS[el])
                    role=team.role(name)
                    c.create_text(x+47,177,text=role,font=font(12),fill=DIM)
                if team.route and self.game_notes:
                    section(197,'装备分配',team.gear)
                    section(272,'实战提醒',team.advice,MINT)
                else:
                    section(201,'出手顺序',team.tip)
                    if team.route:
                        text(27,277,winter.KEYS,DIM,13,399)
                        if team.alternatives:text(27,301,team.alternatives,MINT,13,399)
                    else:text(27,276,team.alternatives,DIM,13,399)
                    text(27,325,team.summary if self.owned else '在桌面双击标记已有角色，优先展示能凑齐的队伍。',WARN if team.missing else DIM,13,399)
                def advance():
                    self.game_notes=False
                    self.game_idx+=1
                    self.present(2)
                if len(choices)>1:btn(295,365,131,'下一队',advance,True)
            else:section(115,'该角色暂无收录队伍','可以换一名核心角色，或按 F9 输入角色名询问。')
        else:
            section(110,'没有读到清晰的详情',self.error,WARN)
            section(221,'也可以直接选角色','点下方「换角色」查看配装、材料和配队，或在聊天框里问「胡桃怎么配队」。',MINT)
        if page==2:btn(26,365,125,'实战库',history,True)
        elif page==0 and getattr(self,'from_panel',False):btn(26,365,125,'返回展柜',self.desk.return_panel,True)
        else:btn(26,365,125,'重新识别',scan,True)
        btn(160,365,125,'换角色',switch)
        if page!=2 or (len(choices)<2 and not self.game_winter):btn(295,365,131,'识图寻宝 F8',g.request)
