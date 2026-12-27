"""Shared authoring, validation and storage for Dragon Spirits. Python 3.10+."""
import hashlib
import contracts
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from functools import lru_cache

import copy
import library
VERSION = '2.0.0'
ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / 'Mods'
KINDS = dict(maps='地图', stories='剧情', dragons='龙魂', skills='技能', talents='天赋', relics='遗物')
ELEMENTS = 'water fire thunder earth wind light dark'.split()
STATS = '生命 攻击 防御 魔攻 魔防 敏捷'.split()
TILES = {'.':'沙地', '=':'石径', '+':'浅滩', '*':'草地', '~':'深水', '#':'礁石','o':'贝壳',':':'海星','P':'棕榈'}
GRAPHICS = ['!$Blueflame', '$crystal', '!$chest', '!$arrow', '!$Flame_4c']
PASSIVE = dict(direction='攻击', element='all', percent=15, below=100)
DEFAULTS = {
    'maps': dict(x=10,y=11,rows=['~'*20]+['~'+'.'*18+'~']*13+['~'*20]),
    'stories': dict(map=1,x=10,y=7,graphic=GRAPHICS[0],trigger='确认',script='说 海风吹过，水面泛起涟漪。'),
    'dragons': dict(desc='来自远海的龙魂。',area='海岸',element='water',art=2,level=8,
                    stats=[100,90,95,120,95,110],skills=[151,163,154,165,166,189,542,335,195,313],talents=[4,5],
                    stars=1,contract=contracts.default(),gold=50),
    'skills': dict(desc='造成水系魔法伤害。',element='water',category='魔法',power=120,
                   cost=20,icon=3,animation=178,heal=0,sp=0,buff='无',debuff='无',stages=1),
    'talents': dict(desc='技能威力提高15%。',icon=0,**PASSIVE),
    'relics': dict(desc='装备后技能威力提高15%。',icon=81,kind='加护',rarity=2,price=500,
                   stat='全属性',gain=3,**PASSIVE)
}
OPTIONS = {'element':ELEMENTS,'category':['物理','魔法','辅助'],'graphic':GRAPHICS,
           'trigger':['确认','踩踏'],'buff':['无']+STATS[1:],'debuff':['无']+STATS[1:],'direction':['攻击','防守'],
           'kind':['加护','收藏'],'stat':['全属性']+STATS}
LIMITS = dict(id=(1,99),x=(0,99),y=(0,99),map=(1,99),art=(1,162),level=(0,20),
              stars=(1,4),gold=(0,99999),power=(0,2000),cost=(0,100),
              icon=(0,719),animation=(0,780),heal=(0,100),sp=(0,100),stages=(1,5),
              percent=(0,300),below=(1,100),rarity=(1,5),price=(0,99999),gain=(1,100))
LABELS = dict(id='编号',name='名称',x='横坐标 X',y='纵坐标 Y',map='所在地图编号',graphic='事件行走图',
              trigger='触发方式',script='剧情指令',desc='说明',area='分布区域',element='属性',art='外观原型编号',
              level='野生等级',stats='六维',skills='技能池',talents='天赋',stars='星级',contract='契约条件',
              gold='掉落金币',category='类别',power='威力',cost='消耗 SP',icon='图标编号',animation='动画编号',
              heal='回复生命 %',sp='回复 SP',buff='强化自身',debuff='弱化对手',stages='强化 / 弱化级数',direction='威力修正',percent='幅度 %',
              below='自身血量不高于 %',kind='遗物类型',rarity='稀有度',price='价格',stat='全队属性',gain='增加值',
              rows='地形')
BLOCKED='~#P:'
HELP = """地图 20×15 到 100×100，坐标从 0 开始，x,y 是出生点。~ # P : 阻挡。入口填地图编号，0 隐藏。
剧情逐行写指令。说 文本｜询问 问题（是执行首段，否执行否则段）｜若标记 key｜若契约 龙魂编号｜若胜利｜否则｜结束
标记 key｜清除 key｜对战 龙魂编号｜赠送 遗物编号｜传送 地图编号｜返回｜等待 帧数｜停止
询问和各类若必须用结束收尾，可嵌套。传送、返回会结束本段。标记跟随存档。每行对白建议 24 字内。
技能池和天赋用整数表示原作编号，用字符串 @1 表示本项目编号 1。技能池前四项出战，天赋按 15/20 级解锁。
六维按生命、攻击、防御、魔攻、魔防、敏捷排列。技能池固定 10 项，前四项出战。星级 1～4。contract 按 mod_guide 的 contracts 设置，仍受原作限制。
天赋和加护按持有者 HP 上限条件修正指定属性技能威力。攻击增加，防守减少。收藏只用 stat 和 gain，在背包内全队生效。
项目文件名 slug 和槽位 slot 使用后保持不变。各类编号独立，均为 1..99。启用后重启游戏在自由移动时按 F6。"""

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def number(n, lo, hi, label):
    check(type(n) is int and lo <= n <= hi, f'{label} 应为 {lo} 至 {hi} 的整数')

