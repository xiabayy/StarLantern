"""Per-UID materials, shared goals and BetterGI.AccountRecords v1 exchange."""
from collections import Counter
from datetime import datetime,timezone,timedelta
from pathlib import Path
from copy import deepcopy
import json,re,os,tempfile
import growth as db

LOCAL='本机'
LIMIT=8*1024*1024
MAX=(1<<63)-1
def now():return datetime.now(timezone.utc)
def stamp():return now().isoformat()
def uid(key):return isinstance(key,str) and bool(re.fullmatch('[1-9][0-9]{8,9}',key))
def require(ok,msg='库存格式不正确，未更改任何记录。'):
    if not ok:raise ValueError(msg)
def valid(s,n=128):
    return isinstance(s,str) and 0<len(s)<=n and s==s.strip() and s.isprintable()
def qty(n):return type(n)==int and 0<=n<=MAX
def date(s):
    try:
        dt=datetime.fromisoformat(s)
        if dt.utcoffset() is not None:return dt.astimezone(timezone.utc)
    except (TypeError,ValueError,OverflowError):pass
    raise ValueError('库存时间缺失或没有时区，未导入。')
def unique(pairs):
    obj=dict(pairs)
    require(len(obj)==len(pairs),'文件含重复字段，未导入。')
    return obj
def parse(data):
    try:return json.loads(data.decode('utf-8-sig'),object_pairs_hook=unique)
    except (UnicodeError,json.JSONDecodeError,RecursionError):raise ValueError('无法读取这个 JSON 文件。') from None
def blank():return dict(items={},plans={},targets={})
def check_record(name,r,incoming=False):
    require(valid(name) and isinstance(r,dict) and qty(r.get('quantity')) and 'verifiedAt' not in r)
    dt=date(r.get('recordedAt'))
    if incoming:require(dt<=now()+timedelta(minutes=5),'库存时间晚于本机时间，请检查时钟。')
    batches=r.get('expirations') if r.get('expirations') is not None else []
    require(isinstance(batches,list) and len(batches)<=100)
    total=0
    for b in batches:
        require(isinstance(b,dict) and qty(b.get('quantity')) and b['quantity']>0)
        date(b.get('expiresAt'))
        total+=b['quantity']
    require(total<=r['quantity'],'分批到期数量超过库存总量。')
def exchange(data):
    require(len(data)<=LIMIT,'文件超过 8 MiB。请选单账号库存导出文件。')
    o=parse(data)
    require(isinstance(o,dict) and o.get('format')=='BetterGI.AccountRecords' and type(o.get('version'))==int and o['version']==1,'请选择 BetterGI 的库存导出 JSON（AccountRecords v1）。')
    accounts=o.get('accounts')
    sources=o.get('sources')
    defs=o.get('itemDefinitions')
    require(isinstance(accounts,dict) and len(accounts)==1 and isinstance(sources,dict) and isinstance(defs,dict))
    key,body=next(iter(accounts.items()))
    require(uid(key) and isinstance(body,dict) and not body.get('deltas'),'仅接收单个有效 UID 的库存总量，不叠加增量。')
    items=body.get('inventory')
    require(isinstance(items,dict) and 0<len(items)<=5000,'文件没有库存，或超过 5000 项。')
    rows={}
    for name,arr in items.items():
        require(isinstance(arr,list) and len(arr)==1)
        r=arr[0];check_record(name,r,True)
        ref=r.get('source')
        require(valid(ref,1024) and isinstance(sources.get(ref),dict))
        src=sources[ref]
        require(src.get('reference')==ref and isinstance(src.get('displayName'),str) and len(src['displayName'])<=1024)
        label=' '.join(src['displayName'].split())[:72]
        require(label.isprintable())
        rows[name]=dict(quantity=r['quantity'],recordedAt=r['recordedAt'],source='BetterGI'+(' · '+label if label else ''))
        if r.get('expirations'):
            rows[name]['expirations']=[dict(quantity=b['quantity'],expiresAt=b['expiresAt']) for b in r['expirations']]
    for name,desc in defs.items():
        require(name in rows and isinstance(desc,dict) and valid(desc.get('category')))
        rows[name]['category']=desc['category']
    return key,rows
