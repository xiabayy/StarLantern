"""No real clipboard, login or network required."""
import json,unittest,threading
from unittest.mock import patch,MagicMock
from urllib.parse import parse_qs,urlsplit
import wish_sync as w,wishes,test_companion

SAMPLE='https://webstatic.mihoyo.com/hk4e/event/e20190909gacha-v3/index.html?authkey_ver=1&auth_appid=webview_gacha&region=cn_gf01&authkey=DEMO%2BONLY%2F0123%3D&game_biz=hk4e_cn&unwanted=test#/log'
def demo_grant():return w.parse_link(SAMPLE)
def fake_rows():
    return [dict(row,uid='100000000') for row in json.loads(test_companion.sample_wishes())['hk4e'][0]['list']]

class NoWait:
    def is_set(self):return False
    def wait(self,delay):return False
def run(fetch):
    return w.download(demo_grant(),NoWait(),lambda *a:None,fetch)

class Check(unittest.TestCase):
    def test_header(self):
        template='Version:0.9\r\nStartHTML:%010d\r\nSourceURL:'+SAMPLE.replace('%','%%')+'\r\n'
        data=(template % len(template % 0)).encode()
        link=w.header_link(data+b'<html>ignored</html>')
        self.assertEqual(w.parse_link(link).params['authkey'],'DEMO+ONLY/0123=')
        self.assertFalse(w.header_link(b'StartHTML:0000000022\r\n<html>\r\nSourceURL:'+SAMPLE.encode()+b'\r\n'))
        self.assertNotIn('DEMO',repr(w.parse_link(link)))
        self.assertNotIn('unwanted',w.parse_link(link).params)
    def test_variants(self):
        link=SAMPLE.split('#')[0].replace('?','#/log?')
        self.assertEqual(w.parse_link(link).server,w.CN)
        hdr=('Version:1.0\r\nStartHTML:-1\r\nSourceURL:'+SAMPLE+'\r\n<html>').encode()
        self.assertEqual(w.header_link(hdr),SAMPLE)
        self.assertFalse(w.header_link(b'<html>\r\nSourceURL:'+SAMPLE.encode()))
    def test_reject(self):
        for bad in ['','100000000',SAMPLE.replace('https:','http:'),SAMPLE.replace('mihoyo.com','mihoyo.com.invalid'),
                    SAMPLE.replace('cn_gf01','os_asia'),SAMPLE.replace('webview_gacha','other'),
                    SAMPLE.replace('authkey=', 'authkey=a&authkey='),SAMPLE.replace('/hk4e/', '/nap/'),
                    SAMPLE.replace('authkey=', 'invalid=')]:
            with self.assertRaises(w.SyncError) as err:w.parse_link(bad)
            self.assertNotIn('DEMO',str(err.exception))
    def test_global(self):
        s=SAMPLE.replace('webstatic.mihoyo.com/hk4e','gs.hoyoverse.com/genshin').replace('cn_gf01','os_asia').replace('hk4e_cn','hk4e_global')
        self.assertEqual(w.parse_link(s).server,w.OS)
    def test_pages(self):
        rows=fake_rows()
        seen=[]
        def fetch(grant,code,page,cursor):
            seen.append((code,page,cursor))
            if code=='301':return rows[(page-1)*20:page*20]
            if page==1:return [dict(rows[0],gacha_type=code)]
            return []
        result=run(fetch)
        self.assertIn(('301',2,'308'),seen)
        self.assertEqual(len(result['100000000']),5)
        self.assertEqual(len(result['100000000']['301']),327)
        existing=wishes.parse(test_companion.sample_wishes())
        self.assertEqual(wishes.merge(existing,result)[1:],(4,327))
        self.assertNotIn('authkey',json.dumps(result))
    def test_reject_mix_and_stall(self):
        row=fake_rows()[0]
        for fetch in (lambda *a:[row],lambda *a:[row,dict(row,id='123',uid='200000000')],lambda *a:[],lambda *a:[dict(row,gacha_type='302')]):
            with self.assertRaises(w.SyncError):run(fetch)
    def test_cancel(self):
        halt=threading.Event()
        halt.set();g=demo_grant()
        with self.assertRaises(w.SyncError):w.download(g,halt,lambda *a:None,lambda *a:self.fail('cancelled'))
        self.assertFalse(g.params)
    def test_backoff(self):
        f=MagicMock(side_effect=[w.SlowDown(),w.SlowDown(),w.SlowDown()])
        with self.assertRaises(w.SyncError):run(f)
        self.assertEqual(f.call_count,3)
    @patch('wish_sync.http.client.HTTPSConnection')
    def test_request(self,client):
        resp=client.return_value.getresponse.return_value
        resp.status=200
        resp.read.return_value=b'{"retcode":0,"data":{"list":[]}}'
        self.assertEqual(w.request(demo_grant(),'301',3,'100'),[])
        self.assertEqual(client.call_args.args[0],w.CN)
        args=client.return_value.request.call_args.args
        self.assertEqual(urlsplit(args[1]).path,w.API)
        params=parse_qs(urlsplit(args[1]).query)
        self.assertEqual(params['authkey'],['DEMO+ONLY/0123='])
        self.assertEqual(params['end_id'],['100'])
        resp.read.return_value=b'{"retcode":-100,"message":"DEMO"}'
        with self.assertRaises(w.SyncError) as err:w.request(demo_grant(),'200',1,'0')
        self.assertNotIn('DEMO',str(err.exception))
        resp.status=302
        with self.assertRaises(w.SyncError):w.request(demo_grant(),'301',1,'0')
