"""Light character sheet used by both the UID page and the local PNG export."""
import io,zipfile,os,math
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops,ImageColor
import growth as db, relic, artwork, showcase

FONTS=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
PACK=Path(__file__).with_name('portraits.pack')
INK='#1e252e'
NOTE='#535e67'
DIM='#777f88'
TEAL='#187666'
ACTIVE='#225675'
SHEET='#f4f6f9'
LINE='#e4e8ec'
WHITE='#ffffff'
PALETTE={
    '风':('#19866f','#b6e0d7'),'火':('#b6533a','#f7c4ac'),'水':('#2070a6','#aed6f0'),
    '草':('#62812e','#d9eab2'),'雷':('#7954a3','#dac8f2'),'岩':('#9b681d','#f4dda7'),
    '冰':('#2785a1','#bce8f1')}
def colors(name):
    el=db.PEOPLE.get(name,{}).get('element','')
    return el,*PALETTE.get(el,(TEAL,'#c1ded9'))

def grade(score):
    if score is None:return '—',NOTE,'#f3f4f6'
    for gate,tag,ink,bg in [(100,'MAX','#995d0b','#fff0c9'),(80,'SSS','#106b57','#dff6eb'),
                             (72,'SS','#1c5c80','#e0effa'),(65,'S','#5c529b','#ece8fb'),
                             (55,'A','#866026','#faf0dd'),(45,'B','#4b6173','#e8eef5'),(0,'C','#636970','#edf0f3')]:
        if score>=gate:return tag,ink,bg
    return '—',NOTE,'#f3f4f6'

def counted(piece,review):
    nums=piece.get('upgrades')
    if not nums or review['total'] is None:return None
    return sum(nums.get(k,0) for k in review['hits'])

def sample():
    """Illustrative build, no account ID. All scores go through the real reviewer."""
    facts=[
        [('元素精通',117,5),('暴击率',3.5,0),('防御力%',6.6,0),('暴击伤害',7.8,0)],
        [('暴击率',3.9,0),('生命值%',4.7,0),('元素充能效率',18.1,2),('元素精通',82,3)],
        [('暴击伤害',5.4,0),('元素充能效率',16.2,2),('暴击率',7.4,1),('攻击力%',9.3,1)],
        [('暴击率',3.5,0),('元素充能效率',25.3,4),('暴击伤害',11.7,1),('攻击力',14,0)],
        [('暴击率',3.1,0),('元素充能效率',16.2,2),('防御力',44,1),('暴击伤害',11.7,1)]]
    gear={}
    for i,(slot,sub) in enumerate(zip(relic.SLOTS,facts)):
        group='炽烈的炎之魔女' if i==1 else '翠绿之影'
        gear[slot]=dict(slot=slot,group=group,name=showcase.PIECES.get((group,slot),slot),
              wearer='砂糖',stars=5,level='20',warn=[],main=relic.FIXED.get(slot,'元素精通'),
              main_value=['4780','311','187','187','187'][i],subs=[(k,v) for k,v,x in sub],
              upgrades={k:x for k,v,x in sub},cv=round(sum(v*(2 if k=='暴击率' else 1) for k,v,_ in sub if k in ('暴击率','暴击伤害')),1))
    for x in gear.values():x['example']=True
    return dict(name='砂糖',level='95',cons=6,friendship=10,talents='10 / 10 / 10',bonuses=(0,3,3),
        weapon='寝正月初晴',weapon_info='Lv.90   精炼 1',weapon_stars=5,weapon_stats=[('基础攻击','542'),('元素精通','265')],
        stats=list(zip(('生命','攻击','防御','精通','暴击','暴伤','充能'),('14,789','1,142','819','1,022','23.3%','86.5%','175.8%'))),
        bonus=('风元素伤害加成','39.0%'),pieces=gear)

def reviews(hero):return {k:relic.review(x,hero['name']) for k,x in hero['pieces'].items()}
def mean_score(revs):
    values=[r['total'] for r in revs.values() if r['total'] is not None]
    return (round(sum(values)/len(values),1) if values else None),len(values)

def short(k):
    return k.replace('元素充能效率','元素充能').replace('元素伤害加成','伤加成').replace('物理伤害加成','物伤加成').rstrip('%')