def review(account,rows):
    changes={};skip=0
    for name,r in rows.items():
        prev=account['items'].get(name)
        if prev and date(prev['recordedAt'])>=date(r['recordedAt']):skip+=1
        else:changes[name]=r
    return changes,skip
def export(key,account):
    require(uid(key),'导出到 BetterGI 前请先切换到 UID 账本。')
    items=account['items']
    require(items,'还没有可导出的实存数量。')
    src='StarPet.Inventory'
    package=dict(format='BetterGI.AccountRecords',version=1,exportedAt=stamp(),sources={src:dict(reference=src,displayName='星灯库存')},itemDefinitions={},accounts={key:dict(inventory={})})
    for name,r in items.items():
        copy={k:r[k] for k in ('quantity','recordedAt','expirations') if k in r}
        copy['source']=src
        package['accounts'][key]['inventory'][name]=[copy]
        if r.get('category'):package['itemDefinitions'][name]=dict(category=r['category'])
    raw=json.dumps(package,ensure_ascii=False,indent=2).encode('utf8')
    require(len(raw)<=LIMIT,'导出内容超过 BetterGI 允许的大小。')
    return raw
def atomic(path,data):
    path=Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.stock-',delete=False) as f:
        tmp=Path(f.name)
        try:f.write(data);f.flush();os.fsync(f.fileno())
        except OSError:
            f.close();tmp.unlink(missing_ok=True);raise
    try:tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)
def cost(hero,plan):
    require(hero in db.PEOPLE and isinstance(plan,(list,tuple)) and len(plan)==4)
    require(all(isinstance(p,(list,tuple)) and len(p)==2 and all(type(n)==int for n in p) for p in plan))
    return db.materials(hero,*plan[0],plan[1:])
def check(acc):
    require(isinstance(acc,dict) and all(isinstance(acc.get(k),dict) for k in ('items','plans','targets')))
    require(len(acc['items'])<=5000,'单个账号最多记录 5000 项。')
    for name,r in acc['items'].items():
        check_record(name,r)
        require(valid(r.get('source'),128))
    for hero,plan in acc['plans'].items():cost(hero,plan)
    for name,v in acc['targets'].items():require(valid(name) and qty(v))
def needs(acc):
    result=Counter()
    for hero,plan in acc['plans'].items():result.update(cost(hero,plan))
    for name,v in acc['targets'].items():result[name]=max(result[name],v)
    return result
def state(acc,name,target,t=None):
    t=t or now()
    r=acc['items'].get(name)
    if not r:return None,None,'待录入'
    exp=[date(b['expiresAt']) for b in r.get('expirations',[])]
    if exp and min(exp)<=t:return None,None,'已到期待核'
    value=r['quantity'];gap=max(target-value,0)
    tag=('即将到期' if exp and min(exp)<=t+timedelta(days=1) else '超过 7 天' if t-date(r['recordedAt'])>timedelta(days=7) else '待补' if gap else '已备齐' if target else '已记录')
    return value,gap,tag
def names():
    import artwork
    extra={n for n,(_,url) in artwork.INDEX.items() if '/meta-gs/material/' in url}
    return sorted(extra|set(db.D['materials'])|set(db.D['domains'])|{k for n in db.PEOPLE for k in db.materials(n,0,6,[(1,10)])}|{'大英雄的经验','精锻用魔矿','须臾树脂','脆弱树脂','原石','纠缠之缘','相遇之缘','摩拉'})
