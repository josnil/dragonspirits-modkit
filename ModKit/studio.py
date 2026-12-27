"""Workshop dialogs. Only the manager operates directly on installed projects."""
import copy,json,tkinter as tk
from pathlib import Path
from tkinter import ttk,messagebox,filedialog,simpledialog
import combat,library,packages,project as ds,proposals

def run(w,fn):
    try:return fn()
    except Exception as e:messagebox.showerror('请检查输入',str(e),parent=w)

def strip(w):
    f=ttk.Frame(w)
    f.pack(fill='x',pady=4)
    return f

def btn(f,label,fn,primary=False):
    b=ttk.Button(f,text=label,command=lambda:run(f,fn),style='Accent.TButton' if primary else 'TButton')
    b.pack(side='left',padx=3)
    return b

def window(app,title,hint):
    app.commit()
    win=tk.Toplevel(app)
    win.title('龙魂工坊   /   '+title)
    win.transient(app)
    win.grab_set()
    w=ttk.Frame(win,padding=14)
    w.pack(fill='both',expand=True)
    ttk.Label(w,text=title,style='Hero.TLabel').pack(anchor='w')
    ttk.Label(w,text=hint,style='Tip.TLabel',wraplength=750).pack(anchor='w',pady=7)
    return w

def table(w,labels,h=8):
    box=ttk.Frame(w)
    box.pack(fill='both',expand=True)
    tv=ttk.Treeview(box,columns=list(labels),show='headings',selectmode='browse',height=h)
    for k,label in labels.items():
        tv.heading(k,text=label)
        tv.column(k,width=max(76,740//len(labels)),anchor='center')
    scroll=ttk.Scrollbar(box,command=tv.yview)
    scroll.pack(side='right',fill='y')
    tv.config(yscrollcommand=scroll.set)
    tv.pack(fill='both',expand=True)
    return tv

def selected(tv):
    ds.check(tv.selection(),'请先选择列表中的一项')
    return tv.selection()[0]

def output(w,height=8):
    t=tk.Text(w,width=80,height=height,wrap='word',bg='#172d41',fg='#eaf8f7',relief='flat',padx=10,pady=8)
    t.pack(fill='both',expand=True,pady=4)
    def show(text):
        t.config(state='normal')
        t.delete('1.0','end')
        t.insert('1.0',text)
        t.config(state='disabled')
    return show

def manager(app):
    app.commit()
    if app.p!=app.before and (app.rev or ds.projects() or len(app.past)>1):
        if not messagebox.askokcancel('管理已安装项目','当前项目尚未保存。先保存再管理吗？',parent=app) or not app.write():return
    w=window(app,'MOD 管理器','启停会切换独立存档目录。先启用依赖，再启用使用它的 MOD。导入前请退出游戏，导入后检查依赖及代码草稿。')
    tv=table(w,dict(slug='命名空间',title='标题',version='版本',slot='槽位',status='状态',dep='依赖数',issues='检查'))
    show=output(w,6)
    def refresh(key):
        nonlocal report
        report=library.report()
        tv.delete(*tv.get_children())
        for r in ds.projects():
            n=r['slug']
            tv.insert('', 'end',iid=n,values=(n,r.get('title','读取失败'),r.get('version','—'),r.get('slot','—'),
                '启用' if r.get('enabled') else '停用',len(r.get('dependencies',{})),'需处理' if n in report['problems'] else '通过'))
        if tv.exists(key):
            tv.selection_set(key)
            tv.see(key)
        app.list_projects()
    def detail(e=None):
        if not tv.selection():return
        n=selected(tv)
        text='加载顺序    '+' → '.join(report['order'])+'\n存档目录    '+report['profile']
        if n in report['problems']:text+='\n'+'\n'.join(report['problems'][n])
        try:
            p,_=ds.read(n)
            text+='\n依赖    '+'   '.join(f'{k} ≥ {v}' for k,v in p['dependencies'].items())+'\n互斥    '+'、'.join(p['conflicts'])
        except Exception:pass
        show(text)
    def toggle():
        n=selected(tv)
        p,rev=ds.read(n)
        p['enabled']=not p['enabled']
        profile=library.guard(p)['profile']
        if not messagebox.askokcancel('确认切换',('启用 ' if p['enabled'] else '停用 ')+n+'\n重启后存档目录为 '+profile,parent=w):return
        ds.save(p,rev)
        if app.p['slug']==n:app.open_project(n)
        refresh(n)
    def edit():
        n=selected(tv)
        w.winfo_toplevel().destroy()
        app.open_project(n)
    def export():
        n=selected(tv)
        path=filedialog.asksaveasfilename(parent=w,initialfile=n+'.dsmod',defaultextension='.dsmod',filetypes=[('龙魂 MOD','*.dsmod')])
        if not path:return
        ds.check(path.lower().endswith('.dsmod'),'请保存为 .dsmod')
        code=messagebox.askyesnocancel('导出代码','附带本地 Ruby 函数体吗？包含已停用的代码，接收者必须重新审核。选择否仅导出数据和自绘图。',parent=w)
        if code is None:return
        r=packages.export(n,Path(path),code)
        show('已导出 '+path+'\nSHA-256   '+r['sha256'])
    def install():
        file=filedialog.askopenfilename(parent=w,filetypes=[('龙魂 MOD','*.dsmod')])
        if not file:return
        path=Path(file)
        r=packages.unpack(path)
        n=r['slug']
        ds.check(not r['blocked'],'\n'.join(r['blocked']))
        summary=('升级' if r['upgrade'] else '新增并停用')+f"   {r['title']}  /  {n}   v{r['version']}\n槽位 {r['original_slot']} → {r['slot']}    自绘图 {r['assets']}    待审草稿 {len(r['drafts'])}\n"
        summary+='\n'.join(r['diagnostics']['problems'].get(n,[]))
        if not messagebox.askokcancel('导入预览',summary+'\n只安装可信来源的包。升级会保留原有本地脚本。',parent=w):return
        packages.unpack(path,r['sha256'],r['revision'],True,r['slot'])
        if app.p['slug']==n or not app.rev:app.open_project(n)
        refresh(n)
    f=strip(w)
    for name,fn in [('启用 / 停用',toggle),('打开编辑',edit),('导入包',install),('导出包',export),('重新检查',lambda:refresh(app.p['slug']))]:
        btn(f,name,fn,name=='启用 / 停用')
    report={}
    tv.bind('<<TreeviewSelect>>',detail)
    tv.bind('<Double-1>',lambda e:run(w,edit))
    refresh(app.p['slug'])
    return w

def metadata(app):
    w=window(app,'版本与依赖   /   '+app.p['slug'],'每行写一个依赖和最低版本，如 tidepool 1.0.0。互斥项目用空格分隔。引用示例为 tidepool:skills:1。')
    v=ttk.Entry(strip(w))
    v.insert(0,app.p['version'])
    ttk.Label(v.master,text='本包版本    ').pack(side='left')
    v.pack(side='left')
    ttk.Label(w,text='依赖项目    最低版本').pack(anchor='w')
    deps=tk.Text(w,width=68,height=7)
    deps.insert('1.0','\n'.join(k+' '+value for k,value in app.p['dependencies'].items()))
    deps.pack()
    ttk.Label(w,text='互斥项目').pack(anchor='w')
    bad=ttk.Entry(w)
    bad.insert(0,' '.join(app.p['conflicts']))
    bad.pack(fill='x')
    def apply():
        rows=[s.split() for s in deps.get('1.0','end').splitlines() if s.strip()]
        ds.check(all(len(x)==2 for x in rows) and len(dict(rows))==len(rows),'依赖格式错误或代号重复')
        p=dict(app.p,version=v.get().strip(),dependencies=dict(rows),conflicts=bad.get().split())
        library.meta(p)
        apply_project(app,w,p)
    btn(strip(w),'应用到项目',apply,True)
    return w

def mark(app):
    if app.p!=app.past[-1]:
        app.past.append(copy.deepcopy(app.p))
        app.past=app.past[-32:]
        app.future.clear()

def show_project(app,p):
    item=app.current
    k,_,idx=item.partition(':')
    if idx and int(idx)>=len(p[k]):item=k
    app.p=p
    app.refresh(item)

def apply_project(app,w,p):
    w.winfo_toplevel().destroy()
    show_project(app,p)
    mark(app)
    app.notice.set('已应用。按 Ctrl+S 校验并写入项目。')

def history(app,undo):
    app.commit()
    mark(app)
    if undo:
        ds.check(len(app.past)>1,'没有可撤销的修改')
        app.future.append(app.past.pop())
    else:
        ds.check(app.future,'没有可重做的修改')
        app.past.append(app.future.pop())
    show_project(app,copy.deepcopy(app.past[-1]))

def recovery_path(app):
    return ds.ROOT/'ModKit'/'Recovery'/(app.p['slug']+'.json')

def autosave(app):
    try:
        if not app.p or app.grab_current():return
        app.commit()
        mark(app)
        if app.p!=app.before and app.p!=app.last_auto:
            data=json.dumps(dict(revision=app.rev,project=app.p),ensure_ascii=False).encode()
            proposals.put(recovery_path(app),data)
            app.last_auto=copy.deepcopy(app.p)
    except Exception as e:app.notice.set('暂未自动暂存   '+str(e))
    finally:app.after(15000,lambda:autosave(app))

def restore(app):
    app.commit()
    mark(app)
    path=recovery_path(app)
    ds.check(path.is_file(),'此项目没有暂存记录')
    data=json.loads(path.read_bytes())
    p=data['project']
    ds.check(p['slug']==app.p['slug'] and p['slot']==app.p['slot'],'暂存项目身份不匹配')
    msg='暂存基于较早版本，请确认不会覆盖新内容。\n' if data['revision']!=app.rev else ''
    if messagebox.askyesno('恢复暂存',msg+'恢复到编辑器？保存前不会改变游戏。',parent=app):
        p['enabled']=app.p['enabled']
        show_project(app,p)
        mark(app)

def references(app):
    app.commit()
    ds.check(app.kind in ds.KINDS and app.row,'请选中一个具体条目')
    key=f"{app.p['slug']}:{app.kind}:{app.row['id']}"
    hits=library.refs(key,app.p)
    messagebox.showinfo('引用   /   '+key,'\n'.join(x['slug']+'    '+x['source'] for x in hits) or '无数据引用。Ruby 和已有存档需单独检查。',parent=app)

def bulk(app):
    k=app.kind
    ds.check(k in ds.KINDS and app.p[k],'请先选中有条目的分类')
    w=window(app,'批量编辑   /   '+ds.KINDS[k],'按编号匹配。可粘贴表格，第一列编号，其余列按表头填，使用 Tab 分隔。可删去不修改的行或列，应用时整体验证。')
    data=tk.Text(w,height=18,width=92,wrap='none',undo=True)
    sb=ttk.Scrollbar(w,orient='horizontal',command=data.xview)
    data.config(xscrollcommand=sb.set)
    data.pack(expand=True,fill='both')
    sb.pack(fill='x')
    fields={ds.LABELS[key]:key for key,v in app.p[k][0].items() if type(v) in (str,int) and key!='script'}
    data.insert('1.0','\t'.join(fields)+'\n'+'\n'.join('\t'.join(str(r[key]) for key in fields.values()) for r in app.p[k]))
    def apply():
        p=copy.deepcopy(app.p)
        rows=data.get('1.0','end').strip('\n').splitlines()
        names=[fields[n] for n in rows[0].split('\t')]
        ds.check(names[0]=='id' and len(set(names))==len(names),'编号必须在首列，列名不可重复')
        byid={r['id']:r for r in p[k]}
        seen=set()
        for line in rows[1:]:
            parts=line.split('\t')
            num=int(parts[0])
            ds.check(num in byid and num not in seen and len(parts)==len(names),'编号错误、重复或列数不符 '+parts[0])
            seen.add(num)
            for key,v in zip(names,parts):byid[num][key]=int(v) if type(byid[num][key])==int else v
        ds.validate(p)
        if messagebox.askyesno('应用',f'已校验 {len(seen)} 行，写入编辑器？',parent=w):apply_project(app,w,p)
    btn(strip(w),'检查并应用',apply,True)
    return w

def validate_combat(p):
    combat.validate(p,{k:{r['id']:r for r in p[k]} for k in ds.KINDS})

def designer(app,k):
    title={'ai':'战斗 AI','rules':'战斗事件','states':'自定义状态'}[k]
    hint={'ai':'优先级从上到下，招式序号对应当前出战四招。跳过不可用招式。先添加，再应用。',
          'rules':'生命按百分比，行动从 1 起。效果数值填百分比或状态号。技能的受击后指来袭技能，击败指终结技。',
          'states':'每次自身行动后结算生命和持续时间。威力为百分比增减。同号刷新，负回复保留 1 HP。在战斗事件中附加。'}
    w=window(app,title,hint[k]+(' 来源 dragons 龙魂，skills 技能，talents 天赋，relics 加护。' if k=='rules' else ''))
    p=copy.deepcopy(app.p)
    rows=p[k]
    template=combat.TEMPLATES[k]
    labels={key:combat.LABELS[key] for key in template}
    tv=table(w,labels,7)
    controls={}
    def names(key):
        kind='dragons' if key=='dragon' else controls['kind'].get()
        return [str(r['id'])+'  '+r['name'] for r in p[kind]]
    def set_owner(e=None):
        values=names('owner')
        controls['owner'].config(values=values)
        controls['owner'].set(values[0] if values else '')
    form=strip(w)
    for i,(key,label) in enumerate(labels.items()):
        r,c=divmod(i,3)
        ttk.Label(form,text=label).grid(row=r,column=c*2,sticky='e',padx=4)
        if key in combat.OPTIONS or key in ('dragon','owner'):
            v=combat.OPTIONS[key] if key in combat.OPTIONS else names(key)
            control=ttk.Combobox(form,values=v,state='readonly',width=15)
        else:control=ttk.Entry(form,width=17)
        control.grid(row=r,column=c*2+1,padx=4,pady=5)
        controls[key]=control
        if key=='kind':control.bind('<<ComboboxSelected>>',set_owner)
        if key in combat.OPTIONS:control.set(template[key])
    def fill(row):
        for key,c in controls.items():
            val=row[key]
            if key in ('owner','dragon'):
                items=names(key)
                c.config(values=items)
                c.set(next((s for s in items if s.split()[0]==str(val)),items[0] if items else ''))
            elif key in combat.OPTIONS:c.set(val)
            else:
                c.delete(0,'end')
                c.insert(0,str(val))
    def render(i=None):
        tv.delete(*tv.get_children())
        for j,row in enumerate(rows):
            values=[]
            for key in labels:
                v=row[key]
                if key=='kind':v=ds.KINDS[v]
                if key in ('dragon','owner'):
                    v=next((x['name'] for x in p[row.get('kind','dragons')] if x['id']==v),str(v))
                values.append(v)
            tv.insert('','end',iid=str(j),values=values)
        if i is not None and rows:
            tv.selection_set(str(min(i,len(rows)-1)))
            tv.see(selected(tv))
    def change(op):
        i=len(rows) if op=='新增' else int(selected(tv))
        if op in ('新增','更新选中'):
            row={}
            for key,c in controls.items():
                v=c.get().strip()
                if key in ('dragon','owner'):
                    ds.check(v,'请先在主界面添加对应来源')
                    v=v.split()[0]
                row[key]=int(v) if key in combat.LIMITS else v
            rows[i:i+1]=[row]
        elif op=='删除':rows.pop(i)
        else:
            j=i+(-1 if op=='上移' else 1)
            if not 0<=j<len(rows):return
            rows[i],rows[j]=rows[j],rows[i]
            i=j
        render(i)
    def apply():
        validate_combat(p)
        apply_project(app,w,p)
    f=strip(w)
    for op in ('新增','更新选中','上移','下移','删除'):btn(f,op,lambda x=op:change(x))
    btn(f,'应用整个列表',apply,True)
    row=template.copy()
    if app.row and app.kind in combat.OPTIONS['kind']:
        if k=='ai' and app.kind=='dragons':row['dragon']=app.row['id']
        if k=='rules':row.update(kind=app.kind,owner=app.row['id'])
    fill(row)
    render()
    tv.bind('<<TreeviewSelect>>',lambda e:fill(rows[int(selected(tv))]) if tv.selection() else None)
    return w

def plugins(app):
    w=window(app,'战斗插件','把本项目规则、状态和 AI 打成可复用的数据插件。导入时默认停用，按本项目编号绑定。插件按表中顺序在主规则后执行，不加载外部程序。')
    p=copy.deepcopy(app.p)
    rows=p['plugins']
    tv=table(w,dict(slug='插件',version='版本',enabled='状态',ai='AI',rules='事件',states='状态数'))
    def render():
        tv.delete(*tv.get_children())
        for j,x in enumerate(rows):
            tv.insert('','end',iid=str(j),values=[x['slug'],x['version'],'启用' if x['enabled'] else '停用']+[len(x[k]) for k in combat.TEMPLATES])
    def export():
        validate_combat(p)
        name=simpledialog.askstring('导出插件','插件代号',initialvalue=p['slug'],parent=w)
        if not name:return
        ds.path_for(name)
        x=dict(slug=name,version=p['version'],enabled=False,**{k:p[k] for k in combat.TEMPLATES})
        path=filedialog.asksaveasfilename(parent=w,initialfile=name+'.dsplugin',defaultextension='.dsplugin')
        if path:
            ds.check(path.lower().endswith('.dsplugin'),'请保存为 .dsplugin')
            proposals.put(Path(path),json.dumps(x,indent=2,ensure_ascii=False).encode())
    def add():
        path=filedialog.askopenfilename(parent=w,filetypes=[('战斗插件','*.dsplugin')])
        if not path:return
        ds.check(Path(path).stat().st_size<=1048576,'插件过大')
        x=json.loads(Path(path).read_bytes())
        x['enabled']=False
        validate_combat(dict(p,plugins=rows+[x]))
        rows.append(x)
        render()
    def change(op):
        i=int(selected(tv))
        if op=='remove':rows.pop(i)
        elif op=='inspect':return messagebox.showinfo('插件数据',json.dumps(rows[i],ensure_ascii=False)[:800],parent=w)
        else:rows[i]['enabled']=not rows[i]['enabled']
        render()
    def apply():
        validate_combat(p)
        apply_project(app,w,p)
    f=strip(w)
    for title,fn in [('导出主规则',export),('导入插件',add),('启用 / 停用',lambda:change('toggle')),('详情',lambda:change('inspect')),('移除',lambda:change('remove')),('应用',apply)]:
        btn(f,title,fn,title=='应用')
    render()
    return w

def simulate(app):
    w=window(app,'战斗实验室',combat.SIM)
    row=strip(w)
    names=[str(d['id'])+'  '+d['name'] for d in app.p['dragons']]
    picks=[]
    for i in range(2):
        c=ttk.Combobox(row,width=18,values=names,state='readonly')
        if names:c.current(min(i,len(names)-1))
        c.pack(side='left',padx=5)
        picks.append(c)
    turns=ttk.Spinbox(row,from_=1,to=100,width=6)
    turns.set(20)
    turns.pack(side='left')
    show=output(w,17)
    def battle():
        ds.check(names,'请先添加龙魂')
        result=combat.simulate(app.p,*[int(x.get().split()[0]) for x in picks],int(turns.get()))
        show('结果    '+result['winner']+'     剩余生命   '+str(result['hp'])+'\n\n'+'\n'.join(result['log']))
    def analyze():
        data=combat.analyze(app.p,True)
        lines=['校验与镜像对练    '+('通过' if data['valid'] else '需检查')]
        for n,msg in data['diagnostics']['problems'].items():lines.append(n+'   '+'、'.join(msg))
        for r in data['dragons']:
            lines.append(f"{r['name']}   {r['stars']} 星   总值 {r['total']}   同星中位数 {r['median']}   四轮镜像剩余生命 {r.get('smoke',r.get('error'))}")
        show('\n'.join(lines))
    btn(row,'开始对练',battle,True)
    btn(row,'平衡分析与自测',analyze)
    return w

def flow(app):
    w=window(app,'剧情流程图','点节点编辑内容。分支按缩进展开，金线连接条件、否则与结束。移动或删除条件时会带上整段分支。')
    seq=[s.strip() for s in app.row['script'].splitlines() if s.strip()]
    box=ttk.Frame(w)
    box.pack(fill='both',expand=True)
    cv=tk.Canvas(box,width=735,height=345,bg='#172d41',highlightthickness=0)
    sb=ttk.Scrollbar(box,command=cv.yview)
    sb.pack(side='right',fill='y')
    cv.config(yscrollcommand=sb.set)
    cv.pack(fill='both',expand=True)
    entry=ttk.Entry(w)
    entry.pack(fill='x',pady=5)
    starts=('若','询问')
    pos=0
    def draw(i):
        nonlocal pos
        pos=max(0,min(i,len(seq)-1))
        cv.delete('all')
        entry.delete(0,'end')
        if seq:entry.insert(0,seq[pos])
        stack=[]
        for j,s in enumerate(seq):
            y=10+j*46
            if s in ('否则','结束') and stack:
                last=stack.pop()
                x=14+len(stack)*32
                cv.create_line(x+18,last+34,x+18,y,fill='#f5c96a',width=2,arrow='last')
            x=14+len(stack)*32
            if s.startswith(starts) or s=='否则':stack.append(y)
            cv.create_rectangle(x,y,700,y+34,fill='#08766f' if j==pos else '#29445a',outline='#e6b961' if s.startswith(starts) else '#54829a')
            cv.create_text(x+10,y+17,text=str(j+1)+'    '+s[:36],fill='white',anchor='w')
        height=max(345,len(seq)*46+18)
        cv.config(scrollregion=(0,0,710,height))
        if pos*46<cv.canvasy(0) or pos*46+46>cv.canvasy(345):cv.yview_moveto(max(0,pos*46-140)/height)
    def end(i):
        if not seq[i].startswith(starts):return i+1
        depth=0
        for j in range(i,len(seq)):
            if seq[j].startswith(starts):depth+=1
            elif seq[j]=='结束':depth-=1
            if not depth:return j+1
        return len(seq)
    def change(op):
        i=pos
        s=entry.get().strip()
        if op in ('插入','添加分支'):
            i=min(len(seq),pos+1)
            seq[i:i]=[s or '说 对白'] if op=='插入' else ['询问 要继续吗？','说 好。','否则','停止','结束']
        elif seq:
            j=end(i)
            if op=='更新':seq[i]=s
            elif op=='删除':del seq[i:j]
            elif op=='上移' and i:
                prev=next((a for a in range(i) if end(a)==i),i-1)
                seq[prev:j]=seq[i:j]+seq[prev:i]
                i=prev
            elif op=='下移' and j<len(seq):
                after=end(j)
                seq[i:after]=seq[j:after]+seq[i:j]
                i+=after-j
        draw(i)
    def apply():
        s='\n'.join(seq)
        ds.validate_story(dict(app.row,script=s),{k:{r['id'] for r in app.p[k]} for k in ds.KINDS},app.p['dependencies'])
        app.row['script']=s
        apply_project(app,w,app.p)
    cv.bind('<Button-1>',lambda e:draw(int((cv.canvasy(e.y)-10)//46)))
    cv.bind('<MouseWheel>',lambda e:cv.yview_scroll(-int(e.delta/120),'units'))
    f=strip(w)
    for op in ('更新','插入','添加分支','上移','下移','删除'):btn(f,op,lambda x=op:change(x))
    btn(f,'校验并应用',apply,True)
    draw(0)
    return w

def paint(app,e):
    x,y=app.coords(e)
    rows=app.row['rows']
    width,height=len(rows[0]),len(rows)
    def inside(a,b):return 0<=a<width and 0<=b<height
    if not inside(x,y):return
    mode=app.paint_mode.get()
    sym=app.brush.get()
    if mode=='吸管':
        app.brush.set(rows[y][x])
        app.paint_mode.set('画笔')
        return
    if mode in ('矩形','复制区域'):
        if app.corner is None:
            app.corner=(x,y)
            app.notice.set(f'起点 {x}, {y}   请单击对角格')
            return
        a,b=app.corner
        app.corner=None
        x1,x2=sorted((x,a))
        y1,y2=sorted((y,b))
        if mode=='复制区域':
            app.clip=[line[x1:x2+1] for line in rows[y1:y2+1]]
            app.paint_mode.set('粘贴区域')
            return
        cells=[(i,j) for i in range(x1,x2+1) for j in range(y1,y2+1)]
    elif mode=='粘贴区域':
        clip=getattr(app,'clip',None)
        ds.check(clip,'请先复制区域')
        ds.check(inside(x+len(clip[0])-1,y+len(clip)-1),'粘贴区域超出边界')
        for j,line in enumerate(clip):rows[y+j]=rows[y+j][:x]+line+rows[y+j][x+len(line):]
        return app.draw()
    else:
        color=rows[y][x]
        cells={(x,y)}
        todo=[(x,y)]
        while todo:
            a,b=todo.pop()
            for i,j in ((a-1,b),(a+1,b),(a,b-1),(a,b+1)):
                if inside(i,j) and rows[j][i]==color and (i,j) not in cells:
                    cells.add((i,j))
                    todo.append((i,j))
    for a,b in cells:rows[b]=rows[b][:a]+sym+rows[b][a+1:]
    app.draw()

def toolbar(app,side):
    f=strip(side)
    btn(f,'管理器',lambda:manager(app),True)
    b=ttk.Menubutton(f,text='创作工具')
    m=tk.Menu(b,tearoff=0)
    b.config(menu=m)
    b.pack(side='left',padx=2)
    for title,fn in [('版本与依赖',metadata),('战斗 AI',lambda a:designer(a,'ai')),('战斗事件',lambda a:designer(a,'rules')),
                     ('自定义状态',lambda a:designer(a,'states')),('战斗插件',plugins),('对练与平衡分析',simulate),
                     ('查找条目引用',references),('批量编辑',bulk),('恢复自动暂存',restore)]:
        m.add_command(label=title,command=lambda cb=fn:run(app,lambda:cb(app)))
    f=strip(side)
    for title,undo,key in [('撤销',True,'z'),('重做',False,'y')]:
        def act(e=None,u=undo):
            if e and isinstance(e.widget,tk.Text):return
            run(app,lambda:history(app,u))
            return 'break'
        btn(f,title,act)
        app.bind('<Control-'+key+'>',act)
    btn(f,'对练',lambda:simulate(app))
    app.after(15000,lambda:autosave(app))
