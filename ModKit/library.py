"""Project identities, dependencies and reference checks. No save data is opened."""
import re
import zlib
import project as ds

DEFAULTS=dict(version='1.0.0',dependencies={},conflicts=[],ai=[],rules=[],states=[],plugins=[])
EXT=re.compile(r'([a-z][a-z0-9_]{0,31}):(maps|dragons|skills|relics|talents|stories):([1-9][0-9]?)')
OPS={'对战':'dragons','若契约':'dragons','赠送':'relics','传送':'maps'}

def version(v):
    ds.check(isinstance(v,str) and re.fullmatch(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}',v),'版本请填三段数字，例如 1.0.0')
    return tuple(map(int,v.split('.')))

def meta(p):
    version(p.get('version','1.0.0'))
    deps=p.get('dependencies',{})
    bad=p.get('conflicts',[])
    ds.check(type(deps)==dict and type(bad)==list,'依赖应为对象，冲突应为列表')
    for slug in list(deps)+bad:
        ds.path_for(slug)
        ds.check(slug!=p['slug'],'不能依赖或排斥自身')
    for v in deps.values():version(v)
    ds.check(not set(deps).intersection(bad),'同一项目不能同时设为依赖与冲突')

def external(v,k,deps):
    m=isinstance(v,str) and EXT.fullmatch(v)
    return bool(m and m[2]==k and m[1] in deps)

def links(p):
    for d in p['dragons']:
        for k in ('skills','talents'):
            for ref in d[k]:
                if type(ref)==str:
                    yield d['name'],(p['slug']+':'+k+':'+ref[1:] if ref.startswith('@') else ref)
    for s in p['stories']:
        yield s['name'],f"{p['slug']}:maps:{s['map']}"
        for i,line in enumerate(s['script'].splitlines(),1):
            op,_,arg=line.strip().partition(' ')
            if op in OPS:
                arg=arg.strip()
                if arg.isdecimal():arg=str(int(arg))
                yield f"{s['name']} 第{i}行",arg if ':' in arg else f"{p['slug']}:{OPS[op]}:{arg}"
    if p['entry']:yield '入口',f"{p['slug']}:maps:{p['entry']}"
    for m in p['maps']:
        for ev in m.get('rm',{}).get('events',[]):
            for page in ev[3]:
                for code,_,args in page[-1]:
                    if code==201:yield m['name']+' 传送',f"{p['slug']}:maps:{args[1]}"
    import combat
    for r in combat.rows(p,'ai'):yield '战斗 AI',f"{p['slug']}:dragons:{r['dragon']}"
    for r in combat.rows(p,'rules'):yield r['event'],f"{p['slug']}:{r['kind']}:{r['owner']}"

def installed():
    mods={}
    failures={}
    for f in sorted(ds.MODS.glob('*.json')):
        try:
            p,_=ds.read(f.stem)
            ds.validate(p)
            mods[f.stem]=p
        except Exception as e:failures[f.stem]=[str(e)]
    return mods,failures

def profile(mods):
    s='-'.join(f"{p['slot']}_{p['slug']}" for p in sorted(mods.values(),key=lambda m:m['slot']) if p['enabled'])
    return 'Save/DSMods/'+(str(zlib.crc32(s.encode())) if len(s)>100 else s) if s else 'Save'

def report(candidate=None):
    mods,bad=installed()
    if candidate is not None:
        ds.validate(candidate)
        import copy
        mods[candidate['slug']]=ds.normalize(copy.deepcopy(candidate))
        bad.pop(candidate['slug'],None)
    errors={slug:[] for slug in mods}
    order=[]
    def issue(n,t):
        if t not in errors[n]:errors[n].append(t)
    for n,p in mods.items():
        for other,q in mods.items():
            if n==other:continue
            if p['slot']==q['slot']:issue(n,'槽位重复 '+other)
            if q['enabled'] and (other in p.get('conflicts',[]) or n in q.get('conflicts',[])):
                issue(n,'与已启用项目互斥 '+other)
        for m in p['maps']:
            mid=1000+p['slot']*100+m['id']
            if (ds.ROOT/'Data'/f'Map{mid}.rvdata2').exists():issue(n,'与原作地图冲突 '+str(mid))
        for dep,v in p.get('dependencies',{}).items():
            q=mods.get(dep)
            if not q:issue(n,f'缺少依赖 {dep} ≥ {v}')
            elif version(q['version'])<version(v):issue(n,f'{dep} 需要 ≥ {v}，本机为 '+q['version'])
            elif not q['enabled']:issue(n,'需先启用 '+dep)
        for label,ref in links(p):
            slug,k,num=ref.split(':')
            if slug!=n and slug in mods and not any(x['id']==int(num) for x in mods[slug][k]):
                issue(n,label+' 引用不存在 '+ref)
    def visit(n,path):
        if n in path:
            cycle=path[path.index(n):]
            for x in cycle:issue(x,'循环依赖 '+' → '.join(cycle+[n]))
            return
        if n in order:return
        for d in sorted(mods[n].get('dependencies',{})):
            if d in mods:
                visit(d,path+[n])
                if errors[d]:issue(n,'依赖异常 '+d)
        order.append(n)
    for n in sorted(mods):visit(n,[])
    return dict(problems={**bad,**{k:v for k,v in errors.items() if v}},
                order=[k for k in order if mods[k]['enabled'] and not errors[k]],
                active=[k for k,p in mods.items() if p['enabled']],profile=profile(mods))

def guard(p):
    # Broken or disabled packages can be repaired without turning them on.
    r=report(p)
    if p['enabled']:
        for n in [p['slug']]+r['active']:
            if n in r['problems']:raise ValueError(n+' · '+'；'.join(r['problems'][n]))
    else:
        for n in r['active']:
            if p['slug'] in ds.read(n)[0]['dependencies']:
                raise ValueError('请先停用依赖此项目的 '+n)
    return r

def refs(target,extra=None):
    ds.check(EXT.fullmatch(target),'引用格式应为 tidepool:skills:1')
    mods,_=installed()
    if extra:mods[extra['slug']]=extra
    return [dict(slug=n,source=label) for n,p in mods.items() for label,v in links(p) if v==target]

def dependencies(p):
    for n in p.get('dependencies',{}):
        try:yield ds.read(n)[0]
        except (OSError,KeyError,ValueError):continue

def resolve(p,k,v):
    if isinstance(v,int):return ds.catalog(k).get(v)
    if v.startswith('@'):return next((r for r in p[k] if '@'+str(r['id'])==v),None)
    if not external(v,k,p.get('dependencies',{})):return None
    slug,_,i=v.split(':')
    return next((r for q in dependencies(p) if q['slug']==slug for r in q[k] if r['id']==int(i)),None)

def available(preferred=0):
    used={it.get('slot') for it in ds.projects()}
    return next((n for n in [preferred]+list(range(1,81)) if 1<=n<=80 and n not in used),None)
