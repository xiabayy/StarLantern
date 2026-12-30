"""Public Enka showcase. No game session, auth key or user profile on disk."""
import json, re, math
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import growth, relic

DB=json.loads(Path(__file__).with_name('panel_ids.json').read_bytes())
ITEMS={**DB['characters'],**DB['weapons']}
SLOTS=dict(zip('BRACER NECKLACE SHOES RING DRESS'.split(),relic.SLOTS))
PIECES={tuple(pair):name for name,pair in growth.ITEMS.items()}
STATS=dict(zip('HP ATTACK DEFENSE HP_PERCENT ATTACK_PERCENT DEFENSE_PERCENT CRITICAL CRITICAL_HURT CHARGE_EFFICIENCY ELEMENT_MASTERY HEAL_ADD PHYSICAL_ADD_HURT'.split(),
               '生命值 攻击力 防御力 生命值% 攻击力% 防御力% 暴击率 暴击伤害 元素充能效率 元素精通 治疗加成 物理伤害加成'.split()))
STATS.update({en+'_ADD_HURT':cn+'元素伤害加成' for en,cn in zip('FIRE WATER WIND ICE ELEC ROCK GRASS'.split(),'火水风冰雷岩草')})

def uid(s):
    s=str(s).strip()
    if not re.fullmatch('[1-9][0-9]{8,9}',s):
        raise ValueError('请填写 9 或 10 位数字 UID。')
    return s

def endpoint(s):
    return 'https://enka.network/api/uid/'+uid(s)

def stat(p,key):
    name=STATS.get(p[key].removeprefix('FIGHT_PROP_'),'未知属性')
    value=float(p.get('statValue',p.get('propValue')))
    if not math.isfinite(value):raise ValueError
    return name,value

# Enka Appendix IDs encode rarity, property family and tier. Only expose
# reinforcement counts if the whole list can be reconciled with the piece.
AFFIX = dict(zip((2,3,5,6,8,9,20,22,23,24),
                '生命值 生命值% 攻击力 攻击力% 防御力 防御力% 暴击率 暴击伤害 元素充能效率 元素精通'.split()))
