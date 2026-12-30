"""In-game atlas crop. Markers use the same world coordinates as the desktop atlas."""
from dataclasses import dataclass
from functools import lru_cache
import math,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageTk
from maptiles import TileLayer
import nearby
from regions import floor_id,same_zone

NAVY='#102239'
GOLD='#ffda88'
MINT='#50f4df'
WHITE='#f8ffff'
FAINT='#d1e4f2'
from daylight import PAPER as PANEL,IVORY,TEAL,INK,EDGE

@dataclass(frozen=True)
class View:
    mid:int
    w:int
    h:int
    x:float
    y:float
    z:float
    angle:float
    floor_id:int=0

    @classmethod
    def fit(cls,fix,p,w,h,large,north=False,area=False):
        if not same_zone(p,fix):raise ValueError('mismatched maps or floors')
        a=0. if north else fix['angle']
        cs,sn=math.cos(a),math.sin(a)
        u,v=p['x']-fix['x'],p['y']-fix['y']
        dx,dy=cs*u+sn*v,-sn*u+cs*v
        # Always keep the actor and the pin tip on the map, including far references.
        # Reserve space for the compass, scale and marker heads.
        margin_x,margin_y=(94,68) if large else (68,47)
        zoom=min(2.45 if large else 1.65,
                 max(1,w-2*margin_x)/max(1.,abs(dx)),
                 max(1,h-2*margin_y)/max(1.,abs(dy)))
        if area:zoom=min(.89,zoom*.62)
        return cls(p['mid'],w,h,(fix['x']+p['x'])/2,(fix['y']+p['y'])/2,zoom,a,floor_id(fix))

    def project(self,p):
        dx,dy=p['x']-self.x,p['y']-self.y
        cs,sn=math.cos(self.angle),math.sin(self.angle)
        return self.w/2+(cs*dx+sn*dy)*self.z,self.h/2+(cs*dy-sn*dx)*self.z

    def crop(self,tiles):
        return tiles.render(self.mid,self.w,self.h,self.x-self.w/(2*self.z),self.y-self.h/(2*self.z),
                            self.z,angle=self.angle,smooth=True,floor_id=self.floor_id)

@lru_cache(24)
def font(size,bold):
    path=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for f in (('msyhbd.ttc','msyh.ttc') if bold else ('msyh.ttc','msyhbd.ttc')):
        try:return ImageFont.truetype(str(path/f),size)
        except OSError:pass
    return ImageFont.load_default(size=size)

class Pen:
    """Antialias the UI separately so the underlying tiles are resampled only once."""
    def __init__(self,w,h):
        self.k=3
        self.layer=Image.new('RGBA',(self.k*w,self.k*h))
        self.d=ImageDraw.Draw(self.layer)
    def xy(self,*pts):return tuple(round(x*self.k) for x in pts)
    def circle(self,x,y,r,fill,edge=None,t=1):
        self.d.ellipse(self.xy(x-r,y-r,x+r,y+r),fill=fill,outline=edge,width=round(t*self.k))
    def box(self,x,y,x2,y2,r,fill,edge=None):
        self.d.rounded_rectangle(self.xy(x,y,x2,y2),r*self.k,fill,edge,width=self.k)
    def poly(self,c,*pts):
        self.d.polygon(self.xy(*pts),fill=c)
    def line(self,c,t,*pts):
        self.d.line(self.xy(*pts),fill=c,width=round(t*self.k),joint='curve')
    def label(self,x,y,txt,size,color=WHITE,*,bold=True,stroke=0):
        self.d.text(self.xy(x,y),txt,fill=color,font=font(size*self.k,bold),anchor='mm',
                    stroke_width=round(stroke*self.k),stroke_fill=NAVY)
    def symbol(self,x,y,chest,ink,bg,size=1.):
        s=size
        if chest:
            self.poly(ink,x-8*s,y-2*s,x-6*s,y-6*s,x+6*s,y-6*s,x+8*s,y-2*s,x+8*s,y+6*s,x-8*s,y+6*s)
            self.line(bg,1.4*s,x-8*s,y-s,x+8*s,y-s)
            self.box(x-1.7*s,y-1.4*s,x+1.7*s,y+2.6*s,.4,bg)
        else:
            self.poly(ink,x,y-9*s,x+2.6*s,y-2.6*s,x+9*s,y,x+2.6*s,y+2.6*s,
                      x,y+9*s,x-2.6*s,y+2.6*s,x-9*s,y,x-2.6*s,y-2.6*s)
            self.circle(x,y,1.6*s,bg)
    def pin(self,x,y,dy,chest,big):
        # The tiny dot, not the center of the marker head, is the geographic coordinate.
        r=16 if big else 13
        cy=y+dy
        self.poly(NAVY,x-8,cy,x+8,cy,x,y)
        self.poly(GOLD,x-5.5,cy,x+5.5,cy,x,y+math.copysign(2,dy))
        self.circle(x,cy,r+1,WHITE)
        self.circle(x,cy,r,GOLD,NAVY,2)
        self.symbol(x,cy,chest,NAVY,GOLD,1.13 if big else .94)
        self.circle(x,y,3.6,GOLD,NAVY,1.4)
    def compass(self,angle):
        x,y=22,31
        self.circle(x,y,13,IVORY,EDGE,.9)
        self.label(x,11,'N',10,stroke=1.1)
        u,v=-math.sin(angle),-math.cos(angle)
        for sign,col in [(1,'#db8617'),(-1,'#7a9ca0')]:
            self.poly(col,x+10*sign*u,y+10*sign*v,x+4.3*v,y-4.3*u,x-4.3*v,y+4.3*u)
    def distance_scale(self,h,z,big):
        n=next((m for m in (2000,1000,500,250,200,100,50,25,20,10,5) if m*z<= (91 if big else 54)),5)
        x,y=13,h-10
        for c,t in ((NAVY,4),(WHITE,1.5)):
            self.line(c,t,x,y-4,x,y,x+n*z,y,x+n*z,y-4)
        self.label(x+n*z/2,y-13,f'{n} m',10,stroke=1.1)

