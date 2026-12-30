"""Offline lookup, upgrade costs and roster-aware team planning. No account access."""
import json,re,datetime
from collections import Counter
from pathlib import Path
import winter
import archive_data as archive
from dataclasses import dataclass
BASE=Path(__file__).resolve().parent
D=json.loads((BASE/'guide_data.json').read_bytes())
PEOPLE=D['people']
SETS=D['sets']
ITEMS=D['items']
ALIASES={'水龙':'那维莱特','那维':'那维莱特','龙王':'那维莱特','芙芙':'芙宁娜','水神':'芙宁娜','万叶':'枫原万叶','叶天帝':'枫原万叶','雷神':'雷电将军','雷军':'雷电将军','草神':'纳西妲','小草神':'纳西妲','草主':'草旅行者','风主':'风旅行者','火主':'火旅行者','岩主':'岩旅行者','公子':'达达利亚','胡堂主':'胡桃','仆人':'阿蕾奇诺','火神':'玛薇卡','奶奶':'茜特菈莉','茜奶奶':'茜特菈莉','神子':'八重神子','心海':'珊瑚宫心海','皇女':'菲谢尔','海森':'艾尔海森','绫华':'神里绫华','绫人':'神里绫人','一斗':'荒泷一斗','散兵':'流浪者','女仆':'诺艾尔','岩神':'钟离','少女':'哥伦比娅','白马':'兹白','艾菲':'爱可菲','主角':'风旅行者','班爷':'班尼特','班神':'班尼特','久岐':'久岐忍','玛薇':'玛薇卡','雷国':'雷电将军'}
ALIASES.update(winter.ALIASES)
TOKENS=sorted(set(PEOPLE)|set(ALIASES),key=len,reverse=True)
NAMES=re.compile('|'.join(map(re.escape,TOKENS)))
def names(text,aliases=True):
    result=[]
    for m in NAMES.finditer(text):
        s=m[0]
        if s not in PEOPLE and not aliases:continue
        name=ALIASES.get(s,s)
        if name not in result:result.append(name)
    return result

STAT={'生':'生命值%','防':'防御力%','攻':'攻击力%','精':'元素精通','充':'元素充能效率','率':'暴击率','伤':'暴击伤害','治':'治疗加成','双':'暴击率/暴击伤害','物':'物理伤害加成'}
STAT.update({k:k+'元素伤害加成' for k in '水火冰雷岩草风'})
def stats(s):
    return list(dict.fromkeys(STAT[x] for x in s.replace('双','率伤')))
def short(s):
    return s.replace('元素伤害加成','伤').replace('物理伤害加成','物伤').replace('元素充能效率','充能').replace('暴击率','暴击').replace('暴击伤害','暴伤').replace('元素精通','精通').replace('治疗加成','治疗').replace('生命值%','生命%').replace('攻击力%','攻击%').replace('防御力%','防御%')
def brief(s):
    return '/'.join(dict.fromkeys(short(STAT[c]) if c!='双' else '双暴' for c in s))
@dataclass(frozen=True)
class Build:
    role:str
    sets:str
    sands:str
    goblet:str
    crown:str
    subs:str
    talents:str
    weapon:str
    tip:str
    @property
    def main(self):
        return '沙 '+brief(self.sands)+'   杯 '+brief(self.goblet)+'   冠 '+brief(self.crown)
    @property
    def priority(self):
        return ' · '.join(short(k) for k in stats(self.subs))
    def accepts(self,slot,main):
        if slot in ('生之花','死之羽'):return main=={'生之花':'生命值','死之羽':'攻击力'}[slot]
        options={'时之沙':self.sands,'空之杯':self.goblet,'理之冠':self.crown}
        return main in stats(options.get(slot,''))
def lines(file):
    return [s.strip().split('|') for s in (BASE/file).read_text(encoding='utf8').splitlines() if s.strip()]
