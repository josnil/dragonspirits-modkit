"""Column menus shared by the game catalog and move/talent picker."""
import tkinter as tk
from tkinter import ttk,messagebox
from project import catalog,KINDS

class Columns:
    def __init__(self,grid,refresh):
        self.grid=grid
        self.refresh=refresh
        self.context=None
        self.clear(False)
    def clear(self,update=True):
        self.filters={}
        self.order=[]
        if update:self.refresh()
    def apply(self,context,rows,titles):
        if context!=self.context:
            self.context=context
            self.clear(False)
        self.rows=rows
        self.titles=titles
        for c in self.grid['columns']:
            tag=next((('↓' if rev else '↑')+str(i) for i,(col,rev) in enumerate(self.order,1) if col==c),'')
            self.grid.heading(c,text=titles[c]+tag+(' ◆' if c in self.filters else ' ▾'),command=lambda c=c:self.menu(c))
        result=[r for r in rows if self.matches(r)]
        for col,rev in reversed(self.order):
            result.sort(key=lambda r:self.key(str(r.get(col,''))),reverse=rev)
        return result
    def key(self,v):
        return (0,int(v)) if v.isdecimal() and len(v)<12 else (1,v.casefold())
    def matches(self,row,skip=None):
        return all(c==skip or str(row.get(c,'')) in allowed for c,allowed in self.filters.items())
    def menu(self,col):
        win=tk.Toplevel(self.grid)
        win.title(self.titles[col]+' · 排序和筛选')
        win.transient(self.grid.winfo_toplevel())
        win.grab_set()
        win.geometry('410x465')
        def finish():
            win.destroy()
            self.refresh()
        def sort(rev):
            self.order=[pair for pair in self.order if pair[0]!=col]
            if rev is not None:self.order.append((col,rev))
            finish()
        bar=ttk.Frame(win,padding=8)
        bar.pack(fill='x')
        for name,v in [('升序',False),('降序',True),('移除此列排序',None)]:
            ttk.Button(bar,text=name,command=lambda v=v:sort(v)).pack(side='left',padx=2)
        ttk.Label(win,text='排序按添加顺序优先。勾选可多选，支持跨列组合。').pack()
        q=tk.StringVar()
        ttk.Entry(win,textvariable=q).pack(fill='x',padx=10,pady=5)
        vals=sorted({str(r.get(col,'')) for r in self.rows if self.matches(r,col)},key=self.key)
        chosen=set(self.filters.get(col,vals))
        shown=[]
        opts=ttk.Frame(win)
        opts.pack(side='bottom',pady=8)
        box=tk.Listbox(win,exportselection=False,bd=0,activestyle='none')
        sb=ttk.Scrollbar(win,command=box.yview)
        sb.pack(side='right',fill='y')
        box.configure(yscrollcommand=sb.set)
        box.pack(fill='both',expand=True,padx=8)
        def show(*a):
            shown[:]=[v for v in vals if q.get().casefold() in v.casefold()]
            box.delete(0,'end')
            for v in shown:box.insert('end',('☑  ' if v in chosen else '☐  ')+(v or '空白'))
        def toggle(e):
            if shown:
                index=box.nearest(e.y)
                pos=box.yview()[0]
                chosen.symmetric_difference_update({shown[index]})
                show()
                box.yview_moveto(pos)
            return 'break'
        def apply(clear=False):
            if clear:self.filters.pop(col,None)
            else:self.filters[col]=chosen.intersection(shown)
            finish()
        for name,fn in [('全选',lambda:(chosen.update(shown),show())),('全不选',lambda:(chosen.clear(),show())),('清除此列筛选',lambda:apply(True)),('应用',apply)]:
            ttk.Button(opts,text=name,command=fn).pack(side='left',padx=2)
        q.trace_add('write',show)
        box.bind('<Button-1>',toggle)
        show()
        return win

def choices(app,k):
    rows={str(i):dict(r,source='原作') for i,r in catalog(k).items()}
    for r in app.p[k]:
        rows['@'+str(r['id'])]=dict(r,source='当前 MOD',type=r.get('element',''),sp_cost=r.get('cost',''))
    import library
    for dep in library.dependencies(app.p):
        for r in dep[k]:
            ref=f"{dep['slug']}:{k}:{r['id']}"
            rows[ref]=dict(r,source=dep['slug'],type=r.get('element',''),sp_cost=r.get('cost',''))
    return rows

