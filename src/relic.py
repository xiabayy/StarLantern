"""Parse the rightmost equipment panel only. Discard unrelated words and pixels."""
import re,unicodedata
import growth as db, rating

SLOTS=('生之花','死之羽','时之沙','空之杯','理之冠')
FIXED={'生之花':'生命值','死之羽':'攻击力'}
MAIN={k:[v] for k,v in FIXED.items()}
MAIN.update({k:db.stats('生攻防精'+s) for k,s in [('时之沙','充'),('空之杯','水火冰风草雷岩物'),('理之冠','双治')]})
SUBS=['暴击率','暴击伤害','元素充能效率','元素精通','攻击力%','生命值%','防御力%','攻击力','生命值','防御力']
LIMITS=dict(zip(SUBS,[23.4,46.7,39,140,35,35,44,120,1800,140]))
PERCENT=set(db.STAT.values())-{'元素精通','暴击率/暴击伤害'}
NAMES=sorted({s.rstrip('%') for items in [*MAIN.values(),SUBS] for s in items},key=len,reverse=True)
ALT='|'.join(map(re.escape,NAMES))
SUB=re.compile('('+ALT+r')\+(\d{1,4}(?:\.\d{1,2})?)(%?)')
def value(k,x):
    return f'{x:g}'+('%' if k in PERCENT else '')
def normalize(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).replace('暴击几率','暴击率').replace('暴伤','暴击伤害').replace('·','').replace('•','')
def parse(lines):
    items=[normalize(s) for s in lines if s]
    full=' '.join(items)
    found=[(name,setname,slot) for name,(setname,slot) in db.ITEMS.items() if normalize(name) in full]
    kind=next((slot for slot in SLOTS if slot in full),'')
    name,group,slot=found[0] if found else ('',next((k for k in db.SETS if normalize(k) in full),''),kind)
    if len(found)>1:return None
    if not slot and not group:return None
    main=FIXED.get(slot,'')
    main_value=''
    level=''
    sub=[]
    wearer=''
    warn=[]
    for line in items:
        if '已装备' in line:
            choices=db.names(line,False)
            if len(choices)==1:wearer=choices[0]
    for i,s in enumerate(items):
        if '件套' in s:break
        if re.fullmatch(r'\+(?:[0-9]|1[0-9]|20)',s):
            level=s[1:]
            continue
        m=SUB.search(s)
        if m:
            k,num,mark=m.groups()
            if mark and k in ('生命值','攻击力','防御力'):k+='%'
            if k not in SUBS:continue
            if k in PERCENT and not mark:warn.append('百分号缺失')
            if '.' in num and k not in PERCENT:warn.append('数值单位不清')
            sub.append((k,float(num)))
        elif not sub:
            m=re.fullmatch('('+ALT+r')(\d+(\.\d+)?)?%?',s)
            if not m:continue
            k=m[1]
            if slot not in FIXED and k in ('攻击力','生命值','防御力'):k+='%'
            if k in MAIN.get(slot,[]):
                main=k
                following=items[i+1] if i+1<len(items) else ''
                raw=m[2] or (following.rstrip('%') if re.fullmatch(r'\d+(?:\.\d+)?%?',following) else '')
                if raw:main_value=value(main,float(raw))
    if not sub and not main_value:return None
    if kind and kind!=slot:warn.append('部位不符')
    if len(sub)>4:warn.append('副词条过多')
    if len(sub)<3:warn.append('副词条可能未读全')
    return dict(name=name,group=group,slot=slot,main=main,main_value=main_value,level=level,subs=sub[:4],wearer=wearer,warn=warn)

def errors(r):
    issues=list(r.get('warn',[]))
    if not r.get('slot') or r.get('main') not in MAIN.get(r.get('slot'),()):issues.append('请核对部位与主词条')
    if not r.get('subs'):issues.append('请填写副词条')
    elif str(r.get('level',''))=='20' and len(r['subs'])<4:issues.append('满级五星应有四条副词条')
    if str(r.get('level','')) not in [str(x) for x in range(21)]:issues.append('请核对强化等级')
    keys=set()
    for k,x in r.get('subs',[]):
        if k in keys or k==r['main']:issues.append('主副词条重复或有两条相同副词条')
        if not (0<x<=LIMITS.get(k,0)) or (k not in PERCENT and x!=int(x)):issues.append(k+' 数值异常')
        keys.add(k)
    if len(keys)>4:issues.append('副词条超过 4 条')
    return list(dict.fromkeys(issues))

