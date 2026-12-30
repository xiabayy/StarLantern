"""Extract the Chinese gameplay fields from genshin-db 5.2.18 (MIT)."""
import re,json,sys,tarfile
from pathlib import Path
from collections import Counter

def plain(text):
    return re.sub(r'\n{2,}','\n',text.replace('**','').replace('\r','')).strip()
def extract(src):
    base=Path(__file__).resolve().parents[1]/'src'
    people=json.loads((base/'guide_data.json').read_bytes())['people']
    skills={};weapons={};sets={}
    for key,t in src['talents'].items():
        hero=re.sub(r'旅行者 \((.)元素\)',r'\1旅行者',t['name'])
        rows=[]
        for k,v in t.items():
            if k.startswith(('combat','passive')):
                tag={'combat1':'普攻','combat2':'战技','combat3':'爆发'}.get(k,'被动' if k.startswith('passive') else '特殊')
                rows.append([tag,v['name'],plain(v['description'])])
        for i in range(1,7):
            v=src['constellations'][key]['c'+str(i)]
            rows.append([str(i)+'命',v['name'],plain(v['description'])])
        skills[hero]=rows
    if skills.keys()!=people.keys():raise ValueError(skills.keys()^people.keys())
    counts=Counter(w['name'] for w in src['weapons'].values())
    for w in src['weapons'].values():
        name=w['name']+(' #'+str(w['id']) if counts[w['name']]>1 else '')
        effects=[plain(w['r'+str(i)]['description']) for i in range(1,6) if w.get('r'+str(i))]
        weapons[name]=[w['rarity'],w['weaponText'],w.get('mainStatText') or '',w.get('effectName') or '',effects]
    for a in src['artifacts'].values():
        sets[a['name']]=[[tag,plain(a[k])] for k,tag in [('effect1Pc','一件套'),('effect2Pc','两件套'),('effect4Pc','四件套')] if a.get(k)]
    regions=[v['name'] for v in src['characters'].values() if v.get('region')=='至冬']
    for group in (skills,weapons,sets):print(len(group),[k for k,v in group.items() if not v])
    (base/'reference.json').write_text(json.dumps(dict(skills=skills,weapons=weapons,sets=sets,winter=regions),ensure_ascii=False,separators=(',',':')),encoding='utf8')
if __name__=='__main__':
    with tarfile.open(sys.argv[1],'r:gz') as tar:
        extract(json.load(tar.extractfile('package/src/min/data.min.json'))['data']['ChineseSimplified'])
