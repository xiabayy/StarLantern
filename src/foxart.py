"""Original articulated two-dimensional fox. Design space is 200 by 200.
Shapes are Bezier paths drawn at runtime, including expressions and props.
"""
from math import cos,sin,pi,exp
from functools import lru_cache
from PIL import Image, ImageDraw

@lru_cache(720)
def path(ops):
    out=[ops[0]]
    for a in ops[1:]:
        if len(a)==2:out.append(a);continue
        x,y=out[-1]
        u,v,s,t,l,r=a
        for i in range(1,13):
            p=i/12;q=1-p
            out.append((x*q**3+3*u*p*q*q+3*s*p*p*q+l*p**3,y*q**3+3*v*p*q*q+3*t*p*p*q+r*p**3))
    return out

class Pen:
    def __init__(self,scale):
        self.image=Image.new('RGBA',(200*scale,200*scale))
        self.d=ImageDraw.Draw(self.image)
        self.s=scale*.93
        self.joint()
    def joint(self,x=0,y=0,angle=0,dx=0,dy=0,flip=1,stretch=1):
        k=self.s;co=cos(angle)*k;si=sin(angle)*k
        self.a=co*flip;self.b=-si*stretch;self.c=si*flip;self.e=co*stretch
        self.x=(x+dx+9)*k-self.a*x-self.b*y
        self.y=(y+dy+11)*k-self.c*x-self.e*y
    def point(self,x,y):
        return round(self.x+self.a*x+self.b*y),round(self.y+self.c*x+self.e*y)
    def shape(self,fill,*ops,edge=None,width=2):
        points=[self.point(*p) for p in path(ops)]
        if fill:self.d.polygon(points,fill)
        if edge:
            if fill:points.append(points[0])
            self.d.line(points,edge,width=max(1,round(width*self.s)),joint='curve')
    def line(self,col,width,*ops):
        self.shape(None,*ops,edge=col,width=width)
    def oval(self,x,y,rx,ry,col,edge=None,w=1.5):
        a,b=self.point(x,y)
        rx=round(rx*self.s);ry=round(ry*self.s)
        self.d.ellipse((a-rx,b-ry,a+rx,b+ry),col,edge,max(1,round(self.s*w)))
    def star(self,x,y,r,fill='#ffe095',edge='#945329'):
        self.shape(fill,*[(x+sin(i*pi/5)*r*(.51 if i%2 else 1),y-cos(i*pi/5)*r*(.51 if i%2 else 1)) for i in range(10)],edge=edge,width=1.1)

def bump(t,at,length):
    return max(0,1-abs(t-at)/length)**2

