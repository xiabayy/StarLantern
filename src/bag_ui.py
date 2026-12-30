"""Shared in-game review and desktop correction for an in-memory scan."""
import queue,threading,time
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
import shot,bag_scan,artwork,stock,daylight as ui
from daylight import TEAL,INK,DIM,GOLD,WARN
from atelier import label,row,block,entry,font

class Scanner:
    def __init__(self,pet):
        self.pet=pet;self.g=pet.game;self.book=pet.advisor.stock
        self.running=False;self.pending=None;self.permission=False
        self.events=queue.SimpleQueue()
        self.cancel=threading.Event()
        self.selected=set();self.index=0;self.status='';self.notice=''
        self.origin=None;self.edits=set()
    def overlay(self):
        self.g.present([('背包扫描','','')],advice=8)
    def stop(self):
        self.cancel.set()
    def hotkey(self):
        if self.running:self.stop();return
        if self.pending and self.pending.hits:self.overlay();return
        self.begin()
    def authorize(self):
        import sys,ctypes,os
        from pathlib import Path
        h=self.g.active
        if not h or h!=shot.target() or not self.permission:return
        if self.pet.active or self.pet.voice.state or getattr(getattr(self.pet.advisor,'desk',None),'sync_view','') in ('running','preview'):
            self.notice='请先结束对话或完成抽卡同步。';self.g.draw();return
        # User initiated Windows elevation. No links, secrets or arbitrary file paths.
        execute=ctypes.windll.shell32.ShellExecuteW
        execute.argtypes=[ctypes.c_void_p]+[ctypes.c_wchar_p]*4+[ctypes.c_int]
        execute.restype=ctypes.c_void_p
        rc=execute(None,'runas',sys.executable,f'--resume-inventory {int(h)}',str(Path(sys.executable).parent),1)
        if (rc or 0)>32:
            self.pet.quit()
        else:
            self.notice='未获得授权，可改选「只读当前屏」。'
            if self.g.visible:self.g.draw()
    def begin(self,partial=False):
        import sys
        g=self.g
        if self.running or not g.active or g.active!=shot.target():return
        if self.book.locked or g.waiting or self.pet.advisor.busy or self.pet.voice.state:
            g.present([('暂时无法扫描','请等上次识别或录音结束，并检查材料仓库是否可写。','')],duration=5);return
        self.permission=False
        if not partial and getattr(sys,'frozen',False) and '--test-pet' not in sys.argv and bag_scan.higher_privilege(g.active):
            self.permission=True;self.notice='';self.pending=None
            self.overlay()
            return
        from pipeline import dispatcher
        self.cancel=threading.Event();event=self.cancel
        self.pending=None;self.selected.clear();self.edits.clear();self.notice=''
        self.index=0;self.origin=h=g.active
        self.running=True;self.status='请松开组合键，稍候…'
        self.count=self.pages=0
        self.pet.advisor.busy=True
        g.has_result=False
        self.overlay()
        report=bag_scan.Report(self.book.key)
        def work():
            def progress(s):self.events.put(('step',(s,report.pages,len(report.hits))))
            try:
                port=bag_scan.GamePort(h,event)
                bag_scan.Scan(port,report,progress).run()
            except Exception as ex:report.reason='窗口未就绪，请重试。'+type(ex).__name__
            finally:self.events.put(('end',report))
        dispatcher.submit(work)
    def accept(self,report):
        self.pending=report
        self.index=0;self.edits.clear();self.notice=''
        self.selected={name for name,r in report.hits.items() if r.sure and not r.conflict and r.value is not None}
    def poll(self):
        if self.running and (self.origin!=shot.target() or self.g.advice!=8 or not self.g.visible):self.stop()
        while not self.events.empty():
            kind,data=self.events.get()
            if kind=='step':self.status,self.pages,self.count=data
            else:
                self.running=False;self.pet.advisor.busy=False;self.accept(data)
                if self.cancel.is_set() and not data.complete:data.reason='扫描已停止，未自动写入。'
                if self.pet.advisor.tab==7 and getattr(self.pet.advisor,'store_view',None):
                    v=self.pet.advisor.store_view
                    if v.item.winfo_exists():v.scan_btn.config(text='核对扫描' if data.hits else '自动扫描')
                if not self.g.active:self.pet.notify('背包扫描已停止。'+('到「材料仓库 → 核对扫描」查看已读取的材料。' if data.hits else data.reason))
            if self.g.visible and self.g.advice==8 and self.g.active:self.g.draw()
    def names(self):
        return sorted(self.pending.hits,key=lambda n:(self.pending.hits[n].sure,n))
    def flip(self,name):
        h=self.pending.hits[name]
        if h.conflict or h.value is None:
            self.notice='请在桌面「材料仓库 → 核对扫描」中手动修正。'
        else:
            self.selected.symmetric_difference_update({name})
            self.notice=''
        self.g.draw()
    def page(self,step):
        self.index=(self.index+step)%max(1,(len(self.pending.hits)+4)//5)
        self.g.draw()
    def account(self):
        r=self.pending
        if r.mismatch:return 'UID 不一致，未写入'
        if r.uid and r.key!=stock.LOCAL:return '已核对 UID · 尾号 '+r.uid[-4:]
        if r.uid:return '本机账本 · 游戏尾号 '+r.uid[-4:]
        return 'UID 未读到 · '+('本机账本' if r.key==stock.LOCAL else '账本尾号 '+r.key[-4:])
    def save(self):
        done,stale=self.pending.commit(self.book,self.selected)
        self.pending=None;self.selected.clear();self.edits.clear()
        return f'更新 {done} 项，跳过 {stale} 项较新或相同记录。'
    def apply(self):
        if not self.pending or not self.selected:return
        try:msg=self.save()
        except (ValueError,OSError) as e:
            self.notice=str(e)[:32];self.g.draw();return
        self.g.present([('材料仓库已更新',msg+'未选中的材料保持不变。','')],duration=6)
    def redraw(self,g,text,btn):
        c=g.c
        text(25,13,'背包扫描',TEAL,16,154,True)
        if self.permission:
            btn(357,8,69,'收起',g.hide)
            text(28,74,'全背包扫描需要 Windows 授权',TEAL,18,395,True)
            text(28,125,'原神以管理员身份运行。授权后星灯会重启为管理员，并自动回顶、翻页和切换两栏。请保持背包打开。',INK,14,390)
            text(28,218,'重启会清空临时对话和未保存的输入。若不授权，仍可读取当前可见材料。',DIM,14,390)
            if self.notice:text(28,291,self.notice,WARN,13,390)
            btn(28,351,149,'只读当前屏',lambda:self.begin(True))
            btn(186,351,240,'授权并继续全扫',self.authorize,True)
            return
        if self.running:
            text(260,15,'扫描中   ·   请勿移动鼠标',GOLD,13,180)
            ui.box(c,26,65,402,108,ui.MIST,14)
            text(44,83,self.status,TEAL,17,365,True)
            text(44,124,f'已扫描 {self.pages} 屏    ·    识别到 {self.count} 种材料',INK,14,361)
            text(30,203,'自动回顶、滚动并切换「养成道具」和「材料」。',INK,15,385)
            text(30,263,'再按一次扫描快捷键或切出游戏即可停止。扫描结束后请核对数量，确认后才会保存。',DIM,14,380)
            btn(27,355,396,'停止扫描',self.stop,True)
            return
        r=self.pending
        if r is None:return
        btn(357,8,69,'收起',g.hide)
        text(124,15,self.account(),WARN if not r.uid or r.mismatch else TEAL,12,225)
        if not r.hits and r.visible:
            text(27,54,f'当前屏 · {len(r.visible)} 格，图标未匹配，不入账',TEAL,15,396,True)
            c.pictures=[]
            for i,(tile,(value,_)) in enumerate(r.visible[:32]):
                im=ImageTk.PhotoImage(Image.fromarray(tile[:125]).resize((36,36)),master=c)
                c.pictures.append(im)
                x=50+i%8*50;y=98+i//8*55
                c.create_image(x,y,image=im)
                c.create_text(x,y+25,text=str(value or '—'),font=font(12,True),fill=INK)
            text(27,304,r.reason,WARN,13,400)
            btn(30,351,183,'关闭',g.hide)
            btn(222,351,196,'重新扫描',self.begin,True)
            return
        if not r.hits:
            text(30,84,'未读取到可用材料',INK,19,370,True)
            text(30,134,r.reason or '请确认物品图标和数量完整可见。',WARN,14,385)
            text(30,212,'请切到养成道具或材料。若游戏以管理员运行，请先退出星灯，再用管理员入口启动。',DIM,14,380)
            btn(30,351,183,'关闭',g.hide)
            btn(222,351,196,'重新扫描',self.begin,True)
            return
        names=self.names()
        text(25,52,f'已读 {len(names)} 种    ·    {r.pages} 屏    ·    '+('两栏已翻完' if r.complete else '仅部分结果'),INK,14,389,True)
        for i,n in enumerate(names[self.index*5:self.index*5+5]):
            hit=r.hits[n];y=81+i*45
            ui.box(c,24,y,405,41,ui.MIST if n in self.selected else ui.IVORY,9)
            artwork.draw(c,46,y+20,n,32)
            text(68,y+11,n[:11],INK,13,160)
            text(222,y+11,'冲突' if hit.conflict else str(hit.value or '待核'),TEAL if hit.sure else GOLD,13,75,True)
            btn(306,y+5,112,'✓ 已选' if n in self.selected else '待核对' if not hit.sure else '选入',lambda n=n:self.flip(n),n in self.selected)
        msg=self.notice or r.reason or f'养成道具 {r.sections.get(2,0)} 屏 · 材料 {r.sections.get(4,0)} 屏 · 跳过 {r.ignored} 格次，待核项默认不保存。'
        text(25,308,msg[:48],GOLD if self.notice or r.reason else DIM,12,401)
        btn(25,357,63,'上页',lambda:self.page(-1))
        text(96,364,f'{self.index+1}/{(len(names)+4)//5}',TEAL,13,53)
        btn(144,357,64,'下页',lambda:self.page(1))
        btn(214,357,72,'放弃',self.discard)
        btn(294,357,132,f'确认 {len(self.selected)} 项',self.apply,True)
    def discard(self):
        self.pending=None;self.selected.clear();self.edits.clear();self.g.hide()
    def desktop(self,warehouse):
        a=warehouse.a
        if self.running:return
        r=self.pending
        if not r or not r.hits:
            messagebox.showinfo('自动扫描背包','先选好账本，回到原神按 B 打开背包。在「养成道具」或「材料」页按 Ctrl + Alt + B。若按键已占用可用 Ctrl + Alt + F6。\n\n星灯会移动鼠标、自动滚动并切换分类。请勿同时操作鼠标。再按一次或切出游戏即可停止。\n\n扫描后先预览，确认才会入账。未核对的结果会保留到星灯退出。',parent=a.w)
            return
        if r.key!=self.book.key:
            warehouse.tell('请先切回原账本「'+r.key+'」查看扫描。',True);return
        win=tk.Toplevel(a.w);win.title('星灯 · 核对扫描')
        win.configure(bg=ui.BG);win.transient(a.w)
        win.geometry('730x502');win.minsize(704,460)
        head=block(win);head.pack(fill='x')
        label(head,'核对扫描',TEAL,19,True).pack(side='left',padx=15,pady=13)
        label(head,self.account()+'    ·    '+str(r.pages)+' 屏',DIM,13).pack(side='right',padx=14)
        msg=label(win,r.reason or '核对图标和实存数量。双击切换选中，未勾选项不会覆盖库存。',GOLD,13,wraplength=680)
        msg.pack(anchor='w',padx=16,pady=9)
        content=block(win);content.pack(fill='both',expand=True,padx=14,pady=(0,13))
        side=block(content,ui.IVORY,width=206);side.pack(side='right',fill='y');side.pack_propagate(False)
        tree=ttk.Treeview(content,columns=('sel','item','old','new','status'),show='headings',style='Stock.Treeview',selectmode='browse')
        for key,cap,w in zip(tree['columns'],['选入','材料','现有','扫描','状态'],[52,156,77,74,72]):
            tree.column(key,width=w,anchor='center');tree.heading(key,text=cap)
        sb=ttk.Scrollbar(content,command=tree.yview);sb.pack(side='right',fill='y')
        tree.config(yscrollcommand=sb.set);tree.pack(fill='both',expand=True)
        pic=tk.Label(side,bg=ui.IVORY,bd=0);pic.pack(pady=(9,4))
        heading=label(side,'',TEAL,15,True);heading.pack()
        field=entry(side,14);field.pack(pady=7,ipady=4)
        names=self.names()
        def current():return names[int(tree.selection()[0])]
        def show(e=None):
            if not tree.selection():return
            n=current();hit=r.hits[n]
            pic.image=ImageTk.PhotoImage(Image.fromarray(hit.tile).resize((102,125)),master=win)
            pic.config(image=pic.image);heading.config(text=n[:13])
            field.delete(0,'end');field.insert(0,str(hit.value or ''))
        def paint(i):
            n=names[i];hit=r.hits[n];old=self.book.current['items'].get(n,{}).get('quantity','—')
            tree.item(str(i),values=('✓' if n in self.selected else '—',n,old,hit.value or '—','已修正' if n in self.edits else '冲突' if hit.conflict else '已识别' if hit.sure else '待核'))
            submit.config(text=f'保存已选 {len(self.selected)} 项')
        def correct():
            n=current();s=field.get().strip()
            if not s.isascii() or not s.isdigit() or len(s)>7 or int(s)<1:
                msg.config(text='请输入 1 至 9999999 的整数。');return
            r.hits[n].value=int(s);r.hits[n].conflict=False
            self.edits.add(n);self.selected.add(n);paint(names.index(n))
        def flip(e=None):
            if not tree.selection():return
            n=current();hit=r.hits[n]
            if hit.conflict or hit.value is None:msg.config(text='请先根据右侧原图修正数量。');return
            self.selected.symmetric_difference_update({n});paint(names.index(n))
        def close():
            win.destroy()
            if warehouse.item.winfo_exists():warehouse.build()
        def store():
            try:summary=self.save()
            except (ValueError,OSError) as e:msg.config(text=str(e)[:60]);return
            close();warehouse.tell(summary)
        def dismiss():
            self.pending=None;self.selected.clear();close()
        ui.Action(side,'修正并选入',correct,'selected').pack(pady=3)
        ui.Action(side,'放弃本次扫描',dismiss,'soft').pack(side='bottom',pady=6)
        submit=ui.Action(side,'保存',store,'sun');submit.pack(side='bottom')
        for i in range(len(names)):tree.insert('','end',iid=str(i));paint(i)
        tree.bind('<<TreeviewSelect>>',show)
        tree.bind('<Double-Button-1>',flip);tree.bind('<space>',flip)
        tree.selection_set('0');show()
        win.protocol('WM_DELETE_WINDOW',win.destroy)
        win.bind('<Escape>',lambda e:win.destroy())
        win.grab_set()
