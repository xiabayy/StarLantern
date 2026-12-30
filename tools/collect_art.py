"""Rebuild static illustrated guide assets from genshin-db 5.2.18 identifiers.
Usage: python collect_art.py path/to/genshin-db-5.2.18.tgz path/to/cache
"""
import urllib.parse,concurrent.futures, re,io,json,sys,time,tarfile,urllib.request,urllib.error,hashlib
from pathlib import Path
from PIL import Image
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/'src') not in sys.path: sys.path.insert(0,str(ROOT/'src'))
import growth as db

def index(file):
    if file.suffix=='.json':return json.loads(file.read_bytes())
    with tarfile.open(file) as tar:
        d=json.load(tar.extractfile('package/src/min/data.min.json'))
    return {k:{key:(v['name'],v['id'],d['image'][k].get(key,{})) for key,v in d['data']['ChineseSimplified'][k].items()} for k in ('characters','weapons','artifacts','materials')}

def sources(d):
    def urls(link):
        return [link]
    for name,i,meta in d['characters'].values():
        if name=='空':name='旅行者'
        elif name not in db.PEOPLE:continue
        yield name,[meta['hoyowiki_icon'],*urls(meta['mihoyo_icon'])]
    count=Counter(x[0] for x in d['weapons'].values())
    for name,i,meta in d['weapons'].values():
        key=name+(' #'+str(i) if count[name]>1 else '')
        yield key,urls(meta.get('mihoyo_icon') or meta['mihoyo_awakenIcon'])
    for name,i,meta in d['artifacts'].values():
        for k,slot in zip(('flower','plume','sands','goblet','circlet'),('生之花','死之羽','时之沙','空之杯','理之冠')):
            if 'mihoyo_'+k in meta:yield name+'/'+slot,urls(meta['mihoyo_'+k])
def retrieve(args):
    key,links,cache=args
    for url in dict.fromkeys(links):
        url=urllib.parse.quote(url,safe='/:.%_-')
        assert re.fullmatch(r'https://[\w.-]+\.(?:mihoyo\.com|hoyoverse\.com|hoyolab\.com|githubusercontent\.com|biligame\.com)/[^ ]+',url),url
        raw=cache/(hashlib.sha256(url.encode()).hexdigest()+'.png')
        try:
            if not raw.is_file():
                time.sleep(.13)
                with urllib.request.urlopen(url,timeout=13) as r:data=r.read(4_000_001)
                if len(data)>4_000_000:continue
                with Image.open(io.BytesIO(data)) as im:
                    if im.width<64 or im.height<64 or max(im.size)>3000:continue
                    im.verify()
                raw.write_bytes(data)
            if hashlib.sha256(raw.read_bytes()).hexdigest()=='ae5d4d9be2e3ee89c0fc94a326aaefd8412c55d916bef6f7d28c88ebf771af7b':continue
            return key,[raw.name,url]
        except urllib.error.HTTPError as e:
            if e.code==429:raise
        except (OSError,ValueError):pass
    return key,None
def download(src,cache):
    cache.mkdir(exist_ok=True,parents=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        rows={}
        for i,(key,v) in enumerate(pool.map(retrieve,[(k,l,cache) for k,l in src])):
            rows[key]=v
            if not v:print('missing',key,flush=True)
            if i%50==0:print(i,flush=True)
    return rows
BASE='https://raw.githubusercontent.com/yoimiya-kokomi/miao-plugin/master/resources/meta-gs/'
def supplement(rows,cache):
    kinds=dict(zip(('单手剑','双手剑','长柄武器','法器','弓'),('sword','claymore','polearm','catalyst','bow')))
    slots=('生之花','死之羽','时之沙','空之杯','理之冠')
    catalog=cache/'materials.json'
    if not catalog.exists():
        with urllib.request.urlopen(BASE+'material/data.json',timeout=20) as r:catalog.write_bytes(r.read())
    d=json.loads(catalog.read_bytes())
    md={n:x['type'] for n,x in d.items()}
    md.update({n:v['type'] for x in d.values() for n,v in x.get('items',{}).items()})
    extra={}
    for n,val in rows.items():
        if val:continue
        if '/' in n:
            name,slot=n.split('/')
            extra[n]=[BASE+f'artifact/imgs/{name}/{slots.index(slot)+1}.webp']
        else:
            kind=kinds[db.archive.WEAPONS[n][1]]
            extra[n]=[BASE+f'weapon/{kind}/{n.split(" #")[0]}/icon.webp']
    mats={m for n in db.PEOPLE for m in db.materials(n,0,6,[(1,10)])}
    for n in sorted(mats):
        if n in md:extra[n]=[BASE+f'material/{md[n]}/{n}.webp']
    extra['摩拉']=['https://patchwiki.biligame.com/images/ys/3/34/60ggyaeh31ait5jbwj9dqjsypgd0jle.png']
    extra['智识之冕']=['https://raw.githubusercontent.com/genshindev/api/master/assets/images/materials/talent-book/crown-of-insight']
    rows.update(download(extra.items(),cache))
    return rows

if __name__=='__main__':
    cache=Path(sys.argv[2])
    if (cache/'primary.json').exists():rows=json.loads((cache/'primary.json').read_bytes())
    else:
        rows=download(sources(index(Path(sys.argv[1]))),cache)
        (cache/'primary.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    supplement(rows,cache)
    (cache/'links.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    print(len(rows),sum(bool(v) for v in rows.values()))
