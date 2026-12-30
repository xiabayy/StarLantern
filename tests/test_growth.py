import unittest,re
from itertools import product
from unittest.mock import patch
from PIL import Image
import growth as d, relic, winter

def feather():
    return relic.parse(['角斗士的归宿','死之羽','攻击力','311','+20','暴击率+3.1%','防御力+10.2%','暴击伤害+27.2%','元素充能效率+5.8%','角斗士的终幕礼','2件套：攻击力+18%','八重神子已装备'])

class Builds(unittest.TestCase):
    def test_references(self):
        self.assertEqual(len(d.ORDER),len(set(d.ORDER)))
        self.assertTrue(set(d.ALIASES.values())<=set(d.PEOPLE))
        for k in d.ORDER:
            self.assertEqual(len(d.PEOPLE[k]['asc']),6)
            self.assertEqual(len(d.PEOPLE[k]['tal']),9)
            rows=d.materials(k,0,6,[(1,10)]*3)
            self.assertTrue(all(v>0 and d.origin(m) for m,v in rows.items()),k)
            self.assertIn(k,d.compact(k))
        for name,b in d.BUILDS.items():
            self.assertTrue(d.teams([name]),name)
            self.assertTrue(set(re.split('[/+]',b.sets))<=set(d.SETS))
            for slot,opts in relic.MAIN.items():self.assertTrue(any(b.accepts(slot,k) for k in opts),name)
            self.assertTrue(set(d.stats(b.subs))<=set(relic.SUBS))
        for name,slots,tip in d.PARTIES:
            self.assertTrue(tip)
            for group in product(*slots):
                self.assertEqual(len(set(group)),4,name)
                self.assertTrue(set(group)<=set(d.BUILDS),name)
    def test_materials(self):
        counts=d.materials('那维莱特',0,6,[(1,10)])
        for m,v in [('摩拉',2072500),('原海麟角',46),('幽光星星',168),('亘古树海之一瞬',6),('智识之冕',1)]:
            self.assertEqual(counts[m],v)
        self.assertIn('苍白的遗荣  周一 / 周四 / 周日',d.requirements('那维莱特')[2])
        self.assertFalse(d.materials('胡桃',4,4,[(4,4)]))
        self.assertEqual(d.materials('班尼特',6,6,[(9,10)]*3)['智识之冕'],3)
        with self.assertRaises(ValueError):d.materials('胡桃',1,0)
        with self.assertRaises(ValueError):d.materials('胡桃',3,6,[(9,11)])
    def test_party(self):
        pool=['雷电将军','夜兰','班尼特','香菱']
        t=d.teams(['雷电将军'],pool,True)[0]
        self.assertIn('行秋',t.alternatives)
        self.assertEqual(t.members,pool)
        self.assertEqual(t.missing,[])
        self.assertFalse(d.teams(['雷电将军'],pool[:-1],True))
        self.assertEqual(d.teams(['夜兰','雷电将军'],pool[:-1])[0].missing,['香菱'])
        self.assertIn('雷神国家队',d.answer('按我已有角色配队',owned=pool))
        self.assertIn('雷神国家队',d.answer('我有雷神，夜兰、班尼特、香菱，怎么配队'))
        self.assertIn('胡桃',d.answer('胡堂主怎么养'))
        self.assertIn('逐影猎人',d.answer('水龙圣遗物怎么搭配'))
        self.assertEqual(d.answer('今天好累'),'')
    def test_winter_content(self):
        self.assertEqual(len(winter.PLANS),len(winter.BY_TITLE))
        self.assertEqual(len(d.teams(route='至冬')),19)
        for route,count in zip(winter.ROUTES,[13,6]):
            choices=d.teams(route=route)
            self.assertEqual(len(choices),count)
            self.assertTrue(all(t.route==route and t.summary=='示例阵容' for t in choices))
        for p in winter.PLANS:
            self.assertLessEqual(sum(len(s)>1 for s in p.slots),1)
            for group in product(*p.slots):
                t=next(t for t in d.teams([],group,True,p.route) if t.title==p.title)
                self.assertEqual(t.members,list(group))
                self.assertTrue(t.gear and t.advice)
                self.assertNotRegex(t.guide(),r'[{}]')
                self.assertEqual(t.guide(),d.answer(t.title+' 的手法 '+'、'.join(group),owned=group))
                self.assertEqual(t.summary,'已凑齐')
                self.assertIn('冰',[d.PEOPLE[n]['element'] for n in group])
                self.assertIn('雷' if p.route=='星超导' else '风',[d.PEOPLE[n]['element'] for n in group])
                self.assertTrue(all(t.role(n) for n in group))
                self.assertNotIn(p.title,[x.title for x in d.teams(group[:1],group[1:],True)])
    def test_winter_guide(self):
        self.assertEqual(d.names('冰之女皇、冰神、冰主、木偶、薇斯娜、瑞希'),['安娜丝塔夏','冰旅行者','桑多涅','薇斯纳','梦见月瑞希'])
        for word in ('星超导','星扩散'):self.assertIn(word,d.answer('至冬队伍','胡桃'))
        self.assertNotIn('女皇',d.answer('没有女皇怎么组队','胡桃'))
        self.assertIn('女皇点EQ',d.answer('女皇后台怎么配队'))
        self.assertIn('女皇长EQ',d.answer('冰神站场手法'))
        self.assertIn('点按战技',d.answer('女皇后台圣遗物'))
        self.assertIn('特殊战技',d.answer('达妮卡站场配装'))
        self.assertIn('米提亚长E',d.answer('米提亚主C怎么组队'))
        self.assertIn('米提亚点E',d.answer('米提亚后台配队'))
        self.assertIn('低配',d.answer('桑多涅平民队'))
        self.assertIn('冰主四星队',d.answer('星超导冰主低配队'))
        self.assertIn('薇斯纳冰盾',d.answer('星扩散平民队'))
        a=d.answer('没有奥黛塔，薇斯纳怎么组星扩散','雷电将军')
        self.assertIn('薇斯纳',a)
        self.assertNotIn('奥黛塔',a)
        self.assertEqual(d.party_names('没女皇、奥黛塔，冰主怎么配队'),(['冰旅行者'],{'安娜丝塔夏','奥黛塔'}))
        pool=['薇斯纳','沃雅妮莎','冰旅行者','砂糖']
        t=d.teams([],pool,True,'星扩散')[0]
        self.assertIn('砂糖E',t.tip)
        self.assertNotIn('珐露珊',t.tip+t.gear+t.advice)
        self.assertIn('已凑齐',d.answer('已有角色怎么组星扩散',owned=pool))
        self.assertFalse(d.teams([],pool[:-1],True,'至冬'))
        self.assertNotIn('珐露珊',d.answer('没有珐露珊，薇斯纳怎么配队',owned=pool))
    def test_archive_integrity(self):
        a=d.archive
        self.assertEqual(d.PEOPLE.keys(),a.SKILLS.keys())
        self.assertEqual(d.PEOPLE.keys(),d.BUILDS.keys())
        self.assertEqual(d.SETS.keys(),a.SETS.keys())
        self.assertEqual({a.normalize(n) for n in d.PEOPLE},set(a.HEROES))
        self.assertEqual(len(a.ROWS),len({frozenset(t.names) for t in a.ROWS}))
        self.assertTrue(a.STATS['raw']>=len(a.ROWS)>100)
        for n,rows in a.SKILLS.items():
            self.assertEqual(sum(tag.endswith('命') for tag,_,_ in rows),6)
            self.assertTrue(any(k.strip() in a.WEAPONS and a.WEAPONS[k.strip()][1]==d.PEOPLE[n]['weapon'] for k in d.BUILDS[n].weapon.split('/')))
        for row in a.ROWS:
            self.assertEqual(row.count,row.up+row.down)
            self.assertTrue(set(row.names)<=a.HEROES.keys())
            self.assertEqual(len(row.names),len(set(row.names)))
    def test_illustrated_guides(self):
        import artwork as art
        required={d.archive.normalize(n) for n in d.PEOPLE}|set(d.archive.WEAPONS)
        required.update('/'.join(p) for p in d.ITEMS.values())
        required.update(m for n in d.PEOPLE for m in d.materials(n,0,6,[(1,10)]))
        self.assertEqual(required,set(art.INDEX))
        for n in d.PEOPLE:
            self.assertIn(art.resolve(n),required)
        for s in d.SETS:
            self.assertIn(art.resolve(s),required)
        for k in required:
            im=art.thumb(k,36)
            self.assertTrue(im is not None and im.getbbox(),k)
            self.assertLessEqual(max(im.size),36)
        self.assertFalse(art.resolve('未知装备'))
        for t in d.teams(route='至冬'):
            for move in t.tip.split(' → '):self.assertIn(d.names(move)[0],t.members)
    def test_archive_filters(self):
        a=d.archive
        rows=a.find(['安娜丝塔夏'],['奥黛塔'],side=1)
        self.assertTrue(rows and all('安娜丝塔夏' in t.names and '奥黛塔' not in t.names and t.up>0 and len(t.names)==4 for t in rows))
        self.assertEqual([r.up for r in rows],sorted((r.up for r in rows),reverse=True))
        self.assertEqual(a.find(owned=rows[0].names,only=True),[rows[0]])
        self.assertEqual(a.find(owned=rows[0].names[:3],only=True),[])
        self.assertEqual(a.find(['冰旅行者']),a.find(['旅行者']))
        self.assertIn('YSHelper',d.answer('没有奥黛塔，女皇深渊上半配队'))
        self.assertNotIn('奥黛塔',d.answer('没有奥黛塔，女皇深渊上半配队'))
        self.assertIn('2命',d.answer('冰神二命效果'))
        self.assertIn('精炼 5 阶',d.answer('狼的末路精炼5效果'))
        self.assertIn('四件套',d.answer('炉火融炼之心效果'))
        self.assertIn('持有',d.answer('女皇使用率'))
        self.assertEqual(d.answer('深渊法师的宝箱在哪里'),'')
    def test_equipment(self):
        f=feather()
        self.assertEqual((f['wearer'],f['main_value'],len(f['subs'])),('八重神子','311',4))
        self.assertEqual(relic.review(f,'八重神子')['cv'],'33.4')
        self.assertIn('不靠双暴',relic.review(f,'久岐忍')['next'])
        self.assertIn('也可以比较',d.answer('这件适合谁','胡桃',artifact=f))
        crown=relic.parse(['角斗士的凯旋','理之冠','暴击伤害','9.3%','+0','暴击率+3.9%','攻击力+19','元素精通+21'])
        self.assertEqual(relic.review(crown,'胡桃')['cv'],'7.8')
        self.assertIn('换个角色',relic.review(crown,'久岐忍')['verdict'])
    def test_guard(self):
        f=feather()
        self.assertFalse(relic.parse(['角色详情','攻击力','1500','暴击伤害+30%']))
        self.assertFalse(relic.parse(['角斗士的归宿','角斗士的凯旋','攻击力','311','+20','暴击率+3.1%']))
        for changes in [dict(subs=f['subs'][:3]),dict(subs=f['subs'][:3]+[('暴击率',4)]),dict(subs=f['subs'][:3]+[('攻击力',20)]),dict(main='暴击率'),dict(subs=[('暴击率',90)]),dict(level='-2')]:
            self.assertEqual(relic.review(dict(f,**changes),'胡桃')['cv'],'待核对')
    def test_character(self):
        im=Image.new('RGB',(1920,1080))
        with patch('vision.ocr',side_effect=[['生命值','12345'],['火元素/胡桃']]):
            self.assertEqual(relic.scan(im),{'item':None,'hero':'胡桃'})
        with patch('vision.ocr',side_effect=[['胡桃'],['钟离']]):
            self.assertIn('error',relic.scan(im))
if __name__=='__main__':unittest.main()
