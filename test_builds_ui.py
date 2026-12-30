"""Drive the actual Tk views, with isolated data and a fixture in place of the game."""
from pathlib import Path
import sys,traceback,time,os
from PIL import ImageGrab,Image

def verify(pet,report):
    import star,shot,gameview,shortcuts,vision,relic,atelier
    r=star.r
    a=pet.advisor
    g=pet.game
    records=[]
    h=gameview.hwnd(pet.window)
    own=gameview.hwnd(g.w)
    def log(*args):
        records.append(' '.join(map(str,args)))
        report.write_text('\n'.join(records),encoding='utf8')
    def fail(*args):
        log('FAIL',''.join(traceback.format_exception(*args)))
        pet.quit()
    r.report_callback_exception=fail
    def grab(w,name):
        r.update_idletasks()
        ImageGrab.grab(window=gameview.hwnd(w)).save(report.with_name(report.stem+'-'+name+'.png'))
    def click(x,y):
        for seq in ('<Motion>','<ButtonPress-1>','<ButtonRelease-1>'):
            g.c.event_generate(seq,x=x,y=y)
    def flow():
        cases=Path(sys.argv[sys.argv.index('--cases')+1])
        assert a.file.parent.parent.resolve()==report.parent.resolve(), 'use disposable LOCALAPPDATA'
        assert not shot.target()
        grab(pet.panel,'pet')
        grab(pet.window,'fox')
        if '--ui-sample' in sys.argv:
            from types import SimpleNamespace
            before=(pet.x,pet.y)
            pet.press(SimpleNamespace(x_root=100,y_root=100))
            pet.move(SimpleNamespace(x_root=85,y_root=90))
            pet.release(SimpleNamespace(x_root=85,y_root=90))
            pet.place(*before)
            assert pet.opened
            pet.focus()
            pet.entry.insert(0,'那维莱特怎么配队')
            old=pet.advisor.reply
            pet.advisor.reply=lambda *args:'带上芙宁娜、枫原万叶和钟离。先让钟离开盾，芙宁娜挂水，万叶扩散，最后换那维莱特重击。'
            pet.send()
            for _ in range(12):
                yield 'desk reply'
                if not pet.active:break
            pet.advisor.reply=old
            assert pet.chat and pet.card_extra>0 and pet.log.get('1.0','end')==g.chat.log.get('1.0','end')
            grab(pet.panel,'reply')
            pet.clear()
            assert pet.card_extra==0 and not pet.chat
            pet.fold();pet.open(False)
            yield 'desk restored'
            assert pet.opened and len(pet.tools)==7
            log('PASS desktop chat, input, expand, clear, collapse, reopen and drag')
            import foxmotion
            fox=pet.anim
            assert fox.path.parent==a.file.parent
            def touch(x,y):
                for event in ('<Motion>','<ButtonPress-1>','<ButtonRelease-1>'):
                    pet.canvas.event_generate(event,x=x,y=y)
            coat=fox.coat.get()
            fox.controls(time.monotonic(),95,140,False,False)
            assert fox.show_bar
            touch(96,186)
            assert fox.coat.get()!=coat and foxmotion.load_style(fox.path)[0]==fox.coat.get()
            fox.paint('idle',.6,(0,0),1)
            grab(pet.window,'coat')
            touch(96,186)
            assert fox.coat.get()==coat
            touch(46,186)
            assert fox.motion.action=='eat'
            touch(145,186)
            assert fox.motion.action=='sleep'
            touch(87,88)
            assert fox.motion.action=='wave'
            touch(162,112)
            assert fox.motion.action=='tickle' and pet.opened
            fox.controls(time.monotonic(),95,140,True,False)
            assert not fox.show_bar
            log('PASS fox switch, persistence, snack, nap, wake, tail and hidden game toolbar')
            if (cases/'question.wav').exists():
                import sounddevice as sd,wave,numpy as np
                from speech_input import RATE
                assert sd.get_portaudio_version()[0]>0
                try:sd.check_input_settings(channels=1,dtype='int16',samplerate=RATE)
                except Exception:log('No default input format, fixture only')
                else:log('PASS PortAudio default input format')
                v=pet.voice
                def fixture_audio(stop,ready,meter):
                    ready();meter(1300)
                    assert stop.wait(7)
                    with wave.open(str(cases/'question.wav')) as w:
                        assert w.getframerate()==RATE
                        return np.frombuffer(w.readframes(w.getnframes()),np.int16)
                v.engine.source=fixture_audio
                def tap_voice():
                    for seq in ('<Motion>','<ButtonPress-1>','<ButtonRelease-1>'):
                        pet.card.event_generate(seq,x=277,y=334+pet.card_extra)
                original=pet.advisor.reply
                pet.advisor.reply=lambda *args:'3 加 2 等于 5。'
                g.chat.keys.bound[0x520]=('Ctrl+Alt+Y','voice')
                tap_voice()
                yield 'listen'
                assert v.state=='record',v.state
                grab(pet.panel,'record')
                tap_voice()
                for i in range(38):
                    yield 'voice desktop'
                    if not v.state and not pet.active:break
                assert pet.chat and '星灯' in pet.question and '3加2' in pet.question and '5' in pet.answer,pet.log.get('1.0','end')
                grab(pet.panel,'spoken')
                pet.advisor.reply=original
                pet.clear()
                pet.focus();pet.entry.insert(0,'已有文字')
                for seq in ('<Motion>','<ButtonPress-1>'):
                    pet.card.event_generate(seq,x=277,y=334)
                yield 'hold'
                yield 'dictate'
                assert v.state=='record'
                pet.card.event_generate('<ButtonRelease-1>',x=277,y=334)
                assert v.state=='decode'
                for i in range(16):
                    yield 'dictate desktop'
                    if not v.state:break
                assert pet.entry.get().startswith('已有文字') and '3加2' in pet.entry.get() and not pet.chat
                pet.entry.delete(0,'end')
                tap_voice();yield 'cancel'
                pet.act()
                yield 'discard'
                assert not v.state and not pet.chat and not pet.entry.get()
                log('PASS voice desktop, ASR, reply, existing draft, cancellation')
        mock='--ui-sample' in sys.argv
        if mock:
            from pipeline import Frame
            # Keep the interaction test reproducible without any player screenshots.
            Frame.read=classmethod(lambda cls,h,path,sample:cls(Image.new('RGB',(650,900)),'fixture',bool(h)))
            original_ocr=vision.ocr
            vision.ocr=lambda im:['裁判的时刻','时之沙','攻击力','14.9%','+4','生命值+269','防御力+21','暴击率+3.5%','暴击伤害+7.8%']
            atlas=star.atlas
            atlas.w.attributes('-alpha',0.)
            atlas.w.update_idletasks()
            gameview.guard(atlas.w)
            atlas.open()
            if atlas.wide:atlas.toggle_layout()
            yield 'map'
            for _ in range(14):
                if not atlas.chart.tiles.busy:break
                yield 'tiles'
            yield 'tiles'
            grab(atlas.w,'atlas')
            atlas.w.withdraw()
        a.build()
        a.w.attributes('-alpha',0.)
        a.w.update_idletasks()
        gameview.guard(a.w)
        if mock:
            a.w.deiconify=lambda:None
            for seq in ('<Motion>','<ButtonPress-1>','<ButtonRelease-1>'):
                pet.card.event_generate(seq,x=212,y=258)
            del a.w.deiconify
            assert not pet.opened and a.tab==1
            log('PASS desktop navigation via the illustrated book')
        a.open(1)
        a.search.insert(0,'水龙')
        a.refresh_list();a.select_first()
        assert a.hero=='那维莱特'
        a.boxes[1][1].set('10');a.calculate()
        assert '2,072,500' in a.total['text']
        a.search.delete(0,'end');a.refresh_list()
        a.owned=set();a.toggle()
        assert atelier.Advisor(pet).owned=={a.hero}
        yield 'desktop'
        grab(a.w,'hero')
        if mock:
            import stock
            old_stock=a.stock
            store=a.file.parent/'qa-stock.json'
            store.unlink(missing_ok=True)
            a.stock=stock.Book(store)
            a.add_plan()
            assert a.tab==7
            warehouse=a.store_view
            warehouse.choose('幽光星星')
            warehouse.have.insert(0,'86');warehouse.save()
            assert '还差 82' in a.reply('幽光星星库存还差多少？','',True)
            for name,count in [('摩拉',1750000),('原海麟角',29),('异海凝珠',60),('异色结晶石',35),('「公平」的哲学',12),('涤净青金块',11),('智识之冕',2)]:
                a.stock.edit(name,count,0)
            warehouse.refresh('幽光星星')
            yield 'stock'
            grab(a.w,'stock')
            assert warehouse.tree.winfo_width()>535 and warehouse.item.winfo_viewable()
            assert len(warehouse.rows)>200
            warehouse.filter('待补')
            assert len(warehouse.rows)==5,len(warehouse.rows)
            warehouse.filter('全部')
            assert stock.Book(store).current['items']['幽光星星']['quantity']==86
            from unittest.mock import patch
            fixture_path=store.with_name('stock-exchange.json')
            fixture_path.write_bytes(stock.export('123456789',a.stock.current))
            with patch('stock_ui.filedialog.askopenfilename',return_value=str(fixture_path)),patch('stock_ui.messagebox.askyesno',return_value=False):
                warehouse.load()
                assert a.stock.key==stock.LOCAL and len(a.stock.data['books'])==1
            with patch('stock_ui.filedialog.askopenfilename',return_value=str(fixture_path)),patch('stock_ui.messagebox.askyesno',return_value=True):
                warehouse.load()
                assert a.stock.key=='123456789' and not a.stock.current['plans']
                assert a.stock.current['items']['幽光星星']['quantity']==86
            warehouse.switch(stock.LOCAL)
            warehouse.revise()
            assert a.tab==1 and a.boxes[1][1].get()=='10'
            a.stock=old_stock
            a.show(1)
            yield 'wait for remounted equipment pictures'
            log('PASS inventory preview, planned costs, voice lookup, filters, persistence and edit')
            if '--stock-only' in sys.argv:return
        if mock:
            assert a.cost.pictures and a.head_icon.image
            def find_gear(root):
                for w in root.winfo_children():
                    if hasattr(w,'image') and w.cget('cursor')=='hand2':return w
                    child=find_gear(w)
                    if child:return child
            find_gear(a.page).event_generate('<Button-1>',x=10,y=10)
            yield 'open pictured gear'
            assert a.tab==4 and a.book==3 and a.archive_booklist.get(0)=='逐影猎人'
            a.show(1)
            yield 'return to hero'
            log('PASS equipment picture opens correct encyclopedia page')
        a.list.event_generate('<ButtonPress-1>',x=60,y=52)
        a.list.event_generate('<ButtonRelease-1>',x=60,y=52)
        assert a.hero=='芙宁娜',a.hero
        a.list.move_selection(-1)
        assert a.hero=='那维莱特'
        a.tabs[2].event_generate('<ButtonPress-1>',x=30,y=15)
        a.tabs[2].event_generate('<ButtonRelease-1>',x=30,y=15)
        assert a.tab==2
        yield 'desktop'
        grab(a.w,'team')
        if mock:
            def command(root,title):
                for child in root.winfo_children():
                    if getattr(child,'title',None)==title:return child
                    found=command(child,title)
                    if found:return found
            a.owned=set()
            a.search.insert(0,'女皇')
            a.refresh_list();a.select_first()
            assert a.hero=='安娜丝塔夏'
            command(a.page,'至冬').invoke()
            assert a.route=='至冬' and a.selected_team.members[0]==a.hero
            yield 'winter'
            assert a.order_icons.winfo_ismapped() and len(a.order_icons.pictures)==5
            grab(a.w,'winter')
            command(a.page,'星扩散').invoke()
            for _ in range(2):command(a.page,'下一队').invoke()
            command(a.page,'换成 砂糖').invoke()
            assert '砂糖E' in a.selected_team.tip and '珐露珊' not in a.selected_team.tip
            yield 'winter-swap'
            assert len(a.order_icons.pictures)==4
            grab(a.w,'swap')
            command(a.page,'至冬低配').invoke()
            assert a.selected_team.budget and a.route=='至冬低配'
            a.show(3)
            yield 'archive'
            assert len(a.archive_rows)>4000
            command(a.page,'含至冬角色').invoke()
            a.choose('安娜丝塔夏')
            yield 'archive-filtered'
            assert all('安娜丝塔夏' in t.names for t in a.archive_rows)
            grab(a.w,'database')
            grid=a.archive_grid
            assert grid.visible_icons and '0' in grid.visible_icons
            grid.yview_moveto(.7)
            yield 'scroll portraits'
            assert grid.visible_icons and '0' not in grid.visible_icons
            assert len(grid.visible_icons)<30
            for iid,(lineup,photo) in grid.visible_icons.items():
                assert lineup==a.archive_rows[int(iid)].names and grid.item(iid,'image')
            log('PASS archive row portraits, virtual scroll, correct members')

            a.archive_search.insert('end',' 没有奥黛塔')
            assert len(a.archive_rows)>100 and all('奥黛塔' not in t.names for t in a.archive_rows)
            a.archive_search.delete(5,'end')
            command(a.page,'上半').invoke()
            assert a.archive_rows[0].up==max(r.up for r in a.archive_rows)
            a.show(4)
            command(a.page,'命座').invoke()
            yield 'book'
            grab(a.w,'constellations')
            command(a.page,'武器').invoke()
            a.archive_search.insert(0,'狼的末路')
            a.archive_search.event_generate('<KeyRelease>',keysym='e')
            yield 'weapons'
            assert a.archive_booklist.get(0)=='狼的末路'
            grab(a.w,'weapons')
            command(a.page,'圣遗物').invoke()
            yield 'sets'
            grab(a.w,'sets')
            a.scope('',False)
            a.choose('那维莱特');a.owned={a.hero};a.refresh_list()
            import showcase,wishes,test_companion
            a.show(5)
            desk=a.desk
            yield 'preview'
            grab(a.w,'sucrose')
            assert not desk.profile and desk.sheet.hero['name']=='砂糖'
            assert len(desk.sheet.rects)==5
            sheet=desk.sheet
            x,y,w0,h0=sheet.rects[1]
            sheet.event_generate('<ButtonRelease-1>',x=int(x+w0/2),y=int(y+h0/2))
            yield 'example item'
            assert a.item.get('example') and a.item['slot']=='死之羽'
            grab(a.w,'example-piece')
            a.show(5)
            command(a.tools,'手动录入').invoke()
            yield 'empty input'
            assert not a.item and not a.board_view and len(a.fields)==4
            grab(a.w,'manual')
            a.show(5)
            log('PASS illustrated preview, card click and manual form')
            old_query=showcase.query
            showcase.query=lambda uid:showcase.decode(test_companion.sample_panel(),uid)
            desk.key.set('100000000')
            command(a.tools,'查询展柜').invoke()
            for _ in range(10):
                yield 'profile'
                if not desk.pending:break
            showcase.query=old_query
            assert desk.profile and len(desk.profile['heroes'][0]['pieces'])==5
            yield 'profile display'
            grab(a.w,'profile')
            from unittest.mock import patch
            out=report.with_name(report.stem+'-export.png')
            with patch('relic_sheet.filedialog.asksaveasfilename',return_value=str(out)):
                command(a.tools,'保存图片').invoke()
            with Image.open(out) as snap:
                import relic_board
                assert snap.size==(2160,1140)
                assert snap.tobytes()==relic_board.render(desk.sheet.hero,{})[0].tobytes()
            desk.sheet.invoke(0)
            assert a.tab==0 and a.item['slot']=='生之花' and a.hero=='那维莱特'
            a.show(6)
            import companion_ui
            import test_wish_sync as demo,wish_sync
            old_paste,old_request=wish_sync.paste,wish_sync.request
            try:
                # Synthetic two-page response. Never inspect the clipboard in automated checks.
                wish_sync.paste=demo.demo_grant
                rows=demo.fake_rows()[:23]
                def api(grant,code,page,cursor):
                    return rows[(page-1)*20:page*20] if code=='301' else []
                wish_sync.request=api
                command(a.tools,'同步祈愿').invoke()
                yield 'sync-start'
                grab(a.w,'sync')
                before=desk.path.read_bytes() if desk.path.exists() else None
                command(a.tools,'粘贴并同步').invoke()
                for _ in range(40):
                    yield 'sync pages'
                    if desk.sync_view!='running':break
                assert desk.sync_view=='preview',desk.sync_text
                assert (desk.path.read_bytes() if desk.path.exists() else None)==before
                assert len(desk.preview['100000000']['301'])==23
                yield 'sync preview'
                grab(a.w,'preview')
                command(a.tools,'确认合并到本机').invoke()
                assert desk.sync_view=='' and 'DEMO' not in desk.path.read_text(encoding='utf8')
                assert wishes.load(desk.path)==desk.books
                log('PASS sync preview, explicit merge, no secret in saved history')
            finally:
                wish_sync.paste=old_paste
                wish_sync.request=old_request
            fixture=report.with_suffix('.uigf.json')
            fixture.write_text(test_companion.sample_wishes(),encoding='utf8')
            previous=companion_ui.picker
            try:
                companion_ui.picker=lambda *_:fixture
                command(a.tools,'导入 UIGF').invoke()
                command(a.tools,'导入 UIGF').invoke()
                assert '跳过 327 条' in a.message.cget('text')
                assert wishes.load(desk.path)==desk.books
            finally:
                companion_ui.picker=previous
                fixture.unlink()
            desk.funds[desk.account]=['8000','12','0','21','60']
            desk.render()
            yield 'wish'
            grab(a.w,'wish')
            geometry=a.w.geometry()
            a.w.geometry('940x646+8+8')
            yield 'compact wish'
            yield 'settle compact wish'
            grab(a.w,'small-wish')
            from tkinter import ttk
            def walk(w):
                for child in w.winfo_children():
                    yield child
                    yield from walk(child)
            fields=[w for w in walk(a.tools) if type(w)==ttk.Entry]
            assert [e.get() for e in fields]==['42','8000','12','21','60']
            fields[1].delete(0,'end');fields[1].insert(0,'200')
            def result(text):
                return any(w.winfo_class()=='Label' and text in w.cget('text') for w in walk(a.tools))
            assert result('18,700 原石')
            sel=next(w for w in walk(a.tools) if type(w)==ttk.Combobox and w.get()=='未知 / 小保底')
            sel.current(1);sel.event_generate('<<ComboboxSelected>>')
            yield 'guaranteed'
            assert result('4,300 原石')
            for k in ('四星','下一页','武器活动','常驻','新手','角色活动'):
                command(a.tools,k).invoke()
            a.show(5)
            yield 'compact showcase'
            grab(a.w,'small-profile')
            assert not a.pick_button.winfo_ismapped()
            for w in walk(a.tools):
                if w.winfo_class()=='Label' and w.cget('text').startswith('双暴 '):
                    assert w.winfo_height()>=w.winfo_reqheight(),(w.winfo_height(),w.winfo_reqheight())
            a.w.geometry(geometry)
            a.item=None
            log('PASS UID, equipment, individual review, wish pools and planner')
            log('PASS winter filters, alias selection and rotation after substitution')
        a.show(0)
        yield 'desktop'
        grab(a.w,'form')
        a.read(path=cases/'case3.img')
        yield 'import'
        assert a.item and a.item['group']=='逐影猎人',a.message['text']
        yield 'settle'
        for i,(key,e) in enumerate(a.fields):
            assert e.winfo_ismapped() and e.winfo_width()>60 and float(e.get())==a.item['subs'][i][1],e.winfo_geometry()
        grab(a.w,'item')
        if mock:
            a.w.geometry('940x646+24+24')
            yield 'small'
            a.show(3)
            yield 'compact'
            grab(a.w,'small-db')
            assert a.archive_grid.winfo_height()>=100
            a.scope('至冬')
            import winter
            for i,plan in enumerate(winter.PLANS):
                a.team_idx=i;a.show(2);r.update_idletasks()
                for part in a.guide_labels:
                    assert part.winfo_ismapped() and part.winfo_height()>=part.winfo_reqheight() and part.winfo_rooty()+part.winfo_reqheight()<=a.page.winfo_rooty()+a.page.winfo_height(),(plan.title,part['text'],part.winfo_geometry(),part.winfo_reqheight(),a.page.winfo_height())
                if i==0:
                    yield 'settled mini'
                    grab(a.w,'small-team')
            log('PASS compact desktop winter details',len(winter.PLANS))
            a.scope('',False)
            a.show(1)
            yield 'settled'
            grab(a.w,'small')
            a.show(0)
            yield 'small-form'
            yield 'settled'
            assert all(e.winfo_ismapped() and e.winfo_width()>65 for k,e in a.fields)
            grab(a.w,'small-item')
            vision.ocr=lambda im:['角斗士的归宿','死之羽','攻击力','311','+20','暴击率+3.1%','防御力+10.2%','暴击伤害+27.2%','元素充能效率+5.8%','八重神子已装备']
        a.fields[0][1].delete(0,'end');a.fields[0][1].insert(0,'9999')
        a.analyse(True)
        assert relic.errors(a.item)
        log('PASS desktop cost, roster save, party, screenshot import, manual correction guard')
        # Tk may activate the transparent desktop test form on deiconify.
        # Simulate leaving that form BEFORE claiming that the game is foreground.
        # Never take focus from an external window.
        front=shot.user.GetForegroundWindow()
        if front in (gameview.hwnd(a.w),gameview.hwnd(star.atlas.w),gameview.hwnd(pet.panel),own):
            shot.user.SetForegroundWindow(h)
            yield 'switch to fixture'
        assert shot.user.GetForegroundWindow() not in (gameview.hwnd(a.w),own)
        shot.game=lambda x:x==h
        shot.target=lambda:h
        def fixture(handle):
            assert handle==h
            with Image.open(cases/'case0.img') as im:return im.convert('RGB'),'fixture'
        shot.capture=fixture
        focused=shot.user.GetForegroundWindow()
        g.sync()
        assert shot.user.GetForegroundWindow()!=own
        log('PASS foreground retained at entry',focused==shot.user.GetForegroundWindow())
        assert a.w.state()=='withdrawn'
        g.chat.keys.bound={i:(label,action) for i,_,_,label,action,_ in shortcuts.BINDINGS}
        g.chat.keys.game=True
        if mock:
            from unittest.mock import patch
            import wish_sync,test_wish_sync
            with patch.object(wish_sync,'paste',test_wish_sync.demo_grant),patch.object(wish_sync,'request',lambda grant,code,page,cursor:test_wish_sync.fake_rows()[:5] if code=='301' and page==1 else []):
                g.chat.key_event(0x518)
                click(371,257+g.chat.card_extra)
                yield 'open game wishes'
                assert g.advice==10
                grab(g.w,'wish-game')
                click(203,365)
                for _ in range(35):
                    yield 'sync in game'
                    if desk.sync_view!='running':break
                assert desk.sync_view=='preview',desk.sync_text
                grab(g.w,'wish-confirm')
                click(302,363)
                assert not desk.sync_view and g.advice==10
                import wish_screen
                click(326,365)
                yield 'screen history'
                assert desk.screen
                with patch.object(shot,'capture',lambda h:(None,'mock')),patch.object(wish_screen,'read',lambda im:[['2025-01-01 12:10:00','冷刃',3]]):
                    click(345,365)
                    for _ in range(20):
                        yield 'capture history'
                        if desk.screen.pending:break
                    assert desk.screen.pending,desk.screen.msg
                    grab(g.w,'wish-read')
                    click(318,365)
                    yield 'collect history'
                    assert desk.screen.pages
                    click(194,365)
                    yield 'save history'
                    assert wish_screen.SLOT in wishes.load(desk.path)
                    desk.books.pop(wish_screen.SLOT)
                    wishes.save(desk.path,desk.books)
                    desk.account=next(iter(desk.books))
                g.hide()
                log('PASS wish sync from F9, preview and merge')
            import bag_scan,test_bag
            from unittest.mock import patch
            saved_ocr=vision.ocr
            vision.ocr=original_ocr
            prev_book=pet.bag.book
            path=a.file.parent/'fake-bag.json'
            path.unlink(missing_ok=True)
            pet.bag.book=stock.Book(path)
            with patch.object(bag_scan,'GamePort',test_bag.FakePort):
                g.chat.key_event(0x521)
                assert pet.bag.running and g.advice==8
                grab(g.w,'bag-start')
                yield 'automatic bag'
                assert not pet.bag.running and pet.bag.pending and pet.bag.pending.complete,pet.bag.pending
                assert pet.bag.pending.sections=={2:2,4:2}
                assert not path.exists() and len(pet.bag.selected)>72
                grab(g.w,'bag-review')
                click(169,370)
                assert pet.bag.index==1
                n=len(pet.bag.selected)
                click(345,370)
                assert len(stock.Book(path).current['items'])==n and pet.bag.pending is None
                assert shot.user.GetForegroundWindow()!=own
                g.hide()
            pet.bag.book=prev_book
            vision.ocr=saved_ocr
            log('PASS automatic bag scroll, two tabs, manual review, confirmation and focus',n)
        if mock:
            from test_uid import hud
            from pipeline import Frame
            import uid_scan
            previous_read=Frame.read
            previous_scan=uid_scan.capture
            previous_query=showcase.query
            requests=[]
            def local_query(key):
                requests.append(key)
                return showcase.decode(test_companion.sample_panel(),key)
            showcase.query=local_query
            Frame.read=classmethod(lambda cls,h,path,sample:cls(hud(1920,1080),'uid-test',True))
            desk.profile=None;desk.key.set('');desk.refresh.clear()
            try:
                shot.user.SendMessageW(own,0x312,0x51f,0x550003)
                yield 'uid-hotkey'
                assert g.advice==7 and desk.stage=='confirm' and desk.key.get()=='100000000',(g.advice,desk.stage)
                assert not requests and a.w.state()=='withdrawn' and shot.user.GetForegroundWindow()!=own
                assert '100000000' not in g.chat.keys.summary()
                grab(g.w,'uid-confirm')
                click(302,345)
                for _ in range(8):
                    yield 'uid-results'
                    if desk.stage=='results':break
                assert desk.stage=='results' and len(requests)==1
                assert shot.user.GetForegroundWindow()!=own
                grab(g.w,'uid-gear')
                if g.sheet_size()[0]>=805:
                    click(310,24)
                    yield 'large panel'
                    assert g.advice==9
                    grab(g.w,'full')
                    click(g.sheet_size()[0]-165,22)
                    assert g.advice==7
                click(347,382)
                assert desk.index==1
                click(222,382)
                assert desk.index==0
                click(379,132)
                assert g.advice==0 and a.item['slot']=='生之花'
                expected=relic.review(a.item,a.hero)['score']
                assert expected in [g.c.itemcget(i,'text') for i in g.c.find_all() if g.c.type(i)=='text']
                click(77,381)
                assert g.advice==7 and desk.stage=='results'
                uid_scan.capture=lambda h:None
                g.chat.key_event(0x51f)
                yield 'uid blank'
                assert desk.stage=='retry' and len(requests)==1
                uid_scan.capture=lambda h:'100000001'
                g.chat.key_event(0x51f)
                g.begin(h);g.complete(h,'切换寻宝')
                yield 'uid cancel'
                assert g.advice is None and desk.key.get()=='100000000'
                log('PASS Ctrl+Alt+U actual OCR, confirmation, focus, hero switch, rating, back, failure and cancellation')
            finally:
                Frame.read=previous_read
                uid_scan.capture=previous_scan
                showcase.query=previous_query
        shot.user.SendMessageW(own,0x312,0x51d,0x760000)
        yield 'f7'
        assert g.advice==0 and a.hero=='八重神子',(g.advice,g.items,a.item,a.error)
        assert relic.review(a.item,a.hero)['cv']=='33.4'
        assert shot.user.GetWindowLongW(own,-20)&gameview.NOACT and shot.user.GetForegroundWindow()!=own,(hex(shot.user.GetWindowLongW(own,-20)),shot.user.GetForegroundWindow(),own)
        grab(g.w,'card')
        click(188,67)
        yield 'tab'
        assert g.advice==1
        grab(g.w,'gear')
        click(376,67)
        yield 'tab'
        assert g.advice==3
        grab(g.w,'mats')
        click(259,68)
        yield 'tab'
        assert g.advice==2
        grab(g.w,'party')
        click(198,381)
        yield 'tab'
        assert g.advice==6
        grab(g.w,'picker')
        if mock:
            click(374,63)
            yield 'winter picker'
            assert a.pick_winter
            grab(g.w,'winter-picker')
            click(64,101)
            yield 'select featured'
            assert a.game_winter and g.advice==2 and a.hero in winter.members('至冬')
            click(198,381)
            yield 'reset picker'
        click(164,95)
        yield 'tab'
        assert g.advice==2 and a.hero=='那维莱特'
        g.chat.key_event(0x518)
        if mock and (cases/'question.wav').exists():
            v.review.set(True)
            g.chat.key_event(0x520)
            yield 'voice game'
            assert v.state=='record' and v.game and g.chat.visible and not g.chat.typing
            grab(g.w,'record-game')
            g.chat.key_event(0x520)
            for i in range(16):
                yield 'voice typing'
                if not v.state:break
            assert '3加2' in g.chat.entry.get() and shot.user.GetForegroundWindow()!=own
            g.chat.entry.delete(0,'end');g.chat.placeholder()
            v.review.set(False)
            original=pet.advisor.reply
            pet.advisor.reply=lambda *args:'等于 5。'
            click(271,334+g.chat.card_extra)
            yield 'voice mic'
            assert v.state=='record'
            click(271,334+g.chat.card_extra)
            for i in range(16):
                yield 'voice direct'
                if not v.state and not pet.active:break
            assert '3加2' in pet.question and '5' in pet.answer and g.chat.visible and not g.chat.typing
            pet.advisor.reply=original
            log('PASS game voice shortcut, review, button, direct reply, focus')
        assert g.chat.visible and pet.ask('胡桃怎么配队',True)
        yield 'chat'
        assert '行秋' in pet.answer,pet.answer
        grab(g.w,'chat')
        if mock:
            assert pet.ask('没有奥黛塔，薇斯纳怎么组星扩散',True)
            yield 'winter chat'
            assert '薇斯纳' in pet.answer and '奥黛塔' not in pet.answer and '星扩散' in pet.answer,pet.answer
            assert '星超导' in a.reply('至冬配队','解谜点',True)
            assert not a.reply('至冬地图宝箱在哪','',True)
            log('PASS F9 winter offline query, exclusions, map question guard')
        g.chat.back()
        assert g.advice==2 and not g.chat.visible
        log('PASS F7 window message, panel, CV, switch tabs and hero, F9 offline guide and return')
        old=vision.ocr
        vision.ocr=lambda im:['元素精通','火元素 / 胡桃','等级']
        g.chat.key_event(0x51e)
        yield 'alt'
        assert g.advice==1 and not a.item and a.hero=='胡桃'
        vision.ocr=lambda im:['无关画面']
        g.chat.key_event(0x51d)
        yield 'blank'
        assert g.advice==4 and not g.has_result
        g.chat.key_event(0x51d)
        g.begin(h)
        g.complete(h,'测试寻宝结果')
        yield 'cancel'
        assert g.advice is None and g.items[0][1]=='测试寻宝结果'
        vision.ocr=old
        g.chat.keys.bound.clear()
        log('PASS Ctrl+Alt+R, character, no results, stale scan discarded on F8')
        if mock:
            import growth
            from itertools import combinations
            count=0
            clashes=[]
            for hero in growth.ORDER:
                a.hero=hero
                for tab in (1,2,3):
                    for idx in range(max(1,len(growth.teams([hero]))) if tab==2 else 1):
                        a.game_idx=idx
                        a.present(tab)
                        count+=1
                        labels=[(g.c.bbox(i),g.c.itemcget(i,'text')) for i in g.c.find_all() if g.c.type(i)=='text']
                        for (x,y,u,v),content in labels:
                            if content and (x<9 or u>445 or y<3 or v>407):clashes.append((hero,tab,'edge',content))
                        for ((x,y,u,v),one),((l,t,q,b),two) in combinations(labels,2):
                            if not one or not two:continue
                            if min(u,q)-max(x,l)>3 and min(v,b)-max(y,t)>2:
                                clashes.append((hero,tab,one,two))
                if count%45==0:yield 'layout'
            assert not clashes,(len(clashes),clashes[:6])
            log('PASS all hero and team layouts',count)
            a.owned=set()
            a.hero='安娜丝塔夏';a.game_idx=0
            a.present(2)
            yield 'check'
            grab(g.w,'winter-hud')
            click(76,380)
            yield 'abyss'
            assert a.live_list
            assert len(g.c.pictures)==17
            grab(g.w,'game-db')
            click(341,378)
            yield 'next'
            assert a.live_idx==1
            click(76,380)
            yield 'recover'
            assert not a.live_list
            log('PASS abyss database, encyclopedia, in-game pagination and return')
            click(320,108)
            yield 'notes'
            assert a.game_notes
            grab(g.w,'winter-detail')
            click(345,379)
            yield 'advance'
            assert a.game_idx==1 and not a.game_notes
            from itertools import product
            tested=0
            for plan in winter.PLANS:
                for names in product(*plan.slots):
                    a.hero=names[0];a.owned=set(names)
                    a.game_idx=next(i for i,t in enumerate(growth.teams([a.hero],a.owned)) if t.title==plan.title)
                    for a.game_notes in (True,False):
                        a.present(2)
                        labels=[(g.c.bbox(i),g.c.itemcget(i,'text')) for i in g.c.find_all() if g.c.type(i)=='text']
                        for (x,y,u,v),content in labels:
                            if content and (x<9 or u>445 or y<3 or v>407 or (y<350 and v>353)):clashes.append((plan.title,'edge',content))
                        for ((x,y,u,v),one),((l,t,q,b),two) in combinations(labels,2):
                            if one and two and min(u,q)-max(x,l)>3 and min(v,b)-max(y,t)>2:
                                clashes.append((plan.title,one,two))
                        tested+=1
            assert not clashes,(len(clashes),clashes[:6])
            log('PASS winter rotation and equipment cards for every substitution',tested)
        log('PASS ALL')
    tasks=flow()
    def advance():
        try:stage=next(tasks)
        except StopIteration:
            pet.quit()
            return
        start=time.monotonic()
        def poll():
            assert time.monotonic()-start<40,stage
            if a.busy or pet.active:r.after(95,poll)
            else:r.after(120,advance)
        r.after(230,poll)
    r.after(250,advance)