BUILDS={n:Build(*v) for n,*v in lines('builds.txt')}
PARTIES=[(title,[s.split('/') for s in slots.split()],tip) for title,slots,tip in lines('parties.txt')]
PARTIES.extend(p.record() for p in winter.PLANS)
ORDER=list(BUILDS)+[n for n in PEOPLE if n not in BUILDS]
def who(n):
    p=PEOPLE[n]
    return ' · '.join([p['element'],p['weapon'],BUILDS[n].role if n in BUILDS else '材料速查'])
def materials(n,start=0,end=6,talents=()):
    p=PEOPLE[n]
    if not 0<=start<=end<=6:raise ValueError('突破阶段应在 0 至 6 之间，目标不能低于当前阶段。')
    rows=p['asc'][start:end]
    for a,b in talents:
        if not 1<=a<=b<=10:raise ValueError('天赋等级应在 1 至 10 之间，目标不能低于当前等级。')
        rows+=p['tal'][a-1:b-1]
    total=Counter()
    for row in rows:
        for item,count in row:total[item]+=count
    return total
def origin(key):
    if key in D['domains']:
        entrance,days=D['domains'][key]
        return entrance+'  '+' / '.join(days)
    if key.startswith(('燃愿玛瑙','坚牢黄玉','涤净青金','哀叙冰玉','最胜紫晶','生长碧翡','自在松石')):
        return '对应元素首领掉落，也可在合成台转化'
    return D['materials'].get(key,'')
def books(n):
    return list(dict.fromkeys(origin(x[0]) for group in PEOPLE[n]['tal'] for x in group if x[0] in D['domains']))
def requirements(n):
    p=PEOPLE[n]
    return ('突破  '+'、'.join(m for m,c in p['asc'][-1] if m!='摩拉'),
            '天赋  '+'、'.join(m for m,c in p['tal'][-1] if m not in ('摩拉','智识之冕')),
            '\n'.join(books(n)) or '详见材料清单')
def today():
    t=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))-datetime.timedelta(hours=4)
    return '周'+'一二三四五六日'[t.weekday()]
@dataclass
class Team:
    title:str
    members:list
    missing:list
    alternatives:str
    tip:str
    route:str=''
    gear:str=''
    advice:str=''
    budget:bool=False
    tracked:bool=False
    def role(self,name):
        default=BUILDS[name].role
        return winter.role(name,name==self.members[0],default) if self.route else default
    def guide(self):
        return '\n'.join(filter(None,(
            self.title+' · '+self.line,self.summary if self.tracked else '',self.tip,
            winter.KEYS if self.route else '',self.gear,self.advice,self.alternatives)))
    @property
    def line(self):return '  /  '.join(self.members)
    @property
    def summary(self):
        if not self.tracked:return '示例阵容'
        return '缺 '+'、'.join(self.missing) if self.missing else '已凑齐'
def teams(required=(),owned=(),only=False,route="",exclude=()):
    required=set(required)
    exclude=set(exclude)
    owned=set(owned)-exclude
    results=[]
    for label,slots,tip in PARTIES:
        plan=winter.BY_TITLE.get(label)
        if route and (not plan or route not in ('至冬',plan.route)):continue
        lineup=[];alts=[]
        for slot in slots:
            slot=[n for n in slot if n not in exclude]
            if not slot:break
            chosen=next((n for n in slot if n in required),None) or next((n for n in slot if n in owned),slot[0])
            lineup.append(chosen)
            if len(slot)>1:alts.append(chosen+' 可换 '+' / '.join(n for n in slot if n!=chosen))
        if len(lineup)!=4 or not required.issubset(lineup):continue
        missing=[n for n in lineup if n not in owned] if owned else []
        if only and (missing or not owned):continue
        team=Team(label,lineup,missing,'，'.join(alts),tip,tracked=bool(owned))
        if plan:
            team.route=plan.route
            team.budget=plan.budget
            team.tip,team.gear,team.advice=plan.render(lineup)
        results.append(team)
    return sorted(results,key=lambda t:len(t.missing))