def path_for(slug):
    check(isinstance(slug,str) and re.fullmatch('[a-z][a-z0-9_]{0,31}',slug)
          and not re.fullmatch('con|prn|aux|nul|com[0-9]|lpt[0-9]',slug), '项目代号请用小写字母开头，含字母、数字、下划线，最长 32 位')
    dest=MODS/(slug+'.json')
    check(MODS.resolve()==MODS and not dest.is_symlink() and dest.resolve().parent==MODS.resolve(), '禁止链接路径')
    return dest

def record(kind,i):
    return dict(id=i,name=f'新{KINDS[kind]}{i}',**json.loads(json.dumps(DEFAULTS[kind])))

def blank(slug,slot,title):
    path_for(slug)
    p=dict(**copy.deepcopy(library.DEFAULTS),slug=slug,slot=slot,title=title,enabled=False,entry=1,**{k:[] for k in KINDS})
    p['maps'].append(record('maps',1))
    p['stories'].append(dict(record('stories',1), name='归途',x=10,y=13,graphic='!$arrow',script='返回'))
    return p

@lru_cache
def learnings():
    # Read numeric pairs from the game's embedded table without running Ruby.
    import zlib
    file=ROOT/'Data'/'Scripts.rvdata2'
    if not file.exists():return {}
    raw=file.read_bytes()
    for m in re.finditer(rb'x[\x01\x9c\xda]',raw):
        try:chunk=zlib.decompress(raw[m.start():])
        except zlib.error:continue
        if b'SKILL_LEARNINGS=' not in chunk:continue
        rows=re.findall(rb'(?m)^(\d+),[^\n]*?"\{([^}]+)\}',chunk)
        return {int(i):list(map(int,re.findall(rb'=>\s*(\d+)',row))) for i,row in rows}
    return {}

