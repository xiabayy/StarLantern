"""Local UIGF import, banner counters and worst-case planning."""
import json,re
from pathlib import Path
from datetime import datetime
from showcase import ITEMS,uid

POOLS={'301':('角色活动',90),'302':('武器活动',80),'500':('集录',90),'200':('常驻',90),'100':('新手',0)}
RANKS={name:stars for name,stars in ITEMS.values()}

def pool(code):
    return '301' if str(code)=='400' else str(code)

def read_json(path):
    with Path(path).open('rb') as f:data=f.read(32*1024*1024+1)
    if len(data)>32*1024*1024:raise ValueError('文件超过 32 MB，请拆分后再试。')
    return data

def parse(data):
    try:
        root=json.loads(data)
        accounts=root.get('hk4e')
        if accounts is None:accounts=[dict(uid=root['info']['uid'],list=root['list'])]
        if not isinstance(accounts,list):raise TypeError
        result={}
        for a in accounts:
            key=uid(a['uid'])
            for i,r in enumerate(a['list'],1):
                code=pool(r.get('gacha_type') or r.get('uigf_gacha_type'))
                if code not in POOLS:raise ValueError(f'第 {i} 条卡池未知，未更改记录。')
                rid=str(r['id'])
                if not re.fullmatch('[0-9]{1,20}',rid):raise TypeError
                rid=str(int(rid))
                date=str(r['time'])
                datetime.strptime(date,'%Y-%m-%d %H:%M:%S')
                name,rank=ITEMS.get(str(r.get('item_id')),('',None))
                name=name or str(r.get('name') or '').strip()
                rank=rank or RANKS.get(name) or r.get('rank_type')
                if str(rank) not in ('3','4','5'):
                    raise ValueError(f'第 {i} 条无法识别星级，请导出含 rank_type 的记录。')
                if r.get('rank_type') and str(rank)!=str(r['rank_type']):raise TypeError
                if not name:name='物品 #'+str(r.get('item_id','?'))[:10]
                if len(name)>90 or not name.isprintable():raise TypeError
                current=result.setdefault(key,{}).setdefault(code,{})
                record=[date,name,int(rank)]
                if rid in current and current[rid]!=record:raise TypeError
                current[rid]=record
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError,ValueError) as ex:
        if type(ex) is ValueError and str(ex).startswith(('第 ','请填写')):raise
        raise ValueError('文件格式不符，请选择含 UID、记录 ID、时间和卡池的原神 UIGF JSON。') from None
    if not result:raise ValueError('文件里没有原神抽卡记录。')
    return result

def merge(old,new):
    accounts={key:{code:rows.copy() for code,rows in pools.items()} for key,pools in old.items()}
    added=total=0
    for key,pools in new.items():
        for code,rows in pools.items():
            target=accounts.setdefault(key,{}).setdefault(code,{})
            total+=len(rows)
            for rid,row in rows.items():
                if rid in target:
                    if target[rid][2]!=row[2]:raise ValueError('相同记录 ID 的星级冲突，已取消合并。')
                    continue
                target[rid]=row
                added+=1
    return accounts,added,total-added

def summary(records,code):
    cap=POOLS[code][1]
    rows=[records[k] for k in sorted(records,key=int)]
    last=0
    five=[]
    for i,(date,name,stars) in enumerate(rows,1):
        if stars==5:
            five.append((date,name,i-last))
            last=i
    pity=len(rows)-last
    invalid=bool(cap and (pity>=cap or any(v>cap for _,_,v in five)))
    avg=sum(v for _,_,v in five[1:])/(len(five)-1) if len(five)>1 and not invalid else None
    return dict(rows=rows,total=len(rows),four=sum(r[2]==4 for r in rows),five=five,pity=pity,avg=avg,invalid=invalid)

def budget(code,pity,guaranteed,primos,fates,days=0,daily=0):
    cap=POOLS[code][1]
    if not cap:raise ValueError('新手池不计算五星保底。')
    if not 0<=pity<cap:raise ValueError(f'垫抽应为 0 到 {cap-1}。')
    if min(primos,fates,days,daily)<0:raise ValueError('资源不能为负数。')
    left=cap-pity
    target=left+(0 if guaranteed or code=='200' else cap)
    available=primos+160*fates+days*daily
    return dict(left=left,target=target,pulls=available//160,short=max(0,160*target-available),
                surplus=max(0,available-160*target))

def save(path,records):
    if not records:
        path.unlink(missing_ok=True)
        return
    tmp=path.with_suffix('.tmp')
    data=json.dumps(records,ensure_ascii=False,separators=(',',':')).encode('utf8')
    if len(data)>32*1024*1024:raise ValueError('本机记录已达 32 MB，已取消合并。')
    tmp.write_bytes(data)
    tmp.replace(path)

def load(path):
    if not path.exists():return {}
    obj=json.loads(read_json(path))
    for key,pools in obj.items():
        if key!="截图记录":uid(key)
        for code,rows in pools.items():
            if code not in POOLS:raise ValueError
            for rid,(date,name,rank) in rows.items():
                if not (rid.isascii() and rid.isdigit() and len(rid)<=20 and rank in (3,4,5)
                        and isinstance(name,str) and isinstance(date,str)):raise ValueError
    return obj