def decorate(frame,view,fix,p,targets,large,status,anchors=()):
    w,h=frame.size
    pen=Pen(w,h)
    sx,sy=view.project(fix)
    tx,ty=view.project(p)
    d=math.hypot(tx-sx,ty-sy)
    shift=27 if large else 22
    if not (sy<ty and abs(sx-tx)<24 and d<shift+26):shift=-shift
    # Keep secondary points subdued. Hide colliding points instead of displacing them.
    used=[(sx,sy,14),(tx,ty,8),(tx,ty+shift,18)]
    if large:
        for q in targets:
            if q['key']==p['key'] or not same_zone(p,q):continue
            x,y=view.project(q)
            if not (28<x<w-28 and 45<y<h-40):continue
            if any(math.hypot(x-a,y-b)<r+13 for a,b,r in used):continue
            if d and abs((x-sx)*(ty-sy)-(y-sy)*(tx-sx))/d<13:continue
            pen.circle(x,y,10,IVORY,TEAL,1.3)
            pen.symbol(x,y,nearby.direct(q),TEAL,IVORY,.69)
            used.append((x,y,10))
    for mid,wx,wy,title,layer in anchors:
        if mid!=view.mid or view.floor_id or layer not in ((None,0,2) if mid==34 else (None,0)):continue
        x,y=view.project({'x':wx,'y':wy})
        if not (30<x<w-30 and 44<y<h-35):continue
        if any(math.hypot(x-a,y-b)<r+13 for a,b,r in used):continue
        if d and abs((x-sx)*(ty-sy)-(y-sy)*(tx-sx))/d<14:continue
        pen.poly(NAVY,x,y-13,x+9,y,x,y+13,x-9,y)
        pen.poly(WHITE,x,y-11,x+7,y,x,y+11,x-7,y)
        pen.poly('#308ae9',x,y-8,x+5,y,x,y+8,x-5,y)
        pen.poly('#adf5ff',x,y-4,x+2.5,y,x,y+4,x-2.5,y)
        used.append((x,y,11))
    if d>6:
        pen.line(NAVY,4.5,sx,sy,tx,ty)
        ux,uy=(tx-sx)/d,(ty-sy)/d
        for a in range(0,int(d),10):
            b=min(a+6,d)
            pen.line('#ffe2a2',2.3,sx+ux*a,sy+uy*a,sx+ux*b,sy+uy*b)
    pen.pin(tx,ty,shift,nearby.direct(p),large)
    pen.circle(sx,sy,12 if large else 10,NAVY,WHITE,1.6)
    pen.circle(sx,sy,7 if large else 5.8,MINT)
    # Put the player label on the side away from the target.
    if large:
        ax=sx+(36 if sx>tx else -36)
        if not any(abs(ax-a)<r+17 and abs(sy-b)<r+11 for a,b,r in used):
            pen.box(ax-17,sy-10,ax+17,sy+10,6,IVORY,EDGE)
            pen.label(ax,sy,'我',12,TEAL)
    pen.compass(view.angle)
    pen.distance_scale(h,view.z,large)
    pen.box(w-66,9,w-9,33,7,IVORY,EDGE)
    pen.label(w-31,21,'缩小' if large else '放大',11,INK)
    x,y=w-53,21
    pen.line(TEAL,1.5,x-4,y,x+4,y)
    if not large:pen.line(TEAL,1.5,x,y-4,x,y+4)
    pen.label(w-51,h-12,'© miHoYo · 米游社',10,stroke=1.)
    if status:
        loading=status.startswith('加载')
        msg='底图加载中' if loading else '底图缺失 · 点此重试'
        half=43 if loading else 64
        pen.box(w/2-half,h-27,w/2+half,h-6,6,IVORY,EDGE)
        pen.label(w/2,h-17,msg,11,TEAL if loading else '#92530c')
    pen.box(.5,.5,w-.5,h-.5,10,None,EDGE)
    layer=pen.layer.resize((w,h),Image.Resampling.LANCZOS)
    image=frame.convert('RGB')
    image.paste(layer,mask=layer.getchannel('A'))
    mask=Image.new('L',(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),10,fill=255)
    return Image.composite(image,Image.new('RGB',(w,h),PANEL),mask)

