"""Shared identity for the minimap, points, tiles and reference index."""
import json
from pathlib import Path
from collections import defaultdict

BASE=Path(__file__).resolve().parent
META={int(k):v for k,v in json.loads((BASE/'tiles.json').read_bytes()).items()}
REALMS=tuple(m for m in META if m!=2)
LAYERS={(l['mid'],l['id']):l for l in json.loads((BASE/'layers.json').read_bytes())}
POINTS={f"{m}-{p}":n for (m,n),layer in LAYERS.items() for p in layer['points']}
BY_NAME=defaultdict(list)
for (m,n),layer in LAYERS.items():
    BY_NAME[m,layer['floor']].append(n)

def floor_id(p):
    if p.get('floor_id'):return p['floor_id']
    if not p.get('floor'):return 0
    if p.get('key') in POINTS:return POINTS[p['key']]
    found=BY_NAME.get((p['mid'],p['floor']),())
    return found[0] if len(found)==1 else -1

def title(fix,short=False):
    mid=fix['mid']
    name=META[mid]['name']
    if short:name={2:'提瓦特',9:'地下矿区'}.get(mid,name)
    layer=LAYERS.get((mid,floor_id(fix)))
    if layer and not short:
        floor=layer['floor']
        twins=BY_NAME[mid,floor]
        if len(twins)>1:floor+=f" ({twins.index(layer['id'])+1})"
        return name+' · '+floor
    return name

def same_zone(first,second):
    return first['mid']==second['mid'] and floor_id(first)==floor_id(second)

def options(fix):
    """Keep automatic result first. Nearby overlays have the same XY origin."""
    mid=fix['mid']
    auto=fix.get('auto_floor',floor_id(fix))
    choices=[auto]
    if mid==2:return choices
    nearby=[]
    for (m,fid),layer in LAYERS.items():
        if m!=mid or fid==auto:continue
        x0,y0,x1,y1=layer['bounds']
        dx=max(x0-fix['x'],0,fix['x']-x1)
        dy=max(y0-fix['y'],0,fix['y']-y1)
        if dx*dx+dy*dy<=45**2:
            nearby.append((dx*dx+dy*dy,(x1-x0)*(y1-y0),fid))
    choices.extend(n for _,_,n in sorted(nearby))
    if auto:choices.append(0)
    suggested=fix.get('suggested_floor')
    if suggested in choices[1:]:
        choices.remove(suggested)
        choices.insert(1,suggested)
    return choices

def cycle(fix):
    choices=options(fix)
    fid=choices[(choices.index(floor_id(fix))+1)%len(choices)]
    layer=LAYERS.get((fix['mid'],fid))
    return dict(fix,floor_id=fid,auto_floor=choices[0],manual=fid!=choices[0],
                floor=layer['floor'] if layer else '')

def layer_caption(fix):
    name=title(fix)
    if not floor_id(fix):
        name+={9:'',34:' · 水下'}.get(fix['mid'],' · 基础层')
    if fix.get('manual'):return name+' · 手选'
    if fix.get('ambiguous') or 'suggested_floor' in fix:return name+' · 待核对'
    return name