def pretty(r):
    return '  ·  '.join(db.short(k).rstrip('%')+' +'+value(k,x) for k,x in r['subs'])
def fits(r,b):
    return b.accepts(r['slot'],r['main'])
def review(r,n):
    b=db.BUILDS.get(n)
    issues=errors(r)
    pairs=r.get('subs',())
    keys={k for k,x in pairs}
    cv=round(sum(x*(2 if k=='暴击率' else 1) for k,x in pairs if k in ('暴击率','暴击伤害')),1)
    check=rating.validate(r) if not issues else ''
    if check:issues.append(check)
    weights=rating.priority(b.subs) if b else {}
    hits=[k for k in weights if k in keys]
    useful='、'.join(db.short(k) for k in hits) or '暂无匹配'
    score='待核对' if r.get('stars',5)==5 else '—'
    rolls={}
    total=None
    matches=[]
    if not issues:
        for hero,build in db.BUILDS.items():
            if not fits(r,build):continue
            potential,_=rating.evaluate(r,build)
            on_set=r['group'] in re.split('[/+]',build.sets)
            if potential>=40:matches.append((potential+3*on_set,hero))
    matches.sort(key=lambda x:-x[0])
    alt='、'.join([hero for _,hero in matches if hero!=n][:5])
    if issues:
        verdict='先核对词条' if r.get('stars',5)==5 else '仅评五星'
        why='，'.join(issues[:3])
        tip='请在桌面养成页校对，或截取单件完整详情重试。'
    elif not b:
        verdict='暂无配装'
        why='暂未收录该角色的属性优先级。'
        tip='可切换角色，或查看下方候选。'
        score='—'
    else:
        total,rolls=rating.evaluate(r,b)
        score=f'{total:.1f}'
        on_set=r['group'] in re.split('[/+]',b.sets)
        why=('推荐套装' if on_set else '可作散件' if r.get('group') else '套装待确认')+'，'+('主词条适合' if fits(r,b) else '主词条不匹配')+'。有效副词条  '+useful
        level=int(r['level'])
        if not fits(r,b):
            verdict='更适合换个角色'
            tip=n+'的'+r['slot']+'优先选'+' / '.join(db.short(k) for k in MAIN[r['slot']] if b.accepts(r['slot'],k))+'。先留着对比其他角色。'
        elif level<20:
            verdict='值得试升' if sum(rolls.values())>=1.3 or on_set and r['slot'] not in FIXED else '过渡备选'
            tip=f'当前分按现有词条算，还能强化 {5-level//4} 次。到 +{(level//4+1)*4} 再看。优先观察'+b.priority+'。'
        else:
            verdict='优先保留' if total>=80 else '值得保留' if total>=65 else '可用过渡' if total>=45 else '优先替换'
            tip='对比同部位的整套属性。优先看'+b.priority+'。'
        if not set(db.stats(b.subs)).intersection({'暴击率','暴击伤害'}):tip+='这套玩法不靠双暴评分。'
    metric='待核对' if issues else f'{cv:.1f}'
    return dict(verdict=verdict,why=why,next=tip,cv=metric,score=score,total=total,rolls=rolls,
                metric='角色适配分 '+score+'  ·  副词条双暴分 '+metric,alt=alt,issues=issues,hits=hits)

def scan(im):
    import vision
    im=im.convert('RGB')
    w,h=im.size
    wide=w>h*1.32
    panel=im.crop((int(w*.651),0,w,h)) if wide else im.copy()
    panel.thumbnail((860,1310))
    lines=vision.ocr(panel)
    item=parse(lines)
    if item and (item['wearer'] or not wide):return dict(item=item,hero=item['wearer'])
    # A set-description page alone or the account stats panel is not an artifact.
    # Only accept a single literal character name on a character screen.
    words=[] if item else [normalize(s) for s in lines]
    if wide:
        left=im.crop((0,0,int(w*.42),int(h*.43)))
        left.thumbnail((820,640))
        words += [normalize(s) for s in vision.ocr(left)]
    choices=[]
    for s in words:
        if len(s)>22:continue
        for n in db.names(s,False):
            if n not in choices and (s==n or s.endswith('/'+n) or s==db.PEOPLE[n]['element']+'元素'+n or '等级' in s or s.startswith(n+'Lv')):choices.append(n)
    if item:return dict(item=item,hero=choices[0] if len(choices)==1 else '')
    if len(choices)==1:return dict(item=None,hero=choices[0])
    return dict(error='没读到单件词条或唯一角色名。请打开圣遗物详情，让右侧主副词条完整可见，或切到角色属性页再试。')