def upgrades(piece,ids):
    if piece['stars']!=5 or not isinstance(ids,list) or len(ids)>9:return {}
    try:
        ids=[int(v) for v in ids]
        if any(not 501021<=v<=501244 or v%10 not in (1,2,3,4) for v in ids):return {}
        names=[AFFIX[(v-501000)//10] for v in ids]
        count=Counter(names)
        if len(count)!=len(piece['subs']) or set(count)!={k for k,v in piece['subs']}:return {}
        steps=int(piece['level'])//4
        if not 0<=steps<=5 or len(ids)-steps not in (3,4) or len(count)!=min(4,len(ids)):return {}
        return {k:n-1 for k,n in count.items()}
    except (KeyError,ValueError,TypeError,OverflowError):return {}

def equipment_stats(flat):
    out=[]
    for x in flat.get('weaponStats',[])[:2]:
        prop=x.get('appendPropId') or x.get('mainPropId') or x.get('appendPropID')
        if not prop:continue
        prop=prop.removeprefix('FIGHT_PROP_')
        name='基础攻击' if prop=='BASE_ATTACK' else STATS.get(prop,'其他')
        val=x.get('statValue',x.get('propValue'))
        if val is None or not math.isfinite(float(val)):continue
        out.append((name,relic.value(name,float(val))))
    return out

def avatar(raw):
    aid=str(raw['avatarId'])
    name=DB['characters'].get(aid,['角色 #'+aid[-4:]])[0]
    if aid in ('10000005','10000007'):
        el={2:'火',3:'水',4:'风',5:'冰',6:'岩',7:'雷',8:'草'}.get(int(raw.get('skillDepotId',0))%10,'')
        name=el+'旅行者'
    level=raw.get('propMap',{}).get('4001',{})
    skills=DB['talents'].get(aid,{})
    lv={skills.get(k):v for k,v in raw.get('skillLevelMap',{}).items()}
    talents=' / '.join(str(lv.get(k,'–')) for k in 'aeq')
    extra=raw.get('proudSkillExtraLevelMap') or {}
    boosted={skills.get(k):extra.get(DB['proud'][k],0) for k in raw.get('skillLevelMap',{}) if k in DB['proud']}
    bonuses=tuple(int(boosted.get(k,0)) for k in 'aeq')
    fp=raw.get('fightPropMap',{})
    stats=[]
    for title,k in zip(('生命','攻击','防御','精通','暴击','暴伤','充能'),('2000','2001','2002','28','20','22','23')):
        val='—'
        if k in fp:
            v=float(fp[k])
            val=f'{v:.1%}' if k in ('20','22','23') else f'{v:,.0f}'
        stats.append((title,val))
    el=growth.PEOPLE.get(name,{}).get('element','')
    bonus_id=dict(zip('火雷水草风岩冰',map(str,range(40,47)))).get(el)
    bonus=(el+'元素伤害加成',f'{float(fp[bonus_id]):.1%}' if bonus_id in fp else '—')
    pieces={}
    weapon=weapon_info=''
    weapon_stats=[]
    weapon_stars=0
    for obj in raw.get('equipList',[]):
        if 'weapon' in obj:
            w=obj['weapon']
            weapon=DB['weapons'].get(str(obj['itemId']),['未知武器'])[0]
            flat=obj.get('flat',{})
            weapon_stars=int(flat.get('rankLevel') or DB['weapons'].get(str(obj['itemId']),['',0])[1] or 0)
            weapon_stats=equipment_stats(flat)
            refine=next(iter(w.get('affixMap',{}).values()),0)+1
            weapon_info=f"Lv.{w.get('level','—')}   精炼 {refine}"
        elif 'reliquary' in obj:
            f=obj['flat']
            slot=SLOTS.get(f.get('equipType','').removeprefix('EQUIP_'))
            if not slot:continue
            match=re.search(r'RelicIcon_(\d+)_',f.get('icon',''))
            sid=str(f.get('setId') or (match[1] if match else ''))
            group=DB['artifacts'].get(sid,['未知套装'])[0]
            main,v=stat(f['reliquaryMainstat'],'mainPropId')
            subs=[stat(p,'appendPropId') for p in f.get('reliquarySubstats',[])]
            cv=round(sum(x*(2 if k=='暴击率' else 1) for k,x in subs if k in ('暴击率','暴击伤害')),1)
            pieces[slot]=dict(name=PIECES.get((group,slot),slot),group=group,slot=slot,wearer=name,
                main=main,main_value=relic.value(main,v),level=str(int(obj['reliquary']['level'])-1),
                subs=subs,warn=[],stars=int(f.get('rankLevel',0)),cv=cv)
            pieces[slot]['upgrades']=upgrades(pieces[slot],obj['reliquary'].get('appendPropIdList'))
    return dict(name=name,level=level.get('val',level.get('ival','—')),cons=len(raw.get('talentIdList',[])),
                art=DB['characters'][aid][0] if aid in ('10000005','10000007') else name,
                friendship=(raw.get('fetterInfo') or {}).get('expLevel','—'),bonus=bonus,bonuses=bonuses,
                weapon_stats=weapon_stats,weapon_stars=weapon_stars,
                talents=talents,stats=stats,weapon=weapon,weapon_info=weapon_info,pieces=pieces)

def decode(data,expected=None):
    try:
        raw=json.loads(data)
        key=uid(raw.get('uid',expected))
        if expected and key!=expected:raise ValueError
        info=raw['playerInfo']
        heroes=[avatar(v) for v in raw.get('avatarInfoList') or ()]
        return dict(uid=key,nick=str(info.get('nickname','旅行者'))[:18],rank=info.get('level','—'),
                    heroes=heroes,ttl=max(1,min(3600,int(raw.get('ttl',60)))))
    except (ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError):
        raise ValueError('无法读取展柜，请核对 UID 后重试。') from None

def query(key):
    req=Request(endpoint(key),headers={'User-Agent':'StarPet/1.0 (Windows; Genshin showcase companion)'})
    try:
        with urlopen(req,timeout=10) as r:
            return decode(r.read(4000000),key)
    except HTTPError as e:
        raise ValueError({400:'请检查 UID 和服务器。',404:'查无此 UID，请核对游戏中的数字。',
            424:'游戏正在维护，请稍后再试。',429:'查询过于频繁，请稍后再试。'}.get(e.code,
            f'Enka 暂时无法查询（HTTP {e.code}），请稍后重试。')) from None
    except OSError:
        raise ValueError('连接 Enka 失败，请检查网络后重试。') from None
