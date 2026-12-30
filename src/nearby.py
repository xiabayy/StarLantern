"""Chest search in the active map and floor, shared by the HUD and atlas."""
import math
from dataclasses import dataclass
from regions import META,LAYERS,floor_id,options

NEAR=60
RINGS=(NEAR,120,180)
GRADES={'普通的宝箱','精致的宝箱','珍贵的宝箱','华丽的宝箱','奇馈宝箱','宝箱'}

def direct(p):
    return '宝箱' in p['kind']

def reward(p):
    return next((q for q in p.get('loot',()) if q in GRADES),'')

def matches(fix,p,boxes_only=False):
    mid=fix.get('mid')
    if mid not in META or p.get('mid')!=mid:return False
    if mid==2:
        if p.get('layer')!='地表/未标' or p.get('floor') or floor_id(fix):return False
    else:
        # A whole map can be underwater (34) or underground (9). The floor
        # overlay id, rather than the icon type, determines the coordinate plane.
        fid=floor_id(fix)
        if fid<0 or (fid and (mid,fid) not in LAYERS) or fid!=floor_id(p):return False
    if '解谜要素' in p.get('loot',()):return False
    if direct(p):return True
    return not boxes_only and bool(reward(p))

def distance(fix,p):
    return math.hypot(p['x']-fix['x'],p['y']-fix['y'])

def eligible(fix,p,reach=NEAR,boxes_only=False):
    return matches(fix,p,boxes_only) and distance(fix,p)<=reach

@dataclass
class Selection:
    rows:list
    reach:int
    remote:bool=False

    @property
    def caption(self):
        if self.remote:return '远处参考'
        if self.reach>NEAR:return f'已扩大到 {self.reach} 米'
        return f'{NEAR} 米内'

def select(fix,rows,*,boxes_only=False,limit=None,pin=None):
    """Use the first nonempty ring, never fill a short list with distant points.
    Beyond the last ring return one explicitly distant reference. A user can
    keep a specific active follow target as long as the caller's leash allows.
    """
    if not fix or fix.get('mid') not in META or limit==0:return Selection([],NEAR)
    closest=None
    chosen=None
    ranked=[]
    for p in rows:
        if not matches(fix,p,boxes_only):continue
        d=distance(fix,p)
        if not math.isfinite(d):continue
        item=(d,p['key'],p)
        if pin and pin['key']==p['key']:chosen=item
        if closest is None or item[:2]<closest[:2]:closest=item
        if d<=RINGS[-1]:ranked.append(item)
    if closest is None:return Selection([],NEAR)
    anchor=chosen or closest
    if anchor[0]>RINGS[-1]:return Selection([anchor[2]],RINGS[-1],True)
    reach=next(r for r in RINGS if anchor[0]<=r)
    points=[p for d,k,p in sorted(ranked,key=lambda x:x[:2]) if d<=reach]
    if limit is not None:
        points=points[:limit]
        if chosen and chosen[2] not in points:points[-1]=chosen[2]
    return Selection(points,reach)

def search(atlas,fix,limit=8,*,boxes_only=False,pin=None):
    pending=(p for p in atlas.rows if p['key'] not in atlas.done)
    return select(fix,pending,boxes_only=boxes_only,limit=limit,pin=pin)

def nearest(atlas,fix,limit=8,*,boxes_only=False):
    return search(atlas,fix,limit,boxes_only=boxes_only).rows

def suggest_floor(atlas,fix,selection,*,boxes_only=False):
    """Offer a one-click cross-check. Never promote another floor automatically."""
    if fix['mid']==2 or fix.get('manual'):return fix
    clean={k:v for k,v in fix.items() if k not in ('suggested_floor','alternative_distance')}
    if selection.rows and selection.reach==NEAR:return clean
    other=set(options(clean)[1:])
    if not other:return clean
    candidates=[]
    for p in atlas.rows:
        if p['mid']!=clean['mid'] or p['key'] in atlas.done:continue
        fid=floor_id(p)
        if fid not in other:continue
        d=distance(clean,p)
        if d<=30 and matches(dict(clean,floor_id=fid,floor=''),p,boxes_only):
            candidates.append((d,fid))
    if not candidates:return clean
    d,fid=min(candidates)
    return dict(clean,suggested_floor=fid,alternative_distance=round(d))

def bearing(fix,p):
    dx=p['x']-fix['x']
    dy=p['y']-fix['y']
    dist=math.hypot(dx,dy)
    a=math.atan2(dy,dx)-fix['angle']
    clock=round(a*6/math.pi+3)%12 or 12
    compass=('东','东南','南','西南','西','西北','北','东北')[round(math.atan2(dy,dx)*4/math.pi)%8]
    fraction=dist/max(1,fix['radius'])
    if dist<4:
        return ('已到宝箱点附近' if direct(p) else '已到解谜点附近'),'请核对高度和图文攻略',0.,0.
    end='小地图外' if fraction>1 else ('到宝箱点' if direct(p) else '到解谜点')
    # Keep the direction pointer inside the dial even for an off-screen goal.
    offset=min(.82,fraction)
    return f'小地图 {clock} 点方向  ·  {compass}',f'平面约 {dist:.0f} 米  ·  {end}',math.cos(a)*offset,math.sin(a)*offset

def label(p):
    if direct(p) or not reward(p):return p['kind']
    grade=reward(p).replace('的宝箱','宝箱')
    if len(set(p.get('loot',())))>1:grade='多种宝箱'
    return p['kind']+' → '+grade

def describe(fix,p):
    from treasure import TIPS,SPECIAL
    where,span,_,_=bearing(fix,p)
    main=label(p)
    if direct(p):main+='  ·  '+(p['place'] or p['area'])
    title=main[:15]+'  #'+p['key'].split('-')[-1]
    tip=SPECIAL.get(p['key'],('',''))[1] or TIPS.get(p['method']) or TIPS.get(p['kind'])
    if not direct(p):
        tip='指向解谜点，完成后再找奖励。'+(tip or '点图文查看具体条件。')
    return title,where+'\n'+span,tip or TIPS['直接获取']

