"""One user-initiated wish import. Accept only a pasted Genshin history page or official URL."""
import ctypes as ct
from ctypes import wintypes as wt
from urllib.parse import urlsplit, parse_qsl, urlencode
import http.client, json, re
import wishes

CN='public-operation-hk4e.mihoyo.com'
OS='public-operation-hk4e-sg.hoyoverse.com'
DOMAINS={CN:CN,'webstatic.mihoyo.com':CN,'hk4e-api.mihoyo.com':CN,
         OS:OS,'gs.hoyoverse.com':OS,'webstatic.hoyoverse.com':OS,'hk4e-api-os.hoyoverse.com':OS,
         'hk4e-api-os.mihoyo.com':OS,'webstatic-sea.mihoyo.com':OS}
API='/gacha_info/api/getGachaLog'
BAD='剪贴板没有可用的官方祈愿链接。若只复制到了表格文字，请改复制完整链接，或在桌面导入 UIGF。'
EXPIRED='祈愿授权无效或已过期。请关闭游戏中的历史记录再打开，重新复制第一页。'
BROKEN='记录格式或分页异常，本次未保存。请重新复制历史记录后再试。'

class SyncError(Exception):pass

class Grant:
    """Do not expose the secret in debug output or store it in the UI."""
    __slots__=('server','params')
    def __init__(self,server,params):
        self.server=server
        self.params=params

def parse_link(raw):
    try:
        if not isinstance(raw,str) or len(raw)>24576:raise ValueError
        raw=raw.strip().strip('\ufeff').replace('&amp;','&')
        if re.search(r'[\s\\\x00-\x1f]',raw):raise ValueError
        u=urlsplit(raw)
        if not u.netloc.isascii():raise ValueError
        server=DOMAINS.get(u.netloc.lower())
        if u.scheme!='https' or not server:raise ValueError
        if u.path not in (API,'/event'+API) and not re.fullmatch(
                r'/(?:hk4e|genshin)/event/e20190909gacha(?:-v\d+)?(?:/index\.html|/)?',u.path):raise ValueError
        # Preserve literal '+' in a pasted key. Do not forward arbitrary parameters.
        query=u.query
        if u.fragment.startswith(('/log?','/history?','/?')):
            query+='&'+u.fragment.split('?',1)[1]
        q=parse_qsl(query.replace('+','%2B'),keep_blank_values=True,max_num_fields=64,errors='strict')
        d=dict(q)
        if any(sum(k==name for k,_ in q)>1 for name in ('authkey','region','auth_appid','game_biz','sign_type','authkey_ver')):raise ValueError
        if not re.fullmatch('[a-zA-Z0-9+/=_-]{12,16384}',d.get('authkey','')):raise ValueError
        if d.get('auth_appid','webview_gacha')!='webview_gacha':raise ValueError
        if d.get('game_biz') and not d['game_biz'].startswith('hk4e_'):raise ValueError
        region=d.get('region','')
        if not re.fullmatch(r'(?:cn_[a-z0-9_]+)' if server==CN else r'os_[a-z0-9_]+',region):raise ValueError
        p={'authkey_ver':'1','sign_type':'2','auth_appid':'webview_gacha','init_type':'301',
           'lang':'zh-cn','region':region,'authkey':d['authkey']}
        for k in ('authkey_ver','sign_type','init_type','game_biz','gacha_id','device_type','platform_type',
                  'win_mode','game_version','auth_appid','plat_type','ext','os_system','timestamp'):
            if k in d and re.fullmatch(r'[a-zA-Z0-9_.-]{0,100}',d[k]):p[k]=d[k]
        return Grant(server,p)
    except (TypeError,ValueError,AttributeError):
        raise SyncError(BAD) from None

def header_link(data):
    # CF_HTML header only. Do not search the selected HTML body for URLs.
    m=re.search(rb'(?im)^StartHTML:\s*(\d{1,10})\r?$',data)
    n=int(m[1]) if m else 0
    if n>len(data) or n==0:
        # Some producers omit the body offset. Never treat HTML body text as a source.
        n=data.find(b'<')
    if not 0<n<=len(data):return ''
    matches=re.findall(rb'(?im)^SourceURL:[ \t]*(https://[^\s<>"]+)\r?$',data[:n])
    if len(matches)!=1:return ''
    return matches[0].decode('ascii','replace')

