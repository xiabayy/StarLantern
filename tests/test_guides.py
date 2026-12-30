"""Offline unit tests. No game, network, or user progress database needed."""
import unittest,tempfile,time
from pathlib import Path
from unittest.mock import patch
import guidebook as gb

class Tests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store=gb.GuideStore(Path(folder.name))
        self.p={'key':'2-2118','img':''}
    def get(self,force=False):
        return list(self.store.load(self.p,force))[-1]
    def test_cache(self):
        with patch.object(gb,'point',return_value=('roof','https://webstatic.mihoyo.com/a.jpg')),patch.object(gb,'photo',return_value=b'jpeg'):
            self.assertEqual(self.get().image,b'jpeg')
        with patch.object(gb,'read_url',side_effect=OSError) as f:
            self.assertEqual(self.get().status,'已缓存')
            f.assert_not_called()
            self.assertEqual(self.get(True).status,'离线缓存')
    def test_bad_point(self):
        with patch.object(gb,'read_url',return_value=b'{"data":{"info":{"map_id":7,"id":2118}}}'):
            with self.assertRaises(ValueError):gb.point(self.p['key'])
            self.assertEqual(self.get().status,'联网失败')
    def test_no_photo(self):
        with patch.object(gb,'point',return_value=('description','')):
            self.assertEqual(self.get().status,'暂无配图')
            self.assertEqual(self.get().text,'description')
    def test_origin(self):
        self.assertTrue(gb.valid_url('https://act-upload.mihoyo.com/example.png'))
        self.assertFalse(gb.valid_url('http://webstatic.mihoyo.com/not-secure'))
        self.assertFalse(gb.valid_url('https://act-upload.mihoyo.com.example.org/a.jpg'))
    def test_bad_photo(self):
        with patch.object(gb,'point',return_value=('note','https://webstatic.mihoyo.com/abc.png')),patch.object(gb,'read_url',return_value=b'bad'):
            v=self.get()
            self.assertEqual((v.text,v.image,v.status),('note',b'','图片未加载'))

if __name__=='__main__':unittest.main()
