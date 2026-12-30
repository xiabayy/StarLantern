import json, sqlite3, unicodedata
from pathlib import Path

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())

class Library:
    def __init__(self,path=':memory:'):
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS guides(id TEXT PRIMARY KEY, rev INTEGER, data TEXT)')
        self.reset()

    def reset(self):
        self.current=None
        self.level=0
        self.options={}

    def load(self,path):
        rows=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if not isinstance(rows,list) or not rows:
            raise ValueError('需要非空 JSON 数组')
        count=0
        with self.db:
            for n,r in enumerate(rows,1):
                def check(ok,key):
                    if not ok: raise ValueError(f'第 {n} 条记录请检查 {key}')
                def valid(s): return isinstance(s,str) and bool(s.strip())
                check(isinstance(r,dict),'记录格式')
                for k in 'id quest objective region location_label verified_for'.split():
                    check(valid(r.get(k)) and norm(r[k]),k)
                check(type(r.get('revision')) is int and r['revision']>0,'revision')
                check(r.get('status') in ('verified','pending'),'status')
                for k,fields in [('source',['label','ref']),('hints',['L1','L2'])]:
                    for f in fields:
                        check(isinstance(r.get(k),dict) and valid(r[k].get(f)),k+'.'+f)
                for k in ('steps','pitfalls','aliases'):
                    check(isinstance(r.get(k),list) and all(valid(x) for x in r[k]),k)
                check(r['steps'],'steps')
                old=self.db.execute('SELECT rev,data FROM guides WHERE id=?',(r['id'],)).fetchone()
                data=json.dumps(r,ensure_ascii=False,sort_keys=True)
                if old and old[1]==data: continue
                check(not old or old[0]<r['revision'],'revision 版本冲突')
                self.db.execute('INSERT OR REPLACE INTO guides VALUES(?,?,?)',(r['id'],r['revision'],data))
                count+=1
        self.reset()
        return count

    def search(self,q,target='',region=''):
        self.reset()
        q,t,g=map(norm,(q,target,region))
        if not q: return '请填写任务名'
        conflict=pending=False
        exact=False
        for data, in self.db.execute('SELECT data FROM guides ORDER BY id'):
            r=json.loads(data)
            names=list(map(norm,[r['quest'],*r['aliases']]))
            if not any(q in s for s in names): continue
            if (t and t not in norm(r['objective'])) or (g and g!=norm(r['region'])):
                conflict=True
                continue
            if r['status']!='verified':
                pending=True
                continue
            self.options[r['id']]=(r['revision'],f"{r['quest']} · {r['location_label']}  /  {r['objective']}  [{r['verified_for']}]")
            exact=q in names and t==norm(r['objective'])
        if not self.options:
            return '攻略待复核' if pending else '目标或地区不符，请核对' if conflict else '暂无攻略，请换关键词或导入资料'
        if len(self.options)==1 and exact:
            self.choose(next(iter(self.options)))
            return '已匹配'
        return '请选择当前位置'

    def choose(self,key):
        self.current=key,self.options[key][0]
        self.level=1

    def action(self,event):
        if self.current and event=='next' and self.level==1: self.level=2
        if self.current and event=='confirm_full': self.level=3

    def card(self):
        if not self.current: return None
        field={1:"json_extract(data,'$.hints.L1')",2:"json_extract(data,'$.hints.L2')",3:"json_extract(data,'$.steps','$.pitfalls','$.source.label','$.source.ref')"}[self.level]
        row=self.db.execute(f'SELECT {field} FROM guides WHERE id=? AND rev=?',self.current).fetchone()
        if not row:
            self.reset()
            return None
        if self.level<3: return row[0]
        steps,tips,label,ref=json.loads(row[0])
        return '\n'.join(f'{i}. {s}' for i,s in enumerate(steps,1))+('\n注意：'+'、'.join(tips) if tips else '')+f'\n来源：{label} · {ref}'
