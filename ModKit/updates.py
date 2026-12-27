"""Opt-in release checks. Only trusted repository URLs are constructed here."""
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser

from project import VERSION

REPO='josnil/dragonspirits-modkit'
PAGE='https://github.com/'+REPO+'/releases'
API='https://api.github.com/repos/'+REPO+'/releases/latest'
HOME=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'DragonSpirits-ModKit'
SETTINGS=HOME/'updates.json'
LIMIT=64*1024*1024

def version_number(text):
    if not isinstance(text,str) or not re.fullmatch(r'v?\d{1,6}\.\d{1,6}\.\d{1,6}',text,re.ASCII):
        raise ValueError('无法识别正式版版本号')
    return tuple(map(int,text.lstrip('v').split('.')))

def parse_release(data):
    if not isinstance(data,dict) or data.get('draft') or data.get('prerelease'):
        raise ValueError('没有可用的正式版信息')
    tag=data.get('tag_name')
    number=version_number(tag)
    filename='DragonSpirits-ModKit-'+tag.lstrip('v')+'.zip'
    result=dict(tag=tag,newer=number>version_number(VERSION),page=PAGE+'/tag/'+tag,
                notes=str(data.get('body') or '此版本暂无说明。')[:12000],asset=None)
    for a in data.get('assets',[]):
        digest=a.get('digest') or ''
        if (a.get('name')==filename and a.get('state')=='uploaded' and
            re.fullmatch('sha256:[0-9a-fA-F]{64}',digest) and 0<a.get('size',0)<=LIMIT):
            result['asset']=(PAGE+'/download/'+tag+'/'+filename,filename,digest[7:].lower(),a['size'])
            break
    return result

def request(url):
    req=urllib.request.Request(url,headers={'User-Agent':'DragonSpirits-ModKit/'+VERSION})
    response=urllib.request.urlopen(req,timeout=12)
    if not response.geturl().startswith('https://'):
        response.close()
        raise ValueError('下载地址必须使用 HTTPS')
    return response

def public_release():
    # Public fallback if the API's shared anonymous quota is exhausted.
    with request(PAGE+'/latest') as res:url=res.geturl()
    if not url.startswith(PAGE+'/tag/'):raise ValueError('无法确认最新发布地址')
    tag=url[len(PAGE+'/tag/'):]
    version_number(tag)
    result=parse_release(dict(tag_name=tag,body='通过 GitHub 发布页检查。点击「打开发布页」查看详细说明。'))
    name='DragonSpirits-ModKit-'+tag.lstrip('v')+'.zip'
    link=PAGE+'/download/'+tag+'/'+name
    try:
        with request(PAGE+'/expanded_assets/'+tag) as res:
            html=res.read(1048576).decode('utf8','replace')
        for row in html.split('</li>'):
            if ('href="'+link.removeprefix('https://github.com')+'"') not in row:continue
            hashes=set(re.findall(r'sha256:([a-fA-F0-9]{64})\b',row))
            if len(hashes)==1:
                result['asset']=(link,name,hashes.pop().lower(),None)
            break
    except OSError:pass
    return result

def latest():
    try:
        with request(API) as res:data=res.read(1048577)
    except OSError:
        return public_release()
    if len(data)>1048576:raise ValueError('版本信息异常')
    return parse_release(json.loads(data))

def download(asset,folder):
    url,name,digest,size=asset
    target=folder/name
    if target.exists():
        if target.stat().st_size<=(size or LIMIT) and hashlib.sha256(target.read_bytes()).hexdigest()==digest:
            return target
        raise ValueError('同名文件已存在且校验值不同，请移动旧文件后重试。')
    sha=hashlib.sha256()
    total=0
    with tempfile.NamedTemporaryFile(dir=folder,delete=False,suffix='.part') as out:
        tmp=Path(out.name)
    try:
        with request(url) as res,tmp.open('wb') as stream:
            while chunk:=res.read(65536):
                total+=len(chunk)
                if total>(size or LIMIT):raise ValueError('安装包大小异常')
                sha.update(chunk)
                stream.write(chunk)
        if (size is not None and total!=size) or sha.hexdigest()!=digest:raise ValueError('安装包校验失败，已丢弃本次下载。')
        tmp.rename(target)
        return target
    finally:tmp.unlink(missing_ok=True)

def settings():
    try:
        d=json.loads(SETTINGS.read_text('utf8'))
        return d.get('auto') is True,int(d.get('last',0))
    except (OSError,ValueError,TypeError,AttributeError):return False,0

