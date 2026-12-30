"""On-demand point information and field photos. No game frame enters this module."""
import io,json,queue,sqlite3,threading,time
import urllib.request as net
from urllib.parse import urlsplit
from contextlib import closing
from collections import OrderedDict
from dataclasses import dataclass
from PIL import Image,ImageOps

API='https://waf-api-takumi.mihoyo.com/common/map_user/ys_obc/v1/map/point/info'
HOSTS={'webstatic.mihoyo.com','act-upload.mihoyo.com','uploadstatic.mihoyo.com','act-webstatic.mihoyo.com'}
LIMIT=18*1024*1024
BUDGET=96*1024*1024
FRESH=14*86400

def valid_url(url):
    try:
        u=urlsplit(url)
        return u.scheme=='https' and u.hostname in HOSTS and not u.username and u.port in (None,443)
    except (ValueError,TypeError):return False

class CheckedRedirect(net.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not valid_url(newurl):raise ValueError('untrusted redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def read_url(url,size):
    with net.build_opener(CheckedRedirect).open(url,timeout=7) as r:
        if int(r.headers.get('Content-Length') or 0)>size:raise ValueError('size')
        b=r.read(size+1)
        if len(b)>size:raise ValueError('size')
        return b

def point(key):
    mid,pid=map(int,key.split('-'))
    url=f'{API}?map_id={mid}&app_sn=ys_obc&lang=zh-cn&point_id={pid}'
    v=json.loads(read_url(url,256*1024))['data']['info']
    if int(v['map_id'])!=mid or int(v['id'])!=pid:raise ValueError('point mismatch')
    return (v.get('content') or '').strip()[:4000],v.get('img') or ''

def photo(url):
    if not valid_url(url):raise ValueError('untrusted photo')
    raw=read_url(url,LIMIT)
    with Image.open(io.BytesIO(raw)) as src:
        if src.format not in ('JPEG','PNG','GIF','WEBP') or src.width*src.height>22000000:
            raise ValueError('photo format')
        if getattr(src,'is_animated',False):
            src.seek(0)
            src.load()
            return raw
        src.draft('RGB',(1640,980))
        src.thumbnail((1680,1260),Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        ImageOps.exif_transpose(src).convert('RGB').save(buf,'JPEG',quality=90)
        return buf.getvalue()

@dataclass(frozen=True)
class Page:
    key:str
    text:str=''
    url:str=''
    image:bytes=b''
    status:str='查询点位…'
    busy:bool=True

class GuideStore:
    def __init__(self,folder):
        self.path=folder/'illustrations.db'
    def connect(self):
        db=sqlite3.connect(self.path,timeout=2)
        db.execute('create table if not exists guides (id text primary key, content text, url text, photo blob, updated integer)')
        return db
    def get(self,key):
        with closing(self.connect()) as db:
            return db.execute('select content,url,photo,updated from guides where id=?',(key,)).fetchone()
    def put(self,page):
        with closing(self.connect()) as db,db:
            db.execute('insert or replace into guides values(?,?,?,?,?)',(page.key,page.text,page.url,page.image,int(time.time())))
            used=0
            for k,n in db.execute('select id,length(photo) from guides order by updated desc,rowid desc').fetchall():
                used+=n
                if used>BUDGET:db.execute('delete from guides where id=?',(k,))
    def load(self,p,force=False):
        k=p['key']
        try:old=self.get(k)
        except sqlite3.Error:old=None
        if old and old[2] and not force and time.time()-old[3]<FRESH:
            yield Page(k,*old[:3],'已缓存',False)
            return
        text,url,blob=old[:3] if old else ('',p.get('img',''),b'')
        try:
            text,current=point(k)
            url=current or p.get('img','')
        except Exception:
            if old and blob:
                yield Page(k,*old[:3],'离线缓存',False)
                return
            if not url:
                yield Page(k,text,status='联网失败',busy=False)
                return
        if not url:
            result=Page(k,text,status='暂无配图',busy=False)
        else:
            yield Page(k,text,url,status='加载现场图…')
            try:
                image=blob if old and old[1]==url and blob and not force else photo(url)
                result=Page(k,text,url,image,'现场图',False)
            except Exception:
                if old and blob:
                    yield Page(k,*old[:3],'离线缓存',False)
                    return
                result=Page(k,text,url,status='图片未加载',busy=False)
        if result.text or result.image:
            try:self.put(result)
            except sqlite3.Error:pass
        yield result

class GuideService:
    """Two background workers coalesce lookups. Only the Tk thread invokes callbacks."""
    def __init__(self,root,folder):
        self.store=GuideStore(folder)
        self.root=root
        self.pending={}
        self.inbox=queue.SimpleQueue()
        self.work=queue.Queue()
        self.recent=OrderedDict()
        for _ in range(2):threading.Thread(target=self.worker,daemon=True,name='star-guides').start()
        root.after(80,self.poll)
    def request(self,p,cb,force=False):
        k=p['key']
        if not force and k in self.recent:
            cb(self.recent[k])
            return
        if k in self.pending:
            self.pending[k].append(cb)
            return
        self.pending[k]=[cb]
        self.work.put((dict(key=k,img=p.get('img','')),force))
    def worker(self):
        while True:
            p,force=self.work.get()
            try:
                for page in self.store.load(p,force):self.inbox.put(page)
            except Exception:self.inbox.put(Page(p['key'],status='暂不可用',busy=False))
    def poll(self):
        self.root.after(80,self.poll)
        while not self.inbox.empty():
            page=self.inbox.get()
            callbacks=self.pending.get(page.key,[])
            if not page.busy:
                self.pending.pop(page.key,None)
                if page.image:
                    self.recent[page.key]=page
                    if len(self.recent)>4:self.recent.popitem(last=False)
            for cb in callbacks:cb(page)