def draw(coat='snow',act='idle',t=0,gaze=(0,0),scale=3,amount=1):
    pen=Pen(scale)
    P,L,O,J=pen.shape,pen.line,pen.oval,pen.joint
    snow=coat=='snow'
    ink='#493337' if snow else '#512f29'
    fur,shade,light,tip,accent=('#fff7e6','#e3cbba','#fffef8','#91706a','#bc8271') if snow else ('#eb8640','#bd542c','#ffae52','#66362e','#af4525')
    cream='#fff9ea';white='#fffef8';tan='#efd5b2'
    scarf,dark,bright=('#3f9b8d','#235b5d','#83d7b8') if snow else ('#366686','#263d5e','#79b4bd')
    moving=act in ('wave','joy','hop','eat','drag','pat','tickle','play','land')
    sleep=amount if act=='sleep' else 0
    pat=act in ('pat','joy')
    happy=pat or act in ('hop','tickle')
    drag=act=='drag'
    food=act=='eat'
    tickle=act=='tickle'
    scan=act=='scan'
    gx,gy=gaze
    if sleep:gx=gy=0
    bounce=0
    if act=='hop':bounce=-abs(sin(pi*t*2))*10*max(0,1-t*.85)
    if act=='land':bounce=5*exp(-t*7)*sin(21*t)
    breath=sin(t*2.6)*1.3
    bob=bounce+breath+(2.8*sin(t*10) if pat or tickle else 0)
    tilt=.073*gx+(.14*sin(t*6) if pat else .11 if act=='wave' else -.15 if scan else .09*sin(5*t) if drag else 0)
    hx=3*gx+(3*sin(t*10) if tickle else 0)
    hy=bob+gy*2+sleep*23+(4*sin(t*9) if food else 0)+(-4 if drag else 0)
    # The tail pivots low on the back. Its tip lags the body.
    wag=.08*sin(2*t)+.034*sin(4*t-.6)
    if moving:wag=.14*sin(8*t-.7)
    if tickle:wag=.22*sin(t*14)
    J(124,143,wag+.18*sleep,dx=-6*sleep,dy=bounce+3*sleep)
    outline=((105,153),(112,120,138,125,150,106),(161,90,154,78,152,73),
             (175,78,188,96,187,118),(191,114),(193,134,181,147,174,152),
             (181,151),(165,173,130,172,105,159))
    P(fur,*outline,edge=ink,width=2.7)
    P(shade,(113,152),(142,162,172,146,186,119),(187,135,175,147,169,153),
      (176,153),(161,167,124,172,108,155))
    P(cream if not snow else '#c4a79e',(154,75),(177,84,186,100,186,119),(189,117),
      (189,121,187,126,186,129),(181,121,171,117,161,118),(165,125),(157,121,146,118,141,118),
      (147,113,166,97,154,75))
    L(light,2,(157,111),(166,100,163,92,162,88))
    L(accent,1.4,(158,149),(168,145,172,138,175,132))
    # Haunches, white chest, hind feet.
    J(90,151,.04*sin(t*7) if drag else 0,dy=bounce+(-2 if drag else 0))
    P(fur,(54,105),(45,120,37,145,48,158),(61,171,120,170,131,156),(141,141,125,114,117,107),edge=ink,width=2.6)
    P(shade,(44,140),(58,153,114,158,132,136),(137,155,124,164,110,164),(51,162),(45,155))
    P(cream,(66,116),(55,136,57,151,67,162),(83,169,107,164,117,158),(121,146,110,122,105,117))
    for side in (-1,1):
        x=87+side*32
        y=158+(6+3*sin(8*t+side) if drag else 0)
        O(x,y,15,10,cream,ink,2.4)
        L('#c29077',1.2,(x-4,y+7),(x-4,y+4))
        L('#c29077',1.2,(x+1,y+8),(x+1,y+5))
    # Windblown neckerchief and enamel star clasp.
    J(120,126,.08*sin(t*3.5),dy=bob*.65)
    P(scarf,(119,122),(136,126,143,117,159,121),(151,129),(158,134),(143,138,131,136,119,127),edge=ink,width=2.3)
    L(bright,2,(130,127),(144,126))
    J(87,124,tilt*.45,dy=bob*.65)
    P(scarf,(40,108),(48,126,60,133,77,139),(87,150),(99,138),(125,132,135,121,135,108),edge=ink,width=2.6)
    L(dark,2,(61,128),(86,138,115,129,121,125))
    L(bright,1.8,(72,135),(86,143))
    O(87,136,9,9,'#e49536',ink,1.7)
    pen.star(87,136,7.1,'#fff0a5','#95542a')
    # Pivot each ear at the skull rather than stretching the whole face.
    for side in [-1,1]:
        fx=87+side*43
        flick=.17*bump(t%6.1,2.1+.32*side,.25)-.11*bump(t%6.1,2.27+.32*side,.19)
        fold=.56*sleep+(.28+sin(t*9)*.13 if pat else .38 if drag else .03*sin(3.5*t+side))
        J(fx,62,tilt+side*(flick+fold),hx,hy+tilt*side*43,side)
        def ear(*ops):
            return [tuple(n+fx if i%2==0 else n for i,n in enumerate(a)) for a in ops]
        P(fur,*ear((-25,46),(-14,30,9,12,18,12),(25,13,27,47,17,70),(-14,67)),edge=ink,width=2.8)
        P(tip,*ear((0,21),(8,15,15,13,18,13),(21,14,22,26,22,32),(17,25),(15,29),(10,22),(7,26)))
        P('#ed9982',*ear((-12,46),(-3,34,10,24,15,23),(19,32,17,51,13,61)),edge=accent,width=1.6)
        P('#ffccb0',*ear((-6,52),(2,37,11,32,14,31),(13,46,12,49,8,57)))
        P(cream,*ear((-10,52),(-1,43,7,42,11,42),(8,48),(15,46),(13,54,6,60,2,60)))
    # Cloud-shaped cheek ruffs and stray forelock.
    J(87,88,tilt,hx,hy)
    face=((87,37),(63,33,37,49,30,73),(28,82,23,87,15,88),(17,94,21,98,25,100),
          (19,103),(29,118,54,128,86,128),(120,128,143,118,154,103),(148,101),
          (154,98,157,93,159,88),(151,90,146,83,143,73),(139,51,115,36,87,37))
    P(fur,*face,edge=ink,width=2.8)
    P(shade,(30,80),(39,54,57,40,86,39),(45,48,43,73,42,81),(37,89,25,92,20,91))
    P(light,(48,62),(65,34,109,35,128,62),(112,53,87,50,70,57),(74,52),(65,52,56,56,48,62))
    P(cream,(18,90),(34,91,48,88,61,94),(73,100,75,94,87,95),
      (100,94,101,101,115,94),(130,87,143,92,156,90),(153,96,146,100,143,101),
      (151,104),(136,121,109,127,86,126),(48,126,30,113,22,104),(30,100),(25,99,20,94,18,90))
    P(tan,(23,104),(49,121,117,131,150,104),(128,134,47,135,23,104))
    L(ink,2.4,(64,39),(68,34,75,33,81,34),(77,29),(85,28,91,32,94,36),(103,33,108,34,111,36))
    P(fur,(65,41),(72,34,76,35,84,36),(80,30),(88,31,91,34,93,39),(105,35),(114,39),(100,47))
    L(accent,1.5,(79,53),(83,54,89,51,91,47))
    # Ears carry a small leaf pin.
    P('#6a9d72',(128,54),(121,49,118,41,121,35),(131,37,133,46,128,54),edge=ink,width=1.5)
    P('#acd18b',(128,54),(130,43,141,41,148,44),(144,54,137,56,128,54),edge=ink,width=1.5)
    O(129,53,4,4,'#efad40',ink,1.4)
    # Eyebrows, cheeks, irises and eyelids.
    blink=max(bump(t%4.8,3.55,.185),bump(t%9.6,3.86,.12))
    for side in (-1,1):
        ex=87+side*28
        ey=84
        O(ex+side*7,101,10,4.9,'#ff9b8d' if happy else '#ffb4a1')
        for k in (-3,1,5):
            x=ex+side*7+k
            L('#e87e6b',1,(x,99),(x-1.6,102))
        O(ex-3*side,65 if not drag else 62,5.2,2.4,'#ae7970' if snow else '#ffe9bb')
        if sleep>.45:
            L(ink,2.9,(ex-9,ey+2),(ex-5,ey+8,ex+6,ey+8,ex+10,ey+2))
        elif happy or (food and sin(9*t)<.05):
            L(ink,3.2,(ex-10,88),(ex-6,76,ex+6,76,ex+10,88))
        elif blink>.34:
            L(ink,2.5,(ex-10,85),(ex+10,85))
        else:
            x=ex+gx*3.2;y=ey+gy*2.7
            O(ex,ey,11.3,13.4,white)
            O(x,y,9.5,12.2,'#462e32')
            O(x,y+3.6,7.6,7.1,'#976138' if snow else '#327574')
            O(x,y-2,6.9,8.5,'#362632')
            L('#ffce79' if snow else '#9ce1cb',1.9,(x-4.6,y+7),(x-2,y+10,x+3,y+9,x+5,y+6))
            O(x-3.5,y-5.6,3.7,3.6,white)
            O(x+4,y+1.8,1.6,1.65,white)
            L(ink,2.3,(ex-10,ey-4),(ex-8,ey-15,ex+7,ey-17,ex+11,ey-6))
    O(87+gx,95,4.4,3.2,ink)
    O(85.8+gx,94,1.2,.75,'#d39174')
    if drag or act=='think':
        O(87,103,3,3.2,'#983f47',ink)
    else:
        if happy or food or (act=='talk' and sin(t*18)>.08):
            P('#ab4c50',(80,101),(82,114,93,114,94,101),edge=ink,width=1.6)
            O(87,108,3.8,2.7,'#ff9889')
        L(ink,1.85,(77,99),(79,104,84,104,87,99),(90,104,95,104,97,99))
    # Paws with beans, holding props or reaching out.
    J(87,136,dy=bob*.6)
    if food:
        O(87,123,18,18,'#c7803b',ink,2.3)
        O(87,120,16,14,'#efbb67')
        for x,y in [(83,111),(94,117),(79,124),(90,128),(98,125)]:O(x,y,2,2,'#9c562b')
        for i in range(int(t*2)%4):O(99+3*i,106-5*i,1.6,1.5,'#dd903b')
    for side in (-1,1):
        reach=act in ('wave','play') and side==-1
        x=87+side*(16 if food else 44 if reach else 15)
        y=129 if food else 122+sin(t*12)*6 if reach else 161 if drag else 150
        if sleep>.4:y=158
        J(x,y,(-.5+.35*sin(t*12) if reach else side*.11),dy=bounce+.4*breath)
        if reach:
            P(fur,(x+2,y),(x+20,y+9),(x+20,y+25),(x-4,y+14),edge=ink,width=2)
        O(x,y,11 if reach else 10,12 if reach else 10,cream,ink,2.1)
        if reach:
            O(x,y+3,5,3.7,'#e99080')
            for j in (-1,0,1):O(x+j*5,y-4+abs(j),1.9,2.3,'#f6aa98')
        else:
            for j in (-1,1):L('#bf8c70',1.15,(x+j*3,y+8),(x+j*3,y+5))
    if scan:
        J(117,86,dy=bob)
        L(ink,7,(129,99),(151,128))
        L('#ac743b',3,(129,99),(150,127))
        O(117,86,22,22,None,ink,5)
        O(117,86,21,21,None,'#f2c35d',2.7)
        L('#ffffff',3,(103,86),(102,80,106,75,110,74))
    J()
    if pat or food:
        for n in (0,1):
            q=(t*.9+n*.56)%1
            if q>.9:continue
            x=24+145*n+sin(7*q)*4;y=62-44*q
            J(0,0,.1,dx=x,dy=y,stretch=1)
            P('#f47573',(0,6),(-16,-4,-5,-12,0,-5),(6,-12,14,-4,0,6),edge='#9b4442',width=1.2)
    elif act=='think' or sleep:
        for i in range(3):
            y=58-i*14+sin(4*t+i)*2;x=161+i*10
            if sleep:
                s=6+i*2
                L('#486b77',2,(x,y),(x+s,y),(x,y+s),(x+s,y+s))
                L('#fff9e9',.85,(x,y-1.5),(x+s,y-1.5))
            elif int(t*4)%4>=i:O(x,y,4,4,'#ffd37a',ink)
    elif act in ('hop','wave','play','tickle'):
        pen.star(18,57+5*sin(t*7),6)
        pen.star(175,48+4*sin(t*8),8)
    return pen.image

def frame(coat,act,t,gaze=(0,0),amount=1):
    return draw(coat,act,t,gaze,3,amount).resize((200,200),Image.Resampling.LANCZOS)