class Book:
    def __init__(self,path):
        self.path=path
        self.locked=False
        self.data=dict(active=LOCAL,books={LOCAL:blank()})
        try:
            raw=parse(path.read_bytes())
            require(isinstance(raw,dict) and isinstance(raw.get('books'),dict) and raw.get('active') in raw['books'] and LOCAL in raw['books'])
            for key,acc in raw['books'].items():
                require(key==LOCAL or uid(key))
                check(acc)
            self.data=raw
        except FileNotFoundError:pass
        except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError):self.locked=True
    @property
    def key(self):return self.data['active']
    @property
    def current(self):return self.data['books'][self.key]
    def update(self,key,change=lambda a:None):
        require(not self.locked,'库存文件损坏或不可读，已停止写入以保护原文件。')
        require(key==LOCAL or uid(key),'请输入首位非零的 9～10 位 UID。')
        acc=deepcopy(self.data['books'].get(key,blank()))
        change(acc);check(acc)
        data=dict(active=key,books={**self.data['books'],key:acc})
        atomic(self.path,json.dumps(data,ensure_ascii=False).encode('utf8'))
        self.data=data
    def plan(self,hero,plan):
        require(cost(hero,plan),'当前和目标相同，无需添加计划。')
        self.update(self.key,lambda a:a['plans'].update({hero:deepcopy(plan)}))
    def edit(self,name,v,target,source='手动核实'):
        require(valid(name),'请填写有效的材料名称。')
        require((v is None or qty(v)) and qty(target),'请输入非负整数。')
        def change(a):
            if v is not None:
                old=a['items'].get(name,{})
                a['items'][name]=dict(quantity=v,recordedAt=stamp(),source=source)
                if old.get('category'):a['items'][name]['category']=old['category']
            if target:a['targets'][name]=target
            else:a['targets'].pop(name,None)
        self.update(self.key,change)
    def merge(self,key,rows):
        changes,skip=review(self.data['books'].get(key,blank()),rows)
        if changes:self.update(key,lambda a:a['items'].update(changes))
        return len(changes),skip
    def answer(self,s):
        if not re.search('库存|备料|还差多少材料|材料缺口|还缺什么材料|材料还差|今天刷什么|今天该刷什么',s):
            if not re.search('还差多少|还缺多少|有多少',s) or not any(n in s for n in set(self.current['items'])|set(needs(self.current))):return ''
        if self.locked:return '本地库存文件不可读，请先检查材料仓库。'
        a=self.current;want=needs(a);items=a['items']
        specific=sorted((k for k in set(want)|set(items)|set(names()) if k in s),key=len,reverse=True)
        asked=db.names(s)
        focus=next((k for k in asked if k in a['plans']),'')
        if asked and not focus and not specific and ('材料' in s or '备料' in s):
            return asked[0]+'还没有备料计划，请在「角色养成」设置目标并加入备料。'
        if not specific and '库存' in s and not re.search('材料|缺|备料|今天',s):
            if not re.fullmatch(r'(?:我的|看看|查一下|查看)?库存[。？?]?',s):
                return '当前账本没找到对应材料。试试说完整名称，例如“幽光星星库存还差多少”。'
            shown=[]
            for k in sorted(items)[:6]:
                v=state(a,k,0)[0]
                shown.append(k+' '+(str(v) if v is not None else '待核'))
            return '当前已记录 '+str(len(items))+' 种材料。'+'、'.join(shown[:6])
        if focus:want=cost(focus,a['plans'][focus])
        lines=[];missing=[];stale=False
        today='今天' in s
        for name in specific[:1] or list(want):
            if today and db.today() not in db.origin(name):continue
            n=want.get(name,0)
            val,gap,tag=state(a,name,n)
            if gap is None:missing.append(name);continue
            stale|=tag in ('超过 7 天','即将到期')
            if gap or specific:
                lines.append(name+f'有 {val:,}'+(f'，还差 {gap:,}' if gap else '，已够用' if n else '')+('，'+db.origin(name) if today else ''))
        if not want and not specific and '今天' in s:return ''
        if not want and not specific:return '先在养成手记的「角色养成」里点「加入备料」，再到「材料仓库」核对数量。'
        msg='；'.join(lines[:6]) or ('' if missing else '今天开放的天赋本暂无已知缺口。' if today else '已记录的计划材料都够用。')
        if len(lines)>6:msg+=f'。另有 {len(lines)-6} 项待补。'
        if missing:msg+=('。' if lines else '')+'待核对：'+'、'.join(missing[:4])+(f'等 {len(missing)} 项。' if len(missing)>4 else '。')
        if stale:msg+='部分记录超过七天或临近到期，请先复核。'
        return (focus or '当前账本')+' · '+msg
