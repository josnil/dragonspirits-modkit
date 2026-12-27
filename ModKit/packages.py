"""Portable bundles. ZIP member names are matched against the project, never extracted."""
from pathlib import Path
import hashlib,io,json,re,time,zipfile,struct
import project as ds
import proposals,scripts,library

LIMIT=64*1024*1024

def inbox(name=''):
    folder=ds.ROOT/'ModKit'/'Packages'
    if name:ds.check(not re.fullmatch(r'con|prn|aux|nul|com[0-9]|lpt[0-9]',name.split('.')[0]) and re.fullmatch(r'[a-z][a-z0-9_.-]{0,86}\.dsmod',name),'文件名应为小写英文、数字、点、下划线或短横线，以 .dsmod 结尾')
    path=folder/name
    ds.check(path.resolve()==path,'禁止链接')
    return path

def members(p):
    slug=p['slug']
    art=ds.path_for(slug).with_suffix('')
    for k in ds.KINDS:
        for r in p[k]:
            n=r['id']
            for prefix in {'dragons':'cd','relics':'i'}.get(k,''):
                name=f'{prefix}_{n}.png'
                yield 'art/'+name,art/name,None
            for hook in (['dragons','ai','battle','contracts'] if k=='dragons' else
                         ['collections'] if r.get('kind')=='收藏' else [k]):
                yield f'drafts/{hook}_{n}.txt',proposals.draft(slug,hook,n),(slug,hook,n)

def checked(path):
    ds.check(path.resolve()==path and not path.is_symlink(),'拒绝链接 '+path.name)
    if path.exists():ds.check(path.is_file() and path.stat().st_nlink==1 and path.stat().st_size<=LIMIT,'文件过大或不是普通文件')
    return path

def check_file(name,b):
    if name.startswith('drafts/'):
        ds.check(len(b)<65000 and b.decode().strip() and b'\x00' not in b,'无效的代码草稿')
    else:
        ds.check(b.startswith(b'\x89PNG\r\n\x1a\n') and b[12:16]==b'IHDR' and len(b)>=33,'无效的 PNG')
        w,h=struct.unpack('>II',b[16:24])
        ds.check(0<w<=4096 and 0<h<=4096 and (not name.startswith('art/i_') or w==h==24),'素材尺寸无效')

def export(slug,path=None,include_code=False):
    p,_=ds.read(slug)
    ds.validate(p)
    p['enabled']=False
    path=path or inbox(slug+'-'+p['version']+'-'+str(time.time_ns())+'.dsmod')
    checked(path)
    buf=io.BytesIO()
    total=0
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        data=json.dumps(p,ensure_ascii=False,indent=2).encode()
        z.writestr('project.json',data)
        total+=len(data)
        for name,src,hook in members(p):
            if hook:
                if not include_code:continue
                body,_,_=scripts.read_local(scripts.script_path(*hook),hook[1])
                if not body.strip():continue
                data=body.encode()
            elif checked(src).is_file():data=src.read_bytes()
            else:continue
            check_file(name,data)
            total+=len(data)
            ds.check(total<=LIMIT and len(z.filelist)<1024,'包超过 64 MB 或 1024 个文件')
            z.writestr(name,data)
    data=buf.getvalue()
    ds.check(len(data)<=LIMIT,'包过大')
    proposals.put(path,data)
    return dict(file=path.name,sha256=hashlib.sha256(data).hexdigest(),files=len(z.filelist))

def unpack(path,sha256='',revision='',apply=False,slot=None):
    raw=checked(path).read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if apply:ds.check(digest==sha256,'包内容已改变，请重新预览')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        ds.check(all(f.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) for f in z.infolist()),'压缩格式不支持')
        ds.check(len(set(names))==len(names)<=1024 and 'project.json' in names,'无效的包目录')
        ds.check(sum(f.file_size for f in z.infolist())<=LIMIT and z.getinfo('project.json').file_size<=1048576,'超出解包上限')
        p=ds.normalize(json.loads(z.read('project.json').decode('utf-8-sig')))
        ds.validate(p)
        slug=p['slug']
        dest=ds.path_for(slug)
        old,rev=ds.read(slug) if dest.exists() else (None,'')
        srcslot=p['slot']
        p['slot']=old['slot'] if old else library.available(srcslot)
        ds.check(p['slot'],'槽位已满')
        if apply:ds.check(revision==rev and slot==p['slot'],'安装目标已改变，请重新预览')
        p['enabled']=bool(old and old['enabled'])
        issues=[]
        if old:
            if library.version(p['version'])<=library.version(old['version']):issues.append('同名包只能升级至更高版本')
            for k in ds.KINDS:
                new={r['id']:r for r in p[k]}
                for r in old[k]:
                    q=new.get(r['id'])
                    if not q or q.get('kind')!=r.get('kind'):issues.append('旧编号消失或类型改变 '+k+str(r['id']))
                    elif k=='maps' and (len(q['rows'])<len(r['rows']) or len(q['rows'][0])<len(r['rows'][0])):
                        issues.append('旧地图缩小 '+str(r['id']))
        allowed={n:f for n,f,_ in members(p)}
        files={}
        for n in names:
            if n=='project.json':continue
            ds.check(n in allowed,'意外文件 '+n)
            target=checked(allowed[n])
            data=z.read(n)
            check_file(n,data)
            if target.exists() and target.read_bytes()!=data and (not old or n.startswith('drafts/')):
                issues.append('已有同名素材或草稿，请先移走 '+n)
            files[target]=data
    info=dict(slug=slug,title=p['title'],version=p['version'],upgrade=bool(old),enabled=p['enabled'],
              original_slot=srcslot,slot=p['slot'],dependencies=p['dependencies'],revision=rev,sha256=digest,
              drafts=[n for n in names if n.startswith('drafts/')],assets=sum(n.startswith('art/') for n in names),
              blocked=issues,diagnostics=library.report(p))
    if not apply:return info
    ds.check(not issues,'；'.join(issues))
    if old:
        ds.check(not p['enabled'] or not info['diagnostics']['problems'].get(slug),'启用中的包存在冲突')
    library.guard(p)
    restore={}
    backup=ds.MODS/'backups'/f'{slug}-{time.time_ns()}'
    try:
        for target,b in files.items():
            prev=target.read_bytes() if target.exists() else None
            if prev==b:continue
            if prev is not None:proposals.put(checked(backup/target.name),prev)
            restore[target]=prev
            proposals.put(target,b)
        return ds.save(p,rev)
    except Exception:
        for f,prev in restore.items():
            if prev is None:f.unlink(missing_ok=True)
            else:proposals.put(f,prev)
        raise
