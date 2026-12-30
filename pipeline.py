"""One capture and one serial analysis lane per frame. GUI and guide I/O are separate."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from PIL import Image,ImageGrab
import miniloc,shot,vision

@dataclass(frozen=True)
class Frame:
    image:Image.Image
    source:str
    live:bool
    @classmethod
    def read(cls,h,path,sample):
        if path:
            with Image.open(path) as im:return cls(im.convert('RGB'),'本地图片',False)
        if sample:return cls(ImageGrab.grab(window=h),'模拟任务',False)
        im,source=shot.capture(h)
        return cls(im,source,True)

class Dispatcher:
    def __init__(self):
        self.lane=ThreadPoolExecutor(1,thread_name_prefix='star-frame')
        self.local=miniloc.LocalIndex()
        self.session=None
        self.last=None
    def locate_live(self,h,im,report):
        # Two independent captures agree before a player position can be used.
        first=miniloc.find(im)
        if not first or 'x' not in first:return first
        if report:report('正在复核小地图位置…')
        second,_=shot.capture(h)
        confirmed=miniloc.find(second,self.local,first)
        if not miniloc.agreed(first,confirmed):
            return {'error':'两次识别的地图、楼层或位置不一致。请稍停，等画面稳定后再按 F8。'}
        return dict(confirmed,verified=True,ambiguous=bool(first.get('ambiguous') or confirmed.get('ambiguous')))
    def submit(self,*args):
        return self.lane.submit(*args)
    def inspect(self,h=None,path=None,sample=False,report=None,*,tracking=None):
        frame=Frame.read(h,path,sample)
        im=frame.image
        if report:report(f'{frame.source}   ·   {im.width} × {im.height}')
        if not shot.valid(im):raise shot.CaptureError('画面过暗或尺寸过小，请等游戏画面稳定后重试。')
        if tracking:
            ticket,previous=tracking
            if self.session!=(h,ticket):
                self.local.clear()
                self.session=(h,ticket)
            current=miniloc.find(im,self.local,previous)
            if not current or 'x' not in current:return current
            if not miniloc.agreed(previous,current):
                self.local.clear()
                return {'error':'地图、楼层或位置已变化，跟随已停止。按 F8 重新定位。'}
            return current
        if not sample:
            fix=self.locate_live(h,im,report) if frame.live else miniloc.find(im)
            if fix:return fix
        return vision.describe(im,frame.live)
    def live(self,h,number):
        def run():
            def notify(stage):vision.events.put(('progress',(number,stage)))
            try:data=self.inspect(h,report=notify)
            except shot.CaptureError as ex:data=str(ex)
            except Exception:data='窗口识图失败，请保持游戏前台和左上角小地图可见。'
            vision.events.put(('live',(number,h,data)))
        return self.submit(run)
    def follow(self,h,ticket,previous,valid):
        def run():
            if not valid():return
            try:fix=self.inspect(h,tracking=(ticket,previous)) if shot.target()==h else None
            except Exception:fix=None
            if valid():vision.events.put(('follow',(ticket,h,fix)))
        return self.submit(run)

dispatcher=Dispatcher()

