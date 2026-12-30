from PIL import Image,ImageDraw,ImageTk
import tkinter as tk
import math,json
from pathlib import Path
from functools import lru_cache
from itertools import product
NAVY='#0c1929'; BLUE='#172c41'; GOLD='#ffda91'; LIGHT='#e8f3fb'; SEA='#77eed7'; DIM='#536f78'
from maptiles import TileLayer,META
import nearby
import daylight as ui
from regions import floor_id,layer_caption
@lru_cache(32)
def emblem(kind,size):
    n=4
    im=Image.new('RGBA',(40*n,40*n))
    d=ImageDraw.Draw(im)
    def shape(fn,points,col,edge=None,stroke=1):
        fn(tuple(round(x*n) for x in points),fill=col,outline=edge,width=max(1,int(stroke*n)))
    def circle(a,b,col,edge=None,stroke=1):shape(d.ellipse,(a,a,b,b),col,edge,stroke)
    def poly(points,col,edge=None):shape(d.polygon,points,col,edge)
    def line(points,col,stroke):d.line(tuple(x*n for x in points),fill=col,width=int(stroke*n),joint='curve')
    if kind=='anchor':
        poly((20,0,33,18,20,39,7,18),'#e6ffff',NAVY)
        poly((20,5,29,18,20,33,11,18),'#338ae4')
        poly((20,10,24,18,20,24,16,18),'#fafcff')
    else:
        col={'done':SEA,'active':GOLD,'active_puzzle':GOLD,'rare':'#e9b0ff','puzzle':'#b5cef9','box':'#d7ecff'}[kind]
        circle(1,39,NAVY)
        selected=kind in ('active','active_puzzle')
        circle(3,37,col if selected else BLUE,col,2)
        ink=NAVY if selected else col
        if kind=='done':line((10,20,17,27,30,13),ink,4)
        elif kind in ('puzzle','active_puzzle'):poly((20,7,23,17,32,20,23,23,20,33,17,23,8,20,17,17),ink)
        else:
            poly((9,18,12,12,28,12,31,18,31,28,9,28),ink)
            line((8,19,32,19),col if kind=='active' else BLUE,2)
            shape(d.rectangle,(17,18,23,23),col if kind=='active' else BLUE)
    return ImageTk.PhotoImage(im.resize((size,size),Image.Resampling.LANCZOS))
def selected_kind(p):
    return 'active' if nearby.direct(p) else 'active_puzzle'
def symbol(p,done):
    if p['key'] in done:return 'done'
    if p['kind'] in ('华丽的宝箱','珍贵的宝箱','奇馈宝箱'):return 'rare'
    return 'box' if nearby.direct(p) else 'puzzle'
