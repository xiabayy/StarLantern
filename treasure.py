from chart import Chart,Index
import nearby,time
import regions
import tkinter as tk
from tkinter import ttk,messagebox
import math,json,sqlite3,threading,queue,urllib.request as net
from guidebook import GuideService
from guideview import GuideCard,W,H
from pathlib import Path
from atlas_data import make
from core import norm
import daylight as ui
from daylight import BG,PAPER as PANEL,INK as TXT,GOLD,TEAL as MINT,DIM
SPECIAL={
'2-2118':('从骑士团大楼附近往上看。','爬到西风骑士团的屋顶，在屋面找宝箱，靠近后即可打开。'),
'2-2119':('把视线移到建筑顶部。','沿着建筑外侧向上攀爬，检查标记处的最高点，到达后直接开箱。'),
'2-11570':('看看城墙一带有没有发亮的起点。','走上发光点启动计时，连续穿过 19 个风圈。沿墙控制步幅，完成后领取华丽宝箱。'),
'2-2043':('留意标记周围可直接互动的箱子。','到达标记位置后直接开箱，无需先启动机关。'),
'2-2044':('沿城墙的方向探索。','登上城墙，沿墙顶走到标记位置即可开箱。')}
TIPS={
 '指引仙灵':'靠近仙灵并跟随它回到仙灵庭。若只看到空庭，可用元素视野观察指向。',
 '温暖仙灵':'跟随暖色仙灵，注意途中严寒值。多座空庭时检查周围是否还有仙灵。',
 '限时挑战':'先查看挑战要求和终点方向，再启动计时。失败后可按原路线重试。',
 '元素方碑':'备好对应元素，先找周围图案或数量提示，再按现场顺序激活。',
 '火炬机关':'找齐周围火炬，用火元素点燃。部分机关需要按特定顺序或只点亮其中几座。',
 '挖掘宝箱':'靠近目标地面，沿周边缓慢移动，寻找「挖掘」交互。',
 '压力机关':'站上踏板观察亮度。需要持续压住时，可尝试放置岩造物。',
 '巨型碎石':'检查附近可破坏的裂纹岩壁，用大剑或岩元素攻击后查看内部。',
 '蓬蓬果':'触碰植株，等果实升空后用弓箭逐一击破。',
 '雷灵':'靠近后盯住移动方向，逐段跟到终点。留意垂直落差。',
 '雷霆探针':'携带雷元素或雷种子引导指针，使其与底座方向对齐。',
 '机关立方':'先记录敲击一块时哪些方块联动，再尝试统一图案方向或亮面数量。',
 '首杀敌人':'检查附近守卫或特殊敌人，首次击败后留意奖励。',
 '古代坚冰':'击碎并拾取深赤之石，趁效果仍在时攻击坚冰。',
 '直接获取':'检查落点周围的建筑、坡面和高低差。若未找到，先确认楼层及是否已经开过。',
 '风车机关':'用风元素攻击风车，观察风场或出现的新路线。',
 '漂浮的风史莱姆':'抬头查看周围路径，用弓箭击破漂浮目标。',
 '被束缚的宝箱':'检查缠绕物和周围机关，先解除束缚再尝试开箱。'}
def direction(dx,dy):
    if abs(dx)+abs(dy)<2:return '附近'
    return ('东','东南','南','西南','西','西北','北','东北')[round(math.atan2(dy,dx)*4/math.pi)%8]+'侧'
def update():
    def read(key):
        if '..' in key or not all(c.isalnum() or c in '/-' for c in key):raise ValueError
        with net.urlopen('https://raw.githubusercontent.com/kxxoling/genshin-map-data/main/data/'+key+'.json',timeout=20) as f:return json.load(f)
    return make(read)
