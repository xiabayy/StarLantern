"""Non-activating hints. All window changes are limited to the pet's Tk windows."""
import ctypes as ct, time,math,os
from ctypes import wintypes as wt
from shot import user
import shot,nearby,shortcuts,regions
import daylight as ui
from guideview import GuideCard,W,H
from fieldmap import FieldMap
from core import norm
from treasure import TIPS,SPECIAL,direction
com=ct.WinDLL('comctl32')
PTR=ct.c_size_t
L=ct.c_ssize_t
CALLBACK=ct.WINFUNCTYPE(L,wt.HWND,wt.UINT,PTR,L,PTR,PTR)
com.DefSubclassProc.argtypes=(wt.HWND,wt.UINT,PTR,L)
com.DefSubclassProc.restype=L
com.SetWindowSubclass.argtypes=(wt.HWND,CALLBACK,PTR,PTR)
com.SetWindowSubclass.restype=wt.BOOL
user.GetClientRect.argtypes=(wt.HWND,ct.POINTER(wt.RECT))
user.ClientToScreen.argtypes=(wt.HWND,ct.POINTER(wt.POINT))
user.GetWindowLongW.argtypes=(wt.HWND,ct.c_int)
user.SetWindowLongW.argtypes=(wt.HWND,ct.c_int,wt.LONG)
user.SetWindowPos.argtypes=(wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.UINT)
user.GetWindowThreadProcessId.argtypes=(wt.HWND,ct.POINTER(wt.DWORD))
user.GetAncestor.argtypes=(wt.HWND,wt.UINT)
user.GetAncestor.restype=wt.HWND
NOACT=0x08000000
# Only the visible editor responds to a native mouse activation. All other
# regions keep the game focused, including quick questions and guide photos.
editors={}
user.GetMessagePos.restype=wt.DWORD
user.ScreenToClient.argtypes=(wt.HWND,ct.POINTER(wt.POINT))
@CALLBACK
def passive(h,msg,wp,lp,sid,data):
    if msg==0x312 and wp in shortcuts.IDS:
        import vision
        vision.events.put(('hotkey',(h,wp)))
        return 0
    if msg==0x21:
        chat=editors.get(h)
        if chat and chat.visible and (lp>>16)&0xffff==0x201:
            pos=user.GetMessagePos()
            pt=wt.POINT(ct.c_short(pos&0xffff).value,ct.c_short(pos>>16).value)
            if user.ScreenToClient(h,ct.byref(pt)) and 29<=pt.x<246 and 309<=pt.y-chat.card_extra<=360:
                user.SetWindowLongW(h,-20,user.GetWindowLongW(h,-20)&~NOACT)
                chat.activating=True
                return 1
        if user.GetWindowLongW(h,-20)&NOACT or shot.target():return 3
    return com.DefSubclassProc(h,msg,wp,lp)
def hwnd(w):
    h=user.GetAncestor(w.winfo_id(),2)
    pid=wt.DWORD()
    user.GetWindowThreadProcessId(h,ct.byref(pid))
    if not h or pid.value!=os.getpid():raise ValueError('not a pet window')
    return h
def guard(w,enabled=True):
    h=hwnd(w)
    if not com.SetWindowSubclass(h,passive,65,0):raise OSError('pet overlay')
    x=user.GetWindowLongW(h,-20)
    user.SetWindowLongW(h,-20,(x|NOACT) if enabled else (x&~NOACT))
    return h
def top(w):
    h=guard(w)
    user.SetWindowPos(h,-1,0,0,0,0,0x13)

def clean(s):
    return ''.join(c for c in str(s) if not c.isdigit() or ord(c)<128).replace('\n',' ').strip()

