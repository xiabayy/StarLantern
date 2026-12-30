import unittest,tempfile
from pathlib import Path
import foxart
from foxmotion import Motion,load_style,save_style

class FoxTests(unittest.TestCase):
    def test_coat(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fox-style.json'
            self.assertEqual(load_style(p),('snow',False))
            for s in ('snow','ember'):
                save_style(p,s,True)
                self.assertEqual(load_style(p),(s,True))
            p.write_bytes(b'{"coat":"bad","quiet":"no"}')
            self.assertEqual(load_style(p),('snow',False))
            p.write_bytes(b'{')
            self.assertEqual(load_style(p),('snow',False))
    def test_pointer(self):
        m=Motion(0)
        for i,x in enumerate([40,70,100,75,45]):m.stroke(x,40,.1*i)
        self.assertEqual(m.step(.46)[0],'pat')
        m.press(89,48,2)
        self.assertEqual(m.step(2.58)[0],'pat')
        self.assertEqual(m.release(2.64),'pat')
        m.press(159,94,4)
        self.assertEqual(m.release(4.1),'tickle')
        m.press(80,67,5)
        self.assertEqual(m.release(5.05),'chat')
        m.press(158,110,6)
        self.assertEqual(m.release(6.1,True),'chat')
        m.press(80,62,7)
        m.move(6,2,7.09)
        self.assertEqual(m.step(7.8)[0],'drag')
        self.assertEqual(m.release(8),'move')
        self.assertEqual(m.step(8.1)[0],'land')
    def test_attention(self):
        m=Motion(0)
        self.assertEqual(m.step(33,(120,90))[0],'wave')
        self.assertGreater(m.gaze[0],0)
        self.assertEqual(m.step(125)[0],'sleep')
        self.assertEqual(m.step(126,work='scan')[0],'scan')
        self.assertEqual(m.step(220,quiet=True)[0],'idle')
        m.play('eat',222)
        self.assertEqual(m.step(223)[0],'eat')
        self.assertEqual(m.step(223.2,(70,80),game=True)[0],'idle')
        self.assertFalse(m.near)
    def test_frames(self):
        self.assertNotEqual(foxart.frame('snow','idle',0).tobytes(),foxart.frame('ember','idle',0).tobytes())
        for act in 'idle wave eat scan think talk pat tickle sleep land drag hop'.split():
            for i in range(36):
                im=foxart.draw('snow',act,i*.072,((-1,1)[i%2],-1),scale=1)
                l,t,r,b=im.getbbox()
                self.assertTrue(l>0 and t>0 and r<200 and b<200,(act,i,im.getbbox()))
