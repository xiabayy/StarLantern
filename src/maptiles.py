"""XYZ web map renderer. The point database, reference descriptors and tiles use one origin."""
from PIL import Image
import io,math,os,time,threading,queue
from pathlib import Path
from collections import OrderedDict
from urllib.request import urlopen

from regions import META,LAYERS
HOST='https://act-webstatic.mihoyo.com/ys-map-op/map'
CACHE=Path(os.environ['LOCALAPPDATA'])/'QuestLantern'/'map-tiles'
BACKGROUND='#dbece9'

def world_pixel(mid,x,y,level=0):
    u,v=META[mid]['origin']
    m=2.0**level
    return (u+x)*m,(v+y)*m
def tile_url(key):
    mid,l,i,j=key
    m=META[mid]
    suffix='P0' if l==0 else 'N'+str(-l)
    return f"{HOST}/{mid}/{m['mapVersion']}/{i}_{j}_{suffix}.webp"
def fetch_floor(mid,fid):
    from guidebook import read_url,valid_url
    info=LAYERS[mid,fid]
    url=info['url']
    if not valid_url(url):raise ValueError('floor image source')
    path=CACHE/f"floor-{mid}-{fid}-{Path(url).stem}.png"
    def decode(data):
        with Image.open(io.BytesIO(data)) as src:
            if src.format!='PNG' or src.width*src.height>12_000_000:raise ValueError('floor image')
            return src.convert('RGBA')
    try:return decode(path.read_bytes())
    except (OSError,ValueError):pass
    data=read_url(url,12*1024*1024)
    result=decode(data)
    try:
        CACHE.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(f'.{os.getpid()}-{threading.get_ident()}.tmp')
        tmp.write_bytes(data)
        tmp.replace(path)
    except OSError:pass
    return result

def fetch(key):
    mid,l,i,j=key
    if l=='floor':return fetch_floor(mid,i)
    path=CACHE/f"{mid}-{META[mid]['mapVersion']}-{l}-{i}-{j}.webp"
    def decode(b):
        with Image.open(io.BytesIO(b)) as src:
            if src.format!='WEBP' or src.size!=(256,256):raise ValueError('invalid tile')
            return src.convert('RGB')
    try:return decode(path.read_bytes())
    except (OSError,ValueError):pass
    with urlopen(tile_url(key),timeout=6) as response:
        b=response.read(768*1024)
    img=decode(b)
    try:
        CACHE.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(f'.{os.getpid()}-{threading.get_ident()}.tmp')
        tmp.write_bytes(b)
        tmp.replace(path)
    except OSError:pass
    return img

def shrink_cache():
    try:
        files=sorted([*CACHE.glob('*.webp'),*CACHE.glob('floor-*.png')],key=lambda p:p.stat().st_mtime,reverse=True)
        size=0
        for f in files:
            size+=f.stat().st_size
            if size>150*1024*1024:f.unlink(missing_ok=True)
    except OSError:pass

