import persona
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
import math,subprocess,sys,os
from core import Library
os.chdir(Path(__file__).resolve().parent)
r=tk.Tk()
r.withdraw()
r.title('星灯 · 旅途手记')
r.overrideredirect(True)
key='#010203'
r.attributes('-transparentcolor',key,'-topmost',True)
r.configure(bg=key)
r.geometry(f'440x636+{r.winfo_screenwidth()-510}+{max(0,(r.winfo_screenheight()-636)//2)}')
import daylight as ui
bg=ui.PAPER; gold=ui.GOLD; white=ui.INK; mint=ui.TEAL; dim=ui.DIM
c=tk.Canvas(r,width=440,height=636,highlightthickness=0,bg=key)
c.pack()
imgs={n:tk.PhotoImage(file=n+'.png') for n in ['fox0','fox1','fox2','lamp0','lamp1','night']}
def txt(x,y,s,size=14,color=white,bold=False,anchor='w',**kw):
    return c.create_text(x,y,text=s,fill=color,font=('Microsoft YaHei UI',-size,'bold' if bold else 'normal'),anchor=anchor,**kw)
def box(x,y,w,h,color,rad=12):
    return c.create_polygon(x+rad,y,x+w-rad,y,x+w,y,x+w,y+rad,x+w,y+h-rad,x+w,y+h,x+w-rad,y+h,x+rad,y+h,x,y+h,x,y+h-rad,x,y+rad,x,y,fill=color,smooth=True)
def bind(items,fn):
    for i in items:
        c.tag_bind(i,'<Button-1>',lambda e,f=fn:f())
        c.tag_bind(i,'<Enter>',lambda e:c.config(cursor='hand2'))
        c.tag_bind(i,'<Leave>',lambda e:c.config(cursor=''))
def button(x,y,w,h,title,fn,fill=ui.ICE,fg=white):
    if fill in (gold,mint):fill,fg=ui.colors('sun' if fill==gold else 'selected')
    items=[box(x,y,w,h,fill),txt(x+w/2,y+h/2,title,14,fg,True,'center')]
    bind(items,fn)
    return items
lib=Library()
lib.load('demo.json')
order=[2,1,3]
lit=[]
tick=voice=0
folded=False
pet=None
def say(s):
    global voice
    voice=24
    c.itemconfig(msg,text=s)
    if pet and r.state()=='withdrawn':pet.notify(s)
def reset():
    lit.clear()
    lib.search('回廊灯阵','点亮入口的三盏灯')
    for i in lamps:c.itemconfig(i,image=imgs['lamp0'])
    c.itemconfig(progress,text='0 / 3')
    say('我是星灯！试着按顺序点亮三盏灯吧。\n卡住了？点「给点提示」，我会一步步陪你。')
def light(i):
    if len(lit)==3:return
    if i in lit:
        say('这盏已经亮啦，试试剩下的灯吧。')
        return
    if order[i]!=len(lit)+1:
        lit.clear()
        for a in lamps:c.itemconfig(a,image=imgs['lamp0'])
        say('灯又熄灭了。换个顺序试试？')
    else:
        lit.append(i)
        c.itemconfig(lamps[i],image=imgs['lamp1'])
        say(['','第一盏亮了！再试试下一盏。','还差最后一盏，加油！',persona.line('点灯')][len(lit)])
    c.itemconfig(progress,text=f'{len(lit)} / 3')
def hint():
    if len(lit)==3:return say('已经通关啦，想再挑战一次就点「重玩」。')
    if lib.level==3:return say(lib.card().splitlines()[0])
    if not shown[0]:shown[0]=True
    else:lib.action('next')
    say(('方向  ·  ' if lib.level==1 else '下一步  ·  ')+lib.card())
def full():
    if messagebox.askyesno('查看完整解法','这会揭晓全部点灯顺序。确定查看吗？',parent=r):
        lib.action('confirm_full')
        say(lib.card().splitlines()[0])
shown=[False]
def restart():
    shown[0]=False
    reset()
