"""Build local portrait thumbnails once. Original art belongs to the respective rights holders."""
import io, json, sys, urllib.parse, urllib.request, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/"src") not in sys.path: sys.path.insert(0,str(ROOT/"src"))
import growth
REV='8ba68eb2623e24d6fd782611be32211ecc6ce623'
BASE='https://raw.githubusercontent.com/yoimiya-kokomi/miao-plugin/'
def grab(name):
    dst=cache/(name+'.webp')
    for branch in (REV,'master'):
        if dst.exists():return
        path='resources/meta-gs/character/'+name+'/imgs/splash.webp'
        try:
            time.sleep(.2)
            with urllib.request.urlopen(BASE+branch+'/'+urllib.parse.quote(path),timeout=18) as response:
                raw=response.read(4_000_001)
            if len(raw)>4000000:continue
            with Image.open(io.BytesIO(raw)) as im:
                if im.format!='WEBP' or min(im.size)<280 or max(im.size)>4500:continue
                im.verify()
            dst.write_bytes(raw)
            return
        except OSError as e:
            if getattr(e,'code',0)==429:raise
    print('Missing',name,flush=True)

def pack():
    names=sorted(set('旅行者' if n.endswith('旅行者') else n for n in growth.ORDER)|{'空','荧'})
    with ThreadPoolExecutor(5) as ex:list(ex.map(grab,names))
    packfile=ROOT/'src'/'portraits.pack'
    with zipfile.ZipFile(packfile,'w',compression=zipfile.ZIP_STORED) as z:
        for el,key in zip('风岩水冰火雷草','anemo geo hydro cryo pyro electro dendro'.split()):
            file=cache.parent/(key+'.png')
            if not file.exists():
                url='https://raw.githubusercontent.com/genshindev/api/master/assets/images/elements/'+key+'/icon'
                file.write_bytes(urllib.request.urlopen(url,timeout=12).read(100000))
            z.write(file,el+'.png')
        for n in names:
            file=cache/(n+'.webp')
            if not file.exists():continue
            with Image.open(file) as im:
                im=im.convert('RGBA')
                # Keep a margin beyond the portrait frame for wider window layouts.
                w,h=im.size
                if w>h*1.16:
                    x=round((w-h*1.16)/2)
                    im=im.crop((x,0,w-x,h))
                im.thumbnail((740,650),Image.Resampling.LANCZOS)
                buffer=io.BytesIO()
                im.save(buffer,'WEBP',quality=76,method=4,alpha_quality=52)
                z.writestr(n+'.webp',buffer.getvalue())
        print(len(z.namelist())-7,'of',len(names),flush=True)
    print(packfile.stat().st_size,flush=True)
if __name__=='__main__':
    cache=Path(sys.argv[1])
    cache.mkdir(exist_ok=True,parents=True)
    pack()

