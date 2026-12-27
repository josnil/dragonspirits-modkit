"""MCP can submit inert text and original pixel art only."""
import os, re, struct, tempfile, zlib
from project import ROOT, MODS, path_for, check, read, number
from scripts import HOOKS

def draft(slug,kind,local):
    path_for(slug)
    number(local,1,99,'编号')
    check(kind in HOOKS,'未知类型')
    path=ROOT/'ModKit'/'Drafts'/slug/f'{kind}_{local}.txt'
    check(path.resolve()==path,'不允许链接')
    return path

def target(slug,kind,local):
    p,_=read(slug)
    group='relics' if kind=='collections' else 'dragons' if kind in ('contracts','battle','ai') else kind
    row=next((r for r in p[group] if r['id']==local),None)
    check(row,'请先保存对应条目')
    if group=='relics':check((kind=='collections')==(row['kind']=='收藏'),'加护用 relics，收藏用 collections')

def put(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    check(path.resolve()==path,'不允许链接')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=f.name
        f.write(data)
    os.replace(temp,path)

def propose_code(slug,kind,local,body):
    file=draft(slug,kind,local)
    target(slug,kind,local)
    check(body.strip() and len(body.encode())<65000 and not re.search(r'[\x00-\x08\x0b-\x1f\u202a-\u202e\u2066-\u2069]',body.replace('\r\n','\n')),'无效代码文本')
    put(file,body.replace('\r\n','\n').encode())
    return dict(pending=True,message='已暂存。请在工坊选中条目，点击审核草稿，审阅后手动保存并启用。')

def icon_path(slug,local):
    number(local,1,99,'编号')
    path=path_for(slug).with_suffix('')/f'i_{local}.png'
    check(path.resolve()==path,'不允许链接')
    return path

def make_icon(slug,local,palette,rows):
    path=icon_path(slug,local)
    p,_=read(slug)
    check(any(r['id']==local for r in p['relics']),'请先保存遗物')
    check(1<=len(palette)<=32 and all(re.fullmatch('[a-zA-Z0-9]',k) and isinstance(v,str) and re.fullmatch('#[0-9a-fA-F]{6}',v) for k,v in palette.items()),'调色板应为单个字母或数字对应 #RRGGBB')
    colors={k:bytes.fromhex(v[1:])+b'\xff' for k,v in palette.items()}
    colors['.']=bytes(4)
    check(len(rows) in (12,24) and all(type(r)==str and len(r)==len(rows) and set(r)<=colors.keys() for r in rows),'请提供 12×12 或 24×24 像素行')
    scale=24//len(rows)
    raw=b''.join((b'\0'+b''.join(colors[c]*scale for c in row))*scale for row in rows)
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',24,24,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
    if path.exists():
        import time
        backup=path.parent/'backups'/f'{path.name}.{time.time_ns()}.bak'
        check(backup.resolve()==backup,'不允许链接')
        put(backup,path.read_bytes())
    put(path,png)
    return dict(created=path.name,size=24)

def api_reference():
    return dict(hooks={k:vars(h) for k,h in HOOKS.items()},version='Ruby 1.9.2',
        usage='先 save_mod，再 propose_code。仅传函数体，无 lambda 外壳。只写待审文本，须用户在工坊审核启用。不可读取本机脚本或图片。不要访问系统、网络或文件。',
        methods={
        'action':'subject_restore_sp(整数), subject_restore_hp_percent(0.0..1.0), subject_add_buff(属性下标,级数), target_add_debuff(属性下标,级数)',
        'owner / other / user / target / dragon':'hp, mhp, hp_rate, agi, alive?, skills, skill_pool, iv, talent?(游戏编号), item?(游戏编号)',
        'skill':'type 如 :water, category 物理1 魔法2 辅助3, power, sp_cost, id',
        'contracts':'按龙魂编号提交，contract.code=99。skills 是已使用的技能对象数组，actions 是行动数，sp 是剩余SP。必须返回 true 才能契约。',
        'event':'ds_say(字符串), ds_choose(问题,选项字符串数组) 返回从0起的编号, have_creature?(游戏编号)',
        'map':'data[x,y,层], width, height, disable_dashing',
        'item':'collection_attr_gain = [属性下标或 :all, 增量]',
        'ai':'按龙魂编号提交。usable 为从 1 起的合法技能槽数组，turn 从 1 起。可用 owner.sp、owner.skills、owner.skill_can_use(skill)；返回槽号或 nil。',
        'battle':'按龙魂编号提交。event 为字符串，登场时 skill 为 nil，other 可能为空。修改生命时保留至少 1 HP。',
        'DSMods':'resolve("tidepool:skills:1") 解析已加载项目的命名空间引用。gid(slot, 本地编号) 返回游戏编号。属性下标0..5依次体力、攻击、防御、魔攻、魔防、敏捷。'})