class Index(tk.Canvas):
    def __init__(self,parent,atlas):
        super().__init__(parent,bg=ui.PAPER,highlightthickness=0)
        self.a=atlas
        self.start=0
        self.index=None
        self.row=58
        self.bind('<Configure>',lambda e:self.paint())
        self.bind('<MouseWheel>',lambda e:self.shift(-3 if e.delta>0 else 3))
        self.bind('<Button-1>',self.click)
        self.bind('<Up>',lambda e:self.a.jump(max(0,(self.index or 0)-1)) if self.a.view else None)
        self.bind('<Down>',lambda e:self.a.next())
    def curselection(self):return (self.index,) if self.index!=None else ()
    def selection_clear(self,*args):
        self.index=None
        self.paint()
    def selection_set(self,i):self.index=i
    def see(self,i):
        if i==0:self.start=0
        if i<self.start or i>=self.start+self.num:self.start=max(0,i-self.num//2)
        self.paint()
    def shift(self,v):
        self.start=max(0,min(self.start+v,len(self.a.view)-self.num))
        self.paint()
    def click(self,e):
        self.focus_set()
        if e.x>self.winfo_width()-10:
            self.start=int(e.y/self.winfo_height()*len(self.a.view))
            self.shift(0)
        else:
            i=self.start+e.y//self.row
            if i<len(self.a.view):self.a.jump(i)
    @property
    def num(self):return max(1,self.winfo_height()//self.row)
    def paint(self):
        if not hasattr(self.a,'view'):return
        super().delete('all')
        w,h=self.winfo_width(),self.winfo_height()
        rows=self.a.view
        self.start=min(self.start,max(0,len(rows)-self.num))
        if not rows:self.create_text(w/2,48,text='没有匹配的点位',fill=DIM,font=('Microsoft YaHei UI',-14))
        for i in range(self.start,min(len(rows),self.start+self.num+1)):
            p=rows[i];y=(i-self.start)*self.row
            active=i==self.index
            if active:
                self.create_rectangle(0,y,w,y+self.row,fill=ui.MIST,outline='')
                self.create_rectangle(0,y,3,y+self.row,fill=ui.LEAF,outline='')
            self.create_image(26,y+29,image=emblem(selected_kind(p) if active and p['key'] not in self.a.done else symbol(p,self.a.done),29))
            title=nearby.label(p) if self.a.player_mode else p['kind']
            self.create_text(51,y+18,text=title[:11]+('…' if len(title)>11 else ''),fill=ui.TEAL if active else ui.INK,font=('Microsoft YaHei UI',-14,'bold'),anchor='w')
            self.create_text(w-17,y+18,text='#'+p['key'].split('-')[-1],fill=DIM,font=('Consolas',-12),anchor='e')
            desc=p['area']+'  /  '+p['place']
            if self.a.player_mode:
                desc=f"约 {nearby.distance(self.a.fix,p):.0f} 米   ·   "+(p['place'] or p['area'])
            elif p['floor'] or p['layer']!='地表/未标':
                desc=(p['floor'] or p['layer'])+'  /  '+p['place']
            self.create_text(51,y+39,text=desc[:18],fill=DIM,font=('Microsoft YaHei UI',-12),anchor='w')
            self.create_line(48,y+57,w-15,y+57,fill=ui.RULE)
        if len(rows)>self.num:
            hh=max(18,h*self.num/len(rows))
            y=(h-hh)*self.start/(len(rows)-self.num)
            self.create_rectangle(w-6,y,w-2,y+hh,fill=ui.EDGE,outline='')
class Chart:
    def __init__(self,a,c):
        self.a=a;self.c=c
        self.tiles=TileLayer(c,self.schedule)
        self.tile_status=''
        self.last_origin=None
        self.last_projected={}
        c.bind('<Map>',self.schedule)
        self.dx=self.dy=0
        self.markers=[]
        self.pending=None
        self.back=None
        self.origin=None
        c.bind('<Configure>',self.schedule)
        c.bind('<Button-1>',self.press)
        c.bind('<B1-Motion>',self.drag)
        c.bind('<ButtonRelease-1>',self.release)
        c.bind('<MouseWheel>',lambda e:self.scale(1.3 if e.delta>0 else 1/1.3,e.x,e.y))
        c.bind('<Motion>',self.hover)
        c.bind('<Leave>',lambda e:c.delete('tip'))
    def schedule(self,*e):
        if not self.pending and self.c.winfo_viewable():self.pending=self.c.after(24,self.paint)
    def press(self,e):self.origin=e.x,e.y,self.dx,self.dy
    def drag(self,e):
        if not self.origin:return
        x,y,u,v=self.origin
        self.dx=u+e.x-x;self.dy=v+e.y-y
        self.schedule()
    def nearest(self,e):
        k=min(self.markers,key=lambda m:math.hypot(m[0]-e.x,m[1]-e.y),default=None)
        if k and math.hypot(k[0]-e.x,k[1]-e.y)<14:return k
    def release(self,e):
        if self.origin and math.hypot(e.x-self.origin[0],e.y-self.origin[1])<5:
            if self.tile_status and e.y<42 and e.x<220:
                self.tiles.retry()
                self.origin=None
                return
            k=self.nearest(e)
            if k and k[2]!=None and k[2]<len(self.a.view):self.a.jump(k[2])
        self.origin=None
    def hover(self,e):
        c=self.c;c.delete('tip')
        k=self.nearest(e)
        c.config(cursor='hand2' if k else 'fleur')
        if not k:return
        t=c.create_text(0,0,text=k[3],fill=ui.INK,font=('Microsoft YaHei UI',-13),tags='tip',anchor='nw')
        _,_,w,h=c.bbox(t)
        c.coords(t,max(9,min(e.x+15,c.winfo_width()-w-10)),max(9,e.y-36))
        l,u,r,b=c.bbox(t)
        bg=c.create_rectangle(l-7,u-4,r+7,b+4,fill=ui.IVORY,outline=ui.EDGE,tags='tip')
        c.tag_lower(bg,t)
    def center(self):
        self.dx=self.dy=0
        self.markers=[]
        if self.a.player_mode and self.a.sel:
            dx=self.a.fix['x']-self.a.sel['x']
            dy=self.a.fix['y']-self.a.sel['y']
            w,h=self.c.winfo_width(),self.c.winfo_height()
            if w<120 or h<120:w,h=730,370
            self.a.zoom=max(.075,min(self.a.zoom,(w-100)/max(1,abs(dx)),(h-100)/max(1,abs(dy))))
            self.dx=dx*self.a.zoom/2
            self.dy=dy*self.a.zoom/2
        self.schedule()
    def scale(self,f,x=None,y=None):
        before=self.a.zoom
        self.a.zoom=max(.075,min(10,before*f))
        mult=self.a.zoom/before
        xx=0 if x is None else x-self.c.winfo_width()/2
        yy=0 if y is None else y-self.c.winfo_height()/2
        self.dx=xx+(self.dx-xx)*mult;self.dy=yy+(self.dy-yy)*mult
        self.schedule()
    def paint(self):
        self.pending=None
        a=self.a;c=self.c
        if not c.winfo_viewable():return
        p=a.sel
        c.delete('all');self.markers=[];self.last_projected={}
        w,h=c.winfo_width(),c.winfo_height()
        if w<8 or h<8:return
        fix=a.fix if a.player_mode else None
        if not p and not fix:
            c.create_text(w/2,h/2,text='没有匹配点位，请调整筛选或重置',fill=DIM,font=('Microsoft YaHei UI',-15))
            return
        focus=fix if fix else p
        mid=focus['mid']
        if mid not in META:
            c.create_text(w/2,h/2,text='此区域尚未配置底图',fill=DIM,font=('Microsoft YaHei UI',-15))
            return
        z=a.zoom
        ox=focus['x']-(w/2+self.dx)/z;oy=focus['y']-(h/2+self.dy)/z
        self.last_origin=mid,ox,oy,z
        fid=floor_id(focus) if mid!=2 else 0
        frame,self.tile_status=self.tiles.render(mid,w,h,ox,oy,z,floor_id=fid)
        self.back=ImageTk.PhotoImage(frame)
        c.create_image(0,0,image=self.back,anchor='nw')
        def xy(x,y):return (x-ox)*z,(y-oy)*z
        def label(x,y,s,col,sz=13):
            for dx,dy in ((-1,0),(1,0),(0,1),(0,-1)):
                c.create_text(x+dx,y+dy,text=s,font=('Microsoft YaHei UI',-sz,'bold'),fill='#19232b')
            c.create_text(x,y,text=s,font=('Microsoft YaHei UI',-sz,'bold'),fill=col)
        def pill(x,y,s,col=LIGHT):
            col={LIGHT:ui.INK,GOLD:ui.GOLD,SEA:ui.TEAL}.get(col,ui.INK)
            tx=c.create_text(x+9,y+13,text=s,fill=col,font=('Microsoft YaHei UI',-12,'bold'),anchor='w')
            l,t,r,b=c.bbox(tx)
            bg=ui.box(c,x,y,r-x+8,26,ui.IVORY,9,ui.EDGE)
            c.tag_lower(bg,tx)
        used=[]
        if p:
            cx,cy=xy(p['x'],p['y'])
            used.append((cx,cy,21))
        if fix:
            px,py=xy(fix['x'],fix['y']);r=a.selection.reach*z
            c.create_oval(px-r,py-r,px+r,py+r,outline='#183444',width=3,dash=(7,5))
            c.create_oval(px-r,py-r,px+r,py+r,outline=SEA,width=2,dash=(7,5))
            if p:
                c.create_line(px,py,cx,cy,fill='#0c2134',width=5)
                c.create_line(px,py,cx,cy,fill=GOLD,width=3,dash=(4,3))
            used.append((px,py,14))
        def free(x,y,r):
            return all((x-u)**2+(y-v)**2>(r+t+1)**2 for u,v,t in used)
        def pin(row,x,y,kind,sz,index,txt):
            # Never move a point away from its geographic coordinate.
            if free(x,y,sz/2):
                c.create_image(x,y,image=emblem(kind,sz))
                used.append((x,y,sz/2))
            else:
                color={'done':SEA,'rare':'#f6bfff','puzzle':'#f2e3b1','anchor':'#55deff'}.get(kind,LIGHT)
                c.create_oval(x-3,y-3,x+3,y+3,fill=color,outline='#0e2134',width=1.5)
            self.markers.append((x,y,index,txt))
            if row:self.last_projected[row['key']]=(x,y)
        for m,u,v,title,layer in a.anchors:
            if m!=mid or fid or layer not in ((None,0,2) if mid==34 else (None,0)) or z<.52:continue
            x,y=xy(u,v)
            if 0<x<w and 0<y<h:pin(None,x,y,'anchor',26,None,title)
        candidates=[]
        for i,row in enumerate(a.view):
            if row['mid']!=mid or row is p:continue
            if p and not fix and not a.all_layers.get() and (row['layer'],row['floor'],floor_id(row))!=(p['layer'],p['floor'],floor_id(p)):continue
            x,y=xy(row['x'],row['y'])
            if -10<x<w+10 and -10<y<h+10:
                candidates.append((i,row,x,y))
        # At overview scales draw small location dots and avoid an icon wall.
        dense=len(candidates)>220
        for i,row,x,y in candidates:
            title=nearby.label(row)+'  ·  '+row['place']+'  #'+row['key'].split('-')[-1]
            if dense or z<.36:
                col=SEA if row['key'] in a.done else '#fff1be' if '宝箱' in row['kind'] else '#c2e1fd'
                c.create_oval(x-1.8,y-1.8,x+1.8,y+1.8,fill=col,outline='#2b3940')
                self.markers.append((x,y,i,title))
                self.last_projected[row['key']]=(x,y)
            else:pin(row,x,y,symbol(row,a.done),26 if z>=1.4 else 19,i,title)
        names=[]
        if z>.21:
            for m,name,u,v,area,parent in a.names:
                if m!=mid:continue
                x,y=xy(u,v)
                if not (42<x<w-42 and 29<y<h-32) or any(abs(x-b)<90 and abs(y-d)<36 for b,d in names):continue
                if any(abs(x-b)<42 and abs(y-d)<25 for b,d,_ in used):continue
                names.append((x,y))
                label(x,y,name,'#fff9e9',15)
        if p:
            col=SEA if p['key'] in a.done else GOLD
            c.create_oval(cx-23,cy-23,cx+23,cy+23,outline='#162643',width=4)
            c.create_oval(cx-23,cy-23,cx+23,cy+23,outline=col,width=2)
            c.create_image(cx,cy,image=emblem('done' if p['key'] in a.done else selected_kind(p),39))
            self.markers.insert(0,(cx,cy,a.list.index,'当前选中 · '+p['kind']+' #'+p['key']))
            self.last_projected[p['key']]=(cx,cy)
        if fix:
            c.create_oval(px-10,py-10,px+10,py+10,fill='#132944',outline='#f3fff9',width=2)
            c.create_oval(px-6,py-6,px+6,py+6,fill='#47ffe4',outline='')
            # Keep the projected pin and the player at their exact positions.
            for tx,ty in ((px,py-25),(px,py+25),(px-46,py),(px+46,py)):
                if not (36<tx<w-36 and 50<ty<h-38):continue
                if any(abs(tx-u)<28+r and abs(ty-v)<10+r for u,v,r in used if (u,v)!=(px,py) or r>15):continue
                label(tx,ty,'截图位置',SEA,12)
                break
        if self.tile_status:pill(13,12,self.tile_status,GOLD)
        elif not fix and p:pill(13,12,META[mid]['name']+'  /  '+(p['floor'] or p['layer']).replace('地表/未标','地表或未标层')[:16])
        elif fix:
            pill(13,12,(layer_caption(fix) if mid!=2 else '上次定位')+'  ·  '+a.selection.caption,SEA)
            if p:pill(13,42,('宝箱点' if nearby.direct(p) else '解谜点')+f'约 {nearby.distance(fix,p):.0f} 米',GOLD)
        x,y=w-37,43
        c.create_oval(x-20,y-20,x+20,y+20,outline=ui.EDGE,fill=ui.IVORY)
        c.create_polygon(x,y-17,x-6,y+2,x,y-1,x+6,y+2,fill='#d8851a')
        c.create_polygon(x,y+16,x-6,y+2,x,y+5,x+6,y+2,fill='#93b7ca')
        label(x,13,'N','#fff9e9',12)
        length=next((k for k in (1000,500,200,100,50,20,10,5) if k*z<=98),5)
        for col,size in (('#162436',5),(LIGHT,2)):
            c.create_line(18,h-18,18,h-13,18+length*z,h-13,18+length*z,h-18,fill=col,width=size)
        label(18+length*z/2,h-28,str(length)+(' m' if mid==2 else ''),LIGHT,11)
        label(w-88,h-16,'底图 © miHoYo · 米游社',LIGHT,11)
