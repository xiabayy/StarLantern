import localvl
import ctypes as ct
from ctypes import wintypes as wt
import threading,queue,json,http.client
from core import norm
user=ct.windll.user32
user.GetForegroundWindow.restype=wt.HWND
events=queue.Queue()
engine=None

from shot import target
import shot

def read(h=None,path=None,sample=False,treasure=False,report=None):
    from pipeline import dispatcher
    return dispatcher.inspect(h,path,sample,report)

def describe(im,live):
    """Expensive fallback after the HUD detector declines a frame."""
    high=im
    im=im.copy()
    im.thumbnail((1600,1000))
    # OCR and visual model work from the same, window-only frame.
    try:lines=ocr(im)
    except Exception:lines=[]
    if live and high.width>=1400:
        try:
            crop=high.crop((0,0,int(high.width*.43),int(high.height*.60)))
            crop.thumbnail((1050,920))
            lines=list(dict.fromkeys(ocr(crop)+lines))
        except Exception:pass
    try:seen=localvl.analyze(im)
    except Exception:seen=None
    if not lines and not seen:raise shot.CaptureError('已截图，但未提取到可用信息。请让左上角小地图完整显示后再试。')
    return lines,seen

def reader():
    global engine
    import numpy as np
    if engine is None:
        from rapidocr_onnxruntime import RapidOCR
        from rapidocr_onnxruntime.ch_ppocr_v3_det import TextDetector
        from rapidocr_onnxruntime.ch_ppocr_v3_rec import TextRecognizer
        from rapidocr_onnxruntime.ch_ppocr_v2_cls import TextClassifier
        class EmbeddedOCR(RapidOCR):
            @staticmethod
            def init_module(module_name,class_name):
                return {cls.__name__:cls for cls in (TextDetector,TextRecognizer,TextClassifier)}[class_name]
        # This bundled RapidOCR release creates a separate ONNX thread pool
        # per model. Bound those pools while constructing the shared reader.
        from rapidocr_onnxruntime import utils
        factory=utils.SessionOptions
        def bounded():
            opt=factory()
            opt.intra_op_num_threads=3
            opt.inter_op_num_threads=1
            opt.add_session_config_entry('session.intra_op.allow_spinning','0')
            return opt
        utils.SessionOptions=bounded
        try:engine=EmbeddedOCR()
        finally:utils.SessionOptions=factory
    return engine

def ocr(im):
    import numpy as np
    result,_=reader()(np.array(im)[:,:,::-1].copy(),use_cls=False)
    return [s.strip() for _,s,p in (result or []) if float(p)>=.5 and norm(s)][:100]

def suggest(lib,lines):
    text=norm(' '.join(lines))
    rows=[json.loads(d) for d, in lib.db.execute('select data from guides')]
    quests={r['quest'] for r in rows if any(norm(k) and norm(k) in text for k in [r['quest'],*r['aliases']])}
    goals={r['objective'] for r in rows if norm(r['objective']) in text and (not quests or r['quest'] in quests)}
    if not quests and len(goals)==1:quests={r['quest'] for r in rows if r['objective'] in goals}
    q=next(iter(quests)) if len(quests)==1 else ''
    return q,next(iter(goals)) if q and len(goals)==1 else ''

