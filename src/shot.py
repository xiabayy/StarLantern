import ctypes as ct
from ctypes import wintypes as wt
import threading,time
user=ct.windll.user32
user.GetForegroundWindow.restype=wt.HWND
user.GetClassNameW.argtypes=(wt.HWND,wt.LPWSTR,ct.c_int)
user.GetWindowTextW.argtypes=(wt.HWND,wt.LPWSTR,ct.c_int)
user.IsIconic.argtypes=(wt.HWND,)
user.IsWindowVisible.argtypes=(wt.HWND,)
user.FindWindowW.restype=wt.HWND
class CaptureError(ValueError):pass
def game(h):
    if not h or not user.IsWindowVisible(h):return False
    name,cls=ct.create_unicode_buffer(256),ct.create_unicode_buffer(96)
    user.GetClassNameW(h,cls,96)
    if cls.value!="UnityWndClass":return False
    user.GetWindowTextW(h,name,256)
    return cls.value=='UnityWndClass' and name.value.strip() in ('原神','Genshin Impact','原神·空月之歌')
def target():
    h=user.GetForegroundWindow()
    return h if game(h) and not user.IsIconic(h) else None
def valid(im):
    if im.width<160 or im.height<90:return False
    lo,hi=im.convert('L').resize((160,90)).getextrema()
    return hi>22 and hi-lo>=15
def wgc(h,still_valid,timeout=2.8):
    if not h or not still_valid():raise CaptureError('窗口已切换，已取消识图。')
    from windows_capture import WindowsCapture
    from PIL import Image
    import cv2
    cap=WindowsCapture(window_hwnd=h,cursor_capture=False)
    ready=threading.Event()
    answer=[]
    @cap.event
    def on_frame_arrived(frame,control):
        try:
            if not answer and still_valid():
                answer.append(cv2.cvtColor(frame.frame_buffer,cv2.COLOR_BGRA2RGB))
        finally:
            control.stop()
            ready.set()
    @cap.event
    def on_closed():
        ready.set()
    controller=cap.start_free_threaded()
    if not ready.wait(timeout):
        controller.stop()
        raise CaptureError('窗口捕获超时。请检查游戏是否处于前台。')
    until=time.monotonic()+.5
    while not controller.is_finished() and time.monotonic()<until:time.sleep(.008)
    if not controller.is_finished():controller.stop()
    if not still_valid():raise CaptureError('窗口已切换，已取消识图。')
    if not answer:raise CaptureError('窗口未返回画面。')
    return Image.fromarray(answer[0])
def capture(h):
    def check():return bool(h) and target()==h
    if not check():raise CaptureError('请先切到原神，再按 F8。')
    try:
        img=wgc(h,check)
        if check() and valid(img):return img,'WGC'
    except Exception:pass
    if not check():raise CaptureError('窗口已切换，已取消识图。')
    from PIL import ImageGrab
    try:
        img=ImageGrab.grab(window=h)
    except Exception:
        raise CaptureError('窗口捕获失败。试试窗口模式，或在桌面右键选图。')
    if not check():raise CaptureError('窗口已切换，已取消识图。')
    if not valid(img):raise CaptureError('拿到的是黑帧。请试试窗口模式，再按 F8。')
    return img,'窗口备用'
