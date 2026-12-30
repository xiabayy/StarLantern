"""Lightweight materials page in the existing build desk."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
import threading,queue,re
from pathlib import Path
import stock,daylight as ui,growth as db,artwork as art
from atelier import block,row,label,entry,font,combo
from daylight import TEAL,DIM,INK,GOLD,WARN,PAPER,MIST,IVORY

def act(p,title,fn,kind='soft',side='left'):
    w=ui.Action(p,title,fn,kind,10,32,13)
    w.pack(side=side,padx=3)
    return w
def icon(p,k,n):
    w=art.icon(p,k,n)
    if w:w.pack(side='left',padx=4)
def number(x):return '—' if x is None else f'{x:,}'
def parse_number(v):
    v=v.strip().replace('，',',')
    if not v:return None
    stock.require(re.fullmatch(r'(?:[0-9]{1,19}|[0-9]{1,3}(?:,[0-9]{3}){1,6})',v),'请填写非负整数，未知数量请留空。')
    return int(v.replace(',',''))
def recognize(lines,catalog):
    # Only a selected material detail with an explicit quantity label is eligible.
    words=[re.sub(r'\s+','',s) for s in lines]
    hits={k for k in catalog if k in words}
    amounts=set()
    for i,s in enumerate(words):
        if s in ('拥有','持有','已有','拥有数量','持有数量','已有数量','拥有：','持有：') and i+1<len(words):s+=words[i+1]
        m=re.fullmatch(r'(?:拥有|持有|已有|当前持有)(?:数量)?[：:]?([0-9,，]+)',s)
        if m:amounts.add(parse_number(m[1]))
    stock.require(len(hits)==len(amounts)==1,'未读到唯一的材料名和持有数量。请截取单件详情，或手动填写。')
    return hits.pop(),amounts.pop()

class Warehouse:
    def __init__(self,a):
        self.a=a;self.book=a.stock;self.mode='全部';self.name='';self.scan=None
        self.build()
    def tell(self,msg,err=False):self.a.message.config(text=msg,fg=WARN if err else TEAL)
    def run(self,fn):
        try:return fn()
        except (ValueError,OSError,OverflowError,RecursionError) as ex:
            self.tell(str(ex)[:90] if isinstance(ex,ValueError) else '文件读写失败，请检查格式、权限及剩余空间。',True)
    def build(self):
        a=self.a;p=a.tools;b=self.book;acc=b.current
        for w in p.winfo_children():w.destroy()
        self.tell('库存文件损坏，已暂停写入。' if b.locked else '在原神按 B 打开背包，再按 Ctrl + Alt + B 自动扫描。再次按键可停止，核对后入账。',b.locked)
        a.calendar.config(text='仅保存在本机    /    数量按各品阶分开统计，不自动合成')
        top=block(p);top.pack(fill='x',pady=(0,9))
        bar=row(top,9);bar.pack_configure(padx=12)
        icon(bar,'摩拉',33)
        label(bar,'材料仓库',TEAL,19,True).pack(side='left',padx=(3,17))
        label(bar,'账本',DIM,13).pack(side='left',padx=5)
        accounts=combo(bar,b.data['books'],13);accounts.set(b.key);accounts.pack(side='left',padx=(0,5))
        accounts.bind('<<ComboboxSelected>>',lambda e:self.run(lambda:self.switch(accounts.get())))
        act(bar,'添加 UID',self.add_uid)
        act(bar,'导入库存',lambda:self.run(self.load),'sun','right')
        act(bar,'导出',lambda:self.run(self.dump),'soft','right')
        act(bar,'识别截图',self.screenshot,'selected','right')
        scanner=a.pet.bag
        self.scan_btn=act(bar,'核对扫描' if scanner.pending and scanner.pending.hits else '自动扫描',lambda:scanner.desktop(self),'selected','right')
        plans=acc['plans']
        mid=row(top,4);mid.pack_configure(padx=15,pady=(0,10))
        label(mid,'备料计划',TEAL,14,True).pack(side='left',padx=(0,9))
        self.pick=combo(mid,list(plans) or ['尚未添加'],14)
        self.pick.current(0);self.pick.pack(side='left',padx=3)
        self.plan_info=label(mid,'',DIM,13);self.plan_info.pack(side='left',padx=8)
        if plans:
            self.pick.bind('<<ComboboxSelected>>',lambda e:self.describe())
            self.describe()
            act(mid,'移除',self.remove_plan,'soft','right')
            act(mid,'改目标',self.revise,'selected','right')
        else:self.plan_info.config(text='添加角色后，会自动合计共用的材料。')
        act(mid,'去养成',lambda:a.show(1),'sun','right')
        body=block(p,ui.BG);body.pack(fill='both',expand=True)
        right=block(body,IVORY,width=283);right.pack(side='right',fill='y',padx=(10,0));right.pack_propagate(False)
        left=block(body);left.pack(fill='both',expand=True)
        metrics=row(left,0);metrics.pack_configure(padx=9,pady=(11,5))
        self.metrics=[]
        for i,(title,bg,color) in enumerate([('计划角色',MIST,TEAL),('待补材料',ui.CREAM,GOLD),('待核数量',ui.ICE,INK),('已备齐',MIST,TEAL)]):
            box=block(metrics,bg);box.grid(row=0,column=i,padx=3,sticky='ew')
            metrics.columnconfigure(i,weight=1,uniform='stock')
            label(box,title,DIM,12).pack(anchor='w',padx=11,pady=(5,0))
            v=label(box,'',color,20,True);v.pack(anchor='w',padx=11,pady=(0,5));self.metrics.append(v)
        controls=row(left,8);controls.pack_configure(padx=12)
        self.filters=[]
        for k in ['全部','待补','待核','今日天赋','已记录']:
            self.filters.append(act(controls,k,lambda k=k:self.filter(k),'selected' if k==self.mode else 'soft'))
        self.query=entry(controls,14);self.query.pack(side='right',ipady=5,fill='x',expand=True,padx=(9,0))
        self.query.bind('<KeyRelease>',lambda e:self.refresh())
        label(controls,'搜索',DIM,12).pack(side='right',padx=(7,0))
        style=ttk.Style(left)
        style.configure('Stock.Treeview',background=PAPER,fieldbackground=PAPER,foreground=INK,rowheight=39,font=font(13),borderwidth=0)
        style.configure('Stock.Treeview.Heading',background=MIST,foreground=TEAL,font=font(13,True),padding=5)
        style.map('Stock.Treeview',background=[('selected','#d6e9dc')],foreground=[('selected',TEAL)])
        frame=block(left);frame.pack(fill='both',expand=True,padx=12)
        tree=self.tree=ttk.Treeview(frame,columns=('have','need','gap','flag'),style='Stock.Treeview',selectmode='browse',height=4)
        for col,caption,width in [('#0','材料',190),('have','实存',91),('need','合计目标',94),('gap','还差',92),('flag','状态',98)]:
            tree.heading(col,text=caption,anchor='w' if col=='#0' else 'center')
            tree.column(col,width=width,minwidth=55,anchor='w' if col=='#0' else 'center',stretch=True)
        tree.tag_configure('warn',foreground='#9a5123',background='#fff9ef')
        tree.tag_configure('ok',foreground=TEAL,background='#f6faf6')
        tree.tag_configure('muted',foreground=DIM)
        sb=ttk.Scrollbar(frame,command=tree.yview);sb.pack(side='right',fill='y')
        tree.config(yscrollcommand=sb.set);tree.pack(fill='both',expand=True)
        tree.bind('<<TreeviewSelect>>',self.select)
        tree.bind('<Double-Button-1>',lambda e:self.edit_focus())
        self.footer=label(left,'',DIM,12);self.footer.pack(anchor='w',padx=14,pady=9)
        box=block(right,IVORY);box.pack(fill='both',expand=True,padx=15,pady=12)
        title=row(box,0)
        self.picture=tk.Label(title,bg=IVORY,bd=0);self.picture.pack(side='left')
        self.heading=label(title,'核对库存',TEAL,17,True,wraplength=184);self.heading.pack(side='left',padx=5)
        label(box,'材料名称',DIM,12).pack(anchor='w',pady=(10,3))
        self.item=ttk.Combobox(box,font=font(14));self.item.pack(fill='x')
        self.item.bind('<<ComboboxSelected>>',lambda e:self.choose(self.item.get()))
        self.item.bind('<Return>',lambda e:self.choose(self.item.get().strip()))
        self.item.bind('<KeyRelease>',self.typing)
        fields=row(box,9)
        for i,caption in enumerate(('实存数量','最低目标')):
            f=block(fields,IVORY);f.grid(row=0,column=i,padx=(0,5),sticky='ew')
            fields.columnconfigure(i,weight=1,uniform='entry')
            label(f,caption,DIM,12).pack(anchor='w',pady=2)
            e=entry(f,10);e.pack(fill='x',ipady=5)
            if i:self.target=e
            else:self.have=e
            e.bind('<Return>',lambda ev:self.run(self.save))
        line=row(box,1)
        act(line,'保存记录',lambda:self.run(self.save),'sun')
        act(line,'新增',lambda:self.choose(''))
        act(line,'清除',self.forget)
        self.status=label(box,'',GOLD,13,True,wraplength=242);self.status.pack(anchor='w',pady=(10,6))
        self.info=label(box,'',DIM,12,wraplength=242);self.info.pack(anchor='w')
        self.origin=label(box,'',TEAL,13,wraplength=242);self.origin.pack(anchor='w',pady=(9,0))
        self.refresh()
    def describe(self):
        plan=self.book.current['plans'][self.pick.get()]
        self.plan_info.config(text='突破 %d → %d    天赋 '%tuple(plan[0])+' / '.join(f'{u}→{v}' for u,v in plan[1:]))
    def revise(self):
        n=self.pick.get();self.a.plan=self.book.current['plans'][n]
        self.a.hero=n;self.a.show(1);self.a.refresh_list()
    def remove_plan(self):
        n=self.pick.get()
        if messagebox.askyesno('移除备料计划',f'移除{n}的计划？实际库存保持不变。',parent=self.a.w):
            def apply():
                self.book.update(self.book.key,lambda a:a['plans'].pop(n))
                self.build()
            self.run(apply)
    def switch(self,key):
        self.book.update(key)
        self.a.plan=self.book.current['plans'].get(self.a.hero,[(0,6),(1,1),(1,1),(1,1)])
        self.name='';self.mode='全部';self.build()
    def add_uid(self):
        desk=getattr(self.a,'desk',None)
        guess=desk.key.get() if desk else ''
        key=simpledialog.askstring('添加账本','请输入 9～10 位 UID，仅用于本机分账。',initialvalue=guess if stock.uid(guess) else '',parent=self.a.w)
        if key:self.run(lambda:self.switch(key.strip()))
    def filter(self,k):
        self.mode=k
        for b in self.filters:b.config(kind='selected' if b.title==k else 'soft')
        self.refresh()
    def refresh(self,select=None):
        a=self.book.current;want=stock.needs(a)
        catalog=set(stock.names())|set(a['items'])|set(want)
        self.catalog=sorted(catalog)
        self.item.config(values=self.catalog)
        self.tree.delete(*self.tree.get_children())
        self.rows={};self.pics=[];data=[];stats=[len(a['plans']),0,0,0]
        query=self.query.get().strip().casefold()
        for name in catalog:
            goal=want[name];v,gap,tag=stock.state(a,name,goal)
            alert=tag in ('超过 7 天','即将到期','已到期待核')
            check=(v is None and goal>0) or alert
            if goal:
                if gap:stats[1]+=1
                if gap==0:stats[3]+=1
            stats[2]+=int(check)
            if query not in name.casefold():continue
            if self.mode=='待补' and not gap:continue
            if self.mode=='待核' and not check:continue
            if self.mode=='今日天赋' and not (goal and db.today() in db.origin(name) and gap!=0):continue
            if self.mode=='已记录' and name not in a['items']:continue
            rank=0 if gap else 1 if check else 2 if goal else 3 if v is not None else 4
            data.append((rank,name,(number(v),number(goal or None),number(gap) if goal else '—',tag),'warn' if gap or alert else 'ok' if goal and gap==0 else 'muted' if v is None else ''))
        for w,v in zip(self.metrics,stats):w.config(text=str(v))
        chosen=None
        common=['摩拉','大英雄的经验','精锻用魔矿','脆弱树脂','须臾树脂','原石','纠缠之缘','相遇之缘','智识之冕']
        for _,name,values,tag in sorted(data,key=lambda r:(r[0],common.index(r[1]) if r[0]==4 and r[1] in common else 100,r[1])):
            im=art.get(self.tree,name,29)
            if im:self.pics.append(im)
            node=self.tree.insert('','end',text='  '+name,image=im or '',values=values,tags=(tag,))
            self.rows[node]=name
            if name==(select or self.name):chosen=node
        self.footer.config(text=f'{len(data)} 项    ·    双击可修改数量。待核含缺失、临期和超过 7 天的记录。' if data else '没有符合当前条件的材料，试试切换到「全部」。')
        if self.rows:
            chosen=chosen or next(iter(self.rows))
            self.tree.selection_set(chosen);self.tree.see(chosen)
            self.choose(self.rows[chosen])
        else:self.choose('')


    def select(self,e):
        sel=self.tree.selection()
        if sel and sel[0] in self.rows and self.rows[sel[0]]!=self.name:self.choose(self.rows[sel[0]])
    def edit_focus(self):
        self.have.focus_set();self.have.select_range(0,'end')
    def typing(self,e):
        if e.keysym in ('Up','Down','Return','Tab','Escape'):return
        key=self.item.get().strip()
        if key!=self.name:
            self.choose(key,typing=True)
    def choose(self,name,typing=False):
        self.name=name;self.scan=None
        if not typing:self.item.set(name)
        a=self.book.current
        r=a['items'].get(name)
        self.picture.image=art.get(self.picture,name,42)
        self.picture.config(image=self.picture.image or '')
        self.heading.config(text=name[:20] or '新建材料')
        for e,val in ((self.have,str(r['quantity']) if r else ''),(self.target,str(a['targets'].get(name,'')))):
            e.delete(0,'end');e.insert(0,val)
        want=stock.needs(a)[name]
        _,gap,tag=stock.state(a,name,want)
        pieces=[]
        for hero,plan in a['plans'].items():
            n=stock.cost(hero,plan)[name]
            if n:pieces.append(f'{hero} {n:,}')
        self.status.config(text=(f'目标 {want:,}   ·   '+(f'还差 {gap:,}' if gap else '已备齐' if gap==0 else '待核对') if want else '实存未知可留空，目标可选'))
        desc='最低目标与角色总需求取较大值。'
        if r:
            desc=r['source'][:22]+'   '+stock.date(r['recordedAt']).astimezone().strftime('%m-%d %H:%M')
            if r.get('expirations'):
                end=min(stock.date(batch['expiresAt']) for batch in r['expirations'])
                desc+='\n最早到期 '+end.astimezone().strftime('%m-%d %H:%M')+' · '+tag
        self.info.config(text=desc+('\n'+'  /  '.join(pieces[:3]) if pieces else ''))
        self.origin.config(text=(db.origin(name) or '')[:75])
        if not name and not typing:self.item.focus_set()
    def save(self):
        n=self.item.get().strip()
        v=parse_number(self.have.get());t=parse_number(self.target.get()) or 0
        stock.require(v is not None or t or n in self.book.current['targets'],'请至少填写实存数量或最低目标。')
        r=self.book.current['items'].get(n)
        if r and v==r['quantity'] and t!=self.book.current['targets'].get(n,0):v=None
        if r and r.get('expirations') and v is not None:
            if not messagebox.askyesno('核实到期批次','手动录入将替换实存总量并清除原到期批次。仅改目标可将实存留空。继续吗？',parent=self.a.w):return
        src='截图核实' if self.scan==(n,v) else '手动核实'
        self.book.edit(n,v,t,src)
        self.query.delete(0,'end');self.name=n;self.filter('全部')
        self.tell(f'已更新「{n}」。最低目标与角色总需求取较大值。')
    def forget(self):
        name=self.item.get().strip()
        if name not in set(self.book.current['items'])|set(self.book.current['targets']):return
        if not messagebox.askyesno('清除记录',f'清除此账本的「{name}」实存数量及最低目标？角色计划保留。',parent=self.a.w):return
        def apply():
            self.book.update(self.book.key,lambda a:[a[k].pop(name,None) for k in ('targets','items')])
            self.refresh()
        self.run(apply)
    def load(self):
        path=filedialog.askopenfilename(parent=self.a.w,title='选择 BetterGI 导出的库存',filetypes=[('库存 JSON','*.json')])
        if not path:return
        with open(path,'rb') as f:key,rows=stock.exchange(f.read(stock.LIMIT+1))
        acc=self.book.data['books'].get(key,stock.blank())
        changes,skip=stock.review(acc,rows)
        if not changes:
            self.tell(f'未更新。{skip} 条记录早于本机或时间相同。');return
        preview=[]
        for name,r in list(changes.items())[:6]:
            old=acc['items'].get(name,{}).get('quantity')
            preview.append(f"{name[:20]}    {number(old)} → {number(r['quantity'])}")
        text=f'将切换到 UID {key}。更新 {len(changes)} 项，跳过 {skip} 项旧记录。其他账本与未列出的材料保持原样。\n\n'+'\n'.join(preview)
        if len(changes)>6:text+=f'\n另有 {len(changes)-6} 项'
        if not messagebox.askyesno('核对 UID 和数量，再合并库存',text,parent=self.a.w):return
        count,skip=self.book.merge(key,rows)
        self.a.plan=self.book.current['plans'].get(self.a.hero,[(0,6),(1,1),(1,1),(1,1)])
        self.name='';self.mode='全部';self.build()
        self.tell(f'已合并 {count} 项，跳过 {skip} 项旧记录。采集时间保持不变。')
    def dump(self):
        raw=stock.export(self.book.key,self.book.current)
        path=filedialog.asksaveasfilename(parent=self.a.w,initialfile='星灯材料库存.json',defaultextension='.json',filetypes=[('库存 JSON','*.json')],title='导出 UID 与实存数量，不含养成目标')
        if path:
            dest=Path(path).resolve()
            stock.require(dest.suffix.lower()=='.json' and not dest.is_relative_to(self.book.path.parent.resolve()),'请将 JSON 保存到星灯数据目录之外。')
            stock.atomic(dest,raw);self.tell('已导出当前 UID 的库存，文件含 UID 和数量，请妥善保管。')
    def screenshot(self):
        path=filedialog.askopenfilename(parent=self.a.w,title='选取带有材料名称和持有数量的单件详情',filetypes=[('材料详情','*.png *.jpg *.jpeg *.webp *.bmp')])
        if not path:return
        if self.a.busy:self.tell('正在识图，请稍候。');return
        self.a.busy=True
        self.tell('正在本机识别单件材料，核对后点击保存才会更新。')
        result=queue.SimpleQueue()
        target=self.book.key;box=self.item;names=list(self.catalog)
        def work():
            try:
                import vision
                from PIL import Image
                with Image.open(path) as im:
                    im.thumbnail((2304,1600))
                    lines=vision.ocr(im.convert('RGB'))
                result.put(recognize(lines,names))
            except Exception:result.put(None)
        def poll():
            if result.empty():self.a.w.after(110,poll);return
            self.a.busy=False
            if self.a.tab!=7 or not box.winfo_exists() or target!=self.book.key:return
            data=result.get()
            if not data:self.tell('未读到唯一的材料名和持有数量，请截取单件材料详情，或手动填写。',True);return
            n,v=data
            self.query.delete(0,'end');self.mode='全部';self.name=n;self.filter('全部')
            self.have.delete(0,'end');self.have.insert(0,str(v))
            self.scan=data
            self.tell(f'识别到{n} × {v:,}，还未入账。请核对右侧数量并保存。')
        threading.Thread(target=work,daemon=True).start()
        poll()

