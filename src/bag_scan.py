"""One bounded scan of the foreground game's two material tabs, with no game-memory access."""
import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass,field
import time
import numpy as np
from PIL import Image
import shot,stock,uid_scan
import bag_vision as view

TABS={2:'养成道具',4:'材料'}
class Stop(Exception):pass

@dataclass
class Report:
    key:str
    stamp:str=field(default_factory=stock.stamp)
    uid:str=''
    hits:dict=field(default_factory=dict)
    pages:int=0
    ignored:int=0
    sections:dict=field(default_factory=dict)
    visible:list=field(default_factory=list)
    finished:list=field(default_factory=list)
    reason:str=''
    @property
    def complete(self):return len(self.finished)==2 and not self.reason
    @property
    def mismatch(self):return self.key!=stock.LOCAL and bool(self.uid and self.uid!=self.key)
    def commit(self,book,selected):
        stock.require(self.key==book.key,'账本已切换，未保存。请切回扫描时的账本。')
        stock.require(not self.mismatch,'游戏 UID 和当前账本不同，请在仓库切换账号后重新扫描。')
        stock.require(bool(selected),'请至少勾选一项。')
        rows={}
        for name in selected:
            hit=self.hits[name]
            stock.require(hit.value is not None and not hit.conflict,'读数冲突或缺失，请先修正。')
            rows[name]=dict(quantity=hit.value,recordedAt=self.stamp,source='背包扫描核实')
        return book.merge(self.key,rows)

user=shot.user
user.WindowFromPoint.argtypes=(wt.POINT,)
user.WindowFromPoint.restype=wt.HWND
user.GetAncestor.argtypes=(wt.HWND,wt.UINT)
user.GetAncestor.restype=wt.HWND
user.GetClientRect.argtypes=(wt.HWND,ct.POINTER(wt.RECT))
user.ClientToScreen.argtypes=(wt.HWND,ct.POINTER(wt.POINT))
user.GetWindowRect.argtypes=(wt.HWND,ct.POINTER(wt.RECT))
class Mouse(ct.Structure):
    _fields_=[('dx',wt.LONG),('dy',wt.LONG),('data',wt.DWORD),('flags',wt.DWORD),('tm',wt.DWORD),('extra',ct.c_size_t)]
class Input(ct.Structure):
    _fields_=[('kind',wt.DWORD),('mouse',Mouse)]
send=user.SendInput
send.argtypes=(wt.UINT,ct.POINTER(Input),ct.c_int)
send.restype=wt.UINT
def pointer():
    p=wt.POINT()
    if not user.GetCursorPos(ct.byref(p)):raise Stop('无法读取鼠标位置。')
    return p.x,p.y
def bounds(h):
    rc=wt.RECT();pt=wt.POINT()
    if not user.GetClientRect(h,ct.byref(rc)) or not user.ClientToScreen(h,ct.byref(pt)):
        raise Stop('无法确认原神窗口位置。')
    return pt.x,pt.y,rc.right,rc.bottom

def higher_privilege(h):
    if ct.windll.shell32.IsUserAnAdmin():return False
    pid=wt.DWORD()
    user.GetWindowThreadProcessId(h,ct.byref(pid))
    kernel=ct.windll.kernel32
    kernel.OpenProcess.restype=wt.HANDLE
    proc=kernel.OpenProcess(0x1000,False,pid.value)
    if not proc:return False
    token=wt.HANDLE();value=wt.DWORD();length=wt.DWORD()
    try:
        api=ct.windll.advapi32
        return bool(api.OpenProcessToken(wt.HANDLE(proc),8,ct.byref(token)) and api.GetTokenInformation(token,20,ct.byref(value),4,ct.byref(length)) and value.value)
    finally:
        if token.value:kernel.CloseHandle(token)
        kernel.CloseHandle(wt.HANDLE(proc))

