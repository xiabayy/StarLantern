"""Local, ordered snapshots of visible Chinese wish history. No account inference."""
import re,unicodedata
from datetime import datetime
import wishes

SLOT='截图记录'
def parse(lines):
    anchors=[]
    for x,y,h,s in lines:
        if re.fullmatch(r'20\d\d[./-]\d\d[./-]\d\d',s):
            s+=next((word for u,v,_,word in sorted(lines) if u>x and abs(v-y)<h*.7 and re.fullmatch(r'\d\d:\d\d:\d\d',word)),'')
        m=re.search(r'(20\d\d)[./-](\d\d)[./-](\d\d)(\d\d):(\d\d):(\d\d)',s)
        if m:
            t=datetime(*map(int,m.groups())).strftime('%Y-%m-%d %H:%M:%S')
            anchors.append((y,h,t))
    rows=[]
    for y,h,t in sorted(anchors):
        cells=[s for x,v,_,s in sorted(lines) if abs(v-y)<max(5,h*.68)]
        matches=set()
        for s in cells:
            for name,stars in wishes.RANKS.items():
                if re.fullmatch(re.escape(name)+r'(?:\(?[345]星\)?)?',s) and stars in (3,4,5):
                    matches.add((name,stars))
        if len(matches)!=1:raise ValueError('有物品未认清，请等列表稳定再读。')
        rows.append([t,*matches.pop()])
    if not rows or len(rows)>10:raise ValueError('未读到完整时间，请打开中文祈愿历史。')
    if any(a[0]<b[0] for a,b in zip(rows,rows[1:])):raise ValueError('时间顺序异常，请重新读取。')
    return rows

def read(im):
    import vision,numpy as np
    im=im.convert('RGB')
    if im.width>1920:im=im.resize((1920,round(im.height*1920/im.width)))
    result,_=vision.reader()(np.array(im)[:,:,::-1].copy(),use_cls=False)
    lines=[]
    for box,s,p in (result or []):
        if float(p)<.55:continue
        ys=[pt[1] for pt in box]
        lines.append((box[0][0],sum(ys)/4,max(ys)-min(ys),re.sub(r'\s+','',unicodedata.normalize('NFKC',s))))
    return parse(lines)

def combine(pages):
    rows=[row for page in pages for row in page]
    if len({str(p) for p in pages})!=len(pages):raise ValueError('这一页已经读取，请翻到下一页。')
    if any(a[0]<b[0] for a,b in zip(rows,rows[1:])):raise ValueError('请按从新到旧的顺序翻页。')
    return {str(i):row for i,row in enumerate(reversed(rows),1)}

class Session:
    def __init__(self,d):
        self.d=d
        self.code=d.pool
        self.pages=[]
        self.pending=[]
        self.msg='从第一页开始，选择对应卡池后读屏。'
        self.busy=False
    def capture(self):
        import queue,threading,shot
        d=self.d
        h=shot.target()
        if not h or self.busy:return
        q=queue.Queue()
        self.busy=True
        def worker():
            try:
                im,_=shot.capture(h)
                page=read(im)
                combine(self.pages+[page])
                q.put((page,'核对物品、数量和池别，漏行请重读。'))
            except ValueError as e:q.put(([],str(e)[:34]))
            except Exception:q.put(([],'未能读屏，请保持祈愿历史在前台。'))
        def poll():
            if q.empty():d.a.w.after(120,poll);return
            self.pending,self.msg=q.get()
            self.busy=False
            if d.screen is self:d.draw_wishes()
        threading.Thread(target=worker,daemon=True).start()
        d.a.w.after(120,poll)
        d.draw_wishes()
    def paint(self,text,btn):
        d=self.d
        def redraw():d.draw_wishes()
        def leave():d.screen=None;redraw()
        def turn():
            codes=list(wishes.POOLS)
            self.code=codes[(codes.index(self.code)+1)%len(codes)]
            redraw()
        def add():
            self.pages.append(self.pending)
            self.pending=[]
            self.msg='已收录，可手动翻到下一页后再读。'
            redraw()
        def save():
            if d.locked or d.sync_view in ('preview','running'):return
            books={**d.books,SLOT:{self.code:combine(self.pages)}}
            try:wishes.save(d.path,books)
            except (OSError,ValueError):self.msg='保存失败，请检查磁盘空间。';redraw();return
            d.books=books
            d.account=SLOT
            d.pool=self.code
            d.plans.pop((SLOT,self.code),None)
            d.page=0
            d.sync_show('','截图记录已保存，未修改 UID 记录。')
            leave()
        if self.busy:
            text(36,158,'正在本机识别祈愿记录…','#246c64',16,380)
            return
        title=wishes.POOLS[self.code][0]
        if not self.pages:btn(26,53,142,title+'  ›',turn)
        else:text(28,59,title,'#246c64',16,140,True)
        text(180,59,f'已收录 {len(self.pages)} 页 · {sum(map(len,self.pages))} 抽','#246c64',14,239)
        text(28,96,self.msg,'#805021',14,394)
        if self.pending:
            for i,(date,name,rank) in enumerate(self.pending):
                x=28+i//5*201;y=142+i%5*34
                text(x,y,f'{rank}★ {name}  {date[-8:]}','#235951',12,199)
            btn(26,352,99,'放弃此页',lambda:(self.pending.clear(),redraw()))
            btn(133,352,102,'重读',self.capture)
            btn(243,352,182,f'收录这 {len(self.pending)} 抽',add,True)
        else:
            text(28,156,'无需复制链接。每次只读取游戏当前页，请按从新到旧的顺序翻页。收起后可从抽卡入口继续。','#456374',14,388)
            text(28,244,'保存将替换上一次的整份「截图记录」，只保留本次所选卡池。不会合并到 UID 历史。','#805021',14,385)
            btn(26,352,104,'放弃返回',leave)
            if self.pages:btn(137,352,130,'保存并替换',save)
            btn(275,352,151,'读取当前页',self.capture,True)
