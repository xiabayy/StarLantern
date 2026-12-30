"""StarPet's build-specific five-star artifact heuristic. Inputs are displayed substat units."""
from functools import lru_cache
import growth as db
# Top single roll by stat. The small rounding tolerance in validate covers displayed values.
MAX={'暴击率':3.89,'暴击伤害':7.77,'元素充能效率':6.48,'元素精通':23.31,
     '攻击力%':5.83,'生命值%':5.83,'防御力%':7.29,'攻击力':19.45,'生命值':298.75,'防御力':23.15}

@lru_cache(None)
def priority(order):
    weights={}
    for rank,key in enumerate(dict.fromkeys(order)):
        w=(1,.9,.75,.6)[min(rank,3)]
        for stat in db.stats(key):
            weights.setdefault(stat,w)
            if stat.endswith('%'):weights.setdefault(stat[:-1],w*.3)
    return weights

def validate(item):
    if item.get('stars',5)!=5:return '仅评五星'
    subs=item.get('subs',[])
    if any(k not in MAX for k,v in subs):return '词条未收录'
    lvl=int(item['level'])
    upgrades=lvl//4
    if len(subs)<min(4,3+upgrades):return '副词条不全'
    if any(v/MAX[k]>1+upgrades+.04 for k,v in subs):return '数值超出强化上限'
    if sum(v/MAX[k] for k,v in subs)>4+upgrades+.1:return '总数值超出强化上限'
    return ''

@lru_cache(None)
def ceiling(order,main):
    # Four distinct starting lines, plus five upgrades on the best eligible stat.
    top=sorted((v for k,v in priority(order).items() if k!=main),reverse=True)[:4]
    return sum(top)+5*max(top,default=0)

def evaluate(item,build):
    order=build.subs
    weight=priority(order)
    match=build.accepts(item['slot'],item['main'])
    rolls={k:v/MAX[k]*weight.get(k,0) for k,v in item['subs'] if k in MAX}
    cap=ceiling(order,item['main'])
    ratio=min(1,sum(rolls.values())/cap) if cap else 0
    score=15+85*ratio if match else 40*ratio
    return round(score,1),rolls
