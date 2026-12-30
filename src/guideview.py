"""A single canvas-based field guide shared by the game overlay and the desktop map."""
import io,math,unicodedata
from PIL import Image,ImageTk
from guidebook import Page
W,H=472,522
import daylight as ui
from daylight import INK,GOLD,TEAL as MINT,DIM as MUTED,PAPER as PANEL

def panel(c,x,y,w,h,color,r=12,edge=''):
    return c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,fill=color,outline=edge,smooth=True,splinesteps=24)

def lines(s):
    out=[]
    for paragraph in s.splitlines():
        line='';units=0.
        for ch in paragraph.strip():
            n=1 if unicodedata.east_asian_width(ch) in 'WFA' else .62
            if units+n>26:
                out.append(line);line='';units=0.
            line+=ch;units+=n
        if line:out.append(line)
    return out

class GuideCard:
    def __init__(self,c,service,layout,back,nextpoint,mark,close=None):
        self.c=c
        self.service=service
        self.layout=layout
        self.back=back
        self.nextpoint=nextpoint
        self.mark=mark
        self.close=close
        self.active=False
        self.serial=0
        self.timer=self.img=self.tk=None
        self.drag=None
        self.bindings=[]
        self.p=None
        self.large=False
        c.bind('<B1-Motion>',self.pan,add='+')
        c.bind('<ButtonRelease-1>',self.release,add='+')
        c.bind('<MouseWheel>',self.wheel,add='+')
    def bind_item(self,item,sequence,action):
        callback=self.c.tag_bind(item,sequence,action)
        self.bindings.append((item,sequence,callback))
    def release_items(self):
        for binding in self.bindings:self.c.tag_unbind(*binding)
        self.bindings.clear()
    def dispose(self):
        self.release_items()
        self.serial+=1
        self.active=self.large=False
        self.drag=None
        self.stop_animation()
        if self.img:self.img.close()
        self.img=self.tk=self.p=self.page=None
        self.c.configure(cursor='')
    def stop_animation(self):
        if self.timer:
            self.c.after_cancel(self.timer)
            self.timer=None
    def open(self,p,done=False,force=False):
        self.dispose()
        self.p=p
        self.done=done
        self.active=True
        self.page=Page(p['key'])
        self.part=0
        self.scale=1
        self.shift=(0,0)
        self.draw()
        seq=self.serial
        def accept(page):
            if seq!=self.serial or not self.active or page.key!=self.p['key']:return
            self.page=page
            if page.image:
                try:
                    self.img=Image.open(io.BytesIO(page.image))
                    self.img.load()
                except Exception:
                    self.img=None
                    self.page=Page(page.key,page.text,status='图片读取失败',busy=False)
            self.draw()
        def start():
            if seq==self.serial and self.active:self.service.request(p,accept,force)
        self.c.after(100,start)
    def caption(self,x,y,msg,color=INK,size=14,bold=False,anchor='nw'):
        return self.c.create_text(x,y,text=msg,fill=color,anchor=anchor,font=('Microsoft YaHei UI',-size,'bold' if bold else 'normal'))
    def btn(self,x,y,w,label,fn,gold=False,h=32):
        fill,ink=ui.colors('sun' if gold else 'soft')
        shape=panel(self.c,x,y,w,h,fill,11)
        text=self.caption(x+w/2,y+h/2,label,ink,13,True,'center')
        for item in (shape,text):
            self.bind_item(item,'<Button-1>',lambda e:fn())
    def expand(self):
        self.large=not self.large
        self.scale=1;self.shift=(0,0);self.drag=None
        self.draw()
    def zoom(self,factor):
        self.scale=max(1,min(4,self.scale*factor))
        self.shift=(0,0)
        self.paint()
    def wheel(self,e):
        if self.active and self.large:self.zoom(1.25 if e.delta>0 else .8)
    def press(self,e):
        if self.large:self.drag=(e.x,e.y,*self.shift)
        else:self.expand()
    def pan(self,e):
        if self.drag and self.large:
            x,y,dx,dy=self.drag
            self.shift=(dx+e.x-x,dy+e.y-y)
            self.paint()
    def release(self,e):
        self.drag=None
    def media(self,x,y,w,h):
        self.c.create_rectangle(x,y,x+w,y+h,fill=ui.MIST,outline=ui.RULE)
        if not self.img:
            label='正在读取点位与现场图…' if self.page.busy else ('这个点位暂时没有配图' if self.page.status=='暂无配图' else '现场图未加载，可点下方刷新')
            self.caption(x+w/2,y+h/2-20,'◇',MINT,30,False,'center')
            self.caption(x+w/2,y+h/2+19,label,MUTED,14,False,'center')
            return
        self.frame=w,h
        self.photo_id=self.c.create_image(x+w/2,y+h/2)
        self.bind_item(self.photo_id,'<ButtonPress-1>',self.press)
        self.paint()
        if getattr(self.img,'is_animated',False):self.timer=self.c.after(120,self.animate)
    def paint(self):
        w,h=self.frame
        im=self.img
        factor=min(w/im.width,h/im.height)*self.scale
        a,b=min(im.width,w/factor),min(im.height,h/factor)
        dx,dy=self.shift
        x=max(0,min(im.width-a,(im.width-a)/2-dx/factor))
        y=max(0,min(im.height-b,(im.height-b)/2-dy/factor))
        self.shift=((im.width-a-2*x)*factor/2,(im.height-b-2*y)*factor/2)
        resized=im.convert('RGB').resize((round(a*factor),round(b*factor)),Image.Resampling.BILINEAR,box=(x,y,x+a,y+b))
        self.tk=ImageTk.PhotoImage(resized,master=self.c)
        self.c.itemconfig(self.photo_id,image=self.tk)
    def animate(self):
        self.timer=None
        if not self.img or not self.active or not self.c.winfo_viewable():return
        try:
            try:self.img.seek(self.img.tell()+1)
            except EOFError:self.img.seek(0)
            self.paint()
            self.timer=self.c.after(max(90,min(2000,self.img.info.get('duration',110))),self.animate)
        except (OSError,ValueError):return
    def turn(self,n):
        self.part=n
        self.draw()
    def draw(self):
        if not self.active:return
        self.stop_animation()
        self.release_items()
        c=self.c
        c.delete('all')
        w,h=self.layout(self.large)
        panel(c,4,3,w-8,h-6,PANEL,17,ui.EDGE)
        p=self.p
        num=p['key'].split('-')[-1]
        import nearby
        title=nearby.label(p)+'  ·  '+(p['place'] or p['area'])
        if self.large:
            self.caption(22,15,title[:22]+'   #'+num,GOLD,16,True)
            self.btn(w-192,10,40,'−',lambda:self.zoom(.8))
            self.btn(w-146,10,40,'＋',lambda:self.zoom(1.25))
            self.btn(w-100,10,78,'返回攻略',self.expand,True)
            self.media(19,53,w-38,h-96)
            self.caption(21,h-34,'米游社 · 原神地图     /     滚轮缩放，放大后可拖动查看细节',MUTED,12)
            return
        self.caption(23,17,'◆   米游社大地图    /    图文攻略',MINT,13,True)
        if self.close:
            self.btn(302,10,80,'返回方向',self.back)
            self.btn(388,10,60,'收起',self.close)
        else:self.btn(352,10,96,'返回地图',self.back)
        self.caption(23,46,title[:20],GOLD,19,True)
        self.caption(448,50,'#'+num,MUTED,14,True,'ne')
        self.media(24,83,424,238)
        floor=p['floor'] or ('地表或未标层' if p['layer']=='地表/未标' else p['layer'])
        self.caption(24,330,(p['area']+'  /  '+floor)[:19],MUTED,13)
        self.caption(448,330,(self.page.status+' · 点击放大' if self.img else self.page.status),MINT,13,False,'ne')
        from treasure import SPECIAL,TIPS
        from_site=bool(self.page.text)
        body=self.page.text or SPECIAL.get(p['key'],('',''))[1] or TIPS.get(p['method']) or TIPS.get(p['kind'])
        if not body:body='暂无该点的文字解法。请对照图中标记，注意所在楼层和高度。'
        if from_site and len(body)<17 and p['key'] in SPECIAL:
            body+='\n星灯提示  '+SPECIAL[p['key']][0]
        content=lines(body)
        total=max(1,math.ceil(len(content)/3))
        self.part=min(total-1,self.part)
        self.caption(24,359,'获取方法' if from_site else '星灯提示',GOLD,14,True)
        if p['method']!=p['kind']:self.caption(101,360,p['method'][:12],MUTED,13)
        if total>1:
            self.btn(307,353,141,f'{self.part+1} / {total}    下一页',lambda:self.turn((self.part+1)%total),False,27)
        for j,line in enumerate(content[3*self.part:3*self.part+3]):
            self.caption(24,388+j*22,line,MINT if line.startswith('星灯提示') else INK,15)
        c.create_line(24,460,448,460,fill=ui.RULE)
        self.btn(24,473,100,'刷新图文' if not self.page.busy else '读取中…',lambda:None if self.page.busy else self.open(p,self.done,True))
        self.btn(132,473,134,'下一个点位',self.nextpoint)
        self.btn(274,473,174,'撤销收集' if self.done else '标记已收集',self.mark,True)