def grades(stats,others=()):
    pool=[d['stats'] for d in catalog('dragons').values()]+list(others)
    return ['SABCDE'[next(j for j,q in enumerate((10,25,50,75,90,100))
                          if sum(x[i]>v for x in pool)+sum(x[i]==v for x in pool)//2<=(len(pool)+1)*q//100)]
            for i,v in enumerate(stats)]

@lru_cache
def catalog(kind):
    """Read only the byte-string pairs in this game's version of GameData."""
    table={'skills':'Skills','talents':'Talents','dragons':'Creatures','relics':'HoldItems','states':'States'}[kind]
    import io
    stream=io.BytesIO((ROOT/'GameData'/(table+'.rvdatax')).read_bytes())
    def take(n):
        b=stream.read(n)
        check(len(b)==n,'数据库不完整')
        return b
    def count():
        n=take(1)[0]
        if n==0:return 0
        if 1<=n<=4:return int.from_bytes(take(n),'little')
        return n-5
    def string():
        check(take(1)==b'"','不是原版数据对')
        return take(count()).decode('utf-8')
    check(take(3)==b'\x04\x08[','不支持的数据库')
    data={}
    for i in range(1,count()+1):
        check(take(2)==b'[\x07','数据对格式不同')
        name,body=string(),string()
        if not name.strip() or name.startswith('[') or not body.strip():continue
        info={'id':i,'name':name}
        for k,v in re.findall(r'^@(type|icon|category|power|sp_cost)\s*=\s*:?(\w+)',body,re.M):
            info[k]=v
        if kind=='skills' and info.get('category') not in ('1','2','3'): continue
        desc=re.search(r"""@desc\s*=\s*["'](.*?)["']\s*(?:\r*\n|$)""",body,re.S)
        info['desc']=' '.join(desc[1].split()) if desc else ''
        if kind=='dragons':
            nums=re.search(r'@base_params\s*=\s*\[([^]]+)\]',body)
            star=re.search(r'@rarity\s*=\s*(\d+)',body)
            if not nums:continue
            info['stats']=list(map(int,re.findall(r'\d+',re.sub(r'#[^\n]*','',nums[1]))))
            info['stars']=int(star[1]) if star else 1
            info['total']=sum(info['stats'])
            names=catalog('skills')
            info['skills']=[names.get(n,{}).get('name','未命名') for n in learnings().get(i,[])]
        data[i]=info
    return data

def validate_story(s, ids, deps=()):
    stack=[]
    lines=s['script'].splitlines()
    check(0<len(lines)<=256 and s['script'].strip(),'剧情为空或超过 256 行')
    for i,line in enumerate(lines,1):
        if not line.strip():continue
        op,_,arg=line.strip().partition(' ')
        arg=arg.strip()
        label=f"剧情 {s['id']} 第 {i} 行"
        if op in ('询问','若标记','若契约','若胜利'):stack.append([i,False])
        if op in ('说','询问'):
            check(0<len(arg)<=100,label+' 对白须为 1~100 字')
        elif op in ('标记','清除','若标记'):
            check(re.fullmatch(r'\w{1,32}',arg),label+' 需要标记名')
        elif op in ('传送','对战','若契约','赠送'):
            table={'传送':'maps','赠送':'relics'}.get(op,'dragons')
            check(library.external(arg,table,deps) or (arg.isdecimal() and int(arg) in ids[table]),label+' 引用了不存在的'+KINDS[table])
        elif op=='等待':
            check(arg.isdecimal() and 1<=int(arg)<=600,label+' 等待 1~600 帧')
        else:
            check(not arg and op in ('否则','结束','返回','停止','若胜利'),label+' 无效指令 '+op)
            if op=='否则':
                check(stack and not stack[-1][1],label+' 否则没有对应分支')
                stack[-1][1]=True
            if op=='结束':
                check(stack,label+' 多余的结束')
                stack.pop()
    if stack:raise ValueError(f"剧情 {s['id']} 第 {stack[-1][0]} 行缺少结束")

def validate(p):
    check(type(p) is dict and set(p)-set(library.DEFAULTS)==set(KINDS)|{'slug','slot','title','enabled','entry'},'项目字段不完整或有未知字段')
    path_for(p['slug'])
    library.meta(p)
    number(p['slot'],1,80,'项目槽位')
    number(p['entry'],0,99,'入口')
    check(type(p['enabled']) is bool,'enabled 必须是布尔值')
    check(isinstance(p['title'],str) and 0<len(p['title'].strip())<=22 and not re.search(r'[\x00-\x1f\\]',p['title']),'标题须为 1~22 字，不含控制符或反斜杠')
    check(len(json.dumps(p,ensure_ascii=False,indent=2).encode())<1024*1024,'项目超过 1 MB')
    ids={k:{} for k in KINDS}
    for kind in KINDS:
        check(isinstance(p[kind], list),KINDS[kind]+' 需要数组')
        for r in p[kind]:
            check(type(r) is dict and set(r)==set(record(kind,1))|({'rm'} if kind=='maps' and 'rm' in r else set()),KINDS[kind]+' 字段有误，请参考模板')
            for k,v in r.items():
                if k=="rm":continue
                label=f"{KINDS[kind]} {r['id']} · {LABELS[k]}"
                if k in LIMITS:number(v,*LIMITS[k],label)
                elif k in OPTIONS:
                    options=OPTIONS[k]+(['all'] if k=='element' and kind in ('talents','relics') else [])
                    check(v in options,label+' 可选 '+str(options))
                elif k not in ('stats','skills','talents','rows','contract'):
                    check(isinstance(v,str) and len(v)<=(20000 if k=='script' else 180 if k=='desc' else 36), label+' 太长或类型错误')
                    check(not re.search(r'[\x00-\x09\x0b-\x1f\\]',v) and (k=='script' or '\n' not in v),label+' 不支持控制符或反斜杠')
            check(r['name'].strip() and r['id'] not in ids[kind],KINDS[kind]+' 名称为空或编号重复')
            ids[kind][r['id']]=r
            if kind in ('talents','relics') and r['direction']=='防守':
                check(r['percent']<=95,'防守减幅不超过 95%')
            if kind=='skills' and r['category']=='辅助':
                check(r['power']==0 and (r['heal'] or r['sp'] or r['buff']!='无' or r['debuff']!='无'),'辅助技能请设威力为 0 并添加效果')
    check(not p['entry'] or p['entry'] in ids['maps'],'入口地图不存在')
    occupied=set()
    for m in p['maps']:
        rows=m['rows']
        check(type(rows) is list and (1 if "rm" in m else 15)<=len(rows)<=100 and isinstance(rows[0],str)
              and (1 if "rm" in m else 20)<=len(rows[0])<=100 and all(isinstance(row,str) and len(row)==len(rows[0])
              and set(row)<=set(TILES) for row in rows),'地图尺寸或地形字符错误')
        if 'rm' in m:
            from rm_import import validate_rm
            validate_rm(m,ids['maps'])
            occupied.update((m['id'],e[1],e[2]) for e in m['rm']['events'])
        events=[s for s in p['stories'] if s['map']==m['id']]
        for r in [m]+events:
            x,y=r['x'],r['y']
            pos=(m['id'],x,y)
            check(x<len(rows[0]) and y<len(rows) and rows[y][x] not in BLOCKED and pos not in occupied,
                  f"{r['name']} 坐标 {pos} 越界、不可走或重叠")
            occupied.add(pos)
        # Normal-priority events block their own cell. A player has to reach
        # a neighbouring cell to interact with them.
        blocked={(s['x'],s['y']) for s in events if s['trigger']=='确认'}
        def neighbours(x,y):
            return [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]
        todo=[(m['x'],m['y'])]
        reached=set(todo)
        while todo:
            for x,y in neighbours(*todo.pop()):
                if (0<=x<len(rows[0]) and 0<=y<len(rows) and rows[y][x] not in BLOCKED
                        and (x,y) not in blocked and (x,y) not in reached):
                    reached.add((x,y))
                    todo.append((x,y))
        for s in events:
            pt=s['x'],s['y']
            check(pt in reached or (pt in blocked and reached.intersection(neighbours(*pt))),
                  f"{m['name']} 的出生点无法到达剧情「{s['name']}」")
    for s in p['stories']:
        check(s['map'] in ids['maps'],s['name']+' 所在地图不存在')
        validate_story(s,ids,p.get('dependencies',{}))
    for d in p['dragons']:
        contracts.validate(d['contract'])
        stats=d['stats']
        check(type(stats) is list and len(stats)==6,'需要六项种族值')
        for n in stats:number(n,1,999,'种族值')
        for kind,lo,hi in [('skills',10,10),('talents',2,2)]:
            refs=d[kind]
            check(type(refs) is list and lo<=len(refs)<=hi and len(set(refs))==len(refs),f'{KINDS[kind]}需 {lo}~{hi} 个不同编号')
            for ref in refs:
                check(library.external(ref,kind,p.get('dependencies',{})) or (type(ref) is int and ref in catalog(kind)) or
                      (isinstance(ref,str) and re.fullmatch('@[1-9][0-9]?',ref) and int(ref[1:]) in ids[kind]),
                      f"{d['name']} 引用了无效{KINDS[kind]} {ref}")
        for folder,prefix in [('Battlers','d_'),('System/DragonCards','c_')]:
            check(any((ROOT/'Graphics'/folder/(prefix+str(d['art'])+ext)).is_file() for ext in ['.rvdata2','.png']),'缺少外观原型 '+str(d['art']))
    import combat
    combat.validate(p,ids)
    return True

def normalize(p):
    for k,v in library.DEFAULTS.items():p.setdefault(k,copy.deepcopy(v))
    for d in p.get('dragons',[]):
        d.setdefault('contract',contracts.default(d.pop('turns',0)))
        if 'chance' in d:
            d.pop('chance')
            d.setdefault('stars',2)
            pool=d['skills']
            for n in record('dragons',1)['skills']:
                if len(pool)<10 and n not in pool:pool.append(n)
    return p

def read(slug):
    raw=path_for(slug).read_bytes()
    p=normalize(json.loads(raw.decode('utf-8-sig')))
    check(p['slug']==slug,'文件名与命名空间不一致')
    return p,hashlib.sha256(raw).hexdigest()

def projects():
    result=[]
    for f in sorted(MODS.glob('*.json')):
        try:
            p,rev=read(f.stem)
            result.append(dict(slug=f.stem,version=p['version'],dependencies=p['dependencies'],conflicts=p['conflicts'],title=p['title'],slot=p['slot'],enabled=p['enabled'],revision=rev))
        except Exception as e: result.append(dict(slug=f.stem,error=str(e)))
    return result

def save(p,revision=''):
    validate(p)
    MODS.mkdir(exist_ok=True)
    dest=path_for(p['slug'])
    check(all(it.get('slot')!=p['slot'] or it['slug']==p['slug'] for it in projects()),'该槽位已被其他项目使用')
    library.guard(p)
    contents=(json.dumps(p,ensure_ascii=False,indent=2)+'\n').encode()
    with tempfile.NamedTemporaryFile(dir=MODS,delete=False) as f:
        tmp=Path(f.name)
        f.write(contents)
    try:
        if dest.exists():
            old,rev=read(p['slug'])
            check(revision==rev,'文件已更改，请重新打开或另存为新代号')
            check(old['slot']==p['slot'],'请保留已有槽位，或使用新代号')
            backup=MODS/'backups'
            backup.mkdir(exist_ok=True)
            shutil.copyfile(dest,backup/f"{dest.stem}-{time.time_ns()}.json")
            os.replace(tmp,dest)
        else:
            check(not revision,'原项目已移走')
            if os.name=='nt':
                os.rename(tmp,dest)
            else:
                os.link(tmp,dest)
    finally:
        tmp.unlink(missing_ok=True)
    return dict(slug=p['slug'],revision=read(p['slug'])[1],enabled=p['enabled'])

def mcp_config():
    return {'mcpServers':{'dragonspirits':{'command':str(Path(sys.executable).with_name('python.exe')),
        'args':['-B',str(ROOT/'ModKit'/'mcp_server.py')]}}}