class GamePort:
    def __init__(self,h,event):
        self.h=h;self.event=event;self.rect=bounds(h)
        self.original=pointer()
        self.last=None
    def guard(self):
        if self.event.is_set() or self.h!=shot.target() or bounds(self.h)!=self.rect:raise Stop('已停止，窗口或前台已变化。')
        if self.last:
            x,y=pointer()
            if abs(x-self.last[0])+abs(y-self.last[1])>28:raise Stop('检测到鼠标移动，扫描已停止。')
    def wait(self,duration):
        deadline=time.monotonic()+duration
        while time.monotonic()<deadline:
            self.event.wait(min(.03,max(0,deadline-time.monotonic())))
            self.guard()
    def capture(self):
        self.guard()
        im,_=shot.capture(self.h)
        self.guard()
        x,y,w,h=self.rect
        if im.size!=(w,h):
            # WGC may include the title bar or invisible non-client borders.
            r=wt.RECT()
            user.GetWindowRect(self.h,ct.byref(r))
            if w<=im.width<=w+36 and h<=im.height<=h+100:
                l=max(0,min((im.width-w)//2,x-r.left))
                t=max(0,min(im.height-h,y-r.top-max(0,x-r.left-l)))
                im=im.crop((l,t,l+w,t+h))
            elif abs(im.width/im.height-w/h)>.012:raise Stop('游戏窗口边界不明确，请切到无边框窗口模式。')
        return view.normalize(im)
    def input(self,frame,action,point):
        self.guard()
        left,top,w,h=self.rect
        x,y=point
        fh,fw=frame.shape[:2]
        if action=='tab':
            if not (fw*.26<x<fw*.7 and 14<=y<=98):raise Stop('未能确认分类按钮，已停止。')
        elif action not in ('up','down') or not (fw*.07<x<fw*.6 and fh*.18<y<fh*.82):
            raise Stop('无法确定滚动区域。')
        place=(left+round(x*w/fw),top+round(y*h/fh))
        if any(user.GetAsyncKeyState(v)&0x8000 for v in (1,2,4,16,17,18)):raise Stop('请松开鼠标及组合键后重试。')
        if not user.SetCursorPos(*place):raise Stop('无法移动鼠标，请检查原神和星灯的权限。')
        self.last=place
        self.wait(.045)
        self.guard()
        if pointer()!=place or user.GetAncestor(user.WindowFromPoint(wt.POINT(*place)),2)!=self.h:
            raise Stop('操作位置被其他窗口遮挡，已停止。')
        events=[Input(0,Mouse(flags=2)),Input(0,Mouse(flags=4))] if action=='tab' else [Input(0,Mouse(flags=0x800,data=120*(6 if action=='up' else -3)))]
        self.guard()
        if send(len(events),(Input*len(events))(*events),ct.sizeof(Input))!=len(events):
            raise Stop('游戏未接收鼠标操作，请检查窗口或权限设置。')
    def restore(self):
        if not self.event.is_set() and self.last and shot.target()==self.h and pointer()==self.last and bounds(self.h)==self.rect:
            user.SetCursorPos(*self.original)

def selected(row):
    if row is None:return None
    areas=row[:,2]
    i=int(areas.argmax())
    return i if areas[i]>1.38*float(np.median(areas)) else None

class Scan:
    def __init__(self,port,report,progress):
        self.port=port;self.result=report;self.progress=progress
        self.deadline=time.monotonic()+900
        self.tab=None
        self.strip=None
    def frame(self):
        if time.monotonic()>self.deadline:raise Stop('扫描达到 15 分钟上限。')
        self.port.guard()
        return self.port.capture()
    def identify(self,img):
        i=view.heading(img);row=view.header(img)
        if i is None:raise Stop('请按 B 打开中文背包，停在「养成道具」或「材料」页后重试。')
        if i<0:i=selected(row)
        if i is None or i<0:raise Stop('分类不明确，请先切到「养成道具」。')
        if row is None and (i not in TABS or not view.cards(img)):raise Stop('没有识别到背包分类栏和物品格。')
        return i,row
    def consistent(self,img):
        row=view.header(img)
        if self.strip is not None:
            if row is None or abs(row[:5,:2]-self.strip[:5,:2]).max()>12:raise Stop('背包已关闭或界面发生变化。')
            if selected(self.strip)==self.tab and selected(row) not in (None,self.tab):raise Stop('背包分类已改变。')
        elif view.heading(img)!=self.tab:raise Stop('背包页发生变化。')
    def switch(self,target):
        if self.tab==target:return
        if self.strip is None:raise Stop('已扫描当前页。分类栏未定位，未自动切换。')
        img=self.frame()
        self.consistent(img)
        row=view.header(img)
        if view.heading(img) not in (-1,self.tab):raise Stop('当前分类不明确，未点击。')
        fresh=self.frame()
        self.consistent(fresh)
        if view.difference(view.signature(img),view.signature(fresh))>3:raise Stop('物品列表已变化，取消切页。')
        img=fresh
        self.progress('切换到'+TABS[target])
        self.port.input(img,'tab',tuple(map(int,row[target,:2])))
        self.port.wait(.72)
        for _ in range(3):
            img=self.frame()
            i,strip=self.identify(img)
            if i==target:
                self.tab=i;self.strip=strip;return
            self.port.wait(.25)
        raise Stop('没有确认切换到'+TABS[target]+'，请检查游戏界面。')
    def stable(self):
        self.port.wait(.23)
        img=self.frame();sig=view.signature(img)
        for _ in range(7):
            self.port.wait(.105)
            other=self.frame();test=view.signature(other)
            if view.difference(sig,test)<1.45:
                self.consistent(other)
                return other,test
            img,sig=other,test
        raise Stop('背包画面持续移动，已暂停扫描。')
    def wheel(self,img,direction):
        # A fresh window capture just before each action guards against stale OCR frames.
        check=self.frame();self.consistent(check)
        if view.difference(view.signature(check),view.signature(img))>3:
            raise Stop('物品列表已变化，已停止。')
        h,w=img.shape[:2]
        self.port.input(check,direction,(int(w*.27),h//2))
    def scan_tab(self,tab):
        self.progress(TABS[tab]+' · 回到顶部')
        img,sig=self.stable()
        if not view.cards(img):raise Stop('没有读到完整物品格，请检查背包缩放和遮挡。')
        try:
            if hasattr(self.port,'h') and higher_privilege(self.port.h):
                raise Stop('原神以管理员运行，星灯无法翻页。请用管理员入口重启星灯。')
            self.top(img,sig)
        except Stop as exc:
            self.port.guard()
            if '鼠标' not in str(exc) and '权限' not in str(exc) and '管理员' not in str(exc):raise
            self.progress('正在识别当前屏')
            boxes=view.cards(img)
            hits,ignored=view.page(img,boxes)
            self.result.pages+=1;self.result.ignored+=ignored
            view.combine(self.result.hits,hits)
            if not hits:
                import cv2
                tiles=[cv2.resize(img[y:y+h,x:x+w],(125,153)) for x,y,w,h in boxes]
                self.result.visible=list(zip(tiles,view.quantities([t[127:151,6:119] for t in tiles])))
            raise
        img,sig=self.stable()
        self.down(img,tab)
    def top(self,img,sig):
        for _ in range(180):
            self.wheel(img,'up')
            img,s=self.stable()
            if view.difference(sig,s)<2.1:break
            sig=s
        else:raise Stop('未确认背包顶部。')
    def down(self,img,tab):
        scanned=0
        for _ in range(320):
            boxes=view.cards(img)
            if not boxes:raise Stop('当前页没有完整的材料格。')
            self.progress(f'{len(self.result.finished)+1}/2  {TABS[tab]} · 第 {scanned+1} 屏')
            hits,ignored=view.page(img,boxes)
            self.port.guard()
            self.result.pages+=1;scanned+=1
            self.result.sections[tab]=scanned
            self.result.ignored+=ignored
            view.combine(self.result.hits,hits)
            last=view.signature(img)
            for attempt in range(3):
                self.wheel(img,'down')
                img,s=self.stable()
                if view.difference(last,s)>=2.1:break
            else:
                if scanned==1 and len(boxes)>=32:
                    raise Stop('滚动后画面没有变化，仅保留已读部分。请确认游戏可接收滚轮。')
                self.result.finished.append(tab)
                return
        raise Stop('已到单栏扫描上限。')
    def run(self):
        try:
            self.progress('核对背包和 UID')
            self.port.wait(.55)
            img=self.frame()
            self.tab,self.strip=self.identify(img)
            u=uid_scan.identify(uid_scan.corner(Image.fromarray(img)))
            check=self.frame()
            self.consistent(check)
            if u:
                v=uid_scan.identify(uid_scan.corner(Image.fromarray(check)))
                if v and u!=v:raise Stop('UID 发生变化，已停止。')
                if u==v:self.result.uid=u
            if self.result.mismatch:raise Stop('游戏 UID 与仓库不同，请先切换账本。')
            order=[4,2] if self.tab==4 else [2,4]
            for tab in order:
                self.switch(tab)
                self.scan_tab(tab)
        except (Stop,shot.CaptureError,view.NotBag) as e:self.result.reason=str(e)
        except Exception as e:self.result.reason='读取中断，请重试。('+type(e).__name__+')'
        finally:
            try:self.port.restore()
            except Exception:pass
        return self.result