def fmt(s):
    s=str(s)
    return f'{int(s):,}' if s.isdecimal() and len(s)==4 else s

@lru_cache(90)
def font(sz,bold=False,num=False):
    face=('consolab.ttf' if bold else 'consola.ttf') if num else ('msyhbd.ttc' if bold else 'msyh.ttc')
    try:return ImageFont.truetype(str(FONTS/face),sz)
    except OSError:return ImageFont.truetype(str(FONTS/'simhei.ttf'),sz)

@lru_cache(16)
def packed(file):
    try:
        with zipfile.ZipFile(PACK) as z, Image.open(io.BytesIO(z.read(file))) as im:
            return im.convert('RGBA')
    except (KeyError,OSError,zipfile.BadZipFile,ValueError):return None

def portrait(hero):
    n=hero.get('art',hero['name'])
    if n.endswith('旅行者'):n='旅行者'
    im=packed(n+'.webp')
    return im if im is not None else artwork.thumb(artwork.resolve(n),256)

def rgb(hex):return ImageColor.getrgb(hex)
def mix(a,b,t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))
def blend(a,b,t):return mix(rgb(a),rgb(b),t)
def ramp(stops,h,mode='RGB'):
    im=Image.new(mode,(1,h))
    steps=[]
    for (a,v),(b,w) in zip(stops,stops[1:]):
        span=round(b*h)-round(a*h)
        steps.extend(mix(v,w,k/span) if mode=='RGB' else round(v+(w-v)*k/span) for k in range(span))
    im.putdata(steps)
    return im

class Pen:
    """Layout units match the 2160 by 1140 share sheet, fonts adapt to the viewport."""
    def __init__(self,width,height,units=2160,aa=True,base=SHEET):
        self.width=width;self.height=height
        self.mul=2 if aa and width<units*.91 else 1
        self.scale=width*self.mul/units
        self.w=units;self.h=height*self.mul/self.scale
        self.im=Image.new('RGB',(width*self.mul,height*self.mul),base)
        self.d=ImageDraw.Draw(self.im)
    def pt(self,*args):return tuple(round(x*self.scale) for x in args)
    def px(self,x):return max(1,round(x*self.scale))
    def box(self,x,y,w,h,bg=WHITE,r=12,edge=None):
        self.d.rounded_rectangle(self.pt(x,y,x+w,y+h),self.px(r),fill=bg,outline=edge,width=self.px(1.4))
    def line(self,x,y,w,col=LINE):
        self.d.line(self.pt(x,y,x+w,y),fill=col,width=self.px(1.35))
    def text(self,x,y,s,sz=22,col=INK,bold=False,anchor='l',num=False,limit=None):
        s=str(s).replace('\n',' ')
        if not s:return 0
        # Avoid compressing Chinese labels below the native text size in a compact window.
        sz=max(sz*self.scale,11*self.mul)
        if num:sz*=1.08
        size=round(sz)
        f=font(size,bold,num)
        if limit:
            bound=self.px(limit)
            length=f.getlength(s)
            if length>bound:
                size=max(round(9.7*self.mul),int(size*bound/length))
                f=font(size,bold,num)
                if f.getlength(s)>bound:
                    while len(s)>1 and f.getlength(s+'…')>bound:s=s[:-1]
                    s=s+'…'
        l,t,r,b=f.getbbox(s)
        xx,yy=self.pt(x,y)
        self.d.text((round(xx-{'l':l,'r':r,'c':(l+r)/2}[anchor]),round(yy-(b+t)/2)),s,font=f,fill=col)
        return (r-l)/self.scale
    def chip(self,x,y,w,h,s,bg,color,sz=20,r=8,bold=True,num=False):
        self.box(x,y-h/2,w,h,bg,r)
        self.text(x+w/2,y,s,sz,color,bold,'c',num,w-7)
    def image(self,im,x,y,w,h=None,color=None):
        if im is None:return
        f=min(self.px(w)/im.width,self.px(h or w)/im.height)
        data=im.resize((max(1,round(im.width*f)),max(1,round(im.height*f))),Image.Resampling.LANCZOS)
        if color:
            mask=data.getchannel('A')
            data=Image.new('RGBA',data.size,color)
            data.putalpha(mask)
        xx,yy=self.pt(x,y)
        self.im.paste(data,(xx-data.width//2,yy-data.height//2),data)
    def icon(self,key,x,y,w,h=None):
        self.image(artwork.thumb(artwork.resolve(key),max(96,self.px(w))),x,y,w,h)
    def inset(self,im,x,y,r=23):
        mask=Image.new('L',im.size)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,im.width-1,im.height-1),self.px(r),fill=255,outline=0,width=self.px(1.3))
        self.im.paste(im,self.pt(x,y),mask)
    def panels(self,rects):
        mask=Image.new('L',self.im.size)
        under=ImageDraw.Draw(mask)
        for x,y,w,h,r in rects:
            under.rounded_rectangle(self.pt(x,y+6,x+w,y+h+6),self.px(r),fill=28)
        self.im.paste('#4e6070',(0,0,*self.im.size),mask.filter(ImageFilter.GaussianBlur(self.px(10))))
        for x,y,w,h,r in rects:self.box(x,y,w,h,WHITE,r,'#dfe5e9')
    def finish(self):
        if self.mul==1:return self.im
        return self.im.resize((self.width,self.height),Image.Resampling.LANCZOS)