class TileLayer:
    def __init__(self,widget,redraw,shared=None):
        self.c=widget
        self.redraw=redraw
        # Readers and writers of the decoded images all run on the Tk thread.
        # Separate request sets prevent the HUD and atlas cancelling each other.
        self.ready=shared.ready if shared is not None else OrderedDict()
        self.missing={}
        self.busy=set()
        self.wanted=set()
        self.work=queue.LifoQueue()
        self.inbox=queue.SimpleQueue()
        self.polling=False
        self.total=0
        self.last=None
        self.last_view=None
        self.loads=0
        for i in range(5 if shared is None else 3):
            threading.Thread(target=self.worker,daemon=True,name='tile-'+str(i)).start()
        if shared is None:threading.Thread(target=shrink_cache,daemon=True).start()
    def worker(self):
        while True:
            key=self.work.get()
            if key not in self.wanted:
                self.inbox.put((key,False))
                continue
            try:image=fetch(key)
            except Exception:image=None
            self.inbox.put((key,image))
    def poll(self):
        changed=False
        while not self.inbox.empty():
            key,img=self.inbox.get()
            self.busy.discard(key)
            if img is False:
                if key in self.wanted:changed=True
                continue
            if img is None:self.missing[key]=time.monotonic()+18
            else:
                self.loads+=1
                if self.loads%400==0:threading.Thread(target=shrink_cache,daemon=True).start()
                self.ready[key]=img
                if len(self.ready)>152:self.ready.popitem(last=False)
            changed|=key in self.wanted
        if changed and self.c.winfo_viewable():self.redraw()
        if self.busy:self.c.after(65,self.poll)
        else:self.polling=False
    def keys(self,mid,l,ox,oy,z,w,h):
        u,v=world_pixel(mid,ox,oy,l)
        unit=2.0**l/z
        mw,mh=META[mid]['totalSize']
        cols=round(mw*2.0**l/256);rows=round(mh*2.0**l/256)
        return [(mid,l,i,j) for j in range(max(0,math.floor(v/256)),min(rows,math.ceil((v+unit*h)/256)))
                for i in range(max(0,math.floor(u/256)),min(cols,math.ceil((u+unit*w)/256)))]
    def render(self,mid,w,h,ox,oy,z,*,angle=0.,smooth=False,floor_id=0):
        level=min(0,max(META[mid]['minZoom'],math.ceil(math.log2(z)-.16)))
        # The desktop uses a north-up crop. For a rotating HUD, invert the same
        # rotation used for pins and fetch the full bounding box, including corners.
        cs,sn=math.cos(angle),math.sin(angle)
        bw=abs(cs)*w+abs(sn)*h
        bh=abs(sn)*w+abs(cs)*h
        tiles=self.keys(mid,level,ox+(w-bw)/(2*z),oy+(h-bh)/(2*z),z,bw,bh)
        if not tiles:return Image.new('RGB',(w,h),BACKGROUND),'已到达地图边界'
        u,v=world_pixel(mid,ox,oy,level)
        unit=2.0**level/z
        mx,my=(u+w*unit/2)/256,(v+h*unit/2)/256
        base=min(t[2] for t in tiles);top=min(t[3] for t in tiles)
        cw=max(t[2] for t in tiles)-base+1;ch=max(t[3] for t in tiles)-top+1
        mosaic=Image.new('RGB',(cw*256,ch*256),BACKGROUND)
        need=[];errors=0
        for key in tiles:
            _,l,i,j=key
            img=self.ready.get(key)
            if img is not None:self.ready.move_to_end(key)
            else:
                need.append(key)
                if self.missing.get(key,0)>time.monotonic():errors+=1
                # A cached parent at the same geographic coordinates avoids blank tiles on zoom.
                for q in range(1,l-META[mid]['minZoom']+1):
                    k=1<<q
                    big=self.ready.get((mid,l-q,i//k,j//k))
                    if big:
                        d=256//k;x=i%k*d;y=j%k*d
                        img=big.crop((x,y,x+d,y+d)).resize((256,256),Image.Resampling.BILINEAR)
                        break
            if img:mosaic.paste(img,((i-base)*256,(j-top)*256))
        need.sort(key=lambda t:(t[2]+.5-mx)**2+(t[3]+.5-my)**2,reverse=True)
        overlay=LAYERS.get((mid,floor_id))
        layer=None
        if overlay:
            key=(mid,'floor',floor_id,0)
            layer=self.ready.get(key)
            if layer is None:
                need.append(key)
                if self.missing.get(key,0)>time.monotonic():errors+=1
            else:self.ready.move_to_end(key)
        self.wanted=set(need)
        for key in need:
            if key in self.busy or self.missing.get(key,0)>time.monotonic():continue
            self.busy.add(key)
            self.work.put(key)
        if self.busy and not self.polling:
            self.polling=True
            self.c.after(65,self.poll)
        u+=unit*((1-cs)*w+sn*h)/2
        v+=unit*((1-cs)*h-sn*w)/2
        frame=mosaic.transform((w,h),Image.Transform.AFFINE,
                     (unit*cs,-unit*sn,u-256*base,unit*sn,unit*cs,v-256*top),
                     Image.Resampling.BICUBIC if smooth else Image.Resampling.BILINEAR,fillcolor=BACKGROUND)
        if overlay:
            # Reproject the distinct PNG bounds, not the XYZ tile origin.
            # Apply the identical inverse rotation around the viewport centre.
            frame=Image.blend(frame,Image.new('RGB',(w,h),'#e1eeea'),.53)
            if layer is not None:
                x0,y0,x1,y1=overlay['bounds']
                dx=layer.width/(x1-x0);dy=layer.height/(y1-y0)
                x=ox-x0+((1-cs)*w+sn*h)/(2*z)
                y=oy-y0+((1-cs)*h-sn*w)/(2*z)
                cut=layer.transform((w,h),Image.Transform.AFFINE,
                      (dx*cs/z,-dx*sn/z,dx*x,dy*sn/z,dy*cs/z,dy*y),Image.Resampling.BILINEAR)
                frame.paste(cut,mask=cut.getchannel('A'))
        self.total=len(tiles)+int(bool(overlay))
        if errors:state='部分底图不可用 · 点击重试'
        elif need:state=f'加载底图  {self.total-len(need)}/{self.total}'
        else:state=''
        return frame,state
    def retry(self):
        self.missing.clear()
        self.redraw()

