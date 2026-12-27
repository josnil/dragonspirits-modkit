"""Local Ruby editor. No part of this module is imported by the MCP service."""
import queue
import proposals
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from scripts import HOOKS, wrap, script_path, read_local, write_local, suggested_example
from ruby_check import compile_only, scan, format_body, TOKENS, KEYWORDS, Diagnostic

NAVY='#15283a'
MONO=('Consolas',12)

class CodePage(tk.Toplevel):
    def __init__(self,parent,slug,kind,record):
        local=record['id']
        path=script_path(slug,kind,local)
        source,enabled,self.raw=read_local(path,kind)
        super().__init__(parent)
        self.title('本地 Ruby 代码  ·  '+record['name'])
        self.geometry('%dx%d'%(min(1130,self.winfo_screenwidth()-50),min(740,self.winfo_screenheight()-100)))
        self.minsize(870,545)
        self.transient(parent)
        self.grab_set()
        self.kind,self.path=kind,path
        self.hook=h=HOOKS[kind]
        self.pending=None
        self.busy=False
        self.example=tk.StringVar(value=suggested_example(kind,record))
        self.status=tk.StringVar()
        self.pos=tk.StringVar()
        self.mode=tk.StringVar()
        self.set_mode(enabled)
        band=tk.Frame(self,bg=NAVY,padx=14,pady=11)
        band.pack(fill='x')
        tk.Label(band,text=f'{record["name"]}    /    {h.title}',font=('Microsoft YaHei UI',13,'bold'),bg=NAVY,fg='white').pack(side='left')
        tk.Label(band,textvariable=self.mode,bg=NAVY,fg='#84dfcd').pack(side='right')
        foot=ttk.Frame(self,padding=(12,6))
        foot.pack(side='bottom',fill='x')
        ttk.Label(foot,textvariable=self.pos).pack(side='right')
        self.feedback=ttk.Label(foot,textvariable=self.status,wraplength=730)
        self.feedback.pack(side='left')
        controls=ttk.Frame(self,padding=(10,6))
        controls.pack(fill='x')
        self.controls=[]
        for text,fn in [('检查语法  F5',self.verify),('整理缩进',self.indent),('保存并停用',lambda:self.verify(False)),('保存并启用',lambda:self.verify(True))]:
            b=ttk.Button(controls,text=text,command=fn,style='Accent.TButton' if '启用' in text else 'TButton')
            b.pack(side='left',padx=4)
            self.controls.append(b)
        proposal=proposals.draft(slug,kind,local)
        self.reviewed=None
        if proposal.is_file():
            def review():
                if self.busy:return
                if self.text()!=self.last and not messagebox.askyesno('载入草稿','要替换编辑区的修改吗？可撤销。',parent=self):return
                body=proposal.read_text('utf8')
                self.reviewed=(proposal,body)
                self.replace(body)
                self.enabled=False
                self.mode.set('MCP 待审 · 尚未保存')
                self.note('请逐行审核，原有代码暂时保持原状态。须明确选择保存并启用。')
            self.load_draft=ttk.Button(controls,text='载入待审草稿',command=review)
            self.load_draft.pack(side='left')
        ttk.Label(controls,text=f'{slug}  /  {path.name}',style='Tip.TLabel').pack(side='right')
        frame=ttk.Frame(self,padding=(12,2))
        frame.pack(fill='both',expand=True)
        frame.columnconfigure(0,weight=3,uniform='code')
        frame.columnconfigure(1,weight=2,uniform='code')
        frame.rowconfigure(0,weight=1)
        left=tk.Frame(frame,bg=NAVY)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,10))
        code='lambda do |'+h.args+'|'
        tk.Label(left,text=code,anchor='w',font=MONO,bg='#254359',fg='#b3ebec',padx=12,pady=6).pack(fill='x')
        tk.Label(left,text='end',anchor='w',font=MONO,bg='#254359',fg='#b3ebec',padx=12,pady=6).pack(side='bottom',fill='x')
        opts=dict(font=MONO,relief='flat',highlightthickness=0,bd=0,pady=8,wrap='none',height=4,spacing3=3)
        self.gutter=tk.Text(left,width=4,bg='#193346',fg='#91aebf',state='disabled',takefocus=False,**opts)
        self.gutter.pack(side='left',fill='y')
        self.box=w=tk.Text(left,width=1,bg=NAVY,fg='#edf6fe',insertbackground='white',selectbackground='#396788',
                           padx=8,undo=True,autoseparators=True,**opts)
        vs=ttk.Scrollbar(left,command=w.yview)
        vs.pack(side='right',fill='y')
        hs=ttk.Scrollbar(left,orient='horizontal',command=w.xview)
        hs.pack(side='bottom',fill='x')
        def sync(a,b):
            vs.set(a,b)
            self.gutter.yview_moveto(a)
        w.configure(yscrollcommand=sync,xscrollcommand=hs.set)
        w.pack(fill='both',expand=True)
        self.gutter.bind('<MouseWheel>',lambda e:'break')
        for tag,color in [('comment','#8db4a2'),('keyword','#d8abff'),('string','#fad88a'),('number','#84dbfa'),('arg','#83e0cf')]:
            w.tag_configure(tag,foreground=color)
        w.tag_configure('bad',background='#793649',underline=True)
        right=ttk.Frame(frame)
        right.grid(row=0,column=1,sticky='nsew')
        ttk.Label(right,text='对应示例',style='Hero.TLabel').pack(anchor='w')
        choice=ttk.Combobox(right,values=list(h.examples),state='readonly',textvariable=self.example)
        choice.pack(fill='x',pady=(5,8))
        choice.bind('<<ComboboxSelected>>',self.preview)
        bottom=ttk.Frame(right)
        bottom.pack(side='bottom',fill='x')
        self.help=ttk.Label(bottom,text=h.notes,style='Tip.TLabel',wraplength=330,justify='left')
        self.help.pack(fill='x',pady=(8,4))
        self.risk=ttk.Label(bottom,text='本地 Ruby 具备游戏进程的文件和系统权限。请只启用自己信任的代码。项目数据需另行保存。',foreground='#874323',wraplength=330)
        self.risk.pack(fill='x',pady=4)
        def resize(e):
            for label in [self.help,self.risk]:label.config(wraplength=max(e.width-8,180))
        right.bind('<Configure>',resize)
        ttk.Button(right,text='用此示例替换左侧内容',command=self.insert_example).pack(side='bottom',fill='x',pady=4)
        self.sample=tk.Text(right,bg='#e2edee',fg=NAVY,wrap='char',font=('Consolas',11),bd=0,padx=10,pady=10,
                            width=1,height=4,spacing2=3,spacing3=5)
        self.sample.pack(fill='both',expand=True)
        self.preview()
        self.last=source if self.raw is not None else h.examples[self.example.get()]
        w.insert('1.0',self.last)
        w.edit_reset()
        w.edit_modified(False)
        w.bind('<<Modified>>',self.changed)
        w.bind('<Tab>',self.tab)
        w.bind('<Return>',self.newline)
        for evt in ['<KeyRelease>','<ButtonRelease-1>']:
            w.bind(evt,self.cursor)
        self.bind('<F5>',lambda e:self.verify())
        self.bind('<Control-s>',lambda e:self.verify(self.enabled))
        self.bind('<Escape>',lambda e:self.close())
        self.protocol('WM_DELETE_WINDOW',self.close)
        self.recolor()
        self.note('左侧已预填本功能示例，尚未启用。' if self.raw is None else '已载入本地代码。F5 检查，Ctrl+S 保持当前启用状态保存。')
        w.focus_set()

    def set_mode(self,enabled):
        self.enabled=enabled
        self.mode.set('Ruby 1.9.2   ·   '+('已启用' if enabled else '未启用'))
    def note(self,text,error=False):
        self.status.set(text)
        self.feedback.configure(foreground='#ae2641' if error else '#12645f')
    def text(self):return self.box.get('1.0','end-1c')
    def preview(self,e=None):
        self.sample.config(state='normal')
        self.sample.delete('1.0','end')
        self.sample.insert('1.0',self.hook.examples[self.example.get()])
        self.sample.config(state='disabled')
    def replace(self,body):
        self.box.edit_separator()
        self.box.replace('1.0','end-1c',body)
        self.box.edit_separator()
        self.box.focus_set()
    def insert_example(self):
        if self.busy:return
        sample=self.hook.examples[self.example.get()]
        if self.text()==sample:return
        if self.text().strip() and not messagebox.askyesno('替换编辑区','要用示例替换左侧代码吗？可按 Ctrl+Z 撤销。',parent=self):return
        self.replace(sample)
    def cursor(self,e=None):
        row,col=self.box.index('insert').split('.')
        self.pos.set(f'行 {row}   列 {int(col)+1}')
    def changed(self,e=None):
        if not self.box.edit_modified():return
        self.box.edit_modified(False)
        if self.pending:self.after_cancel(self.pending)
        self.pending=self.after(220,self.recolor)
    def recolor(self):
        self.pending=None
        w=self.box
        body=self.text()
        lines=body.split('\n')
        top=w.yview()[0]
        self.gutter.configure(state='normal')
        self.gutter.delete('1.0','end')
        self.gutter.insert('1.0','\n'.join(f'{n:3d}' for n in range(1,len(lines)+1)))
        self.gutter.configure(state='disabled')
        self.gutter.yview_moveto(top)
        self.cursor()
        for t in ('comment','keyword','string','number','arg','bad'):w.tag_remove(t,'1.0','end')
        if len(body)>65536:
            self.note('函数太长，请缩短到 64 KB 以内。',True)
            return
        for i,line in enumerate(lines,1):
            for m in TOKENS.finditer(line):
                word=m.group()
                tag=m.lastgroup
                if word in KEYWORDS:tag='keyword'
                elif word in self.hook.args.split(', '):tag='arg'
                elif word.isdigit():tag='number'
                if tag not in ('word','punct'):
                    w.tag_add(tag,f'{i}.{m.start()}',f'{i}.{m.end()}')
        _,hint=scan(body)
        if hint:
            self.mark(hint.line)
            self.note('预检提示  '+str(hint)+'。按 F5 确认。',True)
        elif not self.busy:self.note('已修改。按 F5 用游戏自带的 Ruby 编译检查。')
    def mark(self,n):
        self.box.tag_add('bad',f'{n}.0',f'{n}.end+1c')
    def tab(self,e):
        self.box.insert('insert','  ')
        return 'break'
    def newline(self,e):
        depths,_=scan(self.box.get('1.0','insert')+'\n')
        self.box.insert('insert','\n'+'  '*min(depths[-1],40))
        self.box.see('insert')
        return 'break'
    def indent(self):
        try:self.replace(format_body(self.text()))
        except ValueError as e:self.note(str(e),True)
    def set_busy(self,value):
        self.busy=value
        for b in self.controls:b.config(state='disabled' if value else 'normal')
        self.box.config(state='disabled' if value else 'normal')
    def verify(self,enable=None):
        if self.busy:return 'break'
        if self.pending:
            self.after_cancel(self.pending)
            self.recolor()
        body=self.text()
        self.set_busy(True)
        self.note('正在调用 RGSS3 检查语法，不运行代码…')
        result=queue.Queue()
        def worker():
            try:
                compile_only(wrap(self.kind,body,True),body)
                result.put(None)
            except Exception as e:result.put(e)
        def poll():
            if result.empty():
                self.after(60,poll)
                return
            self.set_busy(False)
            self.box.tag_remove('bad','1.0','end')
            err=result.get()
            if err:
                if isinstance(err,Diagnostic):
                    self.mark(err.line)
                    self.box.see(f'{err.line}.0')
                self.note(str(err),True)
                return
            self.note('Ruby 语法通过。运行效果仍需在游戏中验证。')
            if enable is None:return
            if enable and not messagebox.askyesno('启用本地 Ruby','此代码会在游戏进程内执行，具备完整本机权限。确认已审阅并信任代码，保存并启用吗？',parent=self):return
            try:
                self.raw=write_local(self.path,self.kind,body,enable,self.raw)
                self.last=body
                self.set_mode(enable)
                if self.reviewed:
                    proposal,original=self.reviewed
                    if proposal.is_file() and proposal.read_text('utf8')==original:
                        proposal.replace(proposal.with_suffix('.reviewed'))
                        self.load_draft.pack_forget()
                    self.reviewed=None
                self.note('本地代码已保存并'+('启用' if enable else '停用')+'。重启游戏后生效。')
            except Exception as e:self.note(str(e),True)
        threading.Thread(target=worker,daemon=True).start()
        self.after(60,poll)
        return 'break'
    def close(self):
        if self.busy:return
        if self.text()!=self.last and not messagebox.askyesno('尚未保存','放弃未保存的代码修改吗？',parent=self):return
        if self.pending:self.after_cancel(self.pending)
        self.destroy()
