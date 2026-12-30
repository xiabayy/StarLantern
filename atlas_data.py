import json,math,re
from pathlib import Path

# Keep the mechanism as the point name. Only promote puzzles with evidence of
# a chest reward. A marker for an activity can be the start, not its finish.
BOX_NAMES={'普通':'普通的宝箱','精致':'精致的宝箱','珍贵':'珍贵的宝箱','华丽':'华丽的宝箱','奇馈':'奇馈宝箱'}
BOX_TEXT=re.compile(r'(普通|精致|珍贵|华丽|奇馈)(?:的)?宝箱')
NEGATIVE=re.compile(r'(?:无|没有|并无|不(?:会)?(?:产生|出|提供|奖励|掉落|生成|出现|含|包含|给|发放|解锁|获得)|未产生|不给予)(?:任何|额外|独立|对应|此处|的|一个|普通|精致|珍贵|华丽|奇馈){0,4}宝箱|仅解谜无奖励|(?:不|未)产箱')
GENERIC=re.compile(r'(?:获取|出现|奖励|解锁|可得|获得|得到|有|开启|开出|领取|拿到|宝藏为)(?:了|一|1|2|个|两|处|的|这|此|该|次|新){0,4}宝箱(?!的?位置|的?线索|的?提示|的?地图)')
def rewards(label,label_id,note):
    if NEGATIVE.search(note):return ['解谜要素']
    if label_id in (17,44,45,46,269):return [label]
    types=list(dict.fromkeys(BOX_NAMES[t] for t in BOX_TEXT.findall(note)))
    if types:return types
    if GENERIC.search(note):return ['宝箱']
    return []

def make(read):
    areas={r['id']:r['name'] for r in read('areas')}
    maps=read('maps')
    rows=[]
    names=[]
    anchors=[]
    versions=[]
    for m in maps:
        folder=m['slug']+'/'
        mid=m['id']
        def get(n):return read(folder+n)
        labels=get('labels')
        kinds={k['id']:k['name'] for root in labels if root['name'] in ('露天宝箱','解谜宝箱') for k in root['children']}
        attrs={(str(d['id']),opt['id']):opt['name'] for root in labels if '宝箱' in root['name'] for d in root.get('attrDefs',[]) for opt in d['options']}
        floors={f['id']:f['name'] for g in get('floors') for f in g['floors']}
        versions.append(get('meta')['gameVersion'])
        places=[]
        def add(loc,area,parent):
            a,b,c,d=loc['bounds']
            name=loc['name']
            places.append([name,(a+c)/2,(b+d)/2,area,parent])
            for child in loc.get('children',[]):add(child,area,name)
        for loc in get('locations'):add(loc,areas.get(loc.get('areaId'),m['name']),'')
        names.extend([[mid,*n] for n in places])
        pts=get('points')
        det={d['pointId']:d for d in get('details')}
        for p in pts:
            if p['labelId'] in (2,3):anchors.append([mid,p['x'],p['y'],'神像' if p['labelId']==2 else '锚点',p.get('iconSign',0)])
            if p['labelId'] not in kinds:continue
            x,y=p['x'],p['y']
            area=areas.get(p.get('areaId'),m['name'])
            def distance(n):return (x-n[1])**2+(y-n[2])**2
            n=min([n for n in places if n[3]==area] or places,key=distance,default=[area,0,0,area,''])
            label=kinds[p['labelId']]
            opt=p.get('attrs',{})
            method=attrs.get(('3',opt.get('3')),label)
            detail=det.get(p['id'],{})
            note=detail.get('content','')
            loot=rewards(label,p['labelId'],note)
            # The offline guide for this timed challenge specifies the reward.
            if mid==2 and p['id']==11570 and not loot:loot=['华丽的宝箱']
            layer={1:'地下',2:'水下',3:'水下洞窟'}.get(p.get('iconSign'),'地表/未标')
            features=[k for k in ('山顶','山脚','悬崖','山洞','水底','屋顶','树上','树下','营地','桥下','瀑布','水面','高处','墙角','岩石','洞口','打破','击败','挖掘','点燃','任务','限时','仙灵','火炬','宝箱被锁') if k in note]
            rows.append(dict(key=str(mid)+'-'+str(p['id']),mid=mid,area=area,place=n[0],parent=n[4],x=x,y=y,layer=layer,floor=floors.get(p.get('floorId'),''),kind=label,method=method,loot=loot,features=features,img=detail.get('img',''),difficulty=attrs.get(('10',opt.get('10')),attrs.get(('11',opt.get('11')),''))))
            if mid!=2 and p.get('floorId') and rows[-1]['floor']:
                rows[-1]['floor_id']=int(p['floorId'])
    assert len(rows)==len({r['key'] for r in rows})
    return dict(rewardSchema=2,rows=rows,names=names,anchors=anchors,version='/'.join(sorted(set(versions))))
if __name__=='__main__':
    data=make(lambda k:json.loads(Path(k+'.json').read_bytes()))
    print(len(data['rows']),len(data['names']),len(data['anchors']),data['version'])
    from collections import Counter
    print(Counter(r['area'] for r in data['rows']))
    print(Counter(r['loot'][0] if r['loot'] else '-' for r in data['rows']))
    print(sum(bool(r['img']) for r in data['rows']))
    Path(__file__).with_name('atlas.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
