"""Build a versioned, anonymous lineup snapshot from public aggregate results."""
from pathlib import Path
import json,urllib.request,urllib.parse,time,sys,re

API='https://api.yshelper.com/ys/getAbyssRank.php?star=all&role='
def fetch(key,cache):
    assert re.fullmatch(r'[a-zA-Z0-9_ ]+',key)
    dest=cache/(key+'.json')
    if dest.is_file():return json.loads(dest.read_bytes())
    for attempt in range(3):
        time.sleep(.65+attempt*3)
        try:
            with urllib.request.urlopen(API+urllib.parse.quote(key)+'&lang=zh-cn',timeout=16) as r:
                data=json.load(r)
            if data.get('code')!=200 or not isinstance(data['result'][3],list):raise ValueError(key)
            dest.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
            return data
        except urllib.error.HTTPError as exc:
            if exc.code in (403,429) or attempt==2:raise
        except (OSError,ValueError):
            if attempt==2:raise

def collect(cache):
    cache.mkdir(exist_ok=True,parents=True)
    base=fetch('all',cache)
    for pos,entry in enumerate(base['select_list']):
        data=fetch(entry['value'],cache)
        if data['version']!=base['version']:raise ValueError('榜期不同，请使用新缓存')
        print(pos,entry['title'],len(data['result'][3]),flush=True)
    return base

def build(cache):
    source=collect(cache)
    root=Path(__file__).resolve().parents[1]/'src'
    known=set(json.loads((root/'guide_data.json').read_bytes())['people'])|{'旅行者'}
    teams={};total=0
    roster={k['name']:[k['use'],k['own'],k['use_rate']] for k in source['result'][1]}
    if not roster.keys()<=known:raise ValueError(roster.keys()-known)
    for entry in source['select_list']:
        data=fetch(entry['value'],cache)
        if data['last_update']!=source['last_update']:raise ValueError('榜单时间不同，请重新采集')
        by_icon={x['avatar']:x['name'] for x in data['result'][1]}
        for item in data['result'][3]:
            names=[]
            for role in item['role']:
                avatar=role['avatar']
                name='旅行者' if avatar.endswith(('UI_AvatarIcon_PlayerGirl.png','UI_AvatarIcon_PlayerBoy.png')) else by_icon[avatar]
                names.append(name)
            identity=tuple(sorted(names))
            if not (1<=len(identity)<=4 and len(set(names))==len(names) and set(names)<=known):raise ValueError(identity)
            if entry['value']!='all' and entry['title'].removesuffix('配队') not in identity:raise ValueError(entry)
            counts=[int(item[k]) for k in ['use','up_use_num','down_use_num']]
            if counts[0]!=sum(counts[1:]) or min(counts)<0:raise ValueError(counts)
            if identity in teams and counts!=teams[identity][1:]:raise ValueError((identity,counts,teams[identity]))
            teams.setdefault(identity,[names,*counts])
            total+=1
    result=dict(title=source['title'],updated=source['last_update'],sample=source['top_own'],raw=total,
                heroes=roster,teams=sorted(teams.values(),key=lambda t:-t[1]))
    print('fetched',total,'unique',len(teams),'4-person',sum(len(k)==4 for k in teams))
    path=root/'abyss.json'
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    tmp.replace(path)
if __name__=='__main__':
    build(Path(sys.argv[1]))