def send(*_):
    global chat_id
    chat_id+=1
    t=entry.get().strip()
    entry.delete(0,'end')
    if not t:return
    if t.startswith('/聊') and t[2:].strip():return local_chat(t[2:].strip())
    if t in ('答案','看答案','完整解法','直接说答案'):full()
    elif any(x in t for x in ('重玩','再来','重新开始')):restart()
    elif any(x in t for x in ('提示','怎么','卡住','不会','帮我')):hint()
    elif any(x in t for x in ('你好','嗨','你是谁')):say('你好呀！我是星灯，守着这条回廊的小狐狸。\n拖动我可以移动窗口，点我可以收起面板。')
    else:local_chat(t)
def fold():
    global folded
    folded=not folded
    for i in panel:c.itemconfig(i,state='hidden' if folded else 'normal')
    c.itemconfig(bubble,text='点我展开  ·  右键菜单' if folded else '拖动我移动  ·  点我收起')
def drag(e):
    global start
    start=(e.x_root,e.y_root,r.winfo_x(),r.winfo_y())
def move(e):
    x,y,l,t=start
    r.geometry(f'+{max(0,l+e.x_root-x)}+{max(0,t+e.y_root-y)}')
def release(e):
    if abs(e.x_root-start[0])+abs(e.y_root-start[1])<5:fold()
def animate():
    global tick,voice
    tick+=1
    voice=max(0,voice-1)
    c.coords(fox,102,82+5*math.sin(tick/11))
    c.itemconfig(fox,image=imgs['fox1' if tick%87<3 else 'fox2' if voice and tick%7<4 else 'fox0'])
    r.after(450 if r.state()=='withdrawn' else 60,animate)

box(0,150,440,486,bg,22)
txt(20,181,'回廊灯阵',21,white,True)
button(132,164,130,34,'✦ 宝箱手记',lambda:atlas.open(),gold,bg)
button(285,166,65,30,'重玩',restart)
button(356,166,30,30,'−',fold)
button(392,166,30,30,'×',lambda:hide_game())
c.create_image(20,210,image=imgs['night'],anchor='nw')
progress=txt(35,228,'0 / 3',14,ui.HONEY,True)
lamps=[]
for i,x in enumerate((108,220,332)):
    a=c.create_image(x,287,image=imgs['lamp0'])
    lamps.append(a)
    marks=[c.create_line(x+(j-(order[i]-1)/2)*8-2,341,x+(j-(order[i]-1)/2)*8+2,354,fill=ui.HONEY,width=3) for j in range(order[i])]
    bind([a,*marks],lambda n=i:light(n))
txt(21,393,'✦  星灯',15,mint,True)
txt(415,393,'离线互动',12,dim,anchor='e')
msg=txt(21,414,'',15,white,anchor='nw',width=396)
button(20,482,125,40,'给点提示',hint,gold,bg)
button(155,482,125,40,'完整解法',full)
button(290,482,130,40,'攻略手记 ↗',lambda:library())
box(20,539,400,46,ui.ICE)
entry=tk.Entry(r,bg=ui.ICE,fg=white,insertbackground=gold,relief='flat',font=('Microsoft YaHei UI',-15))
c.create_window(34,562,window=entry,width=296,anchor='w')
entry.bind('<Return>',send)
button(342,545,71,34,'发送',send,mint,bg)
txt(22,607,'点模拟任务试识图 →',13,dim)
panel=c.find_all()
box(190,76,217,44,ui.MINT)
bubble=txt(298,98,'拖动我移动  ·  点我收起',14,white,anchor='center')
bind([bubble],fold)
fox=c.create_image(102,82,image=imgs['fox0'])
for event,fn in [('<ButtonPress-1>',drag),('<B1-Motion>',move),('<ButtonRelease-1>',release)]:c.tag_bind(fox,event,fn)
menu=tk.Menu(r,tearoff=False)
menu.add_command(label='展开 / 收起',command=fold)
menu.add_command(label='返回桌宠',command=lambda:hide_game())
r.bind('<Button-3>',lambda e:menu.tk_popup(e.x_root,e.y_root))
restart()
animate()

import app as guide
import vision,localvl,shot
import threading,queue
from tkinter import filedialog
from pipeline import dispatcher
pending=None
serial=0
sample_window=None
chat_id=0
def library():
    if pet and shot.target():return pet.game.request()
    guide.root.deiconify()
    guide.root.lift()
    guide.root.attributes('-topmost',True)
    guide.pin.set(True)