def compact(n):
    b=BUILDS.get(n)
    if not b:return n+'暂收录突破和天赋材料。\n'+'\n'.join(requirements(n))
    return f'{n} · {b.role}\n{b.sets}，武器可选{b.weapon}。\n{b.main}\n副词条看{b.priority}。天赋{b.talents}。\n{b.tip}'
def route_of(q):
    for r in winter.ROUTES:
        if r in q:return r
    return '至冬' if '至冬' in q or '星烁' in q else ''

def party_names(q):
    """Remember explicit omissions through comma-separated lists, up to a new clause."""
    wanted=[];omit=set()
    end=0;negative=False
    for match in NAMES.finditer(q):
        gap=q[end:match.start()]
        if re.search(r'(没有|缺少|没抽到|不带|不用|去掉|没练|没|缺|无)\s*$',gap):
            negative=True
        elif not re.fullmatch(r'[\s、和或与及]*',gap):negative=False
        name=ALIASES.get(match[0],match[0])
        if negative:omit.add(name)
        elif name not in wanted:wanted.append(name)
        end=match.end()
    return [n for n in wanted if n not in omit],omit

def party_answer(q,focus,owned,route):
    people,omit=party_names(q)
    # A named guide from the team page keeps the exact lineup and its skill sequence.
    exact=next((title for title in winter.BY_TITLE if q.startswith(title)),None)
    if not route and not people and omit.intersection(winter.members('至冬')) and focus not in winter.members('至冬'):
        route='至冬'
    if exact:
        picked=names(q[len(exact):])
        match=next((t for t in teams(picked,owned,route=route) if t.title==exact),None)
        if match:return match.guide()
    from_pool=bool(people) and (('我有' in q and len(people)>1) or len(people)>4 or (len(people)>2 and re.search('已有|只有|只练',q)))
    pool=set(people if from_pool else owned)-omit
    roster=not people and ('已有' in q or '我有' in q)
    required=people or ([focus] if focus and focus not in omit and not route and not roster else [])
    if not route and not required and not pool and not omit:
        return '告诉我想围绕哪位角色配队，或在桌面「养成配队」双击标记已有角色。'
    choices=teams([] if from_pool else required,pool,route=route,exclude=omit)
    if from_pool or (roster and pool) or (not required and pool and not route):
        choices=[t for t in choices if len(t.missing)<4]
    if len(people)==1 and people[0] in winter.members('至冬'):
        if re.search('后台|副[Cc]|辅助',q):choices=[t for t in choices if people[0] in t.members[1:]]
        elif re.search('站场|前台|主[Cc]',q):choices=[t for t in choices if t.members[0]==people[0]]
    if re.search('低配|平民|入门|四星|萌新',q):
        choices.sort(key=lambda t:(bool(t.missing),not t.budget,len(t.missing)))
    if not choices and not from_pool and required and not re.search('手法|站场|后台|星超导|星扩散|辅助',q):
        return archive.query(q,required,omit,owned)
    if not choices:
        return '暂时没有符合这些条件的阵容。可以在「配队攻略」选一个核心角色，或放宽一项限制再试。'
    t=choices[0]
    if route=='至冬' and not people and not re.search('低配|平民|入门|四星|萌新',q):
        rows=[]
        for r in winter.ROUTES:
            option=next((c for c in choices if c.route==r),None)
            if option:
                rows.append(option.title+'\n'+option.line+('（'+option.summary+'）' if pool else '')+'\n'+(winter.INTRO[r].split('。',1)[1] if omit else winter.INTRO[r]))
        if len(rows)>1:return '\n\n'.join(rows)+'\n可继续问「星超导手法」或「星扩散平民队」。'
    # Include the mechanism when a reaction is requested without naming a character.
    intro=winter.INTRO[t.route]+'\n' if route and not people and not omit else ''
    other=next((x for x in choices[1:] if x.route==t.route),None)
    extra=''
    if len(people)==1 and not omit:
        count=len(archive.find(people))
        if count:extra=f'\n实战库还可查看 {count} 套四人阵容，试问「{people[0]}深渊配队」。'
    return intro+t.guide()+('\n备选  '+other.line if other else '')+extra