def paste():
    """Read once from the Windows clipboard on the explicit Paste and sync action."""
    user=ct.WinDLL('user32')
    kernel=ct.WinDLL('kernel32')
    user.RegisterClipboardFormatW.argtypes=[wt.LPCWSTR]
    user.GetClipboardData.restype=wt.HANDLE
    kernel.GlobalLock.argtypes=[wt.HANDLE]
    kernel.GlobalLock.restype=ct.c_void_p
    kernel.GlobalSize.argtypes=[wt.HANDLE]
    kernel.GlobalSize.restype=ct.c_size_t
    kernel.GlobalUnlock.argtypes=[wt.HANDLE]
    fmt=user.RegisterClipboardFormatW('HTML Format')
    import time
    urlfmt=user.RegisterClipboardFormatW('UniformResourceLocatorW')
    for attempt in range(5):
        if user.OpenClipboard(None):break
        time.sleep(.04)
    else:raise SyncError('剪贴板正在使用中，请稍后重试。')
    try:
        for kind in (13,urlfmt,fmt):
            if not kind or not user.IsClipboardFormatAvailable(kind):continue
            handle=user.GetClipboardData(kind)
            if not handle:continue
            n=kernel.GlobalSize(handle)
            if not n or (kind==13 and n>50000):continue
            ptr=kernel.GlobalLock(handle)
            if not ptr:continue
            try:data=ct.string_at(ptr,min(n,32768 if kind==fmt else 50000))
            finally:kernel.GlobalUnlock(handle)
            if kind==fmt:link=header_link(data)
            else:link=data.decode('utf-16-le','replace').split('\0',1)[0].strip()
            if link.lstrip('\ufeff').startswith('https://'):
                try:return parse_link(link)
                except SyncError:continue
        raise SyncError(BAD)
    finally:user.CloseClipboard()

def request(grant,code,page,cursor):
    # No redirects, cookie jar, proxy changes, URL logging or caller-controlled targets.
    if grant.server not in (CN,OS):raise SyncError(BAD)
    query=urlencode(dict(grant.params,gacha_type=code,page=page,size=20,end_id=cursor))
    conn=http.client.HTTPSConnection(grant.server,timeout=12)
    try:
        conn.request('GET',API+'?'+query,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) StarPet/1.0'})
        resp=conn.getresponse()
        if resp.status==429:raise SlowDown()
        if resp.status in (401,403):raise SyncError(EXPIRED)
        if resp.status!=200:raise SyncError('祈愿服务暂时不可用，请稍后重试。')
        data=json.loads(resp.read(524288))
    except (OSError,http.client.HTTPException,ValueError,RecursionError):
        raise SyncError('连接祈愿服务失败，请检查网络后再试。') from None
    finally:conn.close()
    if not isinstance(data,dict):raise SyncError(BROKEN)
    status=data.get('retcode')
    if status in (-110,-429,429) or 'frequent' in str(data.get('message','')).lower():raise SlowDown()
    if status in (-100,-101,-102):raise SyncError(EXPIRED)
    if status!=0:
        msg=str(data.get('message','')).lower()
        if 'authkey' in msg or 'auth key' in msg:return_error=EXPIRED
        elif '频繁' in msg or 'too many' in msg:raise SlowDown()
        else:return_error='祈愿请求未通过，请重新打开历史记录后再试。'
        raise SyncError(return_error)
    result=data.get('data')
    if not isinstance(result,dict) or not isinstance(result.get('list'),list):raise SyncError(BROKEN)
    return result['list']

class SlowDown(Exception):pass

def download(grant,stop,progress,fetch=None):
    """Read all available pages. No writes until the caller approves the normalized preview."""
    fetch=fetch or request
    key=None
    rows=[]
    try:
        for code,(title,_) in wishes.POOLS.items():
            cursor='0'
            for page in range(1,1001):
                if stop.is_set():raise SyncError('已取消同步，原记录未更改。')
                progress(title,page,len(rows))
                for attempt in range(3):
                    if stop.wait(.55 if not attempt else 2**attempt):raise SyncError('已取消同步，原记录未更改。')
                    try:
                        entries=fetch(grant,code,page,cursor)
                        break
                    except SlowDown:
                        if attempt==2:raise SyncError('祈愿查询过于频繁，请稍等几分钟再试。')
                if not entries:break
                if len(entries)>20:raise SyncError(BROKEN)
                # Parallel drops can arrive out of order within the same page.
                entries=sorted(entries,key=lambda item:int(item['id']),reverse=True)
                for item in entries:
                    current=wishes.uid(item['uid'])
                    if key and key!=current:raise SyncError('本次返回了不同账号的记录，已停止同步。')
                    key=current
                    if wishes.pool(item['gacha_type'])!=code:raise SyncError(BROKEN)
                    rid=str(item['id'])
                    if not re.fullmatch('[1-9][0-9]{0,19}',rid) or (cursor!='0' and int(rid)>=int(cursor)):raise SyncError(BROKEN)
                    cursor=rid
                    rows.append({k:item[k] for k in ('id','gacha_type','item_id','name','time','rank_type') if k in item})
                # Continue until explicit end, even when the server returns smaller pages.
            else:raise SyncError('记录页数过多，已停止同步。')
        if not rows:raise SyncError('五类卡池都没有返回记录，请核对游戏账号和历史记录页面。')
        return wishes.parse(json.dumps({'info':{'uid':key},'list':rows}))
    except (KeyError,ValueError,TypeError,AttributeError,IndexError):
        raise SyncError(BROKEN) from None
    finally:
        grant.params.clear()
