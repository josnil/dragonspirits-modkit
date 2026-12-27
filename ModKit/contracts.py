"""Native VX Ace contract predicates. Values are ordered, percentages are integers."""
NAMES={
0:'不可契约',1:'击败对手',2:'我方行动次数',3:'我方剩余 HP 比例',5:'我方强化等级至少',6:'我方弱化等级至少',
7:'最后直接伤害',9:'对手未受直接伤害',10:'对手处于指定状态',11:'我方处于指定状态',12:'最后技能属性和类别',
13:'我方剩余 SP',15:'最后技能 SP 消耗和类别',17:'只使用指定类别技能',18:'未主动换龙',19:'至少使用不同技能数',
20:'队伍状态',21:'行动数达标且全员存活',22:'对手强化等级至少',23:'对手弱化等级至少',24:'全队未治疗',
25:'碎晶持有量至少',26:'指定原作龙魂出战',27:'双方同一状态',28:'持有原作道具',29:'最后出招 CP 至少',
30:'我方 HP 区间',31:'全队同属性',32:'特殊认可（不开放）',33:'两种队伍状态共存',34:'最后技能栏位',
35:'剧情致命一击（不开放）',36:'陷阱剧情',37:'树上竞技 · 开关45',38:'队伍至少十项辅助技能',
39:'教务处 · 开关523',40:'洗手间线索',41:'控制火候',42:'见义勇为',43:'井底植物',44:'躲猫猫',
45:'阅读书籍 · 开关557',46:'开椰子比赛',47:'领主日记 · 变量152≥2',48:'寝室画作 · 开关618和619',
49:'英语剧情',50:'领主往事',51:'物理终击且伤害≥1000',52:'使用至少16种技能',53:'对手狂暴且全员存活',
54:'苏醒后的安排',55:'行动上限取变量186',56:'对手有护盾',99:'自定义 Ruby'}
PARAMS={2:'比较 次数',3:'比较 HP百分比',5:'等级',6:'等级',7:'比较 伤害',10:'状态',11:'状态',
12:'属性 类别',13:'比较 SP',15:'比较 SP 类别',17:'限定类别',19:'种数',20:'状态 阵营',21:'次数',
22:'等级',23:'等级',25:'碎晶',26:'龙魂',27:'状态',28:'道具',29:'CP百分比',30:'下限 上限',
31:'属性',33:'状态 第二状态 阵营',34:'栏位'}
OPTIONS={'比较':['<=','>='],'属性':'water fire earth wind light dark thunder'.split(),
         '类别':['不限','物理','魔法','辅助'],'限定类别':['物理','魔法','辅助'],'阵营':['我方','敌方']}
LIMITS={'栏位':[1,4],'HP百分比':[0,100],'CP百分比':[0,999],'状态':[1,999],'第二状态':[1,999],
        '龙魂':[1,162],'道具':[1,999],'上限':[1,999999],'下限':[0,999999],'SP':[0,999]}
NOTES={k:'此条件原本依赖地图剧情，单独用于野战时只判胜利。' for k in (36,40,41,42,43,44,46,49,50,54)}
NOTES.update({51:'按战斗条件判定，不写原作剧情开关。',52:'按战斗条件判定，不写原作剧情开关。',
              99:'填入战斗提示，应用后点「契约代码」审核或编写函数。未启用或异常时不可契约。',
              28:'填游戏原版道具编号，非加护。',32:'原版判定恒不通过。',35:'原版判定恒不通过。'})
def fields(code):return PARAMS.get(code,'').split()
def default(turns=0):
    return dict(code=2 if turns else 1,args=['<=',turns] if turns else [],description='')