class Updates:
    def __init__(self,app,parent):
        import tkinter as tk
        from tkinter import ttk
        self.app=app
        self.win=self.release=self.busy=None
        enabled,self.last=settings()
        self.auto=tk.BooleanVar(value=enabled)
        self.status=tk.StringVar()
        self.caption='检查更新   ·   v'+VERSION
        self.button=ttk.Button(parent,text=self.caption,command=self.open)
        self.button.pack(side='bottom',fill='x',pady=(8,0))
        if enabled and not 0<=time.time()-self.last<86400:
            app.after(2200,self.background)

    def save(self):
        try:
            HOME.mkdir(parents=True,exist_ok=True)
            SETTINGS.write_text(json.dumps(dict(auto=self.auto.get(),last=self.last)),'utf8')
        except OSError:self.status.set('无法保存偏好设置，请检查用户目录权限。')

    def background(self):
        if self.auto.get() and not self.busy and not self.release:self.run()

    def open(self):
        import tkinter as tk
        from tkinter import ttk
        if self.win:
            self.win.lift()
            return
        win=self.win=tk.Toplevel(self.app)
        win.title('工坊更新')
        win.geometry('610x400')
        win.transient(self.app)
        def close():
            self.win=None
            win.destroy()
        win.protocol('WM_DELETE_WINDOW',close)
        pane=ttk.Frame(win,padding=16)
        pane.pack(fill='both',expand=True)
        ttk.Label(pane,text='龙魂 MOD 工坊     v'+VERSION,style='Hero.TLabel').pack(anchor='w')
        ttk.Label(pane,textvariable=self.status,wraplength=560).pack(anchor='w',pady=8)
        opts=ttk.Frame(pane)
        opts.pack(side='bottom',fill='x')
        self.check=ttk.Button(opts,text='重新检查',command=self.run)
        self.check.pack(side='left')
        ttk.Button(opts,text='打开发布页',command=lambda:webbrowser.open(self.release['page'] if self.release else PAGE)).pack(side='left',padx=6)
        self.fetch=ttk.Button(opts,text='下载安装包',style='Accent.TButton',command=self.get)
        self.fetch.pack(side='right')
        ttk.Checkbutton(pane,text='启动时在后台检查正式版更新（每 24 小时最多一次）',
                        variable=self.auto,command=self.save).pack(side='bottom',anchor='w',pady=10)
        self.notes=tk.Text(pane,wrap='word',height=6,bd=0,padx=10,pady=8,spacing3=5)
        self.notes.pack(fill='both',expand=True)
        if self.busy or self.release:self.render()
        else:self.run()

    def render(self):
        if not self.win:return
        self.check.configure(state='disabled' if self.busy else 'normal')
        ready=self.release and self.release['newer'] and self.release['asset']
        self.fetch.configure(state='normal' if ready and not self.busy else 'disabled')
        self.notes.configure(state='normal')
        self.notes.delete('1.0','end')
        self.notes.insert('end',self.release['notes'] if self.release else '仅查询 GitHub 公开正式版，不上传项目或存档。网络不可用时仍可继续编辑。')
        self.notes.configure(state='disabled')

    def get(self):
        from tkinter import filedialog
        folder=filedialog.askdirectory(parent=self.win,title='选择安装包保存目录')
        if folder:self.run(Path(folder))

    def run(self,folder=None):
        if self.busy:return
        self.busy=True
        result=queue.Queue()
        if folder:
            asset=self.release['asset']
            self.status.set('正在下载安装包，完成后将核对 SHA-256…')
        else:
            self.status.set('正在连接 GitHub 检查正式版…')
        self.render()
        def worker():
            try:result.put(download(asset,folder) if folder else latest())
            except Exception as exc:result.put(exc)
        def poll():
            if result.empty():
                self.app.after(120,poll)
                return
            self.busy=False
            value=result.get()
            if isinstance(value,Exception):
                msg='GitHub 请求受限，请稍后重试。' if isinstance(value,urllib.error.HTTPError) and value.code in (403,429) else str(value)
                self.status.set(('下载失败  ' if folder else '检查失败  ')+msg[:150])
            elif folder:
                self.status.set('校验通过，已保存至 '+str(value)+'。保存工作并退出游戏和工坊，解压到独立目录后运行 Setup.cmd。')
            else:
                self.release=value
                self.last=int(time.time())
                tag=value['tag']
                self.button.configure(text='发现新版   '+tag if value['newer'] else self.caption)
                if value['newer']:
                    self.status.set('最新正式版  '+tag+('   可下载并校验安装包。' if value['asset'] else '   请到发布页查看安装包。'))
                else:self.status.set('已是最新或更高版本。GitHub 正式版  '+tag)
            if not folder and self.auto.get():
                self.last=int(time.time())
                self.save()
            self.render()
        threading.Thread(target=worker,daemon=True).start()
        self.app.after(120,poll)