def hero_bg(p,h,x,y,w,height,r=26,compact=False):
    el,accent,tone=colors(h['name'])
    size=p.pt(w,height)
    img=ramp([(0,blend(WHITE,tone,.14)),(.23,rgb(tone)),(.47,blend(WHITE,tone,.82)),(.7,blend(WHITE,tone,.12)),(1,rgb(WHITE))],size[1]).resize(size)
    pic=portrait(h)
    if pic is not None:
        k=size[1]*(.91 if not compact else 1.13)/pic.height
        if pic.height<265:k=min(k,.88*size[0]/pic.width)
        art=pic.resize((round(pic.width*k),round(pic.height*k)),Image.Resampling.LANCZOS)
        alpha=art.getchannel('A')
        if not compact:
            fade=ramp([(0,0),(.079,210),(.14,255),(.62,255),(.81,46),(.92,4),(1,0)],art.height,'L').resize(art.size)
            alpha=ImageChops.multiply(alpha,fade)
        offset={'砂糖':.055,'那维莱特':.01}.get(h['name'],0)
        ix=round((size[0]-art.width)*.5+size[0]*offset)
        iy=round(size[1]*(.065 if not compact else .02))
        img.paste(art,(ix,iy),alpha)
    p.inset(img,x,y,r)

def hero_panel(p,h,player,rect):
    x,y,w,height,r=rect
    el,accent,tone=colors(h['name'])
    hero_bg(p,h,x,y,w,height,r)
    f=lambda pos:y+pos*height
    p.image(packed(el+'.png'),x+47,f(.047),38,color=accent)
    p.text(x+78,f(.046),h['name'],39,INK,True,limit=w-358)
    p.text(x+34,f(.089),f"Lv.{h['level']}    ·    {h['cons']} 命    ·    好感 {h.get('friendship','—')}",22,NOTE,True,limit=w-260)
    right=x+w-26
    if player:
        p.box(right-237,f(.027),237,height*.067,WHITE,16,LINE)
        p.text(right-16,f(.046),player['nick'],21,INK,True,'r',limit=200)
        p.text(right-16,f(.075),'UID '+player['uid'],18,NOTE,False,'r',True,211)
    elif player is None:
        p.chip(right-110,f(.05),110,40,'示例',WHITE,accent,21,12)
    p.text(x+36,f(.848),'命之座',20,NOTE)
    for i in range(6):
        on=h['cons']>i
        xx=x+153+i*54
        p.chip(xx-20,f(.848),40,40,'C'+str(i+1),accent if on else '#e9eef1',WHITE if on else '#687280',18,21,True,True)
    part=(w-88)/3
    talents=h['talents'].split(' / ')
    for i,(cap,lv,extra) in enumerate(zip(('普攻','战技','爆发'),talents,h.get('bonuses',(0,0,0)))):
        left=x+29+i*(part+15)
        boosted=str(lv).isdigit() and extra>0
        raw=str(int(lv)+extra) if boosted else str(lv)
        p.box(left,f(.892),part,.081*height,'#f1f4f5',17)
        p.box(left,f(.889),part,.08*height,WHITE,17,'#e2e7e9')
        p.text(left+18,f(.911),cap,19,NOTE)
        p.text(left+16,f(.944),'Lv.'+raw,28,accent if boosted else INK,True,num=True,limit=part-70)
        if boosted:p.text(left+part-14,f(.946),'+'+str(extra),19,NOTE,True,'r',True)

