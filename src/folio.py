"""Light paper, a windmill landscape and small hand-drawn travel tools."""
from functools import lru_cache
from pathlib import Path
from math import sin,cos,pi
from PIL import Image,ImageDraw,ImageTk

PAPER='#fffdf7'
INK='#303d39'
SOFT='#6c756b'
GREEN='#365f50'
RED='#bd5138'
RULE='#e4ded0'
LINE='#b7af98'

@lru_cache(1)
def painting():
    with Image.open(Path(__file__).with_name('meadow.png')) as im:return im.convert('RGB')

@lru_cache(16)
def scenic(root,w,h,rad,fade):
    # Draw the header at the widget size, with clipping at its top corners.
    pic=painting().resize((w,h),Image.Resampling.LANCZOS)
    if fade:
        mask=Image.new('L',(w,1))
        mask.putdata([round(255*min(1,x/(w*.42))) for x in range(w)])
        pic=Image.composite(pic,Image.new('RGB',(w,h),fade),mask.resize((w,h)))
    if rad:
        clip=Image.new('L',(w,h))
        ImageDraw.Draw(clip).rounded_rectangle((0,0,w-1,h+rad),rad,fill=255)
        pic.putalpha(clip)
    return ImageTk.PhotoImage(pic,master=root)

def landscape(c,x,y,w,h,rad=0,fade=None):
    c.illustration=scenic(c._root(),w,h,rad,fade)
    c.create_image(x,y,image=c.illustration,anchor='nw')

@lru_cache(48)
def glyph(root,name,size):
    # Small two-ink symbols drawn at high resolution to keep diagonal strokes crisp.
    S=6
    im=Image.new('RGBA',(32*S,32*S))
    d=ImageDraw.Draw(im)
    ink='#384e47';brass='#bb7931';butter='#f3cf88';sage='#b3cfb7';sky='#bad4dd'
    def coords(points):return tuple(round(z*S) for z in points)
    def box(x,y,u,v,fill=None,r=2):
        d.rounded_rectangle(coords((x,y,u,v)),radius=r*S,fill=fill,outline=ink,width=9)
    def circle(x,y,r,fill=None,outline=ink):
        d.ellipse(coords((x-r,y-r,x+r,y+r)),fill=fill,outline=outline,width=9)
    def line(*p,color=ink,weight=1.6):
        d.line(coords(p),color,round(S*weight),joint='curve')
    def shape(*p,color=None,outline=ink):
        d.polygon(coords(p),fill=color)
        if outline:line(*p,*p[:2],color=outline,weight=1.4)
    if name=='hunt':
        circle(16,16,11.5,'#fff6e4')
        circle(16,16,8.6,None,'#d9bc85')
        shape(22,9,18.5,18.5,10,23,13.5,13.5,color=sage)
        shape(22,9,18.5,18.5,13.5,13.5,color=RED,outline=RED)
        circle(16,16,1.2,PAPER,None)
    elif name=='map':
        shape(3,8,11,5,20,8,29,5,29,24,20,27,11,24,3,27,color='#fcf1ce')
        shape(11,5,20,8,20,27,11,24,color=sage)
        line(5,19,10,15,16,19,24,13,color=brass)
        circle(23,11,5,RED,RED)
        shape(19,14,23,20,27,14,color=RED,outline=None)
        circle(23,11,2,PAPER,None)
    elif name=='relic':
        for i in range(5):
            a=2*pi*i/5-pi/2
            circle(16+7*cos(a),16+7*sin(a),5.6,'#f7dbcd' if i%2 else '#ffedd6')
        circle(16,16,4.6,butter)
        circle(16,16,1.7,brass,None)
    elif name=='party':
        circle(22,12,4.5,sky)
        d.arc(coords((15,18,29,31)),180,360,ink,10)
        circle(12.5,10,5.5,sage)
        d.arc(coords((3,17,22,34)),180,360,ink,10)
        line(4,25,21,25)
    elif name=='profile':
        box(5,4,27,28,'#fdf2dc',3)
        circle(16,12,4.2,butter)
        d.arc(coords((9,18,23,29)),180,360,ink,9)
        line(10,24,22,24)
        for y in (10,16,22):line(3,y,7,y)
    elif name=='wish':
        shape(4,11,23,3,26,9,7,17,color=sky)
        box(4,10,28,26,'#fff0d7',3)
        line(10,11,10,15,10,15)
        line(10,17,10,20)
        line(10,22,10,25)
        shape(19,12,21,16,25,18,21,20,19,24,17,20,13,18,17,16,color=butter,outline=brass)
    elif name=='stamp':
        d.rounded_rectangle(coords((1,1,31,31)),5*S,fill=RED)
        for x,y,r in [(7,13,2.5),(13,9,2.6),(20,9,2.6),(25,14,2.4),(16,20,5.8),(12,22,4.2),(21,22,4.2)]:
            circle(x,y,r,'#fff5df',None)
    elif name=='book':
        shape(3,6,9,5,16,8,23,5,29,6,29,25,22,24,16,27,10,24,3,25,color='#fff4dd')
        line(16,8,16,26)
        shape(21,3,25,3,25,15,23,13,21,15,color=RED,outline=None)
        line(6,11,12,12,color=brass)
        line(6,15,12,16,color=brass)
    return ImageTk.PhotoImage(im.resize((size,size),Image.Resampling.LANCZOS),master=root)

def icon(c,name,x,y,size):
    photo=glyph(c._root(),name,size)
    if not hasattr(c,'folio_icons'):c.folio_icons={}
    c.folio_icons[name,size]=photo
    return c.create_image(x,y,image=photo)

def heading(c,name,x,y):
    c.create_text(x,y,text=name,fill=INK,font=('STXingkai',-35),anchor='w')
    icon(c,'stamp',x+81,y-3,17)
