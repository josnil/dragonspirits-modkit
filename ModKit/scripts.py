"""Local trusted Ruby functions. Not imported by the MCP server."""
from pathlib import Path
from dataclasses import dataclass
import os
import time
import tempfile
import zlib

from project import ROOT, path_for, number, check

LOCAL=ROOT/'ModKit'/'LocalScripts'

@dataclass(frozen=True)
class Hook:
    title:str
    args:str
    notes:str
    examples:dict

HOOKS={
'ai':Hook('敌方战斗 AI','owner, other, usable, turn',
    '龙魂作为敌方时，返回可用槽位 1～4。usable 是可用序号数组，turn 是本龙第几次行动。nil 交给规则表和原作。',
    {'低血优先第二招':'owner.hp_rate <= 0.4 && usable.include?(2) ? 2 : nil',
     '首回合先手':'turn == 1 && usable.include?(1) ? 1 : nil'}),
'battle':Hook('龙魂战斗事件','event, owner, other, skill, turn',
    'event 是登场、出招前、出招后、受击后、击败。登场时 other 或 skill 可为 nil。忽略返回值。',
    {'登场恢复':'if event == "登场"\n  owner.hp = [owner.hp + 10, owner.mhp].min\nend',
     '每三次回春':'if event == "出招后" && turn % 3 == 0\n  owner.hp = [owner.hp + 20, owner.mhp].min\nend'}),
'contracts':Hook('战斗胜利时的契约判定','party, user, foe, skills, actions, sp',
    '选择自定义契约并填写描述。user 是我方出战者，foe 为最后对手，skills 是已用技能对象数组，actions 是行动次数，sp 为我方剩余 SP。只有 true 通过。请勿修改战斗状态。',
    {'三招内水系终击':'''# 最后一次使用水系技能，且行动不超过三次。
actions <= 3 && !skills.empty? && skills.last.type == :water''',
     '残血且有余力':'''# 生命不超过一半且至少保留 10 SP。
user.hp_rate <= 0.5 && sp >= 10'''}),

'maps':Hook('地图生成后','map, slot',
    'map 是 RPG::Map。x、y 从 0 开始。改图后重新进入地图才能看到结果。返回值忽略。',
    {'沙地上铺贝壳':'''# 在第 3 行的沙地上放一排贝壳，不覆盖已有装饰。
(3..6).each do |x|
  if map.data[x, 2, 0] == 1545 && map.data[x, 2, 2] == 0
    map.data[x, 2, 2] = 26
  end
end''',
     '夜间禁用冲刺':'''# 地图生成时按本机小时判断。
hour = Time.now.hour
map.disable_dashing = hour >= 20 || hour < 6'''}),
'stories':Hook('剧情开始前','event, state, slot',
    'event 是当前事件解释器。state 是本项目独立的存档哈希，请只存简单数据。返回 false 跳过原有剧情，其他值继续。',
    {'第一次见面':'''# 用本项目专属标记记住玩家。
unless state[:met_lantern]
  event.ds_say("灯光在潮水里闪了三下。")
  state[:met_lantern] = true
end
true''',
     '契约后解锁':'''# 先确认项目里有编号 1 的龙魂。
if event.have_creature?(DSMods.gid(slot, 1))
  true
else
  event.ds_say("得先找到守灯的小龙。")
  false
end'''}),
'dragons':Hook('野生个体生成后','dragon, data, slot',
    'dragon 为 Game_Creature，data 是龙魂资料。只影响新生成的野生个体，结束后重新计算满血。返回值忽略。',
    {'随机替换第四招':'''# 技能池有备用技能时，随机换掉第四招。
reserve = dragon.skill_pool - dragon.skills
unless reserve.empty?
  dragon.skills[3] = reserve.sample
end''',
     '敏捷个体值保底':'''# 六维下标从 0 开始，5 代表敏捷。
dragon.iv[5] = [dragon.iv[5], 15].max'''}),
'skills':Hook('技能结算后','action, user, target, skill, damage',
    '表单伤害和附加效果先结算。damage 为本招直接伤害，辅助或未命中时为 0。仅实战调用，AI 不执行副作用。返回值忽略。',
    {'命中回灵':'''# 造成直接伤害后，额外回复我方 5 SP。
if damage > 0
  action.subject_restore_sp(5)
end''',
     '残血自愈':'''# 自己的剩余生命不超过 40% 时，回复 10% 最大生命。
if user.hp_rate <= 0.40
  action.subject_restore_hp_percent(0.10)
end''',
     '追击弱化':'''# 命中仍然存活的对手后，降低一级魔防。
if damage > 0 && target.alive?
  action.target_add_debuff(4, 1)
end'''}),
'talents':Hook('已解锁天赋的威力倍率','owner, other, skill, side, base',
    'owner 为持有者，other 为对手。side 是“攻击”或“防守”。base 为表单倍率。返回 0 至 5 的最终倍率。AI 也会调用，请勿改动状态。',
    {'半血水系增伤':'''# 替代表单倍率。仅在攻击方半血以下时强化水系技能。
if side == "攻击" && owner.hp_rate <= 0.5 && skill.type == :water
  1.30
else
  1.0
end''',
     '速度优势':'''# 在表单倍率上继续乘算。
if side == "攻击" && owner.agi > other.agi
  base * 1.10
else
  base
end'''}),
'relics':Hook('装备加护的威力倍率','owner, other, skill, side, base',
    '只有装备且加护有效时调用。base 为表单倍率，返回 0 至 5 的最终倍率。AI 也会调用，请勿改动状态。',
    {'物理减伤':'''# 持有者受到物理招式时，降低 20% 威力。
if side == "防守" && skill.category == 1
  0.80
else
  1.0
end''',
     '灯芯琥珀':'''# 满血时增强琥珀的效果，其余情况沿用表单倍率。
if side == "攻击" && skill.type == :water && owner.hp_rate >= 1.0
  1.25
else
  base
end'''}),
'collections':Hook('收藏品数据初始化','item, slot',
    'item 为 RPG::Item。仅在数据库加载时调用，尚无玩家队伍。配置收藏品常驻加成，返回值忽略。',
    {'全队全属性':'''# 同一收藏品只计算一次。
item.collection_attr_gain = [:all, 2]''',
     '潮音贝':'''# 六维按生命、攻击、防御、魔攻、魔防、敏捷排列。
item.collection_attr_gain = [5, 3]'''}),
}