def equipment(p,slot,item,review,rect):
    x,y,w,height,r=rect
    f=lambda pos:y+height*pos
    if not item:
        p.text(x+w/2,f(.43),slot,27,NOTE,True,'c')
        p.text(x+w/2,f(.55),'未装备或未公开',20,DIM,False,'c')
        return
    rarity=item.get('stars',5)
    s=min(91,height*.15)
    top=f(.033)
    p.box(x+17,top,s,s,{5:'#f8ebd3',4:'#eee8fb',3:'#e0f1f9'}.get(rarity,'#ecf3eb'),19)
    p.icon(item['group']+'/'+slot,x+17+s/2,top+s/2,s*.97)
    p.chip(x+17+s-38,top+s-5,55,29,'+'+(item.get('level') or '?'),'#272c35',WHITE,18,9,True,True)
    tx=x+36+s
    p.text(tx,f(.055),slot,20,NOTE)
    label,ink,bg=grade(review['total'])
    if review['total'] is not None:
        p.text(tx,f(.108),review['score'],34,INK,True,num=True,limit=w-s-42)
        p.chip(tx,f(.175),max(55,24+13*len(label)),min(height*.05,31),label,bg,ink,19,7,True,True)
    else:
        p.text(tx,f(.136),f'{rarity} 星' if rarity<5 else review['score'],22,NOTE,True,limit=w-s-41)
    p.text(x+18,f(.24),item.get('group') or '未选套装',21,NOTE,limit=w-30)
    p.box(x+12,f(.285),w-24,.108*height,'#f0f1f4',13)
    p.text(x+22,f(.34),(short(item['main']) if p.width>=1070 else db.short(item['main']).rstrip('%')),21,INK,True,limit=w-135)
    p.text(x+w-20,f(.34),fmt(item['main_value']) or '—',27,INK,True,'r',True,109)
    for i,(k,v) in enumerate(item['subs'][:4]):
        cy=f(.467+i*.111)
        good=k in review['hits'] and not review['issues']
        bg,color=('#e7eff8',ACTIVE) if good else ('#f8f9fa','#757d86')
        p.box(x+12,cy-.045*height,w-24,.09*height,bg,11)
        count=item.get('upgrades',{}).get(k,0)
        pad=21
        value='+'+relic.value(k,v)
        vw=p.text(x+w-pad,cy,value,21,color,good,'r',True,94)
        tw=w-pad*2-vw-(41 if count else 8)
        cap=short(k)
        if p.px(tw)<len(cap)*11*p.mul:cap=db.short(k).rstrip('%')
        kw=p.text(x+pad,cy,cap,20,color,good,limit=tw)
        if count:
            side=min(27,.052*height)
            xx=x+pad+kw+8
            if not good:p.box(xx-1,cy-side/2-1,side+2,side+2,'#aab2ba',7)
            p.chip(xx,cy,side,side,str(count),ACTIVE if good else bg,WHITE if good else color,17,6,True,True)
    p.line(x+19,f(.88),w-38)
    total=counted(item,review)
    p.text(x+22,f(.929),'有效强化',19,NOTE)
    p.text(x+w-22,f(.929),f'{total} 次' if total is not None else '—',22,ACTIVE if total is not None else DIM,True,'r')