class FieldMap:
    """One persistent non-activating game canvas. Never make a second map window."""
    def __init__(self,owner,shared):
        self.owner=owner
        self.c=owner.c
        self.shared=shared
        self.tiles=None
        self.large=False
        self.north=False
        self.area=False
        self.status=''
        self.photo=self.item=self.view=None
        self.key=None
        self.x,self.y=23,70
    def size(self):
        extra=32 if self.owner.fix and self.owner.fix['mid']!=2 else 0
        if not self.large:return 378,332+extra
        if self.owner.screen:
            l,t,r,b=self.owner.screen
            return min(622,r-l),min(488+extra,b-t)
        return 622,488+extra
    def clear(self):
        if self.tiles:self.tiles.wanted=set()
        self.item=self.photo=self.view=self.key=None
        self.status=''
    def reset(self):
        self.clear()
        self.large=self.north=self.area=False
    def make_image(self):
        g=self.owner
        point=g.targets[g.index]
        frame,self.status=self.view.crop(self.tiles)
        import star
        anchors=star.atlas.anchors if self.area else ()
        image=decorate(frame,self.view,g.fix,point,g.targets,self.large,self.status,anchors)
        return ImageTk.PhotoImage(image,master=self.c)
    def redraw(self):
        g=self.owner
        if self.item is None or not g.visible or g.chat.visible or g.field.active or g.waiting:return
        if not g.targets or self.key!=g.targets[g.index]['key']:return
        # Late downloads can only refresh the most recent active map image.
        photo=self.make_image()
        self.c.itemconfigure(self.item,image=photo)
        self.photo=photo
    def draw(self,w,h):
        g=self.owner
        if not self.tiles:self.tiles=TileLayer(self.c,self.redraw,shared=self.shared)
        target=g.targets[g.index]
        self.key=target['key']
        self.y=70 if g.fix['mid']==2 else 102
        self.view=View.fit(g.fix,target,w-46,h-self.y-98,self.large,self.north,self.area)
        self.photo=self.make_image()
        self.item=self.c.create_image(self.x,self.y,anchor='nw',image=self.photo)
        g.bindings.append((self.item,self.c.tag_bind(self.item,'<Button-1>',self.click)))
    def click(self,e):
        if not self.view:return
        x,y=e.x-self.x,e.y-self.y
        if self.status and not self.status.startswith('加载') and abs(x-self.view.w/2)<=70 and y>self.view.h-32:
            self.tiles.retry()
            return
        self.large=not self.large
        if not self.large:self.north=self.area=False
        self.owner.draw()
    def switch_area(self):
        if not self.large:return
        self.area=not self.area
        self.owner.draw()
    def switch_north(self):
        if not self.large:return
        self.north=not self.north
        self.owner.draw()

