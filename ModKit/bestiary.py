"""Text-only native catalog and live MOD card."""
import math
from gridtools import Columns
import tkinter as tk
from tkinter import ttk
from project import catalog, grades, STATS, KINDS, path_for
from pathlib import Path

ELEMENT=dict(water='水',fire='火',earth='土',wind='风',light='光',dark='暗',thunder='雷')
GOLD='#e1c389'
PAPER='#eee6d8'
BG='#16191f'

def preview(app,parent):
    frame=tk.Frame(parent,bg=BG,width=390,height=414)
    frame.pack(side='right',fill='y',padx=(10,0),before=parent.winfo_children()[0])
    frame.pack_propagate(False)
    cv=tk.Canvas(frame,bg=BG,highlightthickness=0,width=1,height=1)
    cv.pack(fill='both',expand=True)
    info=tk.Text(frame,wrap='char',bg='#20252c',fg=PAPER,height=5,relief='flat',
                 padx=12,pady=5,font=('Microsoft YaHei UI',10),width=1)
    info.tag_configure('name',foreground=GOLD)
    info.pack(fill='x',side='bottom')
    def draw(*args):
        if not cv.winfo_exists():return
        cv.delete('all')
        w,h=cv.winfo_width(),cv.winfo_height()
        if w<80:return
        get=lambda k:app.inputs[k].get().strip()
        def label(x,y,msg,color=PAPER,size=10,anchor='w'):
            cv.create_text(x,y,text=msg,fill=color,font=('Microsoft YaHei UI',size),anchor=anchor)
        local=get('id')
        if local.isascii() and local.isdigit() and len(local)<=2:
            f=path_for(app.p['slug']).with_suffix('')/('c_'+str(int(local))+'.png')
            if f.is_file() and f.resolve()==f:
                try:
                    if getattr(cv,'file',None)!=f:
                        img=tk.PhotoImage(file=str(f))
                        cv.pic=img.subsample(max(1,(max(img.width(),img.height())+97)//98))
                        cv.file=f
                    cv.create_image(w-53,50,image=cv.pic)
                except tk.TclError:pass
            else:label(w-55,44,'原型 '+get('art'),GOLD,9,'center')
        label(14,24,ELEMENT.get(get('element'),'')+'  /  '+get('name')[:10],PAPER,13)
        n=int(get('stars')) if get('stars') in ('1','2','3','4') else 0
        label(14,54,'★'*n+'☆'*(4-n),GOLD,13)
        cv.create_line(12,98,w-12,98,fill='#726348')
        info.config(state='normal')
        info.delete('1.0','end')
        info.insert('end','天赋   /   TALENTS\n','name')
        for ref in get('talents').replace('，',',').split(','):
            ref=ref.strip()
            t=next((r for r in app.p['talents'] if '@'+str(r['id'])==ref),None)
            if ':' in ref:
                import library
                t=library.resolve(app.p,'talents',ref)
            if not t and ref.isdecimal() and len(ref)<6:t=catalog('talents').get(int(ref))
            if t:
                info.insert('end',t['name']+'   ','name')
                info.insert('end',t['desc']+'\n')
            else:info.insert('end','待选择天赋\n')
        info.config(state='disabled')
        try:
            stats=list(map(int,get('stats').replace('，',',').split(',')))
            if len(stats)!=6 or not all(0<x<=999 for x in stats):raise ValueError
        except ValueError:
            label(12,126,'请输入六个有效能力值',GOLD)
            return
        others=[d['stats'] for d in app.p['dragons'] if d is not app.row and len(d['stats'])==6 and all(type(v)==int for v in d['stats'])]
        ranks=grades(stats,others)
        label(14,81,'能力总值   '+str(sum(stats)),GOLD)
        cx,cy=w*.26,(h+98)/2
        radius=min(w*.19,(h-146)/2)
        def coord(j,r):
            a=math.pi*j/3
            return cx-math.sin(a)*r,cy-math.cos(a)*r
        for scale in (.33,.66,1):
            cv.create_polygon([coord(j,radius*scale) for j in range(6)],fill='',outline='#4c5158')
        order=[0,1,2,5,4,3]
        for j,i in enumerate(order):
            cv.create_line(cx,cy,*coord(j,radius),fill='#47545d')
            label(*coord(j,radius+14),('体力' if not i else STATS[i]),GOLD,8,'center')
        cv.create_polygon([coord(j,radius*min(1,stats[i]/320)) for j,i in enumerate(order)],
                          fill='#215461',outline='#58cad3',width=2)
        for i,v in enumerate(stats):
            y=105+(i+.5)*(h-114)/6
            label(w*.56,y,'体力' if not i else STATS[i],GOLD)
            label(w*.82,y,str(v),PAPER,11,'e')
            label(w*.92,y,ranks[i],'#89dfdc',11,'center')
    cv.bind('<Configure>',draw)
    for widget in app.inputs.values():
        var=tk.StringVar(value=widget.get())
        widget.var=var
        widget.configure(textvariable=var)
        var.trace_add('write',draw)
    return frame

def lookup(app):
    win=tk.Toplevel(app)
    win.title('原作速查')
    win.geometry('%dx600'%min(1120,app.winfo_screenwidth()-45))
    top=ttk.Frame(win,padding=10)
    top.pack(fill='x')
    def box(values,width):
        w=ttk.Combobox(top,values=values,width=width,state='readonly')
        w.current(0)
        w.pack(side='left',padx=3)
        return w
    keys=['dragons','skills','talents','relics']
    kind=box(['龙魂','技能','天赋','加护'],9)
    element=box(['全部属性']+list(ELEMENT.values()),9)
    stars=box(['全部星级','1 星','2 星','3 星','4 星'],9)
    cat=box(['全部类别','物理','魔法','辅助'],10)
    query=tk.StringVar()
    ttk.Entry(top,textvariable=query).pack(side='left',fill='x',expand=True,padx=6)
    count=ttk.Label(top)
    count.pack(side='right')
    ttk.Label(win,text='   输入名称、编号、描述或技能名筛选。点列头排序及多选筛选，选中看详情，双击复制编号。').pack(anchor='w')
    detail=tk.Text(win,height=6,wrap='word',bg=BG,fg=PAPER,bd=0,padx=14,pady=10,spacing3=4)
    detail.pack(side='bottom',fill='x')
    grid=ttk.Treeview(win,show='headings')
    for axis in ('x','y'):
        sb=ttk.Scrollbar(win,orient='horizontal' if axis=='x' else 'vertical',command=getattr(grid,axis+'view'))
        grid.configure(**{axis+'scrollcommand':sb.set})
        sb.pack(side='bottom' if axis=='x' else 'right',fill=axis)
    grid.pack(fill='both',expand=True)
    titles=dict(id='ID',name='名称',type='属性',stars='星级',total='总值',skills='技能表',desc='描述',
                power='威力',sp_cost='SP',icon='图标',category='类别')
    titles.update({str(i):v for i,v in enumerate(STATS)})
    def selected(e=None):
        detail.config(state='normal')
        detail.delete('1.0','end')
        if grid.selection():
            r=catalog(keys[kind.current()])[int(grid.selection()[0])]
            detail.insert('end',r['name']+'    '+r['desc'])
            if 'skills' in r:detail.insert('end','\n技能表    '+' · '.join(r['skills']))
        detail.config(state='disabled')
    def refresh(*args):
        k=keys[kind.current()]
        grid.delete(*grid.get_children())
        columns=['id','name']
        if k in ('dragons','skills'):columns+=['type']
        else:element.current(0)
        if k=='dragons':columns+=['stars','total']+list('012345')+['skills']
        else:stars.current(0)
        if k=='skills':columns+=['category','power','sp_cost']
        else:cat.current(0)
        for ctrl,active in [(stars,k=='dragons'),(cat,k=='skills'),(element,k in ('dragons','skills'))]:
            ctrl.configure(state='readonly' if active else 'disabled')
        if k!='dragons':columns+=['icon']
        columns+=['desc']
        grid.configure(columns=columns)
        for col in columns:
            grid.column(col,width={'name':130,'skills':420,'desc':420}.get(col,83),minwidth=50,stretch=False)
        rows=[]
        for src in catalog(k).values():
            r=dict(src)
            if element.current() and r.get('type')!=list(ELEMENT)[element.current()-1]:continue
            if stars.current() and r['stars']!=stars.current():continue
            if cat.current() and r['category']!=str(cat.current()):continue
            r['type']=ELEMENT.get(r.get('type'),'')
            if k=='skills':r['category']=['','物理','魔法','辅助'][int(r['category'])]
            if k=='dragons':
                r.update(zip('012345',r['stats']))
                r['skills']='、'.join(r['skills'])
            if all(q in ' '.join(map(str,r.values())).lower() for q in query.get().lower().split()):rows.append(r)
        visible=cols.apply(k,rows,titles)
        for r in visible:
            grid.insert('','end',iid=str(r['id']),values=[r.get(c,'') for c in columns])
        count.config(text=f'{len(visible)} 条')
        if visible:grid.selection_set(grid.get_children()[0])
        selected()
    def copy(e):
        if grid.selection():
            app.clipboard_clear()
            app.clipboard_append(grid.selection()[0])
            win.title('原作速查  ·  已复制 '+grid.selection()[0])
    grid.bind('<<TreeviewSelect>>',selected)
    grid.bind('<Double-1>',copy)
    for w in [kind,element,stars,cat]:w.bind('<<ComboboxSelected>>',refresh)
    cols=Columns(grid,refresh)
    def reset():
        for w in (element,stars,cat):w.current(0)
        query.set('')
        cols.clear()
    ttk.Button(top,text='全部重置',command=reset).pack(side='right')
    query.trace_add('write',refresh)
    refresh()
    return win
