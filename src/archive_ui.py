"""Read-only browser pages hosted in the existing light desktop window."""
import tkinter as tk
from tkinter import ttk
import archive_data as data
import growth as db
import daylight as ui
import artwork as art

def render(a):
    from atelier import block,row,label,entry,font,button,PANEL,TEXT,MINT,DIM,GOLD,WELL
    f=block(a.page)
    f.pack(fill='both',expand=True,padx=14,pady=10)
    line=row(f,0)
    def action(text,fn,on=False):
        w=ui.Action(line,text,fn,'selected' if on else 'soft',10,31,13)
        w.pack(side='left',padx=(0,5))
        return w
    def scroll(parent,w,on_scroll=None):
        sb=ttk.Scrollbar(parent,command=w.yview)
        sb.pack(side='right',fill='y')
        def scrolled(first,last):
            sb.set(first,last)
            if on_scroll:on_scroll()
        w.configure(yscrollcommand=scrolled)
        w.pack(fill='both',expand=True)
    def watch(search,refresh):
        # Also catch Chinese IME commits and mouse paste. Unregister when changing tabs.
        value=tk.StringVar(search,value=search.get())
        search.configure(textvariable=value)
        token=value.trace_add('write',lambda *args:refresh())
        search.bind('<Destroy>',lambda e:value.trace_remove('write',token))
    def area(parent):
        t=tk.Text(parent,wrap='char',font=font(14),fg=TEXT,bg=WELL,bd=0,highlightthickness=0,
                  padx=11,pady=7,width=8,height=3,spacing2=3,spacing3=4,state='disabled')
        t.tag_configure('tag',foreground=MINT,font=font(14,True),spacing1=4)
        t.tag_configure('gold',foreground=GOLD,font=font(14,True))
        scroll(parent,t)
        return t
    def populate(t,rows,icons=(),size=74):
        t.configure(state='normal')
        t.delete('1.0','end');t.pictures=[]
        if icons:
            for key in icons:art.inline(t,key,size)
            t.insert('end','\n')
        for title,body in rows:
            if a.tab==3 and '  ·  ' in title and title.split('  ·  ')[0] in db.BUILDS:
                art.inline(t,title.split('  ·  ')[0],32)
            t.insert('end',title+'\n','tag')
            if body:t.insert('end',body+'\n')
        t.configure(state='disabled')
        t.yview_moveto(0)
    if a.tab==4:
        a.title.config(text='资料图鉴',fg=MINT)
        a.detail.config(text='131 份技能与命座   /   259 条武器   /   65 套圣遗物')
        def kind(i):
            a.book=i;a.show(4)
        for i,key in enumerate(('技能','命座','武器','圣遗物')):
            action(key,lambda i=i:kind(i),a.book==i)
        if a.book<2:
            label(line,'左侧切换角色',DIM,13).pack(side='right')
            holder=row(f,6);holder.pack_configure(expand=True,fill='both')
            t=area(holder)
            populate(t,[(a.hero+'   /   '+tag+'  ·  '+name,desc) for tag,name,desc in data.SKILLS[a.hero] if tag.endswith('命')==(a.book==1)])
            return
        search=entry(line,14);search.pack(side='left',ipady=4,padx=4)
        label(line,'搜名称或武器类型' if a.book==2 else '搜套装名称',DIM,12).pack(side='left')
        pane=block(f);pane.pack(fill='both',expand=True,pady=(10,0))
        left=block(pane);left.pack(side='left',fill='y',padx=(0,10))
        lb=tk.Listbox(left,font=font(13),width=18,height=5,bg=PANEL,fg=TEXT,selectbackground=ui.MINT,selectforeground=MINT,highlightthickness=0,bd=0,exportselection=False,activestyle='none')
        scroll(left,lb)
        right=block(pane);right.pack(fill='both',expand=True)
        t=area(right)
        def select(e=None):
            if not lb.curselection():return
            key=lb.get(lb.curselection()[0])
            if a.book==2:
                w=data.WEAPONS[key]
                details=[(key+'  ·  '+str(w[0])+' 星'+w[1]+'   '+w[2],w[3])]+[(f'精炼 {i} 阶',v) for i,v in enumerate(w[4],1)]
                if not w[4]:details.append(('无武器特效',''))
            else:
                details=[(key,'   '.join(db.SETS.get(key,[])))]+data.equipment(key)
            images=[key] if a.book==2 else [key+'/'+slot for slot in art.SLOTS if key+'/'+slot in art.INDEX]
            populate(t,details,images,108 if a.book==2 else 68)
        def refresh(e=None):
            q=search.get().strip()
            keys=sorted(data.WEAPONS,key=lambda k:(data.WEAPONS[k][1]!=db.PEOPLE[a.hero]['weapon'],-data.WEAPONS[k][0])) if a.book==2 else list(data.SETS)
            lb.delete(0,'end')
            for k in keys:
                if q in k or (a.book==2 and q in data.WEAPONS[k][1]):lb.insert('end',k)
            if lb.size():lb.selection_set(0);select()
            else:populate(t,[('没有匹配的资料','请缩短关键词。')])
        lb.bind('<<ListboxSelect>>',select)
        watch(search,refresh)
        a.archive_booklist=lb
        a.archive_search=search
        refresh()
        return

    a.title.config(text='深渊实战库',fg=MINT)
    a.detail.config(text=f'{data.PERIOD}   /   {len(data.ROWS):,} 套阵容')
    def set_filter(k,v):
        setattr(a,k,v)
        a.show(3)
    action('全榜',lambda:set_filter('bench_winter',False),not a.bench_winter)
    action('含至冬角色',lambda:set_filter('bench_winter',True),a.bench_winter)
    action('✓ 已凑齐' if a.bench_only else '只看已凑齐',lambda:set_filter('bench_only',not a.bench_only),a.bench_only)
    action('含非满队' if a.bench_short else '仅四人',lambda:set_filter('bench_short',not a.bench_short),a.bench_short)
    for i,opt in enumerate(('综合','上半','下半')):
        action(opt,lambda i=i:set_filter('bench_side',i),a.bench_side==i)
    bar=row(f,6)
    search=entry(bar,19);search.pack(side='left',ipady=4)
    a.archive_search=search
    search.insert(0,a.bench_text)
    def clear():
        search.delete(0,'end')
    ui.Action(bar,'清空',clear,'soft',8,29,12).pack(side='left',padx=5)
    amount=label(bar,'',MINT,13,True);amount.pack(side='right')
    label(bar,'可搜「女皇 没有奥黛塔」',DIM,12).pack(side='left')
    label(f,'YSHelper   ·   '+data.DAY+f'   ·   {data.STATS["sample"]:,} 份有效样本    /    次数为出场记录，非胜率',DIM,12).pack(side='bottom',anchor='w',pady=(6,0))
    split=tk.PanedWindow(f,orient='vertical',bg=ui.RULE,sashwidth=4,bd=0,relief='flat')
    split.pack(fill='both',expand=True)
    top=block(split);bottom=block(split)
    split.add(top,minsize=107,height=222,stretch='always')
    split.add(bottom,minsize=98,stretch='always')
    style=ttk.Style(f)
    style.configure('Abyss.Treeview',background=PANEL,fieldbackground=PANEL,foreground=TEXT,font=font(13),rowheight=40,borderwidth=0)
    style.map('Abyss.Treeview',background=[('selected',ui.MINT)],foreground=[('selected',MINT)])
    style.configure('Abyss.Treeview.Heading',font=font(13,True),foreground=MINT)
    grid=ttk.Treeview(top,columns=('team','count','up','down','gap'),show='tree headings',height=5,style='Abyss.Treeview',selectmode='browse')
    grid.heading('#0',text='队员')
    grid.column('#0',width=167,minwidth=167,stretch=False)
    for i,(title,w) in enumerate(zip(('阵容成员','总出场','上半','下半','缺员'),(277,60,51,51,39))):
        grid.heading(i,text=title)
        grid.column(i,width=w,minwidth=35,anchor='w' if i==0 else 'center',stretch=i==0)
    grid.tag_configure('odd',background='#f3f8f8')
    scroll(top,grid,art.table_icons(grid,a))
    a.archive_grid=grid
    t=area(bottom)
    def detail(e=None):
        if not grid.selection():return
        selected=a.archive_rows[int(grid.selection()[0])]
        group=selected.names
        miss=selected.missing({data.normalize(n) for n in a.owned})
        state='缺 '+'、'.join(miss) if miss else '已凑齐'
        rows=[(selected.stats+('    ·    '+state if a.owned else ''),'')]
        if '旅行者' in group:rows.append(('旅行者未区分元素','请结合你的旅行者形态确认适配。'))
        guide=next((g for g in db.teams(group) if len(group)==4 and set(g.members)==set(group)),None)
        if guide:rows.append(('手法参考  ·  '+guide.title,guide.tip+('\n'+guide.gear+'\n'+guide.advice if guide.route else '')))
        if len(group)==4:
            changes=[]
            for idx,name in enumerate(group):
                rest=group[:idx]+group[idx+1:]
                substitutes=data.find(rest,[name],a.owned,a.bench_only,a.bench_winter,a.bench_side,prefer=True)
                if substitutes:
                    opts=[next(x for x in alt.names if x not in rest)+f'（{alt.count} 次）' for alt in substitutes[:3]]
                    changes.append(name+' 可换 '+'、'.join(opts))
            if changes:rows.append(('同三人组合的其他上场记录  ·  优先显示已有角色','\n'.join(changes)))
        rows.append(('角色培养参考  ·  点击左侧角色可筛选队伍','以下为通用配装，统计未提供玩家装备与出手顺序。'))
        for name in group:
            b=db.BUILDS.get(name)
            if b:rows.append((name+'  ·  '+b.role,b.sets+'    '+b.weapon+'\n'+b.main+'\n'+b.tip))
        populate(t,rows)
    def refresh(e=None):
        a.bench_text=q=search.get().strip()
        names,omit=db.party_names(q)
        if '旅行者' in q and not any(n.endswith('旅行者') for n in names+list(omit)):names.append('旅行者')
        rows=data.find(names,omit,a.owned,a.bench_only,a.bench_winter or '至冬' in q,a.bench_side,a.bench_short)
        if q and not names and not omit and '至冬' not in q:rows=[r for r in rows if any(q in n for n in r.names)]
        a.archive_rows=rows
        grid.delete(*grid.get_children())
        amount.config(text=f'{len(rows):,} 队')
        pool={data.normalize(n) for n in a.owned}
        for i,r in enumerate(rows):
            grid.insert('','end',iid=str(i),values=(' / '.join(r.names),f'{r.count:,}',f'{r.up:,}',f'{r.down:,}',len(r.missing(pool)) if pool else '—'),tags=('odd',) if i%2 else ())
        grid.refresh_icons()
        if rows:
            grid.selection_set('0');grid.focus('0');grid.yview_moveto(0);detail()
        else:populate(t,[('没有匹配记录','请先双击标记已有角色。' if a.bench_only and not a.owned else '试试取消筛选。每个角色分榜最多返回 100 条，未上榜的组合也可以在攻略页查看。')])
    grid.bind('<<TreeviewSelect>>',detail)
    watch(search,refresh)
    refresh()
