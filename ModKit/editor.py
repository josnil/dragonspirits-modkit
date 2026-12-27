"""Local Tk desktop editor. All data writes go through project.save."""
import copy
import json
import os
import tkinter as tk
import loader
import updates
import bestiary
import proposals
import gridtools,contracts,studio
from code_page import CodePage
from tkinter import ttk, messagebox, simpledialog
from project import (ROOT, MODS, KINDS, TILES, LABELS, OPTIONS, LIMITS, STATS,
                     HELP, blank, record, read, projects, catalog, save, validate,
                     mcp_config, check, validate_story, path_for)

INK='#172d41'
PAPER='#f2f6f8'
TEAL='#076d6a'
COLORS={'.':'#e9d2a4','=':'#c2926b','+':'#71cece','*':'#8aba82','~':'#3578a5','#':'#64737d','o':'#fae8d6',':':'#fcad84','P':'#4b946d'}
TYPES=dict(water='水',fire='火',earth='土',wind='风',light='光',dark='暗',thunder='雷',all='全部')
PADDING={'padx':5,'pady':4}

def button(parent,label,command,accent=False):
    b=ttk.Button(parent,text=label,command=command,style='Accent.TButton' if accent else 'TButton')
    b.pack(side='left',padx=3,pady=3)
    return b

def bar(parent):
    row=ttk.Frame(parent)
    row.pack(fill='x',pady=3)
    return row

def field(parent,text='',width=18):
    t=ttk.Entry(parent,width=width)
    t.insert(0,str(text))
    return t