def work(kind,number,func):
    try:result=func()
    except shot.CaptureError as e:result=str(e)
    except ValueError as e:result=str(e) if str(e).startswith(('画面','窗口','请先')) else None
    except Exception:
        if '--check' in sys.argv:
            import traceback
            Path(sys.argv[-1]).write_text(traceback.format_exc(),encoding='utf8')
        result=None
    vision.events.put((kind,(number,result)))
last_capture=''
def follow(h,ticket):
    dispatcher.follow(h,ticket,pet.game.fix,lambda:ticket==pet.game.ticket and pet.game.following)
def scan(h=None,path=None,sample=False,treasure=False):
    global pending,serial,last_capture
    if h and not sample and not path and pet:
        if pet.game.waiting:return
        serial+=1
        last_capture=''
        pet.game.begin(h)
        pending=dispatcher.live(h,serial)
        return
    if pet and pet.game.waiting:return
    serial+=1
    if pending:pending.cancel()
    if folded and not treasure and r.state()!='withdrawn':fold()
    if not path and not h:
        atlas.ai.config(text='请在原神前台按 F8，或点击选择图片。')
        say('请在原神前台按 F8。桌面上可点「选图识别」。')
        return
    say(persona.line('识图'))
    atlas.ai.config(text='Qwen3-VL 2B  ·  正在本机定位小地图、识别画面…')
    if treasure:atlas.notice.config(text='正在定位小地图或识别地名…')
    pending=dispatcher.submit(work,'map' if treasure else 'ocr',serial,lambda:vision.read(h,path,sample,treasure))
def pick(treasure=False):
    if pet and shot.target():return pet.game.request()
    path=filedialog.askopenfilename(parent=pet.window if pet else r,title='选择任务截图或裁剪图',filetypes=[('图片','*.png *.jpg *.jpeg *.bmp')])
    if path:scan(path=path,treasure=treasure)
def example():
    global sample_window
    if sample_window and sample_window.winfo_exists():
        sample_window.lift()
        return
    w=sample_window=tk.Toplevel(r)
    w.title('星灯模拟任务')
    w.geometry('540x270+140+180')
    w.configure(bg=bg)
    w.attributes('-topmost',True)
    for s in ['山中之物','调查奇怪的冰']:
        tk.Label(w,text=s,font=('Microsoft YaHei UI',26),bg=bg,fg=white).pack(pady=14)
    tk.Button(w,text='识别此窗口   F8',bg=ui.HONEY,fg=gold,relief='flat',font=('Microsoft YaHei UI',12),command=lambda:scan(int(w.wm_frame(),16),sample=True)).pack(pady=6)
def local_chat(t):
    global chat_id
    chat_id+=1
    say('正在询问本机 Qwen3-VL…')
    threading.Thread(target=work,args=('chat',chat_id,lambda:localvl.chat(t)),daemon=True).start()
