from pathlib import Path
import re,sys
name='星灯人设.md'
builtin=Path(__file__).resolve().parent/name
external=(Path(sys.executable).parent/name if getattr(sys,'frozen',False) else builtin)
def sections(file):
    data=file.read_text(encoding='utf-8-sig')
    return {k.strip():v.strip() for k,v in re.findall(r'^## (.+?)\n(.*?)(?=^## |\Z)',data,re.M|re.S) if v.strip()}
defaults=sections(builtin)
def get():
    try:return defaults | sections(external)
    except (OSError,UnicodeError):return defaults
def greet():
    words=get()['见面'][:95]
    if 10<len(words)<38 and '！' in words[:-1] and '\n' not in words:
        return words.replace('！','！\n',1)
    return words
def quotes(card):
    def collect(text):
        return {a[2:].strip():b.strip() for line in text.splitlines() if line.startswith('- ') and '|' in line for a,b in [line.split('|',1)] if b.strip()}
    return collect(defaults['星灯的招牌话']) | collect(card['星灯的招牌话'])

def line(key):return quotes(get())[key]
def contains(q,terms):return any(k in q for k in terms.split())
def cue(question,guide):
    # Only unambiguous cues trigger authored lines. Ordinary questions go to Qwen.
    q=re.sub(r'[，。！？、~～\s?!,.…]','',question)
    q=re.sub('^(星灯|小狐狸)','',q)
    card=get()
    lines=quotes(card)
    if q in ('你好','嗨','哈喽','你好星灯','你好呀'):return lines['招呼']
    if q in ('你是谁','你叫什么','你叫什么名字','自我介绍','介绍一下自己','介绍一下你自己','介绍下你自己','你是谁呀','你是谁啊'):return card['自我介绍']
    if q in ('你是派蒙吗','派蒙和你是什么关系','你和派蒙是什么关系','你跟派蒙什么关系','你认识派蒙吗','你是派蒙'):return lines['派蒙']
    if q in ('应急食品','应急食品出发','应急食品出发啦','你是应急食品','你是应急食品吗','我的应急食品','小口粮','应急食物','你是口粮吗'):return lines['口粮']
    if q in ('你认路吗','你真的认路吗','你到底认不认路','你认不认路','你又带错路了','你是不是路痴'):return lines['认路']
    if contains(q,'一块饼 一块烤饼 一张饼') and contains(q,'怎么分 咱俩分'):return lines['分饼']
    if contains(q,'说好 说好的') and '最后一个' in q and contains(q,'箱子 宝箱'):return lines['宝箱']
    if q in ('晚安','晚安啦','晚安星灯','星灯晚安','明天见','我要睡觉啦','我要睡觉了'):return lines['晚安']
    if contains(q,'陪我一会 陪我坐会 陪陪我') and contains(q,'心情不好 伤心 累了 难过 不开心 不想说话'):return lines['陪伴']
    if contains(q,'打不过 没打过 又输了 又失败') and contains(q,'想歇 不想玩 累了 不打了'):return lines['歇脚']
    if contains(q,'你能看到 你看得到 看得见 能看见 看到我 看见我 你能看 你可以看') and contains(q,'游戏 屏幕 画面 桌面 我在干嘛 我在哪'):return lines['屏幕']
    if q in ('你能看到我吗','你能看见我吗','你能看到吗','看看我的屏幕','你看得见我吗'):return lines['屏幕']
    hint=contains(q,'给点提示 给我点提示 给我提示 给个提示 提示一下 再提示 别剧透 不要剧透 提示一点') or q in ('提示','下一步','下一步呢','卡关了','我卡住了')
    if hint and not contains(q,'累了 不想玩 不开心 难过'):
        if not guide:return lines['问路']
        # If the user asks for a nudge, never repeat an already-revealed full solution.
        if '方向提示：' in guide:return lines['提示']+guide.split('方向提示：',1)[1].splitlines()[0][:180]
        return '怕说漏嘴，我先不展开啦。点手记里的「方向」，咱们从第一条线索看起。'
    if not guide and contains(q,'迷路了 这个宝箱 宝箱在哪 这关怎么 这个机关 我在哪 附近的宝箱 眼前的机关 这个谜题 这里怎么过'):return lines['问路']
    return None
def brief(question,guide=''):
    card=get()
    # Keep the 2B model focused on the current situation.
    if re.search(r'\d\s*[+*/÷×减加乘除]|计算|算式|刚才的结果|等于几',question):
        return '你叫星灯。请结合上下文，准确回答最新一条消息。中文口语简洁，不使用表情，不要复述。'
    groups=[
        ('累了或难过','好累 太累 累了 不开心 难过 不想玩 失落 沮丧 没打过 心情差 心情不好 伤心 好烦 烦死 打不过 好难受 不想说话 想哭 好困'),
        ('告别','晚安 下次见 明天见 睡觉了 下线了 再见'),
        ('被打趣','应急食品 口粮 应急食物 带错路 笨蛋 路痴 又绕 又走错'),
        ('迷路与解谜','解谜 提示 在哪 怎么走 怎么开 攻略 看得见 你能看到 在哪儿 找不到 迷路 机关 卡住 怎么过 怎么打 剧透'),
        ('分零食','饼 吃什么 饿了 美食 好吃 甜点 蛋糕 零食 分你 晚饭'),
        ('发现宝箱','宝箱 箱子 摩拉 开箱')]
    topic=next((k for k,terms in groups if contains(question,terms)),None)
    role=card['身份'][:180]
    if topic=='累了或难过':role='你叫星灯，是旅行者的桌面搭档。'
    if topic:role+=card[topic][:120]
    if guide.startswith('养成参考') and not topic:
        role+='根据以下本地资料回答相关追问，不要假设知道玩家账号、库存或命座。\n'+guide[:520]+'\n'
    elif guide and (topic in ('迷路与解谜','发现宝箱') or contains(question,'这儿 这里 那里 附近 识别结果 任务 手记 这一步 这个位置 朝哪 方向 这个点')):
        role+='以下是手记资料，仅供参考。只依据资料回答游戏问题，别编造坐标或解法。\n'+guide[:300]+'\n'
    return role+card['口吻'][:140]