class Editor(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('龙魂 MOD 工坊    v2.0.0')
        self.geometry('%dx%d'%(min(1220,self.winfo_screenwidth()-40),min(830,self.winfo_screenheight()-85)))
        self.minsize(930,630)
        self.configure(bg=PAPER)
        self.option_add('*Font',('Microsoft YaHei UI',10))
        self.option_add('*TCombobox*Listbox.font',('Microsoft YaHei UI',10))
        style=ttk.Style(self)
        style.theme_use('clam')
        style.configure('.',font=('Microsoft YaHei UI',10),background=PAPER,foreground=INK)
        style.configure('TButton',background='#e0e9ee',padding=(9,5),borderwidth=0,width=-1)
        style.configure('Accent.TButton',background=TEAL,foreground='white')
        style.map('Accent.TButton',background=[('active','#0c8984')])
        style.configure('Treeview',rowheight=29,background='white',fieldbackground='white',borderwidth=0)
        style.map('Treeview',background=[('selected',TEAL)],foreground=[('selected','white')])
        style.configure('TEntry',padding=5,fieldbackground='white')
        style.configure('TCombobox',padding=4)
        style.configure('Hero.TLabel',font=('Microsoft YaHei UI',15,'bold'))
        style.configure('Tip.TLabel',foreground='#486577')
        head=tk.Frame(self,bg=INK,padx=14,pady=9)
        head.pack(fill='x')
        tk.Label(head,text='龙魂  /  MOD 工坊',font=('Microsoft YaHei UI',15,'bold'),bg=INK,fg='white').pack(side='left',padx=(0,18))
        self.selector=ttk.Combobox(head,state='readonly',width=19,postcommand=self.list_projects)
        self.selector.pack(side='left',padx=3)
        self.selector.bind('<<ComboboxSelected>>',self.open_selected)
        for label,fn in [('新建',self.new),('另存副本',self.clone),('原作速查',self.lookup),('MCP',self.ai),('帮助',self.guide)]:
            button(head,label,fn)
        ttk.Button(head,text='校验并保存   Ctrl+S',style='Accent.TButton',command=self.write).pack(side='right',padx=4)
        self.notice=tk.StringVar()
        tk.Label(self,textvariable=self.notice,anchor='w',padx=14,pady=6,bg='#d6e9e7',fg='#124a50').pack(side='bottom',fill='x')
        body=ttk.Frame(self,padding=12)
        body.pack(fill='both',expand=True)
        side=ttk.Frame(body,width=216)
        side.pack(side='left',fill='y',padx=(0,16))
        side.pack_propagate(False)
        top=bar(side)
        button(top,'＋ 新增',self.add,True)
        button(top,'复制',lambda:self.add(True))
        button(top,'移除',self.remove)
        studio.toolbar(self,side)
        self.updates=updates.Updates(self,side)
        self.tree=ttk.Treeview(side,show='tree',selectmode='browse')
        self.tree.column('#0',width=180,minwidth=120)
        scroll=ttk.Scrollbar(side,command=self.tree.yview)
        self.tree.config(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        self.main=ttk.Frame(body)
        self.main.pack(side='left',fill='both',expand=True)
        self.bind('<Control-s>',lambda e:self.write())
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.current=None
        self.p=None
        self.list_projects()
        default='tidepool' if 'tidepool' in self.slugs else next(iter(self.slugs),None)
        if default:self.open_project(default)
        else:self.setup(blank('my_mod',1,'我的龙魂'),'')

    def error(self,e):
        messagebox.showerror('请检查项目',str(e),parent=self)
    def list_projects(self):
        self.slugs=[r['slug'] for r in projects()]
        self.selector['values']=self.slugs
    def setup(self,p,revision):
        self.p,self.rev=p,revision
        self.past,self.future,self.last_auto=[copy.deepcopy(p)],[],None
        self.before=copy.deepcopy(p) if revision else None
        self.selector.set(p['slug'])
        self.current=None
        self.refresh('home')
        self.notice.set('编辑后按 Ctrl+S 保存。启用项目后重启游戏，在自由探索时按 F6。')
        if studio.recovery_path(self).exists():
            try:
                data=json.loads(studio.recovery_path(self).read_bytes())
                if data['revision']==revision and data['project']!=p:
                    self.notice.set('检测到未保存的编辑。请在「创作工具 → 恢复自动暂存」查看。')
            except (ValueError,KeyError,OSError):pass
    def open_project(self,slug):
        try:self.setup(*read(slug))
        except Exception as e:self.error(e)
    def open_selected(self,event):
        slug=self.selector.get()
        if self.can_leave():self.open_project(slug)
        else:self.selector.set(self.p['slug'])
    def can_leave(self):
        if not self.p:return True
        try:
            self.commit()
            if self.before==self.p:return True
        except Exception:pass
        choice=messagebox.askyesnocancel('未保存的修改','保存修改后再离开当前项目吗？',parent=self)
        if choice is None:return False
        return self.write() if choice else True
    def close(self):
        if self.can_leave():self.destroy()
    def new(self,clone=False):
        if clone:
            try:self.commit()
            except Exception as e:return self.error(e)
        elif not self.can_leave():return
        slug=simpledialog.askstring('新项目','项目代号（小写英文、数字、下划线）',parent=self)
        if not slug:return
        try:
            used=projects()
            check(not any(r['slug']==slug for r in used),'项目代号已存在')
            slot=next((i for i in range(1,81) if not any(r.get('slot')==i for r in used)),None)
            check(slot,'无空闲槽位')
            p=blank(slug,slot,'新的旅程')
            if clone:
                p=copy.deepcopy(self.p)
                p.update(slug=slug,slot=slot,title=p['title'][:18]+' 副本',enabled=False)
            self.setup(p,'')
        except Exception as e:self.error(e)
    def clone(self):self.new(True)
    def write(self):
        try:
            self.commit()
            result=save(self.p,self.rev)
            self.rev=result['revision']
            self.before=copy.deepcopy(self.p)
            self.last_auto=None
            self.list_projects()
            self.notice.set('已校验并保存到 Mods/'+self.p['slug']+'.json   ·   '+('已启用，重启游戏后按 F6' if self.p['enabled'] else '尚未启用，可在项目设置中勾选'))
            return True
        except Exception as e:
            self.error(e)
            return False

    def refresh(self,item):
        studio.mark(self)
        self.tree.delete(*self.tree.get_children())
        self.tree.insert('','end',iid='home',text='项目设置')
        for k,title in KINDS.items():
            self.tree.insert('','end',iid=k,text=f'{title}    {len(self.p[k])}',open=True)
            for i,r in enumerate(self.p[k]):
                self.tree.insert(k,'end',iid=f'{k}:{i}',text=f"{r['id']:02}   {r['name']}")
        self.current=None
        self.tree.selection_set(item)
        self.tree.see(item)
        self.render(item)
    def select(self,event):
        selected=self.tree.selection()
        if not selected or selected[0]==self.current:return
        try:self.commit()
        except Exception as e:
            self.tree.selection_set(self.current)
            return self.error(e)
        self.render(selected[0])
    def add(self,clone=False,position=None):
        try:
            self.commit()
            k='stories' if position else self.kind
            check(k in KINDS,'请先选择左侧的内容分类')
            used={r['id'] for r in self.p[k]}
            i=next((n for n in range(1,100) if n not in used),None)
            check(i,'该类编号已满')
            r=record(k,i)
            if clone and self.row:
                r=copy.deepcopy(self.row)
                r.update(id=i,name=r['name']+' 副本')
            if position:r.update(map=self.row['id'],x=position[0],y=position[1])
            self.p[k].append(r)
            self.refresh(f'{k}:{len(self.p[k])-1}')
        except Exception as e:self.error(e)
    def remove(self):
        if not self.row or self.kind=='home':return
        if messagebox.askyesno('移除','从项目中移除「'+self.row['name']+'」？保存时会检查引用。',parent=self):
            self.p[self.kind].pop(int(self.current.split(':')[1]))
            self.refresh(self.kind)
    def render(self,item):
        for w in self.main.winfo_children():w.destroy()
        self.current=item
        self.kind,_,idx=item.partition(':')
        self.row=self.p if item=='home' else self.p[self.kind][int(idx)] if idx else None
        self.inputs={}
        text='项目设置' if item=='home' else KINDS[self.kind]
        if self.row and item!='home':text+='    /    '+self.row['name']
        heading=bar(self.main)
        ttk.Label(heading,text=text,style='Hero.TLabel').pack(side='left',pady=(2,5))
        directions={'home':'勾选启用，保存后重启游戏。自由探索时按 F6 进入。','maps':'左键绘制，右键放置剧情。出生点须在可通行格。','stories':'一行一条指令。用检查剧情格式定位分支或引用问题。','dragons':'六维与天赋会实时预览。星级单独设定，按同星级原作总值参考平衡。','skills':'先选类别，再设威力与消耗。辅助技能需有附加效果。','talents':'天赋按 15、20 级解锁。用方向和属性限定倍率。','relics':'加护需装备，收藏品在背包生效。自制图标优先于原作编号。'}
        ttk.Button(heading,text='使用指引',command=lambda:messagebox.showinfo(text,directions[self.kind]+'\\n\\n更多例子见顶部帮助。',parent=self)).pack(side='right',padx=3)
        if self.kind in ('skills','talents','relics') and self.row:
            studio.btn(heading,'战斗事件',lambda:studio.designer(self,'rules'))
        if self.kind=='maps' or item=='home':
            ttk.Button(heading,text='导入 RM 地图',command=self.import_maps).pack(side='right',padx=4)
        if self.row and item!='home':
            category='collections' if self.row.get('kind')=='收藏' else self.kind
            pending=proposals.draft(self.p['slug'],category,self.row['id']).is_file()
            ttk.Button(heading,text='审核草稿 / Ruby' if pending else '</>  本地 Ruby 代码',command=self.open_code,style='Accent.TButton').pack(side='right')
            if self.kind=='dragons':
                ttk.Button(heading,text='查看自制图',command=self.view_art).pack(side='right',padx=6)
        if not self.row:
            ttk.Label(self.main,text='选择左侧条目编辑，或添加一项。').pack(anchor='w')
            button(bar(self.main),'＋ 新增'+text,self.add,True)
            return
        if item=='home':
            self.home()
            return
        body=bar(self.main)
        form=ttk.Frame(body)
        form.pack(side='left',fill='both',expand=True)
        form.columnconfigure(1,weight=1)
        form.columnconfigure(3,weight=1)
        count=0
        for k,v in self.row.items():
            if k in ('rows','script','rm'):continue
            if k=='contract':
                if count%2:count+=1
                ttk.Label(form,text='契约条件').grid(row=count//2,column=0,sticky='w',**PADDING)
                c=self.row[k]
                self.contract_label=tk.StringVar(value=contracts.NAMES[c['code']]+'  '+' '.join(map(str,c['args'])))
                ttk.Button(form,textvariable=self.contract_label,command=lambda:contracts.edit(self)).grid(row=count//2,column=1,columnspan=3,sticky='ew',**PADDING)
                count+=2
                continue
            long=k in ('desc','stats','skills','talents','area')
            if long and count%2:count+=1
            line,col=count//2,2*(count%2)
            ttk.Label(form,text=LABELS[k]).grid(row=line,column=col,sticky='w',**PADDING)
            if k in OPTIONS:
                choices=OPTIONS[k]+(['all'] if k=='element' and self.kind in ('relics','talents') else [])
                self.inputs[k]=w=ttk.Combobox(form,values=choices,state='readonly',width=14)
                w.set(v)
            else:
                value=', '.join(map(str,v)) if type(v) is list else v
                self.inputs[k]=w=field(form,value,14)
            w.grid(row=line,column=col+1,columnspan=3 if long else 1,sticky='ew',**PADDING)
            if k in LIMITS:
                w.bind('<FocusIn>',lambda e,key=k:self.notice.set(f'{LABELS[key]} 的范围是 {LIMITS[key][0]} 至 {LIMITS[key][1]}'))
            count+=2 if long else 1
        if self.kind=='dragons':
            panel=bestiary.preview(self,body)
            for key in ('skills','talents'):
                field_ref=self.inputs[key]
                line=field_ref.grid_info()['row']
                field_ref.grid_remove()
                rows=gridtools.choices(self,key)
                text=tk.StringVar()
                def refresh_names(*args,w=field_ref,names=rows,t=text):
                    t.set(' · '.join(names.get(n.strip(),{}).get('name','未知') for n in w.get().split(',')))
                field_ref.var.trace_add('write',refresh_names)
                refresh_names()
                btn=tk.Button(form,textvariable=text,anchor='w',justify='left',relief='flat',bg='white',fg=TEAL,cursor='hand2',command=lambda k=key:self.pick_refs(k))
                btn.grid(row=line,column=1,columnspan=3,sticky='ew',**PADDING)
                btn.bind('<Configure>',lambda e:e.widget.configure(wraplength=max(130,e.width-16)))
            body.bind('<Configure>',lambda e:panel.configure(width=min(398,int(e.width*.43))))
        if self.kind=='maps':self.map_form()
        elif self.kind=='stories':self.story_form()
        else:
            tips={'dragons':'六维顺序为 '+ '、'.join(STATS)+'。点击技能池或天赋名称可筛选替换。前四招出战。点击契约条件可设置参数。',
                  'skills':'辅助技能威力填 0。回复与强化作用于自身，攻击技能也能附带这些效果。动画 0 表示不播放。',
                  'talents':'攻击提升己方技能威力，防守降低对方技能威力。属性选择 all 时全部生效。血量填 100 时无血量限制。',
                  'relics':'加护需装备，使用威力修正、属性、幅度和血量条件。收藏放入背包即生效，只使用全队属性和增加值。用剧情指令「赠送 编号」发放。'}
            self.tip(tips[self.kind]+'\n\n'+'    '.join(k+' '+v for k,v in TYPES.items()))
            if self.kind=='relics':
                png=proposals.icon_path(self.p['slug'],self.row['id'])
                if png.is_file():
                    try:
                        img=tk.PhotoImage(file=str(png)).zoom(3)
                        thumb=tk.Label(self.main,image=img,bg=INK)
                        thumb.image=img
                        thumb.pack(anchor='w')
                    except tk.TclError:pass
                self.tip('可让模型调用 make_relic_icon 绘制原创图标。也可放置 24×24 透明 PNG 到 Mods/'+self.p['slug']+'/'+png.name)
            if self.kind=='dragons':
                tools=bar(self.main)
                button(tools,'选择技能及出战顺序',lambda:self.pick_refs('skills'),True)
                button(tools,'选择天赋',lambda:self.pick_refs('talents'))
                pending=proposals.draft(self.p['slug'],'contracts',self.row['id']).is_file()
                button(tools,'审核契约草稿' if pending else '契约代码',lambda:self.open_code('contracts'),True)
                tools=bar(self.main)
                studio.btn(tools,'战斗 AI',lambda:studio.designer(self,'ai'),True)
                for key,label in [('ai','AI 代码'),('battle','事件代码')]:
                    pending=proposals.draft(self.p['slug'],key,self.row['id']).is_file()
                    button(tools,('待审 · ' if pending else '')+label,lambda k=key:self.open_code(k))
                self.tip('自绘 PNG 放在 Mods/'+self.p['slug']+'/ 下。战斗图 d_编号.png，卡图 c_编号.png。')
    def open_code(self,override=None):
        try:
            self.commit()
            r=self.row
            check(sum(d['id']==r['id'] for d in self.p[self.kind])==1,'请先消除重复编号')
            kind='collections' if self.kind=='relics' and r['kind']=='收藏' else self.kind
            CodePage(self,self.p['slug'],override or kind,r)
        except Exception as e:self.error(e)
    def art_images(self,local):
        folder=path_for(self.p['slug']).with_suffix('')
        if folder.resolve()!=folder:return []
        pictures=[]
        for prefix in ('d','c'):
            file=folder/f'{prefix}_{local}.png'
            if file.resolve()!=file or not file.is_file():continue
            try:
                pic=tk.PhotoImage(file=str(file))
                factor=max(1,(pic.width()+349)//350,(pic.height()+299)//300)
                pictures.append(pic.subsample(factor) if factor>1 else pic)
            except tk.TclError:continue
        return pictures
    def view_art(self):
        try:
            self.commit()
            images=self.art_images(self.row['id'])
            check(images,'没有找到本项目自制 PNG。原作外观仅在游戏内显示。')
            win=tk.Toplevel(self)
            win.title('自制图  ·  '+self.row['name'])
            win.configure(bg=INK)
            win.images=images
            for img in images:tk.Label(win,image=img,bg=INK).pack(side='left',padx=18,pady=16)
        except Exception as e:self.error(e)
    def tip(self,text):
        ttk.Label(self.main,text=text,style='Tip.TLabel',wraplength=max(600,self.winfo_width()-320),justify='left').pack(anchor='w',pady=7)
    def home(self):
        self.tip(f"项目代号    {self.p['slug']}          槽位    {self.p['slot']}          文件    Mods/{self.p['slug']}.json")
        line=bar(self.main)
        studio.btn(line,'版本与依赖   v'+self.p['version'],lambda:studio.metadata(self))
        studio.btn(line,'战斗 AI',lambda:studio.designer(self,'ai'),True)
        studio.btn(line,'战斗事件',lambda:studio.designer(self,'rules'))
        studio.btn(line,'自定义状态',lambda:studio.designer(self,'states'))
        studio.btn(line,'战斗插件',lambda:studio.plugins(self))
        line=bar(self.main)
        for k,label in [('title','显示名称'),('entry','入口地图编号')]:
            ttk.Label(line,text=label).pack(side='left',padx=6)
            self.inputs[k]=w=field(line,self.p[k],20 if k=='title' else 6)
            w.pack(side='left',padx=5)
        self.inputs['enabled']=tk.BooleanVar(value=self.p['enabled'])
        ttk.Checkbutton(line,text='启用 MOD',variable=self.inputs['enabled']).pack(side='left',padx=10)
        ttk.Separator(self.main).pack(fill='x',pady=16)
        if self.p['dragons'] and self.winfo_screenheight()>=850:
            d=self.p['dragons'][0]
            pics=self.art_images(d['id'])
            if pics:
                gallery=tk.Frame(self.main,bg=INK,padx=14,pady=4)
                gallery.pack(fill='x',pady=(0,4))
                gallery.images=[p.subsample(max(1,(p.height()+97)//98)) for p in pics]
                for img in gallery.images:
                    tk.Label(gallery,image=img,bg=INK).pack(side='left',padx=(0,12))
                tk.Label(gallery,text=d['name']+'    /    '+d['area'],bg=INK,fg='#a2e8df',font=('Microsoft YaHei UI',12,'bold')).pack(side='left')
        self.tip('从回潮屿开始试做时，先点「另存副本」。在地图上拖动鼠标绘制地形，右键放置剧情。技能、天赋和龙魂按编号互相引用。')
        self.tip('启用后按 Ctrl+S 保存并重启游戏。在有自己队伍、能自由移动的地图按 F6 进入。再按 F6 返回。每组启用的 MOD 使用独立存档目录，空槽可读取原作同号存档。')
        self.tip('原项目编号与槽位决定存档中的对象身份。已入队的龙魂或持有的遗物请勿随意删除或重新编号。')
        line=bar(self.main)
        button(line,'打开项目目录',lambda:os.startfile(str(MODS)))
        button(line,'查看 MCP 接入',self.ai)
        button(line,'检查项目',self.check_project)
        tools=bar(self.main)
        button(tools,'重新安装接口',lambda:self.toggle_loader(True))
        button(tools,'卸载接口',lambda:self.toggle_loader(False))
        self.tip('请先退出游戏。卸载仅移除加载入口，会保留项目和独立存档。Steam 验证文件后可用重新安装恢复入口。')
    def toggle_loader(self,enable):
        label='安装' if enable else '卸载'
        if messagebox.askyesno('游戏接口','请确认游戏已关闭。现在'+label+'加载入口吗？',parent=self):
            try:
                changed=loader.change(enable)
                self.notice.set(('已'+label if changed else '无需改动')+'，存档与项目已保留。')
            except Exception as e:self.error(e)
    def check_project(self):
        try:
            self.commit()
            validate(self.p)
            self.notice.set('项目数据检查通过。保存时将核对槽位和文件版本。')
        except Exception as e:self.error(e)
    def commit(self):
        if not self.row:return
        temp={}
        for k,w in self.inputs.items():
            v=w.get('1.0','end-1c') if isinstance(w,tk.Text) else w.get()
            original=self.row[k]
            try:
                if type(original) is int:v=int(v)
                if type(original) is list:
                    parts=[s.strip() for s in v.replace('，',',').split(',') if s.strip()]
                    v=[s if s.startswith('@') or ':' in s else int(s) for s in parts]
            except ValueError:raise ValueError(LABELS.get(k,k)+' 请填整数或用逗号分隔的编号')
            temp[k]=v
        if 'id' in temp:
            check(1<=temp['id']<=99,'编号范围为 1~99')
            self.tree.item(self.current,text=f"{temp['id']:02}   {temp['name']}")
        self.row.update(temp)
        studio.mark(self)
    def story_form(self):
        tools=bar(self.main)
        actions=bar(self.main)
        ttk.Label(actions,text='一行一条指令。确认需面向事件，踩踏需走上事件。',style='Tip.TLabel').pack(side='left')
        ttk.Button(actions,text='检查剧情格式',command=self.check_story).pack(side='right')
        ttk.Button(actions,text='整理缩进',command=lambda:self.check_story(True)).pack(side='right',padx=6)
        self.inputs['script']=w=tk.Text(self.main,wrap='word',undo=True,bg='white',fg=INK,borderwidth=0,padx=14,pady=9,height=8,spacing2=3,spacing3=4)
        w.pack(fill='both',expand=True)
        w.insert('1.0',self.row['script'])
        def insert(text):
            w.insert('insert',('\n' if w.index('insert').split('.')[1]!='0' else '')+text+'\n')
            w.focus_set()
        for name,text in [('对白','说 '),('选择','询问 要继续吗？\n说 好。\n否则\n停止\n结束'),('野战','对战 1\n若胜利\n说 胜利了！\n结束'),('一次奖励','若标记 已领取\n停止\n结束\n赠送 1\n标记 已领取'),('契约条件','若契约 1\n说 你们已经相遇。\n结束'),('传送','传送 1'),('返回','返回')]:
            button(tools,name,lambda t=text:insert(t))
        studio.btn(tools,'流程图',lambda:studio.flow(self),True)
        button(tools,'语法',lambda:messagebox.showinfo('剧情语法',HELP,parent=self))
    def check_story(self,indent=False):
        import re
        w=self.inputs['script']
        w.tag_remove('invalid','1.0','end')
        try:
            self.commit()
            validate_story(self.row,{k:{r['id'] for r in self.p[k]} for k in KINDS},self.p.get('dependencies',{}))
        except ValueError as e:
            m=re.search(r'第 (\d+) 行',str(e))
            if m:
                n=m[1]
                w.tag_configure('invalid',background='#ffc7bb')
                w.tag_add('invalid',n+'.0',n+'.end')
                w.see(n+'.0')
            self.notice.set(str(e))
            return
        if indent:
            depth=0
            result=[]
            for line in self.row['script'].splitlines():
                op=line.strip().partition(' ')[0]
                if op in ('否则','结束'):depth-=1
                result.append('  '*depth+line.strip() if line.strip() else '')
                if op in ('询问','若标记','若胜利','若契约','否则'):depth+=1
            w.replace('1.0','end-1c','\n'.join(result))
            self.commit()
        self.notice.set('剧情格式和引用检查通过。')
    def import_maps(self):
        from tkinter import filedialog
        import rm_import
        paths=filedialog.askopenfilenames(parent=self,title='同时选择互相传送的 VX Ace 地图',filetypes=[('VX Ace','Map*.rvdata2')])
        if not paths:return
        try:
            self.commit()
            maps,notes=rm_import.convert(self.p,paths)
            validate(dict(self.p,maps=self.p['maps']+maps))
            report='\n'.join(f"Map{m['rm']['source']} → 本地 {m['id']}，事件 {len(m['rm']['events'])} 个" for m in maps)
            if notes:report+='\n共 '+str(len(notes))+' 条兼容提示\n'+'\n'.join(notes[:10])
            if not messagebox.askokcancel('确认导入',report+'\n使用游戏已有图块集，不复制外部素材。请检查出生点、入口和传送。',parent=self):return
            start=len(self.p['maps'])
            self.p['maps'].extend(maps)
            self.refresh('maps:'+str(start))
            self.notice.set('地图已加入，设置入口并保存。导入事件使用原坐标，可右键查看。')
        except Exception as e:self.error(e)

    def map_form(self):
        controls=bar(self.main)
        imported='rm' in self.row
        self.brush=tk.StringVar(value='spawn' if imported else '.')
        for sym,name in ([] if imported else TILES.items()):
            tk.Radiobutton(controls,text=name,value=sym,variable=self.brush,indicatoron=False,
                bg=COLORS[sym],selectcolor=TEAL if sym in '#~' else 'white',fg='white' if sym in '#~' else INK,activeforeground='white',
                activebackground=TEAL,relief='flat',padx=7,pady=4).pack(side='left',padx=2)
        if not imported:button(controls,'尺寸',self.resize)
        button(controls,'出生点',lambda:self.brush.set('spawn'))
        if not imported:
            tools=bar(self.main)
            self.paint_mode=tk.StringVar(value='画笔')
            self.corner=None
            self.paint_mode.trace_add('write',lambda *args:setattr(self,'corner',None))
            for mode in ['画笔','填充','吸管','矩形','复制区域','粘贴区域']:
                ttk.Radiobutton(tools,text=mode,variable=self.paint_mode,value=mode).pack(side='left',padx=4)
            ttk.Label(tools,text='矩形和复制请点两个对角格。').pack(side='left')
        self.tip('RM 图层只读，色块仅示意。金色为导入事件，右键查看或在空格添加剧情，左键设出生点。' if imported else '左键绘制，右键放置剧情。白色编号是事件，红菱形是出生点。深水、礁石、树干和海星不可通行。')
        self.canvas=tk.Canvas(self.main,bg='#dce6eb',highlightthickness=0,height=240)
        self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',self.draw)
        self.canvas.bind('<Button-1>',self.paint)
        self.canvas.bind('<B1-Motion>',self.paint)
        self.canvas.bind('<Button-3>',self.paint)
        self.canvas.bind('<Motion>',self.coords)
        for k in ['x','y']:self.inputs[k].bind('<KeyRelease>',self.draw)
    def resize(self):
        rows=self.row['rows']
        result=simpledialog.askstring('调整地图','宽 × 高（如 30x20），缩小将裁掉右侧和下方。',initialvalue=f'{len(rows[0])}x{len(rows)}',parent=self)
        if not result:return
        try:
            w,h=map(int,result.lower().replace('×','x').split('x'))
            check(20<=w<=100 and 15<=h<=100,'宽 20~100，高 15~100')
            self.row['rows']=[row[:w].ljust(w,'.') for row in rows[:h]]+['.'*w]*max(0,h-len(rows))
            self.draw()
        except Exception as e:self.error(e)
    def draw(self,e=None):
        c=self.canvas
        rows=self.row['rows']
        w,h=len(rows[0]),len(rows)
        self.size=z=max(2,min(c.winfo_width()//w,c.winfo_height()//h))
        self.left=(c.winfo_width()-w*z)//2
        c.delete('all')
        data=None
        if 'rm' in self.row:
            import struct,base64
            data=struct.unpack('<'+str(w*h*4)+'H',base64.b64decode(self.row['rm']['tiles']))
        for y,row in enumerate(rows):
            for x,s in enumerate(row):
                a,b=self.left+x*z,y*z
                c.create_rectangle(a,b,a+z,b+z,fill=(COLORS[s] if not data else list(COLORS.values())[data[y*w+x]%len(COLORS)]),outline='#b6b6a4' if z>10 else '',tags=(f'cell{x}_{y}',))
        for eid,x,y,_ in self.row.get('rm',{}).get('events',[]):
            a,b=self.left+x*z,y*z
            c.create_rectangle(a,b,a+z,b+z,fill='#fbb64e')
            if z>=12:c.create_text(a+z/2,b+z/2,text=eid)
        for s in self.p['stories']:
            if s['map']!=self.row['id']:continue
            a,b=self.left+s['x']*z,s['y']*z
            c.create_oval(a,b,a+z,b+z,fill=INK,outline='white')
            if z>=12:c.create_text(a+z/2,b+z/2,text=s['id'],fill='white',font=('Arial',min(11,z//2),'bold'))
        try:
            a,b=self.left+int(self.inputs['x'].get())*z,int(self.inputs['y'].get())*z
            c.create_polygon(a,b+z/2,a+z/2,b,a+z,b+z/2,a+z/2,b+z,fill='#d9514b',outline='white')
        except ValueError:pass
    def coords(self,e):
        x,y=(e.x-self.left)//self.size,e.y//self.size
        self.notice.set(f'X {x}    Y {y}    当前工具   '+TILES.get(self.brush.get(),'出生点'))
        return x,y
    def paint(self,e):
        x,y=self.coords(e)
        rows=self.row['rows']
        if not(0<=x<len(rows[0]) and 0<=y<len(rows)):return
        for eid,xx,yy,pages in self.row.get('rm',{}).get('events',[]):
            if (xx,yy)==(x,y):
                if e.num==3:
                    text='\n'.join(f'{code}  {args}' for page in pages for code,_,args in page[-1] if code)
                    messagebox.showinfo('导入事件 '+str(eid),text[:1000] or '空事件',parent=self)
                return
        if e.num==3:
            for i,s in enumerate(self.p['stories']):
                if (s['map'],s['x'],s['y'])==(self.row['id'],x,y):
                    self.tree.selection_set(f'stories:{i}')
                    return
            return self.add(position=(x,y))
        if e.num!=3 and 'rm' not in self.row and self.brush.get()!='spawn' and self.paint_mode.get()!='画笔':
            if e.num==1:studio.run(self,lambda:studio.paint(self,e))
            return
        if self.brush.get()=='spawn':
            for key,n in [('x',x),('y',y)]:
                w=self.inputs[key]
                w.delete(0,'end')
                w.insert(0,n)
        else:
            sym=self.brush.get()
            rows[y]=rows[y][:x]+sym+rows[y][x+1:]
            self.canvas.itemconfigure(f'cell{x}_{y}',fill=COLORS[sym])
            return
        self.draw()

    def pick_refs(self,k):return gridtools.choose(self,k)

    def lookup(self):return bestiary.lookup(self)
    def guide(self):
        win=tk.Toplevel(self)
        win.title('龙魂 MOD 工坊  ·  使用指南')
        win.geometry('840x600')
        doc=tk.Text(win,wrap='word',bg='white',fg=INK,bd=0,padx=25,pady=18,spacing2=4,spacing3=7)
        scroll=ttk.Scrollbar(win,command=doc.yview)
        doc.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y')
        doc.pack(fill='both',expand=True)
        doc.tag_configure('head',font=('Microsoft YaHei UI',14,'bold'),foreground=TEAL,spacing1=10)
        for line in (ROOT/'ModKit'/'使用指南.md').read_text(encoding='utf-8').splitlines():
            if line.startswith(('```','|---')):continue
            if line.startswith('#'):
                doc.insert('end',line.lstrip('# ')+'\n','head')
            else:
                doc.insert('end',line.replace('**','').replace('`','').strip('|')+'\n')
        doc.configure(state='disabled')

    def ai(self):
        win=tk.Toplevel(self)
        win.title('通过 MCP 连接大模型')
        win.geometry('700x470')
        ttk.Label(win,text='本地 MCP  /  dragonspirits',style='Hero.TLabel').pack(anchor='w',padx=14,pady=12)
        ttk.Label(win,wraplength=650,text='请将下方配置合并到支持 stdio 的客户端，重启服务。Codex 可在新会话用 /mcp 检查。工坊不托管模型，模型只会看见客户端交给它的内容。').pack(anchor='w',padx=14)
        config=json.dumps(mcp_config(),ensure_ascii=False,indent=2)
        box=tk.Text(win,height=10,wrap='word',borderwidth=0,padx=10,pady=8)
        box.pack(padx=14,pady=10,fill='both',expand=True)
        box.insert('1.0',config)
        box.config(state='disabled')
        def paste(t):
            self.clipboard_clear()
            self.clipboard_append(t)
            win.title('已复制到剪贴板')
        bottom=bar(win)
        button(bottom,'复制配置',lambda:paste(config),True)
        button(bottom,'复制创作提示词',lambda:paste('请调用 dragonspirits 的 mod_guide、list_mods 和 read_mod，参考 '+self.p['slug']+'，新建独立 MOD。先校验，保存为未启用项目，保留原文件。我的需求是：'))
        ttk.Label(win,text='支持依赖检查、对练、自测、分发包、待审代码和原创遗物图标。模型保存后，请重新选择项目查看修改。',wraplength=650).pack(anchor='w',padx=14,pady=8)

if __name__=='__main__':
    Editor().mainloop()