def archive_question(q):
    return re.search('深渊|实战库|实战配队|出场次数|使用率|数据库|热门队|热门配队|热门阵容|实战阵容|实战队伍|实战榜',q)
def answer(q,focus='',owned=(),artifact=None):
    people=names(q)
    n=people[0] if people else focus
    route=route_of(q)
    if archive_question(q) and not re.search('深渊法师|深渊使徒|深渊咏者|深渊教团|宝箱|地图|任务|剧情',q):
        if re.search('实战库|实战配队|出场|使用率|数据库|热门|阵容|配队|队伍|实战榜|深渊队|上半|下半|怎么组',q):
            included,omit=party_names(q)
            if '旅行者' in q and not any(n.endswith('旅行者') for n in included+list(omit)):included.append('旅行者')
            return archive.query(q,included,omit,owned,focus)
    ref=archive.reference(q,n)
    if ref:return ref
    party=re.search('配队|配什么队|组队|队友|搭配谁|怎么配队|配什么人|阵容|配哪些|队伍|怎么组|怎么搭|手法|输出顺序|出手顺序|配个队|雷国|站场|后台|平民队|低配队',q)
    build=re.search('突破|材料|天赋|圣遗物|套装|武器|词条|养成|培养|配装|怎么养|怎么练',q)
    if n and build and n in ('达妮卡','米提亚','安娜丝塔夏','冰旅行者') and not re.search('队伍|配队|阵容|手法|天赋|材料|突破',q):
        if re.search('站场|前台|主[Cc]',q) and n=='达妮卡':
            return '达妮卡 · 站场输出\n影中沉凝的幻灭，精通沙、攻击杯、双暴冠。优先双暴、攻击和精通。\n长按战技后开爆发，普攻攒满涤尘接特殊战技。零命站场建议另带治疗或护盾。'
        if re.search('后台|辅助|副[Cc]',q):
            if n=='安娜丝塔夏':
                return '安娜丝塔夏 · 后台辅助\n按队友已有套装补炉火、千岩或宗室，也可用肇史之遗提高后台伤害。攻击沙、攻击杯、双暴冠，武器可用最初的大魔术或王下近侍。\n点按战技接爆发，封存自己后换主力。'
            if n=='冰旅行者':
                return '冰旅行者 · 后台挂冰\n星扩散队可用炉火或千岩，攻击沙、攻击杯、双暴冠，武器可用星锋剑。先放战技挂冰，再切风系主力。'
            return compact(n)
    if (party or (route and not build)) and not re.search('怎么搭配圣遗物|圣遗物怎么搭',q):
        return party_answer(q,focus,owned,route)
    if not n or n not in PEOPLE:return ''
    if artifact and re.search('这件|这个圣遗物|这朵|这杯|这顶|适合谁|适合给谁|值得强化|适配分|评分|双暴分|适合他|适合她|留不留|给谁用|能用吗|能带吗',q):
        from relic import review
        report=review(artifact,n)
        return n+' · '+report['verdict']+'\n'+report['why']+'\n'+report['next']+'\n'+report['metric']+('\n也可以比较 '+report['alt'] if report['alt'] else '')
    if re.search('突破|材料|采集|天赋书|周本|星期|周几|哪天|哪里刷|在哪刷',q):
        a,b,c=requirements(n)
        if '圣遗物' in q and n in BUILDS:
            return '\n'.join(k+' · '+(' / '.join(SETS.get(k,[])) or '本地未标注副本') for k in re.split('[/+]',BUILDS[n].sets))
        return n+'\n'+a+'\n'+b+'\n'+c
    if re.search('养成|培养|怎么养|怎么练|出装|圣遗物|套装|武器|词条|天赋|加点|配装|怎么配|攻略|怎么用|怎么玩|怎么打|带什么|怎么堆|练法',q):
        return compact(n)
    return ''