def validate(c):
    if type(c)!=dict or set(c)!={'code','args','description'}:raise ValueError('契约字段错误')
    k,a,d=c['code'],c['args'],c['description']
    if type(k)!=int or k not in NAMES or type(a)!=list or len(a)!=len(fields(k)):raise ValueError('契约类型或参数数量错误')
    if type(d)!=str or len(d)>80 or any(ord(x)<32 or x=='\\' for x in d) or (k==99 and not d.strip()):
        raise ValueError('契约描述限 80 字，自定义条件必须填写')
    for key,v in zip(fields(k),a):
        if key in OPTIONS:
            if v not in OPTIONS[key]:raise ValueError(key+' 超出选项')
        else:
            lo,hi=LIMITS.get(key,[1,99999999])
            if type(v)!=int or not lo<=v<=hi:raise ValueError(f'{key} 应为 {lo}～{hi}')
    if k==30 and a[0]>a[1]:raise ValueError('HP 下限不能高于上限')
    if k==33 and a[0]==a[1]:raise ValueError('请选择两个不同状态')

def guide():
    return dict(types=[dict(code=k,name=v,args=fields(k),note=NOTES.get(k,'')) for k,v in NAMES.items()],
                options=OPTIONS,ranges=LIMITS,default_range=[1,99999999],
                example=dict(code=12,args=['water','魔法'],description='水系魔法终击'),
                custom='code=99, args=[], description 必填。保存后以 contracts 和龙魂本地编号提交待审代码。')

def edit(app):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from project import catalog
    c=app.row['contract']
    win=tk.Toplevel(app)
    win.title('契约条件 · '+app.row['name'])
    win.transient(app)
    win.grab_set()
    pane=ttk.Frame(win,padding=16)
    pane.pack()
    box=ttk.Combobox(pane,values=[f'{k:02}   {name}' for k,name in NAMES.items()],width=48,state='readonly',height=18)
    box.current(list(NAMES).index(c['code']))
    box.pack(fill='x')
    note=ttk.Label(pane,wraplength=410)
    note.pack(fill='x',pady=8)
    params=ttk.Frame(pane)
    params.pack(fill='x')
    ttk.Label(pane,text='战斗中显示的描述（空白使用原作提示）').pack(anchor='w',pady=(10,3))
    desc=ttk.Entry(pane)
    desc.insert(0,c['description'])
    desc.pack(fill='x')
    inputs=[]
    def show(event=None):
        k=list(NAMES)[box.current()]
        if event:desc.delete(0,'end')
        note.config(text=NOTES.get(k,'战斗胜利后检查条件。百分比填整数，技能栏位从 1 开始。'))
        for w in params.winfo_children():w.destroy()
        inputs.clear()
        for i,key in enumerate(fields(k)):
            r=ttk.Frame(params)
            r.pack(fill='x',pady=3)
            ttk.Label(r,text=key,width=13).pack(side='left')
            opts=OPTIONS.get(key)
            table={'状态':'states','第二状态':'states','龙魂':'dragons'}.get(key)
            v=c['args'][i] if k==c['code'] else opts[0] if opts else 1
            if table:
                opts=[str(n)+' '+t['name'] for n,t in catalog(table).items()]
                v=next((x for x in opts if x.split()[0]==str(v)),str(v))
            w=ttk.Combobox(r,values=opts,state='readonly') if opts else ttk.Entry(r)
            if opts:w.set(v)
            else:w.insert(0,v)
            w.pack(side='left',expand=True,fill='x')
            inputs.append((key,w))
    def save():
        try:
            val=dict(code=list(NAMES)[box.current()],args=[w.get() if k in OPTIONS else int(w.get().split(' ')[0]) for k,w in inputs],description=desc.get())
            validate(val)
            app.row['contract']=val
            app.contract_label.set(NAMES[val['code']]+'  '+' '.join(map(str,val['args'])))
            win.destroy()
        except ValueError as e:messagebox.showerror('契约参数',str(e),parent=win)
    box.bind('<<ComboboxSelected>>',show)
    show()
    ttk.Button(pane,text='应用条件',command=save,style='Accent.TButton').pack(pady=(12,0))