def cards(atlas,lib,lines,seen,links=None,gameplay=False):
    import vision
    result=seen or {}
    names=[str(result.get(t,'')).strip() for t in ('place','quest','goal','object','scene')]
    lines=[s for s in lines if s.strip() and not any(k in s.upper() for k in ('UID','玩家编号'))]
    txt=norm(' '.join(lines))
    alltext=txt+norm(' '.join(names))
    q,g=vision.suggest(lib,lines)
    vq,vg=vision.suggest(lib,names)
    if not q and vq:q,g=vq,vg
    hits=[a for a in atlas.names if len(norm(a[1]))>=2 and norm(a[1]) in txt]
    if not hits and names[0]:hits=[a for a in atlas.names if norm(a[1])==norm(names[0])]
    matches=[]
    if q and (not hits or norm(q) in alltext or g):
        lib.search(q,g)
        for id in list(lib.options)[:6]:
            lib.choose(id)
            title=lib.options[id][1].split('  /')[0]
            first=lib.card()
            lib.action('next')
            matches.append((title,first,lib.card()))
    types={'火炬':'火炬机关','仙灵':'指引仙灵','方碑':'元素方碑','限时挑战':'限时挑战','雷灵':'雷灵','压力机关':'压力机关','机关立方':'机关立方','挖掘':'挖掘宝箱'}
    for x in ('华丽的宝箱','精致的宝箱','珍贵的宝箱','普通的宝箱','奇馈宝箱'):types[x]=x
    kinds={v for k,v in types.items() if norm(k) in alltext}
    kind=next(iter(kinds)) if len(kinds)==1 else ''
    if kind and kind in TIPS and not hits:
        matches.append(('可能是'+kind,'先确认画面中的机关类型。',TIPS[kind]))
    used=set()
    hits.sort(key=lambda a:(not a[5],-len(a[1])))
    pools=[]
    if gameplay and hits and not matches:
        return [('仅识别到地名 · '+hits[0][1],'没有确认角色位置，不能据此判断最近宝箱。请保留左上角小地图，停下后再按 F8。','')]
    for mid,place,x,y,area,parent in ([] if gameplay else hits[:8]):
        near=[]
        for p in atlas.rows:
            if p['mid']!=mid or p['key'] in atlas.done:continue
            if kind and kind not in (p['method'],p['kind'],*p['loot']):continue
            dist=math.hypot(p['x']-x,p['y']-y)
            if dist<=350:near.append((dist,p))
        near.sort(key=lambda b:b[0])
        pools.append((place,x,y,near[:3]))
    for n in range(3):
        for place,x,y,near in pools:
            if n>=len(near):continue
            dist,p=near[n]
            if p['key'] in used:continue
            used.add(p['key'])
            dx,dy=p['x']-x,p['y']-y
            where='附近' if dist<12 else '的'+direction(dx,dy)
            title=place+' · '+p['kind']+' #'+p['key'].split('-')[-1]
            text='候选点在「'+place+'」地名中心'+where+'，'+(p['floor'] or p['layer'])+'。请核对位置。'
            detail=SPECIAL.get(p['key'],[''])[0] or TIPS.get(p['method']) or TIPS.get(p['kind'])
            if not detail:
                anchor=min((an for an in atlas.anchors if an[0]==p['mid']),key=lambda a:(a[1]-p['x'])**2+(a[2]-p['y'])**2,default=None)
                detail=('在最近的'+anchor[3]+'的'+direction(p['x']-anchor[1],p['y']-anchor[2])+'。' if anchor else '')+'切回桌面后在地图搜编号 '+p['key']+'。'
            if links is not None:links[len(matches)]=p
            matches.append((title,text,detail))
    if not matches:
        if hits:matches.append(('已读到 · '+hits[0][1],'附近未找到符合条件的未标记点位。试试放大地图，保留一个地名。',''))
        elif result.get('quest'):
            matches.append(('未收录此任务',clean(result['quest'])[:23]+' · 本地库没有匹配攻略。可打开地图查看附近宝箱。',''))
        elif result.get('scene') or result.get('object'):
            matches.append(('已读到画面 · 未匹配',clean(result.get('scene') or result['object'])[:30]+'。请保持左上角小地图完整，再按 F8。',''))
        else:matches.append(('已截到画面 · 线索不足','未看到完整小地图或任务。请回到大世界，等左上角小地图出现后按 F8。',''))
    return matches

