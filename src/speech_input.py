"""Offline 16-kHz Chinese ASR. No audio files, network clients or background listener."""
import os,time,threading,queue,itertools,re
from pathlib import Path
import numpy as np

ROOT=Path(os.environ['LOCALAPPDATA'])/'QuestLantern'/'speech'
RATE=16000
LIMIT=25
class VoiceError(Exception):pass

class Decoder:
    def __init__(self,root):
        import onnxruntime as ort
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=3
        opts.inter_op_num_threads=1
        opts.add_session_config_entry('session.intra_op.allow_spinning','0')
        self.model=ort.InferenceSession(str(root/'model.int8.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
        meta=self.model.get_modelmeta().custom_metadata_map
        self.mean=np.fromstring(meta['neg_mean'],sep=',',dtype=np.float32)
        self.norm=np.fromstring(meta['inv_stddev'],sep=',',dtype=np.float32)
        self.tokens={}
        for line in (root/'tokens.txt').read_text('utf8').split('\n'):
            if line:
                piece,n=line.rsplit(' ',1)
                self.tokens[int(n)]=piece
    def decode(self,samples):
        import kaldi_native_fbank as knf
        op=knf.FbankOptions()
        op.frame_opts.dither=0
        op.frame_opts.window_type='hamming'
        op.frame_opts.snip_edges=True
        op.mel_opts.num_bins=80
        bank=knf.OnlineFbank(op)
        bank.accept_waveform(RATE,samples.astype(np.float32))
        bank.input_finished()
        n=bank.num_frames_ready
        if not n:raise VoiceError('声音太短，请再说一次。')
        frames=np.stack([bank.get_frame(i) for i in range(n)])
        # SenseVoice stacks seven mel frames every six frames, replicating endpoints.
        indexes=np.arange(0,n,6)[:,None]+np.arange(-3,4)
        block=frames[indexes.clip(0,n-1)].reshape(-1,560)
        x=((block+self.mean)*self.norm)[None]
        def scalar(i):return np.array([i],dtype=np.int32)
        logits=self.model.run(['logits'],dict(x=x,x_length=scalar(x.shape[1]),language=scalar(3),text_norm=scalar(14)))[0]
        ids=logits[0].argmax(axis=1)
        words=[self.tokens.get(int(i),'') for i,_ in itertools.groupby(ids) if i]
        if '<|nospeech|>' in words:return ''
        text=''.join(w for w in words if not w.startswith('<')).replace('▁',' ').strip()
        text=re.sub(r'^(你好[，, ]*|嗨[，, ]*|嘿[，, ]*)?(星登|星等|欣登|新灯)(?=[，,。！!？? ]|请|你|帮|告诉|我|在吗|$)',r'\1星灯',text)
        return re.sub(r'(?<=[一-鿿]) +(?=[一-鿿])','',text) if re.search(r'\w',text) else ''

def validate(samples):
    if samples.size<RATE*.36:raise VoiceError('说话时间太短，请再试一次。')
    a=samples[:samples.size//320*320].reshape(-1,320).astype(np.float32)
    rms=np.sqrt(np.mean(a*a,axis=1))
    if (rms>75).sum()<6:raise VoiceError('没听清，请检查麦克风或靠近一点再说。')

def microphone(stop,ready,meter):
    import sounddevice as sd
    # MME's default input supports mono PCM conversion on Windows.
    frames=[]
    with sd.RawInputStream(channels=1,dtype='int16',samplerate=RATE,blocksize=640,latency='low') as mic:
        ready()
        deadline=time.monotonic()+LIMIT
        while not stop.is_set() and len(frames)<LIMIT*25 and time.monotonic()<deadline:
            raw,overflow=mic.read(640)
            chunk=bytes(raw)
            frames.append(chunk)
            a=np.frombuffer(chunk,np.int16).astype(np.float32)
            meter(float(np.sqrt(np.mean(a*a))))
        mic.abort()
    return np.frombuffer(b''.join(frames),np.int16)

class Engine:
    def __init__(self,root=ROOT,source=microphone):
        self.root=root
        self.source=source
        self.events=queue.SimpleQueue()
        self.end=threading.Event()
        self.cancelled=threading.Event()
        self.worker=None
        self.decoder=None
        self.last=0
        self.epoch=0
        self.volume=0
    def start(self):
        if self.worker and self.worker.is_alive():return False
        self.epoch+=1
        self.end.clear();self.cancelled.clear()
        self.volume=0
        self.worker=threading.Thread(target=self.run,args=(self.epoch,),daemon=True)
        self.worker.start()
        return True
    def cancel(self):
        self.epoch+=1
        self.cancelled.set();self.end.set()
    def run(self,epoch):
        def post(stage,msg=''):
            if not self.cancelled.is_set():self.events.put((epoch,stage,msg))
        def meter(level):self.volume=max(self.volume*.72,level)
        stage='load'
        try:
            if not all((self.root/n).is_file() for n in ('model.int8.onnx','tokens.txt')):
                raise VoiceError('未找到语音模型，请检查 QuestLantern 下的 speech 文件夹。')
            stage='mic'
            if self.end.is_set():raise VoiceError('说话时间太短，请再试一次。')
            pcm=self.source(self.end,lambda:post('record'),meter)
            if self.cancelled.is_set():return
            stage='decode'
            validate(pcm)
            post('decode')
            if self.decoder is None:self.decoder=Decoder(self.root)
            if self.cancelled.is_set():return
            text=self.decoder.decode(pcm)
            if not text:raise VoiceError('没有听清说话内容，请再试一次。')
            post('text',text)
        except VoiceError as e:post('error',str(e))
        except Exception:
            post('error','麦克风不可用，请检查 Windows 默认输入设备、麦克风权限和设备占用。' if stage=='mic' else '语音识别失败，请检查本地语音模型和组件。')
        finally:self.last=time.monotonic()
    def poll(self):
        while not self.events.empty():
            epoch,kind,value=self.events.get()
            if epoch==self.epoch:yield kind,value
        if self.decoder and not self.worker.is_alive() and time.monotonic()-self.last>120:
            self.decoder=None
