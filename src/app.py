import os, tkinter as tk
from tkinter import filedialog,messagebox
from pathlib import Path
from core import Library

base=Path(__file__).resolve().parent
folder=Path(os.environ['LOCALAPPDATA'])/'QuestLantern'
folder.mkdir(exist_ok=True)
lib=Library(folder/'guides.db')
if not lib.db.execute('SELECT 1 FROM guides LIMIT 1').fetchone(): lib.load(base/'demo.json')
import sys
if not lib.db.execute("SELECT 1 FROM guides WHERE id='dragonspine-1'").fetchone(): lib.load(base/'snow.json')
root=tk.Tk() if __name__=='__main__' else tk.Toplevel()
if __name__!='__main__':
    root.withdraw()
    root.protocol('WM_DELETE_WINDOW',root.withdraw)
root.title('旅途手记 · 离线解谜助手')
root.geometry('640x775')
import daylight as ui
bg=ui.BG
gold=ui.TEAL
ink=ui.INK
panel=ui.PAPER
root.configure(bg=bg)
root.option_add('*Font','{Microsoft YaHei UI} 11')
def label(parent,text,color=ink,size=11):
    w=tk.Label(parent,text=text,bg=bg,fg=color,font=('Microsoft YaHei UI',size))
    w.pack(anchor='w',pady=4)
    return w
def button(parent,text,fn,accent=False):
    w=ui.Action(parent,text,fn,'sun' if accent else 'ghost')
    w.pack(side='left',padx=(0,8))
    return w
def line():
    w=tk.Frame(root,bg=bg)
    w.pack(fill='x',padx=24,pady=6)
    return w
def clear(*_):
    lib.reset()
    results.delete(0,'end')
    status.config(text='输入任务名，或试试「回廊灯阵」')
    render()
def render():
    value=lib.card()
    title.config(text=['等待选择','01   观察方向','02   下一步','03   完整解法'][lib.level])
    body.config(state='normal')
    body.delete('1.0','end')
    body.insert('end',value or '选择一条记录后，先给你一点方向。')
    body.config(state='disabled')
    more.config(state='normal' if lib.level==1 else 'disabled')
    full.config(state='normal' if lib.level in (1,2) else 'disabled')
def search(*_):
    clear()
    status.config(text=lib.search(*(v.get() for v in fields)))
    for _,s in lib.options.values(): results.insert('end',s)
    if lib.current: results.selection_set(0)
    render()
def select(*_):
    if results.curselection():
        lib.choose(list(lib.options)[results.curselection()[0]])
        render()
def advance():
    lib.action('next')
    render()
def answer():
    if messagebox.askyesno('查看解法','将显示所有步骤，确定继续吗？'):
        lib.action('confirm_full')
        render()
def add():
    path=filedialog.askopenfilename(filetypes=[('攻略 JSON','*.json')])
    if path:
        try: n=lib.load(path)
        except Exception as e:
            messagebox.showerror('未导入',str(e))
            return
        clear()
        status.config(text=f'已更新 {n} 条记录，请重新查询')
head=line()
label(head,'✦  旅途手记',gold,20)
label(head,'雪山攻略据历史资料整理，请核对游戏版本 · demo 为虚构题', ui.DIM,10)
fields=[]
for name in ['任务名','当前目标（选填）','地区（选填）']:
    row=line()
    tk.Label(row,text=name,bg=bg,fg=ink,width=15,anchor='w').pack(side='left')
    v=tk.StringVar()
    fields.append(v)
    e=tk.Entry(row,textvariable=v,bg=panel,fg=ink,insertbackground=gold,relief='flat')
    e.pack(fill='x',ipady=5)
    e.bind('<Return>',search)
    v.trace_add('write',clear)
bar=line()
button(bar,'查询攻略',search,True)
button(bar,'导入 JSON',add)
pin=tk.BooleanVar()
tk.Checkbutton(bar,text='置顶',variable=pin,bg=bg,fg=ink,selectcolor=panel,command=lambda:root.attributes('-topmost',pin.get())).pack(side='right')
status=label(line(),' ',gold,10)
results=tk.Listbox(root,height=4,bg=panel,fg=ink,selectbackground=ui.MINT,selectforeground=ui.TEAL,relief='flat',exportselection=False)
results.pack(fill='x',padx=24)
results.bind('<<ListboxSelect>>',select)
title=label(line(),' ',gold,13)
bar=tk.Frame(root,bg=bg)
bar.pack(side='bottom',fill='x',padx=24,pady=16)
more=button(bar,'再提示一步',advance,True)
full=button(bar,'看完整解法',answer)
button(bar,'收起',clear)
body=tk.Text(root,bg=panel,padx=12,pady=10,fg=ink,wrap='char',relief='flat',spacing2=5)
body.pack(fill='both',expand=True,padx=24)
fields[0].set('山中之物')
search()
if __name__=='__main__': root.mainloop()

