"""Offline mirror of aggregate abyss rows and Chinese game reference fields."""
import json,re
from pathlib import Path
from dataclasses import dataclass

BASE=Path(__file__).resolve().parent
REF=json.loads((BASE/'reference.json').read_bytes())
SKILLS=REF['skills']
WEAPONS=REF['weapons']
SETS=REF['sets']
WINTER=set(REF['winter'])
STATS=json.loads((BASE/'abyss.json').read_bytes())
HEROES=STATS['heroes']
PERIOD=STATS['title'].replace('深渊使用率统计','')
DAY=STATS['updated'][:10]
def normalize(name):
    return '旅行者' if name.endswith('旅行者') else name
@dataclass(frozen=True)
class Row:
    names:tuple
    count:int
    up:int
    down:int
    @property
    def line(self):return '  /  '.join(self.names)
    def missing(self,owned):return [n for n in self.names if n not in owned]
    @property
    def stats(self):return f'出场 {self.count:,} 次   上半 {self.up:,}   下半 {self.down:,}'
ROWS=[Row(tuple(names),*v) for names,*v in STATS.pop('teams')]
BY_HERO={n:[t for t in ROWS if n in t.names] for n in HEROES}
def find(required=(),exclude=(),owned=(),only=False,winter=False,side=0,short=False,prefer=False):
    required=set(map(normalize,required));exclude=set(map(normalize,exclude))
    pool=set(map(normalize,owned))
    rows=BY_HERO.get(next(iter(required)),[]) if required else ROWS
    found=[]
    for t in rows:
        if not short and len(t.names)!=4:continue
        if required and not required.issubset(t.names):continue
        if exclude.intersection(t.names) or (winter and not WINTER.intersection(t.names)):continue
        if side==1 and not t.up or side==2 and not t.down:continue
        if only and not pool.issuperset(t.names):continue
        found.append(t)
    if side:found.sort(key=lambda t:-t.up if side==1 else -t.down)
    if prefer and pool:found.sort(key=lambda t:len(t.missing(pool)))
    return found

def query(q,people,omit,owned,focus=''):
    if not people and focus and not omit and re.search('这个角色|这名角色|他[的能]|她[的能]|使用率',q):people=[focus]
    if '使用率' in q and len(people)==1 and not re.search('配队|阵容|队伍',q):
        n=normalize(people[0])
        used,has,rate=HEROES[n]
        return f'{n} · 深渊 {PERIOD}\n样本中持有 {has:,}，使用 {used:,}，使用率 {rate}%。\nYSHelper · {DAY}，仅代表该期样本。'+('旅行者未区分元素。' if n=='旅行者' else '')
    only=bool(re.search('已有|只用我的|能凑齐',q))
    if only and not owned:return '请先在「养成配队」双击标记已有角色。'
    side=1 if '上半' in q else 2 if '下半' in q else 0
    rows=find(people,omit,owned,only,'至冬' in q,side,'非满' in q,prefer='优先已有' in q)
    if not rows:return f'深渊 {PERIOD} 公开榜单没有符合这些条件的记录。可减少限定角色，或查看「配队攻略」。'
    result=[f'深渊 {PERIOD} · 匹配 {len(rows)} 队']
    for i,t in enumerate(rows[:4]):
        result.append(f'{i+1}. '+t.line+'\n'+t.stats)
    if any('旅行者' in t.names for t in rows[:4]):result.append('旅行者未区分元素。')
    result.append('YSHelper · '+DAY+'，出场次数不代表胜率。')
    return '\n'.join(result)

def equipment(name,rank=1):
    if name in SETS:return [(k,v) for k,v in SETS[name]]
    stars,kind,stat,title,effects=WEAPONS[name]
    return [(f'{stars} 星 · {kind}   {stat}',title or '无武器特效')]+([(f'精炼 {rank} 阶',effects[min(len(effects),rank)-1])] if effects else [])

def reference(q,hero):
    if '效果' in q or '精炼' in q or '套装属性' in q or '图鉴' in q:
        key=next((k for k in sorted([*WEAPONS,*SETS],key=len,reverse=True) if k in q),None)
        if key:
            m=re.search(r'精(?:炼)?([1-5一二三四五])',q)
            rank='12345一二三四五'.index(m[1])%5+1 if m else 1
            return key+'\n'+'\n'.join(a+'  '+b for a,b in equipment(key,rank))
    if hero not in SKILLS:return ''
    rows=SKILLS[hero]
    m=re.search(r'([1-6一二三四五六])命|[cC]([1-6])',q)
    if m and not re.search('配队|能用|值得|推荐|抽不抽',q):
        tag=str('123456一二三四五六'.index(m[1] or m[2])%6+1)+'命'
    elif '命座' in q or '命之座' in q:
        return hero+' · 命之座\n'+'\n'.join(a+'  '+b for a,b,_ in rows if a.endswith('命'))+'\n输入角色名和具体命座查看效果。'
    elif re.search('技能介绍|技能列表|技能说明|有哪些技能',q):
        return hero+' · 技能\n'+'\n'.join(a+'  '+b for a,b,_ in rows if not a.endswith('命'))
    elif re.search('战技|爆发|普攻|被动',q) and re.search('效果|说明|介绍|详情|是什么',q):
        tag=next(k for k in ('战技','爆发','普攻','被动') if k in q)
    else:return ''
    items=[hero+' · '+a+'  '+b+'\n'+desc for a,b,desc in rows if a==tag]
    return '\n'.join(items)