class InGame:
    """Only draw on our already mapped, non-activating canvas during gameplay."""
    def __init__(self,pet,surface,box,bounds):
        from core import Library
        import star
        self.pet=pet
        self.box=box
        self.lib=Library(star.guide.folder/'guides.db')
        self.w,self.c=surface('星灯 · 游戏内提示',378,202)
        self.bounds=bounds
        self.map=FieldMap(self,star.atlas.chart.tiles)
        self.links={}
        self.bindings=[]
        self.field=GuideCard(self.c,star.atlas.service,self.guide_layout,self.back_guide,self.next_guide,self.mark_guide,self.hide)
        self.active=None
        self.shortcut='F8'
        self.advice=None
        self.visible=False
        self.waiting=False
        self.dismissed=False
        self.hide_at=0
        self.fix=None
        self.targets=[]
        self.undokey=None
        self.follow_limit=nearby.NEAR
        self.selection=None
        self.following=False
        self.ticket=0
        self.refresh_at=0
        self.items=[]
        self.index=0
        self.detail=False
        self.footer=''
        self.cx=0
        self.cy=0
        self.current=None
        self.w.geometry('378x202+0+0')
        self.w.update_idletasks()
        for w in (pet.window,self.w):guard(w)
        guard(pet.panel,False)
        self.w.deiconify()
        self.w.update_idletasks()
        top(self.w)
        self.c.bind('<Button-3>',lambda e:self.hide())
        from gamechat import GameChat
        self.chat=GameChat(self)
        self.has_result=False
        self.home_position=None
        self.screen=None
    def client_bounds(self):
        rc=wt.RECT()
        origin=wt.POINT()
        if (not self.active or not user.GetClientRect(self.active,ct.byref(rc)) or
                rc.right<680 or rc.bottom<420 or not user.ClientToScreen(self.active,ct.byref(origin))):return
        return origin.x,origin.y,origin.x+rc.right,origin.y+rc.bottom
    def foreground(self):
        if self.active!=shot.target() or not self.active:return
        self.screen=self.client_bounds()
        if self.screen:
            l,t,r,b=self.screen
            x,y=self.pet.x,self.pet.y
            if not (l<=x and x+200<=r and t<=y and y+200<=b):
                if not self.home_position:self.home_position=(x,y)
                self.pet.place(r-218,max(t+8,b-242))
        self.position(self.cx,self.cy)
        top(self.pet.window)
        top(self.w)
    def position(self,x,y):
        self.cx=x;self.cy=y
        if self.chat.visible:self.layout(424,382+self.chat.card_extra)
        elif self.field.active:self.guide_layout(self.field.large)
        elif self.visible and self.advice==9:self.layout(*self.sheet_size())
        elif self.visible and self.advice is not None:self.layout(*self.pet.advisor.size)
        elif self.visible and self.fix and self.targets and not self.detail:self.layout(*self.map.size())
        else:self.layout(378,234 if self.visible and self.fix and self.fix['mid']!=2 else 202)
    def sheet_size(self):
        l,t,r,b=self.screen or self.bounds(self.cx,self.cy)
        w=min(1260,r-l-24,int((b-t-85)*1.95))
        return w,round(w/1.95)+60
    def layout(self,w,h):
        l,t,r,b=self.screen or self.bounds(self.cx+150,self.cy+100)
        x=self.cx+378-w if self.cx<self.pet.x else self.cx
        x=max(l,min(r-w,x))
        y=max(t,min(b-h,self.cy+202-h))
        if self.chat.visible:
            x=self.pet.x-w+12 if self.pet.x-l>=w-8 else self.pet.x+188
            x=max(l,min(r-w,x))
            y=max(t,min(b-h,self.pet.y-120-getattr(self.chat,'card_extra',0)))
            ty=max(142,min(h-30,self.pet.y+95-y))
            if hasattr(self.chat,'tail') and self.c.type(self.chat.tail):
                self.c.coords(self.chat.tail,*([w-13,ty-10,w-2,ty,w-13,ty+10] if x<self.pet.x else [13,ty-10,2,ty,13,ty+10]))
        if self.advice==9 and self.visible and not self.chat.visible and (w,h)==self.sheet_size():
            x=l+(r-l-w)//2;y=t+(b-t-h)//2
        if self.advice==8 and getattr(getattr(self.pet,'bag',None),'running',False):
            x=max(l,r-w-16);y=max(t,b-h-38)
        self.c.configure(width=w,height=h)
        self.w.geometry(f'{w}x{h}+{x}+{y}')
        return w,h
    def guide_layout(self,large):
        l,t,r,b=self.bounds(self.cx+150,self.cy+100)
        return self.layout(min(900,r-l),min(620,b-t)) if large else self.layout(W,H)
    def guide_point(self):
        if self.fix and self.targets:return self.targets[self.index]
        return self.links.get(self.index)
    def release_items(self):
        for item,callback in self.bindings:self.c.tag_unbind(item,'<Button-1>',callback)
        self.bindings.clear()
        self.map.clear()
    def open_guide(self):
        import star
        p=self.guide_point()
        if not p or self.waiting or not self.active or self.active!=shot.target():return
        self.stop()
        self.hide_at=0
        self.release_items()
        self.field.open(p,p['key'] in star.atlas.done)
    def collapse(self):
        if self.field.active:
            self.field.dispose()
            self.layout(378,202)
    def back_guide(self):
        self.collapse()
        self.draw()
    def next_guide(self):
        if self.fix:
            self.index=(self.index+1)%len(self.targets)
            self.remember_target()
        elif self.links:
            keys=list(self.links)
            self.index=keys[(keys.index(self.index)+1)%len(keys)]
        self.open_guide()
    def mark_guide(self):
        import star
        p=self.guide_point()
        if not p:return
        self.collapse()
        if self.fix:self.mark()
        else:
            star.atlas.set_collected(p['key'],p['key'] not in star.atlas.done)
            self.present([('收集进度已更新','按 F8 重新查找附近未标记的宝箱。','')],duration=4)
    def stop(self):
        self.ticket+=1
        self.following=False
    def chat_context(self):
        if self.waiting or not self.items or not self.has_result:return ''
        if self.advice is not None:return self.pet.advisor.context()
        title,body,detail=self.items[self.index]
        extra=''
        p=self.guide_point()
        if p:
            import star
            page=star.atlas.service.recent.get(p['key'])
            if page and page.text:extra='\n点位说明：'+page.text[:180]
        location=regions.layer_caption(self.fix)+'。' if self.fix and self.fix['mid']!=2 else ''
        return '上次截图的候选，可能已移动。'+location+title+'\n方向提示：'+body.replace('\n','，')+'\n参考：'+detail+extra
    def toggle_chat(self):
        self.sync()
        if self.chat.visible:self.hide()
        elif self.active:self.chat.open()
    def hide(self):
        self.chat.close()
        self.collapse()
        self.stop()
        if self.waiting:self.dismissed=True
        self.release_items()
        self.c.delete('all')
        self.visible=False
        self.hide_at=0
        self.map.reset()
        self.layout(378,202)
    def draw(self):
        if self.chat.visible or not self.active or self.active!=shot.target():return
        self.release_items()
        c=self.c
        c.delete('all')
        self.visible=True
        mw,mh=self.map.size() if self.fix and self.targets and not self.detail else (378,234 if self.fix and self.fix['mid']!=2 else 202)
        if self.advice is not None:mw,mh=self.pet.advisor.size
        if self.advice==9:mw,mh=self.sheet_size()
        self.layout(mw,mh)
        self.box(c,9,3,mw-18,mh-6,ui.PAPER,20,ui.EDGE)
        self.box(c,10,4,mw-20,41,'#eaf6f3',20)
        c.create_rectangle(10,26,mw-10,44,fill='#eaf6f3',outline='')
        c.create_line(11,44,mw-11,44,fill=ui.RULE)
        def text(x,y,t,color=ui.INK,sz=14,width=321,bold=False):
            return c.create_text(x,y,text=t,fill=color,anchor='nw',width=width,font=('Microsoft YaHei UI',-sz,'bold' if bold else 'normal'))
        def btn(x,y,w,label,cb,gold=False):
            tab=self.advice is not None and y==53
            kind=('selected' if gold else 'tab') if tab else ('sun' if gold else 'ghost' if y<31 else 'soft')
            fill,ink=ui.colors(kind)
            if self.advice is not None:
                fill,ink={'sun':('#167765','white'),'soft':('#eaf1f9','#285474'),'selected':('#d8eee9','#126858'),'ghost':('#ffffff','#3c5269')}.get(kind,(fill,ink))
            el=self.box(c,x,y,w,30,fill,11)
            tx=c.create_text(x+w/2,y+15,text=label,fill=ink,font=ui.font(14 if tab else 13,True))
            for item in (el,tx):
                self.bindings.append((item,c.tag_bind(item,'<Button-1>',lambda e,f=cb:f())))
        if self.advice is not None:return self.pet.advisor.draw_game(self.advice,text,btn)
        title,body,extra=self.items[self.index]
        count=f'   {self.index+1}/{len(self.items)}' if len(self.items)>1 else ''
        if self.fix:
            self.draw_near(text,btn,mw,mh)
            return
        if self.index in self.links:btn(161,9,62,'图文',self.open_guide,True)
        btn(230,9,62,'聊天',self.toggle_chat)
        text(26,15,'✦  星灯'+count,ui.TEAL,13,132,True)
        btn(300,9,51,'收起',self.hide)
        text(26,48,title[:23],ui.INK,16,329,True)
        msg=extra if self.detail and extra else body
        text(26,71,msg[:61]+('…' if len(msg)>61 else ''),ui.INK,14)
        text(26,134,self.footer[:48],ui.DIM,12)
        btn(26,158,105,'识别中…' if self.waiting else '识图  '+self.shortcut if len(self.shortcut)<=4 else '识图寻宝',self.request,True)
        if extra:btn(138,158,101,'看方向' if self.detail else '再提示点',self.more)
        if len(self.items)>1:btn(246,158,104,'下个候选',self.next)
    def draw_near(self,text,btn,w,h):
        import star
        c=self.c
        p=self.targets[self.index] if self.targets else None
        label='寻宝'
        if p:
            if self.following:label='跟随中'
            elif self.selection.remote:label='远处参考'
            elif self.selection.reach>nearby.NEAR:label='扩大搜索'
            elif not nearby.direct(p):label='解谜得箱'
            else:label='最近宝箱' if not self.index else '附近宝箱'
        text(25,14,'✦  '+label+(f'   {self.index+1}/{len(self.targets)}' if p else ''),ui.TEAL,13,150,True)
        if w>510:
            btn(w-410,9,86,'回到近景' if self.map.area else '查看周边',self.map.switch_area)
            btn(w-318,9,102,'跟随小地图' if self.map.north else '切到北朝上',self.map.switch_north)
        if self.undokey:btn(w-197,9,50,'撤销',self.undo)
        else:btn(w-206,9,58,'聊天',self.toggle_chat)
        if p and not self.fix.get('manual'):btn(w-142,9,56,'停止' if self.following else '跟随',self.toggle_follow,self.following)
        btn(w-78,9,51,'收起',self.hide)
        title,body,extra=self.items[self.index]
        extra_h=0
        if self.fix['mid']!=2:
            extra_h=32
            choices=regions.options(self.fix)
            name=regions.layer_caption(self.fix)
            suggest='suggested_floor' in self.fix and not self.fix.get('manual')
            warn=(self.fix.get('ambiguous') or suggest) and not self.fix.get('manual')
            if len(choices)>1:
                index=choices.index(regions.floor_id(self.fix))+1
                btn(w-108,67,84,'换层看近点' if suggest else f'换层 {index}/{len(choices)}',self.switch_floor,warn)
            text(25,73,name,ui.GOLD if warn else ui.TEAL,12 if len(name)>17 else 13,w-138,True)
        if not p or self.detail:
            text(26,47,title[:24],ui.INK,16,329,True)
            text(26,73+extra_h,(extra if self.detail else body)[:62],ui.INK,14)
            text(26,135+extra_h,'仅按本机标记筛选，未读取账号进度',ui.DIM,12,327)
        else:
            direct=nearby.direct(p)
            # Keep the database number visible even for long area names.
            name=nearby.label(p)
            if not direct and 1<len(p['loot'])<=3:
                name=p['kind']+' → '+'、'.join(q.replace('的宝箱','').replace('宝箱','') for q in p['loot'])+'宝箱'
            if len(name)>14 and w<=430:name=nearby.label(p)
            heading=text(24,46,name[:15] if w<=430 else name[:24],ui.INK,16,244 if w<=430 else 365,True)
            place=p['place'] or p['area']
            ref='#'+p['key'].split('-')[-1]
            if c.bbox(heading)[2]+len(place)*13+66<w-24:ref=place+'  '+ref
            c.create_text(w-24,55,anchor='e',text=ref,fill=ui.DIM,font=('Microsoft YaHei UI',-12))
            self.map.draw(w,h)
            where=nearby.bearing(self.fix,p)[0]
            distance=nearby.distance(self.fix,p)
            badge='小地图外  ·  ' if distance>self.fix['radius'] else ''
            text(25,h-92,where,ui.INK,15,215,True)
            c.create_text(w-24,h-81,anchor='e',text=badge+f'约 {distance:.0f} 米',fill=ui.GOLD,font=('Microsoft YaHei UI',-14,'bold'))
            if 'suggested_floor' in self.fix and not self.fix.get('manual'):
                desc=f"另一层约 {self.fix['alternative_distance']} 米有点位 · 换层核对"
            elif self.selection.remote:desc='180 米外，仅供参考'
            elif p['layer']=='地下' and not p['floor']:desc='目标在地下 · 请核对入口和高度'
            elif direct:desc='宝箱点  ·  留意高低差'
            elif p['kind']=='限时挑战':desc='挑战点  ·  完成后领取奖励'
            else:desc='解谜点  ·  完成后再找宝箱'
            if self.map.large:
                desc+=('    /    北朝上' if self.map.north else '    /    与小地图同向')
                desc+='    /    '+self.selection.caption
            y=h-57
            c.create_oval(26,y-4,34,y+4,fill=ui.LEAF,outline='#e7feff')
            text(40,y-9,'你的位置',ui.TEAL,12,56)
            if direct:
                c.create_polygon(97,y-2,99,y-5,107,y-5,109,y-2,109,y+5,97,y+5,fill=ui.GOLD)
                c.create_line(97,y-1,109,y-1,fill=ui.PAPER)
                c.create_rectangle(102,y-1,104,y+1,fill=ui.PAPER,outline='')
            else:
                c.create_polygon(103,y-6,105,y-2,109,y,105,y+2,103,y+6,101,y+2,97,y,101,y-2,fill=ui.GOLD)
            text(115,y-9,desc,ui.DIM,12,w-132)
        # Reuse the familiar actions without growing the number of rows.
        slots=[(56,'定位',self.request,True),(76,'含解谜' if star.atlas.boxes_only.get() else '只找箱子',self.switch_targets,False)]
        if p:
            slots.append((53,'图文',self.open_guide,True))
            if len(self.targets)>1:slots.append((62,'下一个',self.next,False))
            slots.append((63 if len(self.targets)>1 else 130,'标已开' if len(self.targets)>1 else '标记已开',self.mark,False))
        room=w-46-(len(slots)-1)*5
        total=sum(t[0] for t in slots)
        allocated=used=0
        for n,(base,word,action,on) in enumerate(slots):
            used+=base
            nxt=round(used*room/total)
            btn(23+allocated+5*n,h-44,nxt-allocated,word,action,on)
            allocated=nxt
    def remember_target(self):
        import star
        if self.fix and self.targets:
            star.atlas.last_key=self.targets[self.index]['key']
    def switch_targets(self):
        import star
        if not self.fix:return
        self.stop()
        value=star.atlas.boxes_only
        value.set(not value.get())
        self.load_near(self.fix)
        self.draw()
    def switch_floor(self):
        if not self.fix or len(regions.options(self.fix))<2:return
        self.stop()
        self.undokey=None
        self.load_near(regions.cycle(self.fix))
        self.draw()
    def load_near(self,fix,keep=None):
        self.advice=None
        import star
        self.selection=nearby.search(star.atlas,fix,boxes_only=star.atlas.boxes_only.get(),pin=keep)
        self.fix=fix=nearby.suggest_floor(star.atlas,fix,self.selection,boxes_only=star.atlas.boxes_only.get())
        self.targets=self.selection.rows
        self.index=self.targets.index(keep) if keep in self.targets else 0
        star.atlas.remember_fix(fix)
        self.remember_target()
        self.items=[nearby.describe(fix,p) for p in self.targets]
        if not self.items:
            helptext='本层没有符合条件的未收集点位。请检查筛选和标记。'
            if len(regions.options(fix))>1:helptext+='点「换层」查看同一位置的其他楼层。'
            self.items=[('当前层没有匹配的宝箱',helptext,'')]
            self.stop()
            self.chat.keys.status('已定位 · '+regions.title(fix)+' · 本层无匹配点位')
        elif not keep:
            p=self.targets[self.index]
            self.chat.keys.status('已定位 · '+regions.title(fix)+' · '+self.selection.caption+' · '+('宝箱点' if nearby.direct(p) else '解谜点')+f'约 {nearby.distance(fix,p):.0f} 米')
        self.detail=False
        self.hide_at=0
        self.footer='小地图  ·  '+str(fix['inliers'])+' 个匹配点'
    def mark(self):
        import star
        if not self.targets or not self.fix:return
        self.stop()
        key=self.targets[self.index]['key']
        star.atlas.set_collected(key,True)
        self.undokey=key
        self.load_near(self.fix)
        self.draw()
    def undo(self):
        import star
        if not self.undokey or not self.fix:return
        self.stop()
        star.atlas.set_collected(self.undokey,False)
        self.undokey=None
        self.load_near(self.fix)
        self.draw()
    def toggle_follow(self):
        if self.following:self.stop()
        elif self.targets and self.active==shot.target() and self.active and not self.fix.get('manual'):
            self.ticket+=1
            self.following=True
            self.follow_limit=max(nearby.NEAR,nearby.distance(self.fix,self.targets[self.index])+15)
            self.refresh_at=0
        self.draw()
    def tracked(self,ticket,h,fix):
        if ticket!=self.ticket or not self.following or not self.visible:return
        if self.active!=h or shot.target()!=h:
            self.hide()
            return
        import star
        if not fix or 'error' in fix or not regions.same_zone(self.fix,fix):
            star.atlas.pending_position=False
            self.present([('跟随已暂停',(fix or {}).get('error') or '看不清小地图。请等小地图完整显示，移动几步后按 F8。','')])
            return
        p=self.targets[self.index]
        if p['key'] in star.atlas.done or not nearby.eligible(fix,p,self.follow_limit,star.atlas.boxes_only.get()):
            star.atlas.remember_fix(fix)
            self.present([('已离开宝箱附近','目标已超出搜索范围，跟随已停止。按 F8 查找现在附近的宝箱。','')])
            return
        detail=self.detail
        self.follow_limit=min(self.follow_limit,max(nearby.NEAR,nearby.distance(fix,p)+15))
        self.load_near(dict(fix,ambiguous=bool(fix.get('ambiguous') or self.fix.get('ambiguous'))),p)
        self.detail=detail and bool(self.targets)
        self.refresh_at=time.monotonic()+1.25
        self.draw()
    def present(self,rows,footer='',duration=0,advice=None):
        self.advice=advice
        self.chat.close()
        self.collapse()
        self.map.reset()
        self.links={}
        self.stop()
        self.fix=None
        self.targets=[]
        self.items=rows
        self.index=0
        self.detail=False
        self.footer=footer
        self.hide_at=time.monotonic()+duration if duration else 0
        self.draw()
    def more(self):
        self.detail=not self.detail
        self.draw()
    def next(self):
        self.stop()
        self.index=(self.index+1)%len(self.items)
        self.remember_target()
        self.detail=False
        self.draw()
    def toggle(self):
        if self.visible:self.hide()
        elif self.items:
            self.hide_at=0
            self.draw()
        else:self.request()
    def request(self):
        import star
        if self.chat.visible:self.chat.close()
        h=shot.target()
        if not h or self.waiting:return
        self.sync()
        star.scan(h=h,treasure=True)
    def begin(self,h):
        import star
        star.atlas.pending_position=False
        self.chat.close()
        self.has_result=False
        self.sync()
        self.foreground()
        self.chat.keys.status('已开始识图')
        self.undokey=None
        self.dismissed=False
        self.waiting=True
        self.current=h
        self.present([('正在读取游戏窗口','如识别到小地图，会再取一帧核对位置。请稍停片刻。','')],'本机处理   ·   不保存画面')
    def progress(self,stage):
        if self.waiting and not self.dismissed and self.current==self.active:
            self.present([('已捕获游戏画面','正在核对小地图位置。结果不一致时不会推荐远处的宝箱。','')],stage)
    def complete(self,h,data,meta=''):
        import star
        self.waiting=False
        self.current=None
        if self.dismissed:
            self.dismissed=False
            self.items=[]
            return
        self.foreground()
        if not data or isinstance(data,str):self.chat.keys.status('游戏窗口捕获失败')
        elif isinstance(data,dict) and 'error' in data:self.chat.keys.status('小地图定位失败')
        elif not isinstance(data,dict):self.chat.keys.status('未定位到小地图 · 已识别画面线索')
        self.has_result=bool(data) and not isinstance(data,str) and not (isinstance(data,dict) and 'error' in data)
        self.chat.close()
        self.collapse()
        links={}
        self.links={}
        if isinstance(data,dict) and 'x' in data:
            self.load_near(data)
            if self.active==h and shot.target()==h:self.draw()
            else:self.hide()
            self.pet.notify(self.items[0][0]+' · '+self.items[0][1].replace('\n','，'))
            return
        if isinstance(data,dict):data=data.get('error')
        if not data or isinstance(data,str):
            rows=[('未完成识图',data or '没有捕获到有效画面，请试试窗口模式。','')]
        else:
            lines,seen=data
            rows=cards(star.atlas,self.lib,lines,seen,links,gameplay=True)
        self.fix=None
        self.targets=[]
        self.items=rows
        self.index=0
        self.detail=False
        self.footer=meta
        if self.active==h and shot.target()==h:
            self.present(rows,meta)
            if links:
                self.links=links
                self.draw()
        else:self.hide()
        self.pet.notify(rows[0][0]+' · '+rows[0][1])
    def sync(self):
        import star
        h=shot.target()
        if self.chat.visible and user.GetForegroundWindow()==self.chat.hwnd and shot.game(self.active):
            if self.chat.activating:self.chat.key_request()
            if self.chat.typing:return self.active
            # A tool or accessibility client can activate even a NOACTIVATE window.
            # Never treat that transient state as switching to a different app.
            if not user.IsIconic(self.active):
                if not self.chat.return_requested:
                    self.chat.return_requested=True
                    user.SetForegroundWindow(self.active)
                return self.active
        if h:self.chat.return_requested=False
        if self.chat.typing:self.chat.release(False)
        if h and h==self.active and self.chat.keys.errors and time.monotonic()-self.chat.keys.last_attempt>8:
            self.chat.register(True)
        if h!=self.active:
            self.has_result=False
            self.active=h
            self.hide()
            self.chat.register(bool(h))
            if h:
                self.pet.fold()
                star.atlas.close_guide()
                for w in (star.atlas.w,star.guide.root,star.sample_window,self.pet.advisor.w):
                    if w and w.winfo_exists() and w.state()=='normal':w.withdraw()
                self.foreground()
                key=self.chat.keys.first('chat','Ctrl+Alt+空格' if self.pet.hotkey else '点小狐狸')
                scan='Ctrl+Alt+Q' if 0x51b in self.chat.keys.bound else self.shortcut
                chat='Ctrl+Alt+空格' if self.pet.hotkey else key
                growth=self.chat.keys.first('growth','聊天框点看装备')
                self.present([('游戏模式已开启',growth+' 圣遗物与养成    ·    '+self.shortcut+' 寻宝\n'+key+' 聊天    ·    Ctrl+Alt+U 识别 UID','')],scan+' 寻宝   /   '+chat+' 聊天   /   '+self.chat.keys.first('bag','聊天窗')+' 扫背包',8)
            else:
                self.screen=None
                if self.home_position:
                    self.pet.place(*self.home_position)
                    self.home_position=None
                if self.pet.window.state()!='withdrawn':self.pet.set_pin()
        if self.visible and self.following and h and not self.waiting and time.monotonic()>=self.refresh_at:
            self.refresh_at=float('inf')
            star.follow(h,self.ticket)
        if self.visible and self.hide_at and self.hide_at<time.monotonic():self.hide()
        return h
