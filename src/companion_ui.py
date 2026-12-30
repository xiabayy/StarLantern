"""Desktop-only showcase and wish history. Keep their state separate from chat."""
import copy, queue, threading, time, re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from atelier import block, label, row, combo, font, note
import daylight as ui
from daylight import BG,PAPER,INK,DIM,TEAL,GOLD,CREAM,MIST,WARN
import artwork as art, growth as db, relic, showcase, wishes, wish_sync

def wipe(p):
    for w in p.winfo_children():w.destroy()

def action(p,title,fn,kind='soft',side='left'):
    b=ui.Action(p,title,fn,kind,10,32,14)
    b.pack(side=side,padx=4)
    return b

def picture(p,key,size,side='left'):
    icon=art.icon(p,key,size)
    if icon:icon.pack(side=side,padx=5)
    return icon

def metric(p,k,v,color=INK):
    cell=block(p,p['bg'])
    cell.pack(side='left',expand=True)
    label(cell,k,DIM,12).pack()
    label(cell,v,color,17,True).pack()

def bar(p):
    wrap=block(p);wrap.pack(fill='x',pady=(0,9))
    line=row(wrap,9);line.pack_configure(padx=11)
    return line

def strip(p):
    body=block(p,BG);body.pack(fill='both',expand=True)
    return body

def picker(a,title):
    return filedialog.askopenfilename(parent=a.w,title=title,filetypes=[('JSON 文件','*.json')])