class Atlas:
    def __init__(self,root,folder,pick):
        self.folder=folder
        self.db=sqlite3.connect(folder/'treasure.db')
        self.db.execute('create table if not exists collected(id text primary key)')
        self.db.execute('create table if not exists notes(id text primary key, data text)')
        self.done={k for k, in self.db.execute('select id from collected')}
        self.events=queue.Queue()
        self.cache={}
        self.sel=None
        self.center=None
        self.level=1
        self.zoom=1.05
        self.fix=self.last_fix=None
        self.last_key=None
        self.boxes_only=tk.BooleanVar(value=False)
        self.selection=None
        self.pending_position=False
        self.last_time=None
        self.all_layers=tk.BooleanVar(value=False)
        self.w=w=tk.Toplevel(root)
        w.withdraw()
        w.title('星灯  ·  宝箱手记')
        w.configure(bg=BG)
        w.geometry(f'{min(1210,w.winfo_screenwidth()-30)}x{min(890,w.winfo_screenheight()-72)}+12+14')
        w.minsize(920,650)
        w.protocol('WM_DELETE_WINDOW',w.withdraw)
        self.font=('Microsoft YaHei UI',-14)
        def band(parent):
            f=tk.Frame(parent,bg=BG)
            f.pack(fill='x',padx=15,pady=4)
            return f
        def text(f,s,color=TXT,size=14):
            a=tk.Label(f,text=s,font=('Microsoft YaHei UI',-size),bg=BG,fg=color)
            a.pack(side='left',padx=(0,9))
            return a
        def btn(f,s,fn,on=False):
            b=ui.Action(f,s,fn,('sun' if s in ('识图寻宝   F8','图文攻略','搜索') else 'selected') if on else 'ghost',pad=11,height=34,size=13)
            b.pack(side='left',padx=(0,6))
            return b
        top=band(w)
        logo=tk.Canvas(top,width=44,height=45,bd=0,highlightthickness=0,bg=BG)
        logo.pack(side='left')
        import folio
        folio.icon(logo,'map',19,22,34)
        text(top,'宝箱地图   ',TXT,21).config(font=('STKaiti',-23,'bold'))
        self.stats=text(top,'',MINT)
        self.wide=False
        self.layout_btn=btn(top,'展开地图',self.toggle_layout,True)
        w.bind('<F11>',lambda e:self.toggle_layout())
        self.up=btn(top,'更新点位',self.refresh)
        def choose_view():
            if self.wide:self.toggle_layout()
            pick()
        btn(top,'识图寻宝   F8',choose_view,True)
        btn(top,'数据说明',self.about)
        self.pin=tk.BooleanVar()
        tk.Checkbutton(top,text='置顶',variable=self.pin,bg=BG,fg=TXT,selectcolor=PANEL,command=lambda:w.attributes('-topmost',self.pin.get())).pack(side='right')
        ui.configure(w)
        bar=band(w)
        def combo(width):
            a=ttk.Combobox(bar,width=width,state='readonly',font=self.font)
            a.pack(side='left',padx=(0,6))
            a.bind('<<ComboboxSelected>>',self.filter)
            return a
        self.area=combo(15)
        self.kind=combo(14)
        self.status=combo(8)
        self.status['values']=('全部状态','未收集','已收集')
        self.status.current(0)
        self.query=tk.StringVar()
        ent=tk.Entry(bar,textvariable=self.query,width=19,font=self.font,bg=PANEL,fg=TXT,insertbackground=MINT,relief='flat',bd=0,highlightthickness=1,highlightcolor=MINT,highlightbackground=ui.EDGE)
        ent.pack(side='left',ipady=6,padx=(0,6),expand=True,fill='x')
        ent.bind('<Return>',self.filter)
        btn(bar,'搜索',self.filter,True)
        btn(bar,'重置',self.reset)
        self.ai=text(band(w),'F8 识别小地图。青色圆点是你的位置，金色标志是目标。',MINT,13)
        self.notice=text(band(w),'',DIM,12)
        
        main=self.main=tk.Frame(w,bg=BG)
        main.pack(fill='both',expand=True,padx=15,pady=(0,12))
        left=self.left=tk.Frame(main,bg=PANEL,width=298)
        left.pack(side='left',fill='y')
        left.pack_propagate(False)
        self.foot=tk.Label(left,font=('Microsoft YaHei UI',-14,'bold'),bg=ui.MINT,fg=MINT,anchor='w',padx=14,pady=10)
        self.foot.pack(fill='x')
        self.list=Index(left,self)
        self.list.pack(fill='both',expand=True)
        right=self.right=tk.Frame(main,bg=BG)
        right.pack(side='left',fill='both',expand=True,padx=(12,0))
        bar2=band(right)
        btn(bar2,'−',lambda:self.scale(.77))
        btn(bar2,'＋',lambda:self.scale(1.3))
        btn(bar2,'回到目标',self.recenter)
        btn(bar2,'点位周边',self.near)
        self.position_btn=btn(bar2,'上次定位',self.go_player,True)
        self.position_btn.configure(state='disabled')
        self.layer_btn=tk.Checkbutton(bar2,text='显示其他层',variable=self.all_layers,command=self.draw,bg=BG,fg=TXT,font=('Microsoft YaHei UI',-12),selectcolor=PANEL,activebackground=BG,activeforeground=MINT)
        self.layer_btn.pack(side='left')
        self.box_btn=tk.Checkbutton(bar2,text='只找箱子',variable=self.boxes_only,command=self.render,bg=BG,fg=TXT,font=('Microsoft YaHei UI',-12),selectcolor=PANEL,activebackground=BG,activeforeground=MINT)
        self.floor_btn=btn(bar2,'换层',self.switch_floor)
        self.floor_btn.pack_forget()
        self.legend=text(bar2,'  ◆ 传送点    ✦ 解谜    ✓ 已收集',DIM,12)
        self.c=tk.Canvas(right,bg=ui.MIST,height=50,highlightthickness=1,highlightbackground=ui.EDGE)
        self.c.pack(fill='both',expand=True,pady=(4,4))
        self.chart=Chart(self,self.c)
        row=band(right)
        self.head=text(row,'',GOLD,16)
        self.mark=btn(row,'标记已收集',self.toggle,True)
        btn(row,'下一条',self.next)
        self.quick_pic=btn(row,'图文攻略',self.openpic,True)
        self.quick_pic.pack_forget()
        self.quick_dist=text(row,'',MINT,14)
        self.quick_dist.pack_forget()
        row=self.tipbar=band(right)
        btn(row,'方向',lambda:self.show(1))
        btn(row,'机制提示',lambda:self.show(2))
        btn(row,'查看解法',lambda:self.show(3))
        self.pic=btn(row,'图文攻略',self.openpic,True)
        self.service=GuideService(root,folder)
        self.guide_canvas=tk.Canvas(right,bg=BG,bd=0,highlightthickness=0)
        self.field=GuideCard(self.guide_canvas,self.service,self.guide_layout,self.close_guide,self.next_guide,self.toggle)
        self.guide_canvas.bind('<Button-3>',lambda e:self.close_guide())
        w.bind('<Escape>',lambda e:self.close_guide())
        w.bind('<Unmap>',lambda e:self.close_guide() if e.widget==w else None,add='+')
        self.body=tk.Text(right,height=4,wrap='char',font=self.font,bg=PANEL,fg=TXT,relief='flat',padx=10,pady=6,spacing2=4)
        scroll2=self.scroll2=ttk.Scrollbar(right,command=self.body.yview)
        scroll2.pack(side='right',fill='y')
        self.body.configure(yscrollcommand=scroll2.set)
        self.body.pack(fill='x')
        self.file=folder/'atlas.json'
        self.install(json.loads((self.file if self.file.exists() else Path('atlas.json')).read_bytes()))
        w.after(180,self.poll)
        self.toggle_layout()
    def toggle_layout(self):
        self.close_guide()
        self.wide=not self.wide
        self.layout_btn.config(text='显示列表' if self.wide else '展开地图')
        if self.wide:
            for widget in (self.left,self.body,self.scroll2,self.tipbar,self.ai.master):
                widget.pack_forget()
            self.quick_pic.pack(side='left',padx=(0,9))
            self.quick_dist.pack(side='left')
            self.right.pack_configure(padx=0)
        else:
            self.quick_pic.pack_forget()
            self.quick_dist.pack_forget()
            self.ai.master.pack(before=self.notice.master,fill='x',padx=15,pady=4)
            self.left.pack(before=self.right,side='left',fill='y')
            self.right.pack_configure(padx=(12,0))
            self.tipbar.pack(fill='x',padx=15,pady=4)
            self.scroll2.pack(side='right',fill='y')
            self.body.pack(fill='x')
        self.chart.schedule()
    def install(self,data):
        self.rows=data['rows']
        if data.get('rewardSchema',0)<2:
            # Older on-disk snapshots can be richer than the embedded database.
            # Enrich only compatible records in memory. Never overwrite a user file.
            packaged=json.loads(Path('atlas.json').read_bytes())
            known={p['key']:p for p in packaged['rows']}
            for p in self.rows:
                match=known.get(p['key'])
                if match and p['kind']==match['kind'] and not p.get('loot'):
                    p['loot']=match.get('loot',[])
        self.names=data['names']
        self.anchors=data['anchors']
        self.version=data['version']
        self.area['values']=['全部地区']+list(dict.fromkeys(['蒙德','璃月','稻妻','须弥','枫丹','纳塔']+[p['area'] for p in self.rows]))
        self.kind['values']=['全部类型','仅有现场图','地下','水下','普通的宝箱','精致的宝箱','珍贵的宝箱','华丽的宝箱','奇馈宝箱','解谜要素']+sorted({p['kind'] for p in self.rows if p['kind'] not in ('普通的宝箱','精致的宝箱','华丽的宝箱','珍贵的宝箱','奇馈宝箱')})
        self.reset()
    def about(self):
        messagebox.showinfo('数据说明',f'米哈游互动地图 · 社区快照 {self.version}\ngithub.com/kxxoling/genshin-map-data\n\n统计露天宝箱与解谜宝箱分类的点位。部分机关不产箱或对应多箱，无法换算成游戏探索度。\n底图和楼层图从米游社按需加载并在本机缓存。F8 支持提瓦特地表及六张独立地图。小地图可能同时显示多个楼层，点「换层」在原位置核对。重按 F8 恢复自动识别。距离是平面估算，无法检查角色高度或账号实际开箱状态。\n\n图文攻略按地图与点位编号查询米游社，只请求点位说明和配图，不上传游戏截图。配图在本地缓存，点刷新可重新查询。更新从 GitHub 读取公开数据。',parent=self.w)
    @property
    def player_mode(self):
        return bool(self.fix and self.center and self.center[3]=='截图小地图')
    def remember_fix(self,fix):
        self.last_key=None
        self.last_fix=dict(fix)
        self.last_time=time.monotonic()
        self.pending_position=True
        self.position_btn.config(state='normal')
    def go_player(self):
        if not self.last_fix:return
        self.pending_position=False
        if self.wide:self.toggle_layout()
        self.fix=dict(self.last_fix)
        result=nearby.search(self,self.fix,boxes_only=self.boxes_only.get())
        self.fix=nearby.suggest_floor(self,self.fix,result,boxes_only=self.boxes_only.get())
        self.status.current(1)
        self.zoom=2.25
        self.all_layers.set(False)
        status='手选楼层' if self.fix.get('manual') else ('双帧已复核' if self.fix.get('verified') else '截图估计')
        self.ai.config(text='✧  '+regions.title(self.fix)+'    ·    '+status+'    ·    青色为角色，金色为目标。按 F8 更新。')
        self.locate(self.fix['mid'],self.fix['x'],self.fix['y'],'截图小地图',self.last_key)
    def open(self):
        import shot
        if shot.target():return
        if self.pending_position:
            self.pending_position=False
            if time.monotonic()-self.last_time<120:return self.go_player()
        self.w.deiconify()
        self.w.lift()
        self.w.after(75,self.chart.schedule)
    def reset(self):
        self.pending_position=False
        self.all_layers.set(False)
        self.boxes_only.set(False)
        self.zoom=1.05
        self.ai.config(text='F8 识别小地图。青色圆点是你的位置，金色标志是目标。')
        for x in (self.area,self.kind,self.status):x.current(0)
        self.query.set('')
        self.filter()
    def filter(self,*a):
        if not a or a[0].widget not in (self.status,self.kind):self.center=None
        self.render()
    def sync_filter(self):
        if self.field.active:return
        toggle=self.box_btn if self.player_mode else self.layer_btn
        other=self.layer_btn if self.player_mode else self.box_btn
        other.pack_forget()
        self.legend.pack_forget()
        self.floor_btn.pack_forget()
        toggle.pack(side='left')
        if self.player_mode:
            choices=regions.options(self.fix)
            if len(choices)>1:
                index=choices.index(regions.floor_id(self.fix))+1
                hint='suggested_floor' in self.fix and not self.fix.get('manual')
                self.floor_btn.configure(text='换层看近点' if hint else f'换层 {index}/{len(choices)}')
                self.floor_btn.pack(side='left',padx=(0,5))
        self.legend.pack(side='left',padx=(0,9))
    def switch_floor(self):
        if not self.player_mode or self.field.active:return
        self.fix=regions.cycle(self.fix)
        self.ai.config(text='✧  '+regions.layer_caption(self.fix)+'    ·    同一截图坐标，按 F8 重新识别。')
        self.render()
    def render(self,idx=0,selected=None):
        region,k,st=self.area.get(),self.kind.get(),self.status.current()
        q=norm(self.query.get())
        import nearby
        player=self.player_mode
        self.sync_filter()
        reach=60 if self.center and self.center[3].startswith('#') else 350
        if not player:self.ai.config(text='F8 识别小地图。青色圆点是你的位置，金色标志是目标。')
        rows=[]
        for p in self.rows:
            if player and p['mid']!=self.fix['mid']:continue
            if region!='全部地区' and p['area']!=region:continue
            if k!='全部类型' and k not in (p['method'],p['kind'],*p['loot']) and not (k=='仅有现场图' and p['img'] or k in ('地下','水下') and k in p['layer']):continue
            if q and q not in norm(' '.join([p['area'],p['place'],p['parent'],p['floor'],p['kind'],p['key'],p['method'],*p['loot'],*p['features']])):continue
            if self.center and not player and (self.center[0]!=p['mid'] or math.hypot(p['x']-self.center[1],p['y']-self.center[2])>reach):continue
            rows.append(p)
        n=sum(p['key'] in self.done for p in rows)
        self.view=[p for p in rows if not st or (p['key'] in self.done)==(st==2)]
        if player:
            pin={'key':selected} if selected else None
            self.selection=nearby.select(self.fix,self.view,boxes_only=self.boxes_only.get(),pin=pin)
            self.view=self.selection.rows
            self.stats.config(text=f'本次显示 {len(self.view)} 个点位    ·    全库 {len(self.rows)} 点')
            if selected:idx=next((i for i,p in enumerate(self.view) if p['key']==selected),0)
            reason='只找箱子，已排除解谜起点。' if self.boxes_only.get() else '含解谜奖励。箭头指向机关位置，完成后再找宝箱。'
            if not self.view:message='本层没有符合条件的点位，请核对筛选和本机收集标记。'
            elif self.selection.remote:message='180 米内无匹配点位。只显示最近的远处参考，按平面距离估算。'
            else:message=self.selection.caption+'  ·  '+reason
            self.notice.config(text=message+'  点击重置退出。')
            self.zoom=min(2.25,170/self.selection.reach)
        else:
            self.selection=None
            self.stats.config(text=f'当前范围  {n} / {len(rows)} 已标记    ·    全库 {len(self.rows)} 点')
            if self.center:
                _,x,y,name=self.center
                self.view.sort(key=lambda p:((p['x']-x)**2+(p['y']-y)**2,p['key']))
                self.notice.config(text=f'以「{name}」为中心，列出 {reach} 地图单位内的点位。这里不是角色位置。点击重置退出。')
            else:
                self.view.sort(key=lambda p:(p['area']!='蒙德',p['area'],p['place']!='蒙德城',p['place'],p['kind']))
                self.notice.config(text='米游社底图    /    拖动地图，滚轮缩放。放大查看密集点位。')
        self.jump(min(idx,len(self.view)-1))
    def jump(self,i):
        self.list.selection_clear(0,'end')
        if i>=0:
            self.list.selection_set(i)
            self.list.see(i)
        self.select()
    def select(self,*a):
        ix=self.list.curselection()
        self.sel=self.view[ix[0]] if ix else None
        if self.field.active and self.field.p!=self.sel:self.close_guide()
        self.foot.config(text=f'探索点位      {len(self.view):,}  项')
        self.chart.center()
        self.show(1)
    def next(self):
        if self.sel:self.jump((self.list.curselection()[0]+1)%len(self.view))
    def scale(self,f):self.chart.scale(f)
    def draw(self):self.chart.schedule()
    def recenter(self):
        if self.player_mode:self.zoom=min(2.25,170/self.selection.reach)
        self.chart.center()
    def near(self):
        if self.player_mode:return self.go_player()
        p=self.sel
        if not p:return
        self.zoom=1.65
        self.locate(p['mid'],p['x'],p['y'],'#'+p['key'])
    def locate(self,mid,x,y,name,selected=None):
        self.pending_position=False
        self.area.current(0)
        self.kind.current(0)
        self.query.set('')
        self.center=(mid,x,y,name)
        self.render(selected=selected)
        self.open()
    def set_collected(self,k,done):
        if done==(k in self.done):return
        with self.db:
            if done:self.db.execute('insert or ignore into collected values (?)',(k,))
            else:self.db.execute('delete from collected where id=?',(k,))
        if done:self.done.add(k)
        else:self.done.discard(k)
        self.render()
    def toggle(self):
        if not self.sel:return
        i=self.list.curselection()[0]
        k=self.sel['key']
        self.close_guide()
        self.set_collected(k,k not in self.done)
        self.jump(min(i,len(self.view)-1))
    def note(self):
        k=self.sel['key']
        cached=self.service.recent.get(k)
        if cached and cached.text:return {'content':cached.text,'img':cached.url}
        if k not in self.cache:
            row=self.db.execute('select data from notes where id=?',(k,)).fetchone()
            self.cache[k]=json.loads(row[0]) if row else {}
        return self.cache[k]
    def guide_layout(self,large):
        c=self.guide_canvas
        w,h=W,H
        if large:
            w=max(W,min(1040,c.master.winfo_width()-6))
            h=max(H,min(720,c.master.winfo_height()-4))
        if not large:
            self.c.pack_configure(padx=(0,W+7) if c.master.winfo_width()>705 else 0)
            self.box_btn.pack_forget()
            self.layer_btn.pack_forget()
            self.legend.pack_forget()
        c.place(relx=1,x=-2,y=0,width=w,height=h,anchor='ne')
        c.tk.call('raise',c._w)
        return w,h
    def close_guide(self):
        if not self.field.active:return
        self.c.pack_configure(padx=0)
        self.field.dispose()
        self.sync_filter()
        self.guide_canvas.place_forget()
    def openpic(self):
        if self.sel:
            self.chart.center()
            self.field.open(self.sel,self.sel['key'] in self.done)
    def next_guide(self):
        self.next()
        self.openpic()
    def show(self,level):
        self.level=level
        p=self.sel
        self.body.config(state='normal')
        self.body.delete('1.0','end')
        self.head.config(text='附近没有符合条件的宝箱' if self.player_mode else '无匹配点位')
        self.mark.config(state='normal' if p else 'disabled')
        self.pic.config(state='disabled')
        self.quick_pic.config(state='normal' if p else 'disabled')
        self.quick_dist.config(text=(f'距角色约 {nearby.distance(self.fix,p):.0f} 米  ·  '+nearby.bearing(self.fix,p)[0]) if p and self.player_mode else '滚轮缩放  ·  拖动平移  ·  F11 切换视图')
        self.mark.config(text='标记已收集')
        if not p:
            self.body.insert('end','本层暂无匹配的宝箱。可换个位置再识图，或重置筛选。' if self.player_mode else '换一个地点或点击重置，查看全部记录。')
        else:
            note=self.note()
            self.pic.config(state='normal')
            self.head.config(text=f"{p['place'][:9]}  ·  {nearby.label(p)[:16]}   #{p['key']}")
            self.mark.config(text='撤销收集' if p['key'] in self.done else '标记已收集')
            near=min((a for a in self.anchors if a[0]==p['mid']),key=lambda a:(a[1]-p['x'])**2+(a[2]-p['y'])**2,default=None)
            lines=[f"{p['area']}  /  {p['parent']}  /  {p['place']}附近    {p['floor'] or p['layer']}"]
            if self.player_mode:lines.append('距截图位置平面约 %.0f 米    ·    '%nearby.distance(self.fix,p)+nearby.bearing(self.fix,p)[0])
            if not nearby.direct(p) and nearby.reward(p):lines.append('到达后完成解谜，奖励标注为'+'、'.join(p['loot'])+'。点图文攻略看具体条件。')
            if near:
                _,x,y,t,z=near
                lines.append(f"最近{t} ({x:.0f}, {y:.0f}) 的{direction(p['x']-x,p['y']-y)}。请核对所在楼层。")
            if level>=2:
                if p['key'] in SPECIAL:lines.append(SPECIAL[p['key']][0])
                lines.append('方式 · '+p['method']+'    '+('难度 '+p['difficulty'] if p['difficulty'] else ''))
                if p['features']:lines.append('现场关键词 · '+'、'.join(p['features']))
            if level>=3:
                if p['loot']:lines.append('标注 · '+'、'.join(p['loot']))
                if note.get('content'):lines.append('米哈游地图说明 · '+note['content'])
                elif p['key'] in SPECIAL:lines.append('点位指引 · '+SPECIAL[p['key']][1])
                else:
                    tip=TIPS.get(p['method']) or ('用对应地区的地灵龛之钥解除封印。' if '地灵龛' in p['method'] else None)
                    if tip:lines.append('通用技巧 · '+tip)
                    lines.append('暂无逐点文字。点「图文攻略」查看米游社现场图与点位说明。')
            self.body.insert('end','\n'.join(lines))
        self.body.config(state='disabled')
    def run(self,key,fn):
        def worker():
            try:self.events.put((key,fn()))
            except Exception:self.events.put((key,None))
        threading.Thread(target=worker,daemon=True).start()
    def refresh(self):
        if not messagebox.askyesno('更新点位','联网下载 GitHub 地图数据并更新本地点位库？收集记录将按点位编号保留。',parent=self.w):return
        self.up.config(state='disabled',text='更新中…')
        self.run('update',update)
    def poll(self):
        self.w.after(180,self.poll)
        try:k,data=self.events.get_nowait()
        except queue.Empty:return
        if k=='update':
            self.up.config(state='normal',text='更新点位')
            if data and len(data['rows'])>=len(self.rows):
                temp=self.file.with_suffix('.tmp')
                temp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
                temp.replace(self.file)
                self.install(data)
                self.notice.config(text='更新成功 · 快照版本 '+self.version)
            else:self.notice.config(text='更新失败或数据不完整，已保留原库。')
            return
    def recognize(self,lines,kind=''):
        if self.wide:self.toggle_layout()
        self.open()
        text=norm(' '.join(lines))
        hits=[a for a in self.names if len(norm(a[1]))>=2 and norm(a[1]) in text]
        hits.sort(key=lambda a:-len(a[1]))
        if not hits and kind:
            self.reset()
            self.kind.set(kind)
            self.filter()
            self.list.selection_clear(0,'end')
            self.select()
            self.notice.config(text='仅识别到机关类型，未确定地点。请选择地区或补充地名，不要按首条记录导航。')
            return
        if not hits:
            self.query.set('')
            self.reset()
            self.list.selection_clear(0,'end')
            self.select()
            self.notice.config(text='未确认地名，请手动搜索或裁剪地图后再试。识别文字：'+' / '.join(lines)[:30])
            return
        def apply(a):
            mid,name,x,y,area,_=a
            self.status.current(0)
            self.locate(mid,x,y,name)
            if kind:
                self.kind.set(kind)
                self.render()
            self.notice.config(text=f'以「{name}」为中心列出 350 地图单位内候选。请核对机关与楼层。')
        if len(hits)==1:
            apply(hits[0])
            return
        w=tk.Toplevel(self.w)
        w.title('选择你附近的地名')
        w.configure(bg=BG)
        w.attributes('-topmost',True)
        tk.Label(w,text='地图里有多个地名，选择一个作为起点',bg=BG,fg=GOLD,font=self.font).pack(padx=16,pady=12)
        box=tk.Listbox(w,font=self.font,width=36,height=min(14,len(hits)),bg=PANEL,fg=TXT,exportselection=False)
        box.pack(padx=14)
        for a in hits:box.insert('end',a[4]+'  ·  '+a[1])
        def go(*_):
            if box.curselection():
                a=hits[box.curselection()[0]]
                w.destroy()
                apply(a)
        box.bind('<Double-1>',go)
        tk.Button(w,text='查看周围点位',command=go,bg=ui.HONEY,fg=GOLD,relief='flat',font=self.font).pack(pady=12)
