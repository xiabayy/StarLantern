"""Export anonymous app data. No player directories, account data or screenshots."""
import csv,sqlite3,sys,tempfile,zipfile
from pathlib import Path
from itertools import product
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT/"src") not in sys.path: sys.path.insert(0,str(ROOT/"src"))
import growth as db
import archive_data as a
import winter

def export(dest):
    with tempfile.TemporaryDirectory() as folder:
        out=Path(folder)
        conn=sqlite3.connect(out/'星灯资料.sqlite')
        def table(name,fields,rows):
            types=fields.split()
            cols=[k.strip('#') for k in types]
            schema=','.join('"'+k+'" '+('integer' if t.endswith('#') else 'text') for k,t in zip(cols,types))
            conn.execute(f'create table "{name}" ({schema})')
            insert=f'insert into "{name}" values ('+','.join('?'*len(cols))+')'
            with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                write=csv.writer(f).writerow
                write(cols)
                for row in rows:
                    assert len(row)==len(cols)
                    write([("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for v in row])
                    conn.execute(insert,row)
        table('实战阵容','阵容号# 人数# 成员一 成员二 成员三 成员四 出场次数# 上半次数# 下半次数# 含至冬角色',
              ([i,len(t.names),*t.names,*(['']*(4-len(t.names))),t.count,t.up,t.down,'是' if a.WINTER.intersection(t.names) else '否'] for i,t in enumerate(a.ROWS,1)))
        table('实战队员索引','阵容号# 角色',([i,n] for i,t in enumerate(a.ROWS,1) for n in t.names))
        conn.execute('create index 角色检索 on 实战队员索引(角色,阵容号)')
        table('角色使用统计','角色 使用数# 持有数# 使用率百分比',([n,*v] for n,v in a.HEROES.items()))
        table('角色配装','角色 元素 武器类型 定位 套装 推荐武器 主词条 副词条 天赋 操作',
              ([n,db.PEOPLE[n]['element'],db.PEOPLE[n]['weapon'],b.role,b.sets,b.weapon,b.main,b.priority,b.talents,b.tip] for n,b in db.BUILDS.items()))
        def parties():
            for name,slots,tip in db.PARTIES:
                for i,group in enumerate(product(*slots)):
                    p=winter.BY_TITLE.get(name)
                    rotation,gear,advice=p.render(group) if p else (tip,'','')
                    yield [name,'替换' if i else '基础',*group,rotation,gear,advice]
        table('配队攻略','方案 类型 成员一 成员二 成员三 成员四 手法参考 装备分配 实战提醒',parties())
        table('技能与命座','角色 类别 名称 说明',([n,*row] for n,rows in a.SKILLS.items() for row in rows))
        table('武器','武器 星级# 类型 副属性 特效 精炼一 精炼二 精炼三 精炼四 精炼五',
              ([k,*v[:4],*v[4],*(['']*(5-len(v[4])))] for k,v in a.WEAPONS.items()))
        table('圣遗物','套装 一件套 两件套 四件套 获取',
              ([n,*[dict(rows).get(key,'') for key in ('一件套','两件套','四件套')],' / '.join(db.SETS.get(n,[]))] for n,rows in a.SETS.items()))
        table('养成材料','角色 项目 原阶段或等级# 目标阶段或等级# 材料 数量# 来源',
              ([n,k,i,i+1,m,count,db.origin(m)] for n,record in db.PEOPLE.items() for k,stat in [('突破','asc'),('单项天赋','tal')] for i,items in enumerate(record[stat],int(stat=='tal')) for m,count in items))
        table('来源','资料 范围 来源',[
              ['实战阵容与角色使用统计',a.STATS['title']+' · '+a.DAY+' · 有效样本 '+str(a.STATS['sample']),'https://api.yshelper.com/ys/getAbyssRank.php?star=all&role=all&lang=zh-cn'],
              ['角色、装备及材料','genshin-db 5.2.18','https://github.com/theBowja/genshin-db'],
              ['配装与出手顺序','星灯整理的示例','参考资料见说明']])
        conn.commit()
        assert conn.execute('pragma integrity_check').fetchone()[0]=='ok'
        conn.close()
        root=ROOT
        (out/'使用说明.txt').write_text('先打开「实战阵容.csv」，用表格软件筛选成员或次数。也可以用 SQLite 查询全部表。\n\n'+(root/'docs'/'架构说明.md').read_text(encoding='utf8').split('## 圣遗物、养成和配队')[0],encoding='utf-8-sig')
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            for file in sorted(out.iterdir()):z.write(file,file.name)
            z.write(root/'licenses'/'genshin-db-LICENSE.txt','genshin-db-LICENSE.txt')
if __name__=='__main__':export(sys.argv[1])