class Desk:
    def __init__(self,a):
        self.a=a
        self.key=tk.StringVar(a.w)
        self.profile=None
        self.pending=False
        self.index=0
        self.refresh={}
        self.problem=''
        self.path=a.file.parent/'wishes-v1.json'
        self.locked=False
        try:self.books=wishes.load(self.path)
        except (ValueError,TypeError,AttributeError,OSError,RecursionError):
            self.books={}
            self.locked=True
        self.account=next(iter(self.books),'')
        self.pool=next(iter(self.books[self.account])) if self.books and self.books[self.account] else '301'
        self.screen=None
        self.sync_view=''
        self.sync_text=''
        self.preview=None
        self.plans={}
        self.funds={}
        self.filter='五星'
        self.page=0
    def tell(self,msg,warn=False):
        self.a.message.config(text=msg,fg=WARN if warn else DIM)
    def render(self):
        wipe(self.a.tools)
        if self.a.board_view:self.showcase(self.a.tools)
        else:self.history(self.a.tools)
    def showcase(self,p):
        import relic_sheet
        relic_sheet.attach(self,p)
    def accept(self,panel,error=''):
        self.profile=panel
        self.problem=error
        self.index=0
        if panel:self.key.set(panel['uid'])
        if self.a.board_view:self.render()
    def fetch(self,callback=None):
        if self.pending:return
        try:key=showcase.uid(self.key.get())
        except ValueError as e:self.tell(str(e),True);return
        wait=self.refresh.get(key,0)-time.monotonic()
        if wait>0:
            msg=f'请在 {int(wait)+1} 秒后重新查询。'
            if callback:callback(msg)
            else:self.tell(msg,True)
            return
        self.pending=True
        self.accept(None)
        q=queue.Queue()
        def work():
            try:q.put((showcase.query(key),''))
            except ValueError as e:q.put((None,str(e)))
            except Exception:q.put((None,'查询未成功，请稍后重试。'))
        def poll():
            try:panel,err=q.get_nowait()
            except queue.Empty:
                self.a.w.after(100,poll);return
            self.pending=False
            self.refresh[key]=time.monotonic()+(panel['ttl'] if panel else 10)
            self.accept(panel,err)
            if callback:callback(err)
        threading.Thread(target=work,daemon=True).start()
        self.a.w.after(100,poll)
    def inspect(self,h,piece=None):
        a=self.a
        a.hero=h['name'];a.team_idx=0;a.from_panel=False
        if piece:a.item=copy.deepcopy(piece)
        a.current=True;a.route='';a.swap='';a.anyone=False
        a.search.delete(0,'end');a.refresh_list()
        a.show(0 if piece else 1)
    def import_wishes(self):
        if self.locked:return
        path=picker(self.a,'选择原神 UIGF JSON，可导入多个 UID')
        if not path:return
        try:
            imported=wishes.parse(wishes.read_json(path))
            self.store_import(imported)
        except (ValueError,OSError) as e:
            self.tell(str(e) if isinstance(e,ValueError) else '文件读取失败，原记录未更改。',True)
    def store_import(self,imported):
        try:
            books,new,dup=wishes.merge(self.books,imported)
            wishes.save(self.path,books)
        except (ValueError,OSError) as e:
            self.sync_text=str(e) if isinstance(e,ValueError) else '文件读取或写入失败，原记录未更改。'
            self.tell(self.sync_text,True)
            self.draw_wishes();return
        self.preview=None
        self.sync_view=''
        self.books=books
        self.account=next(iter(imported))
        if self.pool not in imported[self.account]:self.pool=next(iter(imported[self.account]))
        for k in imported:
            for code in imported[k]:self.plans.pop((k,code),None)
        self.page=0
        if self.a.tab==6:self.render()
        self.sync_text=f'新增 {new} 抽，跳过 {dup} 条重复记录。'
        self.draw_wishes()
        if self.a.tab!=6:return
        self.tell(f'已合并 {len(imported)} 个 UID，新增 {new} 抽，跳过 {dup} 条重复记录。请核对当前保底状态。')
    def forget(self):
        k=self.account
        if not k or not messagebox.askyesno('清除本机记录',f'移除 UID {k} 的所有卡池记录？原始导入文件不受影响。',parent=self.a.w):return
        books=self.books.copy();books.pop(k)
        try:wishes.save(self.path,books)
        except OSError:self.tell('未能清除本机记录。',True);return
        self.books=books
        self.funds.pop(k,None)
        for code in wishes.POOLS:self.plans.pop((k,code),None)
        self.account=next(iter(books),'')
        self.page=0;self.render()
    def history(self,p):
        if self.sync_view:return self.sync_ui(p)
        self.tell('导入的祈愿记录按 UID 合并去重，仅保存在本机。手填预算在退出时清空。角色活动祈愿与祈愿 2 共享保底。')
        if self.locked:self.tell('本机 wishes-v1.json 无法读取，已停止写入以保护原文件。仍可使用手动预算。',True)
        line=bar(p)
        action(line,'同步祈愿',lambda:self.sync_show('start'),'sun').config(state='disabled' if self.locked else 'normal')
        action(line,'导入 UIGF',self.import_wishes).config(state='disabled' if self.locked else 'normal')
        if self.books:
            accounts=combo(line,self.books,13);accounts.set(self.account);accounts.pack(side='left',padx=4,ipady=2)
            def switch(_):
                self.account=accounts.get();self.page=0
                if self.pool not in self.books[self.account]:self.pool=next(iter(self.books[self.account]),'301')
                self.render()
            accounts.bind('<<ComboboxSelected>>',switch)
            action(line,'清除本号',self.forget,'ghost','right')
        def choose(k):
            self.pool=k;self.page=0;self.render()
        for k,(title,cap) in wishes.POOLS.items():
            action(line,title,lambda k=k:choose(k),'selected' if k==self.pool else 'tab')
        rows=self.books.get(self.account,{}).get(self.pool,{})
        data=wishes.summary(rows,self.pool)
        body=strip(p)
        right=block(body,width=358)
        right.pack(side='right',fill='y',padx=(10,0));right.pack_propagate(False)
        left=block(body);left.pack(fill='both',expand=True)
        self.timeline(left,data)
        self.planner(right,data)
    def timeline(self,p,d):
        n=d['total']
        cap=wishes.POOLS[self.pool][1]
        head=block(p,MIST);head.pack(fill='x',ipady=10)
        for k,v in [('总抽数',n),('五星',len(d['five'])),('四星',d['four']),
                    ('平均出金',f"{d['avg']:.1f} 抽" if d['avg'] else '—'),
                    ('已垫抽数',('≥ ' if not d['five'] else '')+str(d['pity']) if n and cap and not d['invalid'] else '—')]:
            metric(head,k,v,TEAL if k!='五星' else GOLD)
        if not n:
            f=block(p);f.pack(expand=True)
            import folio
            artbox=tk.Canvas(f,width=76,height=72,highlightthickness=0,bg=f['bg'])
            artbox.pack(pady=8)
            folio.icon(artbox,'wish',38,36,64)
            label(f,'这个卡池还没有记录',INK,18,True).pack(pady=4)
            label(f,'在游戏中打开祈愿历史第一页，按 Ctrl+A，再按 Ctrl+C。',DIM,14).pack(pady=(8,2))
            label(f,'复制无效时，在游戏里按 F9 → 抽卡 → 截图读页。',DIM,14).pack()
            if not self.locked:ui.Action(f,'从游戏同步',lambda:self.sync_show('start'),'selected').pack(pady=15)
            return
        f=block(p);f.pack(fill='both',expand=True,padx=14,pady=9)
        values={'五星':5,'四星':4,'全部':0}
        stars=values[self.filter]
        if stars==5:
            rows=[(t,name,5,('≥ ' if not i else '')+str(v)+' 抽',v) for i,(t,name,v) in enumerate(d['five'])]
        else:rows=[(t,name,r,str(r)+' 星',0) for t,name,r in d['rows'] if not stars or r==stars]
        rows.reverse()
        pages=max(1,(len(rows)+4)//5)
        self.page=min(self.page,pages-1)
        def set_filter(k):
            self.filter=k;self.page=0;self.render()
        def turn(step):
            self.page=max(0,min(pages-1,self.page+step));self.render()
        line=row(f,2)
        label(line,'祈愿明细',INK,17,True).pack(side='left')
        for title in reversed(values):
            action(line,title,lambda t=title:set_filter(t),'selected' if title==self.filter else 'tab','right')
        msg='记录有异常间隔，请检查缺失或重复，改用手动垫抽。' if d['invalid'] else '按记录 ID 从新到旧排列。首金仅知下限，均值不计首金。'
        label(f,msg,WARN if d['invalid'] else DIM,12).pack(anchor='w',pady=6)
        footer=row(f,0);footer.pack_configure(side='bottom')
        label(footer,f'第 {self.page+1} / {pages} 页   ·   共 {len(rows)} 条',DIM,13).pack(side='left')
        for title,step in [('下一页',1),('上一页',-1)]:
            btn=action(footer,title,lambda s=step:turn(s),'soft','right')
            if not 0<=self.page+step<pages:btn.config(state='disabled')
        if not rows:label(f,'尚无该星级记录，可切换到「全部」。',DIM,14).pack(pady=40)
        for t,name,r,badge,count in rows[5*self.page:5*self.page+5]:
            block(f,ui.RULE,height=1).pack(fill='x')
            line=row(f,1);line.pack_configure(expand=True)
            picture(line,name,39)
            label(line,name[:10],GOLD if r==5 else INK,14,True).pack(side='left',padx=3)
            label(line,badge,TEAL,14,True,width=8).pack(side='right')
            if count and cap:
                c=tk.Canvas(line,width=78,height=12,bg=PAPER,bd=0,highlightthickness=0)
                c.pack(side='right',padx=6)
                ui.box(c,0,2,78,8,MIST,4)
                ui.box(c,0,2,max(5,min(78,count/cap*78)),8,'#eaba69' if count>cap*.8 else '#58b3a3',4)
            label(line,t[:16],DIM,12).pack(side='right',padx=6)
    def planner(self,p,d):
        code=self.pool
        title,cap=wishes.POOLS[code]
        g=block(p);g.pack(fill='both',expand=True,padx=16,pady=12)
        label(g,'原石预算   /   '+title,INK,17,True).pack(anchor='w')
        if not cap:
            note(g,'新手祈愿仅统计历史，无五星保底。切换到角色活动或武器活动即可估算目标所需原石。')
            return
        default=0 if d['invalid'] else d['pity']
        state=self.plans.setdefault((self.account,code),[str(default),0])
        money=self.funds.setdefault(self.account,['0','0','0','0','0'])
        why='按记录末尾计算，请确认中间没有漏抽。' if d['five'] else '未见五星，按已知下限保守估算。'
        if not d['total'] or d['invalid']:why='请输入自上次出五星后又抽了多少次。'
        label(g,why,DIM,12).pack(anchor='w',pady=(4,6))
        fields=[]
        def field(line,k,src,i):
            cell=block(line)
            cell.pack(side='left',fill='x',expand=True,padx=(0,6))
            label(cell,k,DIM,12).pack(anchor='w')
            var=tk.StringVar(cell,src[i])
            box=ttk.Entry(cell,width=9,font=font(14),textvariable=var)
            box.pack(fill='x',ipady=2,pady=(2,0))
            box.bind('<FocusIn>',lambda _:box.select_range(0,'end'))
            def change(*_):
                src[i]=var.get();calc()
            var.trace_add('write',change)
            fields.append(var)
        line=row(g,3)
        field(line,f'已垫抽数  0–{cap-1}',state,0)
        options=['未知 / 小保底','大保底'] if code=='301' else ['命定值 0','命定值 1']
        if code!='200':
            cell=block(line);cell.pack(side='left',padx=2)
            label(cell,'角色保底' if code=='301' else '本期已定轨',DIM,12).pack(anchor='w')
            sel=combo(cell,options,14);sel.current(state[1]);sel.pack(ipady=2,pady=(2,0))
            def guarantee(_):
                state[1]=sel.current();calc()
            sel.bind('<<ComboboxSelected>>',guarantee)
        line=row(g,3)
        field(line,'现有原石',money,0)
        fate=2 if code=='200' else 1
        field(line,'相遇之缘' if fate==2 else '纠缠之缘',money,fate)
        line=row(g,3)
        field(line,'预计攒石天数',money,3)
        field(line,'每日预计原石',money,4)
        box=block(g,MIST);box.pack(fill='x',pady=(10,4))
        summary=label(box,'',TEAL,14,True);summary.pack(anchor='w',padx=12,pady=(9,2))
        big=label(box,'',GOLD,20,True);big.pack(anchor='w',padx=12,pady=2)
        detail=label(box,'',DIM,13);detail.pack(anchor='w',padx=12,pady=(1,9))
        caption={'301':'未知按小保底算。请自行确认上次五星是否歪了。','200':'常驻只计算下一金，无法保底指定角色或武器。',
            '302':'仅适用于本期已定轨武器。换池或改定轨需重新核对命定值。','500':'按本期已定轨目标计算，换期后命定值清零。'}[code]
        note(g,caption+' 每抽 160 原石，各池预算独立估算。',wrap=318)
        def calc():
            try:
                if any(not re.fullmatch('[0-9]{1,7}',v.get().strip()) for v in fields):raise ValueError('请填写非负整数，最多 7 位。')
                pity,primos,fates,days,daily=[int(v.get()) for v in fields]
                b=wishes.budget(code,pity,state[1],primos,fates,days,daily)
            except ValueError as e:
                big.config(text='');detail.config(text='');summary.config(text=str(e),fg=WARN);return
            target='目标' if code!='200' else '常驻五星'
            summary.config(text=f"预计可抽 {b['pulls']:,} 次   ·   下次五星 ≤ {b['left']} 抽",fg=TEAL)
            big.config(text=f"还差 {b['short']:,} 原石" if b['short'] else '预算充足')
            detail.config(text=f"{target}最多还需 {b['target']} 抽，折合 {b['target']*160:,} 原石")
        calc()



    def scan(self,h):
        import shot,uid_scan
        from pipeline import dispatcher
        a=self.a
        g=a.pet.game
        if self.pending or a.busy or g.waiting or h!=shot.target():return
        self.stage='scan'
        self.issue=''
        g.has_result=False
        marker=[('UID 展柜','本机识别','')]
        g.present(marker,advice=7)
        a.busy=True
        g.chat.keys.status('正在本机识别 UID')
        task=dispatcher.submit(uid_scan.capture,h)
        def done():
            if not task.done():
                a.w.after(70,done);return
            a.busy=False
            if not self.active(h,marker):
                self.stage='retry'
                return
            try:k=task.result()
            except Exception:k=None
            if not k:
                self.stage='retry'
                g.chat.keys.status('未能确认右下角 UID')
            else:
                if not self.profile or self.profile['uid']!=k:
                    self.accept(None)
                self.key.set(k)
                self.stage='confirm'
                g.chat.keys.status('UID 待确认')
            g.draw()
        a.w.after(70,done)
    def active(self,h,marker):
        import shot
        g=self.a.pet.game
        return g.items is marker and g.visible and not g.chat.visible and g.advice==7 and g.active==h==shot.target()
    def confirm(self):
        g=self.a.pet.game
        h,marker=g.active,g.items
        if self.stage!='confirm' or not self.active(h,marker) or self.pending:return
        def finish(err):
            self.stage='results' if self.profile and self.profile['heroes'] else 'failed'
            self.issue=err or '展柜没有公开的角色详情，请开启角色详情展示。'
            if self.active(h,marker):
                g.chat.keys.status('展柜已更新' if self.stage=='results' else '未能读取展柜')
                g.draw()
        if self.profile and self.profile['uid']==self.key.get() and self.refresh.get(self.key.get(),0)>time.monotonic():
            finish('');return
        self.stage='loading';g.draw()
        self.fetch(finish)
    def full(self):
        g=self.a.pet.game
        if not self.profile or not self.profile['heroes']:return self.a.scan_uid()
        if g.sheet_size()[0]<805:return self.return_panel()
        self.stage='results'
        g.has_result=False
        g.present([('UID 展柜','圣遗物','')],advice=9)
    def full_draw(self,g,text,btn):
        import relic_board
        from PIL import ImageTk
        w,h=g.sheet_size()
        if w<805 or not self.profile or not self.profile['heroes']:return self.return_panel()
        hero=self.profile['heroes'][self.index]
        image,rects=relic_board.render(hero,self.profile,w-26,h-53)
        c=g.c
        c.pictures=[ImageTk.PhotoImage(image,master=c)]
        c.create_image(13,46,image=c.pictures[0],anchor='nw')
        def turn(step):
            self.index=(self.index+step)%len(self.profile['heroes'])
            if self.a.board_view:self.render()
            g.draw()
        def inspect(piece):
            self.a.from_panel=True
            self.a.item=copy.deepcopy(piece)
            self.a.hero=hero['name']
            self.a.game_idx=self.a.team_idx=0
            self.a.anyone=self.a.game_winter=False
            self.a.route=self.a.swap=''
            self.a.search.delete(0,'end');self.a.refresh_list()
            if self.a.tab<5:self.a.show(0)
            self.a.present(0)
        def pick(e):
            for slot,(x,y,b,d) in zip(relic.SLOTS,rects):
                if x<=e.x-13<x+b and y<=e.y-46<y+d:
                    piece=hero['pieces'].get(slot)
                    if piece and piece['stars']==5 and hero['name'] in db.PEOPLE:inspect(piece)
                    return
        image_id=next(i for i in c.find_all() if c.type(i)=='image')
        g.bindings.append((image_id,c.tag_bind(image_id,'<Button-1>',pick)))
        text(28,12,'星灯    /    圣遗物鉴定       '+str(self.index+1)+' / '+str(len(self.profile['heroes'])),TEAL,15,300,True)
        for i,(title,fn) in enumerate([('上一位',lambda:turn(-1)),('下一位',lambda:turn(1)),('重新识别',self.a.scan_uid),('简版',self.return_panel),('收起',g.hide)]):
            btn(w-452+86*i,9,80,title,fn)
    def return_panel(self):
        g=self.a.pet.game
        if not self.profile or not self.profile['heroes']:return self.a.scan_uid()
        self.stage='results'
        g.has_result=False
        g.present([('UID 展柜','圣遗物','')],advice=7)
    def overlay(self,g,text,btn):
        a=self.a
        c=g.c
        ui.sparkle(c,38,24,13,'#198570')
        text(60,13,'UID 展柜    ·    Ctrl+Alt+U',TEAL,15,260,True)
        btn(364,10,62,'收起',g.hide)
        if self.stage!='results' or not self.profile or not self.profile['heroes']:
            title,hint={
                'scan':('正在读取右下角 UID','请保持游戏前台。画面只在本机处理，不会保存截图。'),
                'retry':('没有读到清晰的 UID','请确保右下角的 UID 和数字完整可见，等画面稳定后重试。也可在桌面「UID 展柜」手填。'),
                'confirm':('UID   '+self.key.get(),'请核对右下角数字。确认后仅将 UID 发给 Enka.Network 查询展柜。可在桌面手动修改。'),
                'loading':('正在查询公开展柜…','查询完成后可在这里切换角色和查看圣遗物。'),
                'failed':('暂时无法查看展柜',self.issue)
            }.get(self.stage,('请重新识别','按 Ctrl+Alt+U 读取右下角 UID。'))
            for i,slot in enumerate(relic.SLOTS):art.draw(c,87+i*70,112,'逐影猎人/'+slot,54)
            c.create_text(226,188,text=title,font=font(22,True),fill=TEAL)
            text(52,231,hint,DIM,15,350)
            if self.stage=='confirm':
                btn(54,328,142,'重新识别',a.scan_uid)
                btn(208,328,186,'确认查询',self.confirm,True)
            elif self.stage not in ('scan','loading'):btn(130,328,190,'重新识别 UID',a.scan_uid,True)
            return
        if g.sheet_size()[0]>=805:btn(281,10,76,'大图',self.full)
        heroes=self.profile['heroes']
        hero=heroes[self.index];name=hero['name']
        def turn(step):
            self.index=(self.index+step)%len(heroes)
            if a.board_view:self.render()
            g.draw()
        def detail(x):
            a.hero=name;a.item=copy.deepcopy(x);a.from_panel=True
            a.team_idx=a.game_idx=0
            a.route='';a.anyone=False;a.swap='';a.game_winter=False
            a.search.delete(0,'end');a.refresh_list()
            if a.tab<5:a.show(0)
            a.present(0)
        art.draw(c,55,80,name,54)
        text(91,54,f"{name}   Lv.{hero['level']}   {hero['cons']} 命",INK,16,290,True)
        text(91,82,hero['weapon']+'    '+hero['weapon_info'],DIM,13,320)
        text(368,56,f'{self.index+1} / {len(heroes)}',TEAL,13,60,True)
        for i,slot in enumerate(relic.SLOTS):
            x=hero['pieces'].get(slot)
            y=112+46*i
            ui.box(c,24,y,404,42,'#f1f6fb',11)
            if not x:
                text(40,y+10,slot+'    未展示',DIM,14);continue
            art.draw(c,48,y+21,x['group']+'/'+slot,38)
            text(74,y+10,slot+' +'+x['level'],INK,13,85,True)
            text(160,y+10,db.short(x['main']).rstrip('%')+' '+x['main_value'],DIM,13,119)
            rev=relic.review(x,name)
            import relic_board
            grade,ink,tint=relic_board.grade(rev['total'])
            text(267,y+10,rev['score'],INK,14,58,True)
            if rev['total'] is not None:
                ui.box(c,309,y+10,32,22,tint,6)
                c.create_text(325,y+21,text=grade,font=('Consolas',-13,'bold'),fill=ink)
            if name in db.PEOPLE and x['stars']==5:
                btn(344,y+6,75,'鉴定',lambda x=x:detail(x))
        text(31,343,'适配分满分 100    ·    桌面展柜可看全套词条',DIM,12,385)
        btn(26,367,125,'重新识别',a.scan_uid)
        if len(heroes)>1:
            btn(160,367,125,'上一位',lambda:turn(-1))
            btn(295,367,131,'下一位',lambda:turn(1),True)



    def open_game_wishes(self):
        self.a.pet.game.present([('抽卡分析','祈愿记录','')],advice=10)
    def draw_wishes(self):
        g=self.a.pet.game
        if g.visible and g.advice==10 and not g.chat.visible:g.draw()
    def game_wishes(self,g,text,btn):
        text(26,13,'抽卡分析   /   祈愿记录',TEAL,16,250,True)
        btn(285,9,68,'聊天',g.toggle_chat)
        btn(360,9,68,'收起',g.hide)
        if self.locked:
            text(29,105,'本地记录损坏，已暂停写入。请先核对桌面抽卡记录。',WARN,15,387)
            return
        if self.sync_view=='running':
            text(30,115,'正在同步祈愿记录',TEAL,19,375,True)
            text(30,164,self.sync_text,INK,14,375)
            btn(120,348,208,'取消同步',self.sync_stop.set)
            return
        if self.screen and self.sync_view in ('','start'):return self.screen.paint(text,btn)
        preview=self.preview if self.sync_view=='preview' else None
        uid=next(iter(preview)) if preview else self.account
        pools=preview[uid] if preview else self.books.get(uid,{})
        text(28,56,('待确认' if preview else '本机记录')+('    ·    截图记录' if uid=='截图记录' else '    ·    UID 尾号 '+uid[-4:] if uid else ''),TEAL,15,380,True)
        for i,(code,(title,cap)) in enumerate(wishes.POOLS.items()):
            y=88+i*36
            ui.box(g.c,25,y,402,31,'#f1f6fb',9)
            data=wishes.summary(pools.get(code,{}),code)
            text(37,y+5,title,INK,14,120)
            text(183,y+5,str(data['total'])+' 抽',TEAL,14,94,True)
            pity=('≥ ' if not data['five'] else '')+str(data['pity']) if cap and data['total'] and not data['invalid'] else '—'
            text(303,y+5,'已垫 '+pity,DIM,13,110)
        if preview:
            text(30,280,self.sync_text+' 核对账号后合并。',TEAL,14,390)
            btn(26,352,132,'放弃',lambda:self.sync_show(''))
            btn(169,352,257,'确认合并到本机',lambda:self.store_import(preview),True)
        else:
            def start():
                if self.sync_view not in ('','start'):return
                self.sync_view='start'
                self.begin_sync()
            text(28,275,self.sync_text or '打开祈愿历史。无法复制链接时点「截图读页」，有官方授权链接可粘贴同步多页。',DIM,13,392)
            def screen():
                import wish_screen
                self.screen=wish_screen.Session(self)
                self.draw_wishes()
            btn(28,352,194,'粘贴并同步',start)
            btn(230,352,194,'截图读页',screen,True)
    def sync_show(self,view,msg=''):
        self.sync_view=view
        self.sync_text=msg
        if view!='preview':self.preview=None
        self.draw_wishes()
        if self.a.tab==6:self.render()

    def begin_sync(self):
        if self.locked or self.sync_view!='start':return
        try:grant=wish_sync.paste()
        except wish_sync.SyncError as ex:
            self.sync_show('start',str(ex));return
        except Exception:
            self.sync_show('start','剪贴板暂时无法读取，请重新复制后重试。');return
        q=queue.Queue()
        stop=self.sync_stop=threading.Event()
        self.sync_show('running','正在连接祈愿服务…')
        def progress(title,page,n):
            q.put(('progress',f'{title}   ·   第 {page} 页    /    已读取 {n:,} 抽'))
        def worker(auth):
            try:q.put(('ok',wish_sync.download(auth,stop,progress)))
            except wish_sync.SyncError as ex:q.put(('error',str(ex)))
            except Exception:q.put(('error','同步中断，请重新复制祈愿历史后再试。'))
            finally:auth.params.clear()
        def poll():
            while True:
                try:kind,value=q.get_nowait()
                except queue.Empty:
                    self.a.w.after(120,poll)
                    return
                if kind=='progress':
                    if not stop.is_set():
                        self.sync_text=value
                        self.draw_wishes()
                        if self.a.tab==6 and getattr(self,'status',None) and self.status.winfo_exists():self.status.config(text=value)
                    continue
                if stop.is_set():
                    self.sync_show('start','已取消同步，原记录未更改。');return
                if kind=='error':
                    self.sync_show('start',value);return
                try:_,new,dup=wishes.merge(self.books,value)
                except ValueError as ex:
                    self.sync_show('start',str(ex));return
                self.preview=value
                self.sync_show('preview',f'新增 {new:,} 抽    ·    重复 {dup:,} 抽')
                return
        threading.Thread(target=worker,args=(grant,),daemon=True).start()
        self.a.w.after(120,poll)

    def sync_ui(self,p):
        self.tell('只在点击「粘贴并同步」时读取一次剪贴板。临时授权仅用于向原神祈愿服务查询，不写入文件。')
        import folio
        body=block(p);body.pack(fill='both',expand=True)
        cover=block(body,ui.IVORY)
        cover.pack(fill='x')
        scenery=tk.Canvas(cover,width=490,height=162,bd=0,highlightthickness=0,bg=ui.IVORY)
        scenery.pack(side='right')
        folio.landscape(scenery,0,0,490,162,fade=ui.IVORY)
        name=block(cover,ui.IVORY)
        name.pack(side='left',padx=40)
        title=label(name,'同步祈愿记录',INK,25,True)
        title.config(font=('STKaiti',-30,'bold'));title.pack(anchor='w')
        label(name,'角色活动、武器活动、集录、常驻和新手祈愿',DIM,14).pack(anchor='w',pady=(9,0))
        if self.sync_view!='running':
            controls=row(body,0);controls.pack_configure(side='bottom',padx=32,pady=18)
            action(controls,'返回抽卡分析',lambda:self.sync_show(''),'ghost')
            if self.sync_view=='start':
                paste=action(controls,'粘贴并同步',self.begin_sync,'sun','right')
                paste.bind('<Control-v>',lambda _:self.begin_sync())
                if self.a.w.state()=='normal':paste.focus_set()
                action(controls,'导入 UIGF',self.import_wishes,'soft','right')
            else:action(controls,'确认合并到本机',lambda:self.store_import(self.preview),'sun','right')
            block(body,ui.RULE,height=1).pack(fill='x',side='bottom',padx=35)
        f=block(body);f.pack(expand=True)
        if self.sync_view=='preview':
            key,pools=next(iter(self.preview.items()))
            rows=[r for book in pools.values() for r in book.values()]
            dates=[r[0][:10] for r in rows]
            label(f,'核对本次同步',TEAL,21,True).pack(pady=4)
            label(f,f'UID  {key}     /     {min(dates)} 至 {max(dates)}     /     共 {len(rows):,} 抽',DIM,14).pack(pady=8)
            band=block(f,MIST);band.pack(fill='x',pady=8,ipady=13)
            for code,(title,_) in wishes.POOLS.items():
                metric(band,title,str(len(pools.get(code,{}))),TEAL)
            label(f,self.sync_text,GOLD,19,True).pack(pady=7)
            label(f,'确认后按 UID 合并到本机，保留以前的记录。返回会放弃本次预览。',DIM,14).pack(pady=5)
            label(f,'仅含游戏接口当前可查询的记录。已过期的历史可另行导入 UIGF。',DIM,13).pack()
            return
        if self.sync_view=='running':
            label(f,'正在自动翻页',TEAL,21,True).pack(pady=8)
            self.status=label(f,self.sync_text,INK,16,True);self.status.pack(pady=8)
            label(f,'可以切换标签页。全部读取完成后，请回到这里核对账号并保存。',DIM,14).pack(pady=6)
            def cancel():
                self.sync_stop.set()
                self.sync_text='正在停止，等待当前请求结束…'
                self.status.config(text=self.sync_text)
            ui.Action(f,'取消同步',cancel,'soft').pack(pady=12)
            return
        def instruction(n,title):
            line=row(f,9)
            label(line,n,GOLD,14,True).pack(side='left',padx=(0,18))
            label(line,title,INK,16,True,width=13).pack(side='left',padx=(0,14))
            return line
        line=instruction('01','打开祈愿历史')
        label(line,'在原神里进入「祈愿 → 历史记录」，等第一页加载完成。',DIM,14).pack(side='left')
        line=instruction('02','只复制第一页')
        for key,caption in [('Ctrl + A','全选，再按'),('Ctrl + C','复制。')]:
            k=label(line,key,TEAL,13,True,padx=8,pady=3)
            k.config(bg=MIST,highlightthickness=1,highlightbackground=ui.EDGE)
            k.pack(side='left',padx=(2,9))
            label(line,caption,DIM,14).pack(side='left',padx=(0,8))
        line=instruction('03','回到星灯')
        label(line,'点「粘贴并同步」，星灯会自动翻页。核对账号后再保存。',DIM,14).pack(side='left')
        if self.sync_text:label(f,self.sync_text,WARN,13,True,wraplength=610).pack(anchor='w',pady=(6,0))
        else:label(f,'无法复制时用游戏内 F9 → 抽卡 → 截图读页。请勿分享授权链接。',DIM,13).pack(anchor='w',padx=(38,0),pady=(12,0))