def choose(app,k):
    from bestiary import ELEMENT
    rows=choices(app,k)
    w=app.inputs[k]
    picked=[v.strip() for v in w.get().split(',') if v.strip()]
    limit=10 if k=='skills' else 2
    win=tk.Toplevel(app)
    win.title('编辑'+KINDS[k])
    win.geometry(f'{min(1120,app.winfo_screenwidth()-45)}x570')
    win.transient(app)
    win.grab_set()
    header=ttk.Frame(win,padding=9)
    header.pack(fill='x')
    ttk.Label(header,text='搜索名称或说明').pack(side='left')
    query=tk.StringVar()
    ttk.Entry(header,textvariable=query,width=24).pack(side='left',padx=8)
    ttk.Label(header,text='点表头筛选。双击添加，满员时先选中右侧要替换的一项。').pack(side='left')
    info=tk.StringVar()
    ttk.Label(win,textvariable=info,wraplength=800,padding=9).pack(side='bottom',fill='x')
    actions=ttk.Frame(win)
    actions.pack(side='bottom',pady=8)
    side=ttk.Frame(win,padding=8)
    side.pack(side='right',fill='y')
    count=ttk.Label(side)
    count.pack()
    current=tk.Listbox(side,exportselection=False,width=25,bd=0)
    current.pack(fill='y',expand=True)
    labels={'source':'来源','name':'名称','type':'属性','category':'类别','power':'威力','sp_cost':'SP','desc':'说明'}
    if k=='talents':labels={c:labels[c] for c in ('source','name','desc')}
    table=ttk.Treeview(win,show='headings',columns=list(labels),selectmode='browse')
    for c in labels:table.column(c,width={'name':130,'desc':330}.get(c,80),minwidth=56)
    sb=ttk.Scrollbar(win,command=table.yview)
    sb.pack(side='right',fill='y')
    table.configure(yscrollcommand=sb.set)
    table.pack(fill='both',expand=True,padx=6)
    for key,r in rows.items():
        r['ref']=key
        r['type']=ELEMENT.get(r.get('type'),'')
        r['category']={'1':'物理','2':'魔法','3':'辅助'}.get(r.get('category'),r.get('category',''))
    def refresh(*a):
        table.delete(*table.get_children())
        found=[r for r in rows.values() if all(q in ' '.join(str(r.get(c,'')) for c in labels).lower() for q in query.get().lower().split())]
        for r in cols.apply(k,found,labels):
            table.insert('','end',iid=r['ref'],values=[r.get(c,'') for c in labels])
    cols=Columns(table,refresh)
    ttk.Button(header,text='重置',command=lambda:(query.set(''),cols.clear())).pack(side='right')
    def update(index=None):
        current.delete(0,'end')
        for i,key in enumerate(picked):
            prefix=('出战' if i<4 else '候补') if k=='skills' else ('15级','20级')[min(i,1)]
            current.insert('end',f" {i+1}   {prefix}   {rows.get(key,{}).get('name','未知')}")
        count.config(text=f'已选 {len(picked)} / {limit}')
        if index is not None and 0<=index<len(picked):current.selection_set(index)
    def adjust(action):
        sel=current.curselection()
        i=sel[0] if sel else None
        if action=='add':
            if not table.selection():return
            key=table.selection()[0]
            if key in picked:return update(picked.index(key))
            if len(picked)<limit:picked.append(key)
            elif i is not None:picked[i]=key
            else:return info.set('已满，请先在右侧点选要替换的位置。')
        elif i is None:return
        elif action=='remove':picked.pop(i)
        elif 0<=i+action<len(picked):
            picked[i],picked[i+action]=picked[i+action],picked[i]
            i+=action
        update(i)
    def save():
        if len(picked)!=limit:return info.set(f'需要选择 {limit} 项。')
        w.var.set(', '.join(picked))
        win.destroy()
    for title,fn in [('加入 / 替换',lambda:adjust('add')),('移除',lambda:adjust('remove')),('上移',lambda:adjust(-1)),('下移',lambda:adjust(1)),('应用',save)]:
        ttk.Button(actions,text=title,command=fn).pack(side='left',padx=5)
    table.bind('<Double-1>',lambda e:adjust('add') if table.identify_row(e.y) else None)
    table.bind('<<TreeviewSelect>>',lambda e:info.set(rows[table.selection()[0]]['desc']) if table.selection() else None)
    current.bind('<Double-1>',lambda e:adjust('remove'))
    query.trace_add('write',refresh)
    update()
    refresh()
    return win