def weapon(p,h,rect):
    x,y,w,height,r=rect
    f=lambda pos:y+height*pos
    size=p.pt(w,height)
    tint='#f8ebd2' if h.get('weapon_stars')==5 else '#ede9fa' if h.get('weapon_stars')==4 else '#ebf0f4'
    grad=ramp([(0,rgb(WHITE)),(.22,rgb(WHITE)),(1,rgb(tint))],size[0])
    grad=grad.transpose(Image.Transpose.ROTATE_90).resize(size)
    mask=ramp([(0,230),(1,90)],size[1],'L').resize(size)
    p.inset(Image.composite(grad,Image.new('RGB',size,WHITE),mask),x,y,r)
    title=h['weapon']
    p.text(x+35,f(.235),'武器',21,NOTE)
    for i in range(min(h.get('weapon_stars',0),5)):
        cx=x+108+21*i;cy=f(.235)
        p.d.polygon([p.pt(cx+math.sin(j*math.pi/5)*(9 if j%2==0 else 4.3),cy-math.cos(j*math.pi/5)*(9 if j%2==0 else 4.3)) for j in range(10)],'#bf923b')
    p.text(x+34,f(.328),title or '未展示武器',36,INK,True,limit=w*.58)
    if not title:return
    p.icon(title,x+w*.815,f(.495),w*.317,height*.6)
    info=h['weapon_info'].replace('   ','  ·  ')
    p.chip(x+35,f(.456),201,min(43,height*.094),info,tint,'#745726' if h.get('weapon_stars')==5 else NOTE,20,11)
    for j,(k,v) in enumerate(h.get('weapon_stats',[])):
        ax=x+35+(w*.284+14)*j
        p.box(ax,f(.565),w*.284,.206*height,WHITE,19,LINE)
        p.text(ax+17,f(.62),short(k),20,NOTE,limit=w*.284-32)
        p.text(ax+15,f(.695),fmt(v),34,INK,True,num=True,limit=w*.284-28)

def details(p,h,revs,rect):
    x,y,w,height,r=rect
    f=lambda pos:y+height*pos
    avg,count=mean_score(revs)
    badge,ink,bg=grade(avg)
    p.text(x+30,f(.088),'面板属性',25,INK,True)
    sub=f"按「{h['name']}」配装权重计分" if h['name'] in db.BUILDS else '暂无配装权重'
    p.text(x+30,f(.164),sub,19,DIM,limit=w-56)
    caption=f'{count} 件均分  {avg:.1f}   ·   {badge}' if avg is not None else '无可评分装备'
    p.chip(x+w-294,f(.089),262,height*.082,caption,bg,ink,21,10)
    stats=list(h['stats'])+[h.get('bonus',('元素伤害加成','—'))]
    names=['生命值上限','攻击力','防御力','元素精通','暴击率','暴击伤害','元素充能效率',stats[-1][0]]
    for j,(label,(_,val)) in enumerate(zip(names,stats)):
        cx=x+30+(j//4)*(w/2)
        cy=f(.292+(j%4)*.152)
        p.text(cx,cy,label,21,NOTE,limit=w/2-145)
        p.text(cx+w/2-60,cy,val,25,ACTIVE if j in (4,5) else INK,True,'r',True,118)
        if j%4!=3:p.line(cx,cy+height*.072,w/2-60)
    p.line(x+30,f(.868),w-60)
    val=sum(v['cv'] for v in h['pieces'].values())
    p.text(x+30,f(.93),('双暴总分   '+f'{val:.1f}') if h['pieces'] else '未展示圣遗物',20,NOTE,True)
    p.text(x+w-125,f(.93),'适配分 / 100',17,DIM,False,'r')
    p.box(x+w-105,f(.897),73,height*.065,'#f9fefd',7,'#589487')
    p.text(x+w-69,f(.93),'星灯',19,TEAL,True,'c')

def layout(p):
    m=16;gap=17;wide=p.w-m*2
    height=p.h-2*m
    left=(m,m,wide*.34,height,30)
    x=m+left[2]+24
    w=p.w-x-m
    cw=(w-4*gap)/5
    split=height*.525
    slots=[(x+i*(cw+gap),m,cw,split,24) for i in range(5)]
    half=(w-20)*.484
    y=m+split+20
    bottom=height-split-20
    return left,slots,(x,y,half,bottom,25),(x+half+20,y,w-20-half,bottom,25)

def render(hero,player,width=2160,height=1140,revs=None):
    p=Pen(width,height)
    left,cards,wp,table=layout(p)
    p.panels([left,*cards,wp,table])
    revs=revs or reviews(hero)
    hero_panel(p,hero,player,left)
    for slot,rect in zip(relic.SLOTS,cards):
        equipment(p,slot,hero['pieces'].get(slot),revs.get(slot),rect)
    weapon(p,hero,wp)
    details(p,hero,revs,table)
    return p.finish(),[p.pt(*rect[:4]) if p.mul==1 else tuple(round(v*width/p.w) for v in rect[:4]) for rect in cards]