def suggested_example(kind,record):
    # Prefer an example that can actually trigger with the current form.
    if kind=='skills' and record.get('category')=='辅助':return '残血自愈'
    if kind=='dragons' and len(record.get('skills',[]))<=4:return '敏捷个体值保底'
    if kind=='talents' and record.get('element') not in ('water','all'):return '速度优势'
    if kind=='relics' and record.get('name')=='灯芯琥珀':return '灯芯琥珀'
    if kind=='collections' and record.get('name')=='潮音贝':return '潮音贝'
    return next(iter(HOOKS[kind].examples))

def script_path(slug,kind,local):
    path_for(slug)
    check(kind in HOOKS,'未知的代码类型')
    number(local,1,99,'本地编号')
    folder=LOCAL/slug
    path=folder/f'{kind}_{local}.rb'
    check(LOCAL.resolve()==LOCAL and folder.resolve()==folder and path.resolve()==path,'本地代码目录不可使用链接')
    return path

def wrap(kind,body,enabled):
    source=f'lambda do |{HOOKS[kind].args}|\n{body}\nend\n'
    crc=zlib.crc32(source.encode('utf-8'))
    return f'# DSLOCAL 1 {int(enabled)} {crc}\n{source}'

def read_local(path,kind):
    if not path.exists():return '',False,None
    raw=path.read_bytes()
    text=raw.decode('utf-8').replace('\r\n','\n')
    header,_,fn=text.partition('\n')
    start=f'lambda do |{HOOKS[kind].args}|\n'
    check(fn.startswith(start) and fn.endswith('\nend\n'),'函数外壳已改变，请先备份并检查文件。')
    body=fn[len(start):-5]
    return body,raw==wrap(kind,body,True).encode('utf-8'),raw

def write_local(path,kind,body,enabled,previous):
    check((path.read_bytes() if path.exists() else None)==previous,'磁盘内容已更新，请先关闭并重新打开代码页。')
    payload=wrap(kind,body,enabled).encode('utf-8')
    if previous==payload:return payload
    path.parent.mkdir(parents=True,exist_ok=True)
    if previous is not None:
        backups=path.parent/'backups'
        check(backups.resolve()==backups,'备份目录不能是链接')
        backups.mkdir(exist_ok=True)
        with (backups/f'{path.name}.{time.time_ns()}.bak').open('xb') as f:f.write(previous)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(payload)
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
    return payload
