"""Offline picture widgets. Keep active photos alive independently of the bounded cache."""
from functools import lru_cache
from pathlib import Path
import io,json,zipfile,tkinter as tk
from PIL import Image,ImageTk
import daylight as ui

SLOTS=('生之花','死之羽','时之沙','空之杯','理之冠')
try:
    archive=zipfile.ZipFile(Path(__file__).with_name('catalog.pack'))
    INDEX=json.loads(archive.read('index.json'))
except (OSError,KeyError,ValueError,zipfile.BadZipFile):
    INDEX={}

def resolve(key):
    if key.endswith('旅行者'):key='旅行者'
    if key in INDEX:return key
    for slot in ('生之花','理之冠'):
        if key+'/'+slot in INDEX:return key+'/'+slot
    return ''

@lru_cache(480)
def thumb(key,size):
    if not key:return None
    try:
        with Image.open(io.BytesIO(archive.read(INDEX[key][0]))) as im:
            img=im.convert('RGBA')
            img.thumbnail((size,size),Image.Resampling.LANCZOS)
            return img
    except (OSError,KeyError,ValueError,zipfile.BadZipFile):return None

@lru_cache(480)
def photo(root,key,size):
    im=thumb(key,size)
    return ImageTk.PhotoImage(im,master=root) if im is not None else None

def get(widget,key,size):
    return photo(widget._root(),resolve(key),size)

def draw(c,x,y,key,size,anchor='center'):
    im=get(c,key,size)
    if not im:return None
    if not hasattr(c,'pictures'):c.pictures=[]
    c.pictures.append(im)
    return c.create_image(x,y,image=im,anchor=anchor)

def inline(t,key,size):
    im=get(t,key,size)
    if im:
        t.pictures.append(im)
        t.image_create('end',image=im,padx=3,align='center')

def icon(p,key,size,command=None):
    im=get(p,key,size)
    if not im:return
    w=tk.Label(p,image=im,bg=p['bg'],bd=0,highlightthickness=0)
    w.image=im
    if command:
        w.configure(cursor='hand2')
        w.bind('<Button-1>',lambda e:command())
    return w

def party_tile(panel,name,element,state,role,view):
    """Stack a larger portrait above the name, or fit it alongside on compact screens."""
    c=tk.Canvas(panel,bg=ui.PAPER,height=96,width=1,highlightthickness=0,bd=0,takefocus=1,cursor='hand2')
    c.pack(fill='x')
    def paint(e=None):
        w=c.winfo_width();h=c.winfo_height()
        if w<60:return
        c.delete('all');c.pictures=[]
        accent=ui.ELEMENTS[element]
        wash=ui.WASH[element]
        ui.box(c,1,1,w-2,h-2,wash,14,accent if c.focus_get()==c else '')
        if h>=130:
            d=h-52
            c.create_oval(w/2-d/2,6,w/2+d/2,6+d,outline='',fill=ui.PAPER)
            draw(c,w/2,h-46,name,d,'s')
            ui.box(c,2,h-47,w-4,45,wash,8)
            c.create_text(w/2,h-34,text=name,font=ui.font(16,True),fill=ui.INK)
            c.create_text(w/2,h-13,text=role,font=ui.font(12),fill=accent)
            c.create_text(18,18,text=element,font=ui.font(13,True),fill=accent)
            if state:c.create_text(w-9,18,text=state,font=ui.font(12),fill=ui.WARN if state=='缺少' else ui.TEAL,anchor='e')
        else:
            d=min(85,w-83)
            c.create_oval(4,h/2-d/2,4+d,h/2+d/2,outline='',fill=ui.PAPER)
            draw(c,4+d/2,h/2,name,d)
            x=d+8
            c.create_text(x,20,text=element+'  '+state,anchor='w',font=ui.font(12),fill=ui.WARN if state=='缺少' else accent)
            c.create_text(x,44,text=name,font=ui.font(13,True),fill=ui.INK,anchor='w')
            c.create_text(x,68,text=role,font=ui.font(12),fill=accent,anchor='w')
    for event in ('<Configure>','<FocusIn>','<FocusOut>'):c.bind(event,paint)
    for event in ('<ButtonRelease-1>','<Return>','<space>'):c.bind(event,lambda e:view())
    return c

def party_height(container,widgets):
    def apply(height):
        h=158 if height>=524 else 135 if height>=475 else 94
        for c in widgets:
            if c.winfo_exists() and int(c['height'])!=h:c.configure(height=h)
    apply(container.master.winfo_height()-20)
    container.bind('<Configure>',lambda event:apply(event.height),add='+')

def roster_strip(parent,names,size):
    strip=Image.new('RGBA',((size+3)*len(names),size))
    for j,name in enumerate(names):
        pic=thumb(resolve(name),size)
        if pic is not None:strip.alpha_composite(pic,(j*(size+3),0))
    return ImageTk.PhotoImage(strip,master=parent)

def table_icons(grid,advisor):
    """Render just the visible sides of the 4,000+ row table, including after filtering."""
    visible={}
    def repaint():
        grid.pending_icons=None
        ids={grid.identify_row(y) for y in range(0,grid.winfo_height(),14)}
        ids.discard('')
        for old in visible.keys()-ids:
            if grid.exists(old):grid.item(old,image='')
            del visible[old]
        for iid in ids:
            group=advisor.archive_rows[int(iid)].names
            if iid not in visible or visible[iid][0]!=group:
                visible[iid]=(group,roster_strip(grid,group,33))
            grid.item(iid,image=visible[iid][1])
    grid.pending_icons=None
    def schedule(*args):
        if grid.pending_icons is None:grid.pending_icons=grid.after_idle(repaint)
    def clear(e):
        if grid.pending_icons is not None:grid.after_cancel(grid.pending_icons)
        visible.clear()
    grid.bind('<Configure>',schedule,add='+')
    grid.bind('<Destroy>',clear,add='+')
    grid.refresh_icons=schedule
    grid.visible_icons=visible
    return schedule