last_seen=None
def match(data):
    global last_seen
    if pet and shot.target():
        pet.game.complete(shot.target(),data,'本地图片')
        return
    if sample_window and sample_window.winfo_exists():sample_window.destroy()
    if not data or isinstance(data,str):
        msg=data or '未能读取图片，请重新选择。'
        atlas.ai.config(text=msg)
        say(msg)
        return
    if isinstance(data,dict):
        if 'error' in data:
            atlas.ai.config(text=data['error'])
            say(data['error'])
            return
        import nearby
        result=nearby.search(atlas,data,1,boxes_only=atlas.boxes_only.get())
        found=result.rows
        atlas.remember_fix(data)
        atlas.go_player()
        if found:
            title,body,_=nearby.describe(data,found[0])
            msg=result.caption+'  ·  '+title+'  ·  '+body.replace('\n','，')
        else:msg='已定位，本层没有符合筛选的点位，请检查本机收集标记。'
        atlas.ai.config(text=msg)
        say(msg)
        return
    lines,seen=data
    last_seen=seen
    result=seen or {}
    title='Qwen3-VL  ·  ' if seen is not None else '视觉模型不可用，已切换 OCR  ·  '
    tags=list(dict.fromkeys(v for v in result.values() if v))
    summary=title+('  /  '.join(tags)[:67] or '请核对文字结果')
    atlas.ai.config(text=summary)
    q,t=vision.suggest(guide.lib,lines)
    vq,vt=vision.suggest(guide.lib,tags)
    verified=bool(q and t)
    if not q:q,t=vq,vt
    elif vq==q and not t:t=vt
    if q and not (not t and any(n[1] in ''.join(lines) for n in atlas.names) and q not in ''.join(lines)):
        library()
        guide.fields[0].set(q)
        guide.fields[1].set(t)
        guide.fields[2].set('')
        if verified:
            guide.search()
            guide.status.config(text=title+('已匹配，核对任务后查看下方提示' if guide.lib.current else '请选择对应地点'))
        else:
            guide.status.config(text=title+'请核对后点查询攻略')
        say('找到「'+q+'」啦！你瞧瞧，是这一步吗？')
        return
    places=tags
    if not any(n[1] in ''.join(lines) for n in atlas.names):lines=lines+places
    raw=' '.join(tags+lines)
    mapping={'火炬':'火炬机关','仙灵':'指引仙灵','元素方碑':'元素方碑','限时挑战':'限时挑战','雷灵':'雷灵','压力机关':'压力机关','机关立方':'机关立方','华丽的宝箱':'华丽的宝箱','精致的宝箱':'精致的宝箱','珍贵的宝箱':'珍贵的宝箱','普通的宝箱':'普通的宝箱','奇馈宝箱':'奇馈宝箱'}
    kinds={v for k,v in mapping.items() if k in raw}
    kind=next(iter(kinds)) if len(kinds)==1 else ''
    atlas.recognize(lines,kind)
    say(summary[:50] if atlas.sel or kind else persona.line('看不清'))
def poll():
    global last_capture
    try:
        while True:
            event,data=vision.events.get_nowait()
            if event=='summon':
                pet.open(True)
            elif event=='hotkey':
                receiver,keyid=data
                if pet and receiver==pet.game.chat.hwnd:pet.game.chat.key_event(keyid)
            elif event=='progress':
                ident,stage=data
                if ident==serial:
                    last_capture=stage
                    pet.game.progress(stage)
            elif event=='follow':
                pet.game.tracked(*data)
            elif event=='live':
                ident,h,result=data
                if ident==serial:
                    extra=''
                    if isinstance(result,tuple):
                        lines,seen=result
                        extra='  ·  OCR '+str(len(lines))+' 行  ·  '+('本地 AI' if seen else '仅文字')
                    pet.game.complete(h,result,last_capture+extra)
            elif event=='capture':
                if pet.game.chat.owns():
                    pet.game.chat.scan()
                    continue
                if sample_window and sample_window.winfo_exists() and int(sample_window.wm_frame(),16)==vision.user.GetForegroundWindow():
                    scan(int(sample_window.wm_frame(),16),sample=True)
                else:scan(data,treasure=atlas.w.state()=='normal')
            elif event in ('map','ocr'):
                ident,result=data
                if ident==serial:match(result)
            elif event=='chat':
                ident,reply=data
                if ident==chat_id:
                    say((reply.replace('\n',' ')[:63]+'…' if len(reply)>64 else reply.replace('\n',' ')) if reply else '本机 Qwen3-VL 暂不可用。识图和手记仍可使用。')
    except queue.Empty:pass
    finally:r.after(45,poll)
button(183,590,103,34,'模拟任务',example)
button(296,590,124,34,'选图识别',pick)
panel=panel+tuple(c.find_all()[-4:])
menu.insert_command(0,label='识别本地图片',command=pick)
menu.insert_command(1,label='模拟任务',command=example)
from treasure import Atlas
atlas=Atlas(r,guide.folder,lambda:pick(True))
menu.insert_command(0,label='宝箱手记',command=atlas.open)

def show_game():
    pet.fold()
    pet.window.withdraw()
    r.deiconify()
    r.lift()
    if folded:fold()
def hide_game():
    r.withdraw()
    pet.window.deiconify()
    pet.open(False)
r.protocol('WM_DELETE_WINDOW',hide_game)
