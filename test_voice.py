import unittest,tempfile,threading
from pathlib import Path
import numpy as np
from speech_input import Engine,validate,VoiceError,RATE,microphone,LIMIT
from unittest.mock import patch

class VoiceTests(unittest.TestCase):
    def test_silence(self):
        for pcm in (np.zeros(RATE,np.int16),np.full(RATE,8,np.int16),np.ones(300,np.int16)*2000):
            with self.assertRaises(VoiceError):validate(pcm)
        validate(np.tile(np.array([150,-150],np.int16),10000))
    def test_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            e=Engine(Path(tmp),lambda *a:self.fail('must not start input'))
            e.start()
            e.worker.join(3)
            self.assertIn('语音模型',next(e.poll())[1])
    def test_timeout(self):
        with patch('sounddevice.RawInputStream') as f:
            mic=f.return_value.__enter__.return_value
            mic.read.return_value=(bytes(1280),False)
            out=microphone(threading.Event(),lambda:None,lambda s:None)
            self.assertEqual(len(out),RATE*LIMIT)
            mic.abort.assert_called_once()
            f.return_value.__exit__.assert_called_once()
    def test_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            for n in ('model.int8.onnx','tokens.txt'):(path/n).touch()
            started=threading.Event()
            def source(stop,ready,meter):
                ready();started.set()
                stop.wait(2)
                return np.zeros(12000,np.int16)
            e=Engine(path,source)
            self.assertTrue(e.start())
            self.assertTrue(started.wait(2))
            self.assertFalse(e.start())
            e.cancel();e.worker.join(2)
            self.assertFalse(e.worker.is_alive())
            self.assertEqual(list(e.poll()),[])
            def denied(*a):raise OSError('denied')
            e.source=denied
            self.assertTrue(e.start())
            e.worker.join(2)
            self.assertIn('麦克风',next(e.poll())[1])
    def test_no_stale_result(self):
        e=Engine()
        e.events.put((e.epoch,'text','不要发送'))
        e.cancel()
        self.assertEqual(list(e.poll()),[])
