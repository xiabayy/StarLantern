"""Register only explicit commands with Windows. No keyboard hooks or input sampling."""
import ctypes as ct
from ctypes import wintypes as wt
import time,json,os
from pathlib import Path

win=ct.WinDLL('user32',use_last_error=True)
win.RegisterHotKey.argtypes=(wt.HWND,wt.INT,wt.UINT,wt.UINT)
win.UnregisterHotKey.argtypes=(wt.HWND,wt.INT)
# id, virtual key, modifiers, label, action, only while in the game
BINDINGS=(
    (0x521,0x42,3,'Ctrl+Alt+B','bag',True),
    (0x522,0x75,3,'Ctrl+Alt+F6','bag',True),
    (0x520,0x59,3,'Ctrl+Alt+Y','voice',False),
    (0x517,0x77,0,'F8','scan',False),
    (0x518,0x78,0,'F9','chat',True),
    (0x519,0x77,3,'Ctrl+Alt+F8','scan',False),
    (0x51a,0x20,3,'Ctrl+Alt+空格','summon',False),
    (0x51b,0x51,3,'Ctrl+Alt+Q','scan',True),
    (0x51c,0x78,3,'Ctrl+Alt+F9','chat',True),
    (0x51d,0x76,0,'F7','growth',True),
    (0x51f,0x55,3,'Ctrl+Alt+U','uid',True),
    (0x51e,0x52,3,'Ctrl+Alt+R','growth',True),
)
IDS=frozenset(row[0] for row in BINDINGS)
class Shortcuts:
    def __init__(self,hwnd,testing=False):
        self.hwnd=hwnd
        self.testing=testing
        self.path=Path(os.environ['LOCALAPPDATA'])/'QuestLantern'/'hotkey-status.json'
        self.game=False
        self.bound={}
        self.errors={}
        self.last_game={}
        self.received={'scan':0,'chat':0,'growth':0,'uid':0,'voice':0,'bag':0}
        self.action='尚未触发'
        self.result='等待游戏前台'
        self.last_attempt=0.
        self.configure(False)
    def close(self):
        for i in list(self.bound):win.UnregisterHotKey(self.hwnd,i)
        self.bound.clear()
        self.errors.clear()
    def configure(self,ingame,hwnd=None):
        if hwnd and self.hwnd!=hwnd:
            self.close()
            self.hwnd=hwnd
        self.game=ingame
        for i,vk,mods,label,action,game_only in BINDINGS:
            if game_only and not ingame:
                if i in self.bound:
                    win.UnregisterHotKey(self.hwnd,i)
                    self.bound.pop(i)
                self.errors.pop(i,None)
                continue
            if i in self.bound:continue
            ct.set_last_error(0)
            if win.RegisterHotKey(self.hwnd,i,0x4000|mods,vk):
                self.bound[i]=(label,action)
                self.errors.pop(i,None)
            else:self.errors[i]=ct.get_last_error()
        self.last_attempt=time.monotonic()
        if ingame:self.last_game=self.labels()
        self.save()
    def labels(self):
        return {label:('已注册' if i in self.bound else '已占用' if self.errors.get(i)==1409 else '注册失败 '+str(self.errors[i]) if i in self.errors else '游戏前台启用') for i,_,_,label,_,_ in BINDINGS}
    def first(self,action,default):
        return next((name for name,a in self.bound.values() if a==action),default)
    def record(self,i):
        if i not in self.bound:return
        label,act=self.bound[i]
        kind='chat' if act=='summon' else act
        if self.game:self.received[kind]+=1
        self.action=label+' · '+('游戏' if self.game else '桌面')
        self.save()
        return act
    def status(self,result):
        if self.result!=result:
            self.result=result
            self.save()
    def save(self):
        if self.testing:return
        # A single overwritten snapshot. No window titles, key stream or conversation.
        data=dict(active=self.game,registered=self.labels(),lastGame=self.last_game,
                  gameActions=self.received,lastCommand=self.action,display=self.result)
        try:
            tmp=self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
            tmp.replace(self.path)
        except OSError:pass
    def summary(self):
        rows=self.last_game or self.labels()
        return '\n'.join(['最近一次游戏前台' if self.last_game else '本次启动尚未检测到游戏前台',
            *[k+'    '+v for k,v in rows.items()],
            '',f"游戏快捷键    寻宝 {self.received['scan']} 次    聊天 {self.received['chat']} 次    养成 {self.received['growth']} 次    展柜 {self.received['uid']} 次",
            '最近指令    '+self.action,'状态    '+self.result,
            '', '打开原神背包后按 Ctrl + Alt + B 或 Ctrl + Alt + F6 扫描，再按一次停止。', 'Ctrl + Alt + Y 开始语音，再按一次结束。', '原神前台按 Ctrl + Alt + U 识别 UID，Ctrl + Alt + R 看圣遗物，Ctrl + Alt + Q 寻宝，Ctrl + Alt + 空格聊天。',
            '如果有收到指令却没看到提示，试试无边框窗口模式。'])

