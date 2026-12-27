"""Data-only battle extensions. The simulator never loads local Ruby."""
import copy
import statistics
import project as ds
import library

TEMPLATES={
    'ai':dict(dragon=1,when='自身生命≤',threshold=40,action='第2招'),
    'states':dict(id=1,name='潮汐',duration=3,regen=5,power=20),
    'rules':dict(kind='dragons',owner=1,event='出招后',when='总是',threshold=0,
                 target='自己',effect='回复%',value=10,once='是')}
OPTIONS=dict(when=['总是','自身生命≤','对手生命≤','自身SP≥','自身SP≤','第N次','每N次'],
             action=['第1招','第2招','第3招','第4招','最高威力','最低消耗','原作决定'],
             kind=['dragons','skills','talents','relics'],event=['登场','出招前','出招后','受击后','击败'],
             target=['自己','对手'],effect=['回复%','削减%','附加状态','解除状态'],once=['是','否'])
LABELS=dict(dragon='龙魂',when='条件',threshold='阈值 / N',action='决策',id='编号',name='名称',
            duration='持续行动数',regen='行动后生命 ±%',power='威力 ±%',kind='来源',owner='所属条目',
            event='时机',target='目标',effect='效果',value='百分比 / 状态号',once='仅一次')
LIMITS=dict(id=(1,99),owner=(1,99),dragon=(1,99),duration=(1,99),regen=(-100,100),
            power=(-100,300),threshold=(0,999),value=(1,100))
NOTE='敌方出招时依次匹配可用招式。生命按百分比，行动从 1 起。技能来源在受击后指来袭技能。削减与负回复保留 1 HP。状态按目标行动结算，同号刷新。'
SIM='估算对练，双方使用规则 AI。简化伤害与 SP，每次行动前恢复 10 SP。忽略原作特效、等级、装备、天赋、属性克制、依赖包事件和 Ruby。'

def layers(p):
    yield p
    yield from (x for x in p.get('plugins',[]) if x['enabled'])

def rows(p,k):
    return [r for x in layers(p) for r in x.get(k,[])]

def validate(p,ids):
    names=set()
    plugins=p.get('plugins',[])
    ds.check(type(plugins)==list and len(plugins)<=32,'插件最多 32 个')
    for x in plugins:
        ds.check(type(x)==dict and x.keys()=={'slug','version','enabled',*TEMPLATES} and type(x['enabled'])==bool,'战斗插件结构错误')
        ds.path_for(x['slug'])
        library.version(x['version'])
        ds.check(x['slug'] not in names,'插件重名')
        names.add(x['slug'])
    active=set()
    for x in [p]+plugins:
        states=set()
        for k,t in TEMPLATES.items():
            group=x.get(k,[])
            ds.check(type(group)==list and len(group)<=256,k+' 最多 256 行')
            for r in group:
                ds.check(type(r)==dict and r.keys()==t.keys(),k+' 字段错误')
                for key,v in r.items():
                    if key in OPTIONS:ds.check(v in OPTIONS[key],LABELS[key]+' 超出选项')
                    elif key in LIMITS:ds.number(v,*LIMITS[key],LABELS[key])
                    else:ds.check(type(v)==str and 0<len(v.strip())<=16 and v.isprintable(),'请填写 1～16 字状态名称')
                if k=='states':
                    ds.check(r['id'] not in states,'重复状态编号')
                    states.add(r['id'])
                    continue
                if '次' in r['when']:ds.check(r['threshold']>0,'行动次数必须大于零')
                else:ds.check(r['threshold']<=100,'生命 / SP 阈值最大 100')
                if k=='ai':
                    ds.check(r['dragon'] in ids['dragons'],'AI 绑定的龙魂不存在')
                    continue
                obj=ids[r['kind']].get(r['owner'])
                ds.check(obj and obj.get('kind')!='收藏','规则来源须为本项目龙魂、技能、天赋或加护')
                ds.check(r['kind']!='skills' or r['event']!='登场','登场时没有技能')
                if '状态' in r['effect']:ds.check(r['value'] in states,'状态须与规则定义在同一插件或主项目中')
        if x is p or x['enabled']:
            ds.check(not states.intersection(active),'已启用的插件与项目状态号冲突')
            active.update(states)
    ds.check(all(len(rows(p,k))<=256 for k in TEMPLATES),'各类启用规则合计上限为 256 行')

def matches(r,a,b):
    n=r['threshold']
    return {'总是':True,'自身生命≤':a.hp*100<=n*a.maxhp,'对手生命≤':b.hp*100<=n*b.maxhp,
            '自身SP≥':a.sp>=n,'自身SP≤':a.sp<=n,'第N次':a.turn==n,'每N次':a.turn%max(n,1)==0}[r['when']]

class Unit:
    def __init__(self,p,i,label):
        d=next((x for x in p['dragons'] if x['id']==i),None)
        ds.check(d,'请选择项目中的龙魂')
        self.i,self.name,self.stats=i,label+d['name'],d['stats']
        self.hp=self.maxhp=self.stats[0]*5
        self.turn,self.sp=1,100
        self.used,self.states=set(),{}
        self.moves={}
        for j,ref in enumerate(d['skills'][:4],1):
            s=library.resolve(p,'skills',ref)
            ds.check(s,'缺少技能 '+str(ref))
            self.moves[j]=dict(ref=ref,name=s['name'],power=int(s.get('power') or 0),
                cost=int(s.get('cost',s.get('sp_cost',0))),category=s['category'],heal=s.get('heal',0),sp=s.get('sp',0))

    def choose(self,ai,b):
        moves={i:s for i,s in self.moves.items() if s['cost']<=self.sp}
        if not moves:return None
        for r in ai:
            if r['dragon']!=self.i or not matches(r,self,b):continue
            k=r['action']
            if k=='最低消耗':return min(moves.values(),key=lambda s:s['cost'])
            if k in ('最高威力','原作决定'):break
            if int(k[1]) in moves:return moves[int(k[1])]
        return max(moves.values(),key=lambda s:s['power'])

    def heal(self,n):
        if self.hp:self.hp=max(1,min(self.maxhp,self.hp+int(self.maxhp*n/100)))

def simulate(project,first,second,turns=20):
    p=project
    ds.validate(p)
    ds.number(turns,1,100,'回合数')
    u,v=Unit(p,first,'甲·'),Unit(p,second,'乙·')
    ai,rules=rows(p,'ai'),rows(p,'rules')
    states={r['id']:r for r in rows(p,'states')}
    log=[]
    def emit(event,a,b,s=None):
        for j,r in enumerate(rules):
            if event!=r['event'] or j in a.used or not matches(r,a,b):continue
            if r['kind']=='skills':
                if not s or s['ref']!='@'+str(r['owner']):continue
            elif r['kind']!='dragons' or r['owner']!=a.i:continue
            t=a if r['target']=='自己' else b
            if t.hp<=0:continue
            if r['once']=='是':a.used.add(j)
            n=r['value']
            if r['effect']=='附加状态':t.states[n]=states[n]['duration']
            elif r['effect']=='解除状态':t.states.pop(n,None)
            else:t.heal(n if r['effect']=='回复%' else -n)
            if len(log)<400:log.append(event+' '+t.name+' '+r['effect']+str(n))
    order=sorted((u,v),key=lambda x:-x.stats[-1])
    for a,b in (order,order[::-1]):emit('登场',a,b)
    for turn in range(1,turns+1):
        for a,b in (order,order[::-1]):
            a.sp=min(100,a.sp+10)
            s=a.choose(ai,b)
            if not s:
                log.append(f'{turn} {a.name} 等待 SP')
                continue
            emit('出招前',a,b,s)
            k=1 if s['category'] in ('物理','1') else 3
            scale=max(0,100+sum(states[n]['power'] for n in a.states))
            damage=0 if s['category'] in ('辅助','3') else int(s['power']*a.stats[k]*scale/(100*b.stats[k+1]))
            b.hp=max(0,b.hp-damage)
            a.sp=min(100,a.sp-s['cost']+s['sp'])
            a.heal(s['heal'])
            log.append(f"{turn} {a.name} → {s['name']} 伤害 {damage}  对方剩余 {b.hp}  自身 SP {a.sp}")
            emit('出招后',a,b,s)
            if b.hp:emit('受击后',b,a,s)
            else:emit('击败',a,b,s)
            for n in list(a.states):
                a.heal(states[n]['regen'])
                a.states[n]-=1
                if not a.states[n]:del a.states[n]
            a.turn+=1
            if not b.hp:break
        if not min(u.hp,v.hp):break
    return dict(note=SIM,winner=u.name if not v.hp else v.name if not u.hp else '未分胜负',hp=[u.hp,v.hp],log=log)

def analyze(project,test=False):
    ds.validate(project)
    info=library.report(project)
    results=[]
    base=ds.catalog('dragons')
    for d in project['dragons']:
        values=[s['total'] for s in base.values() if s['stars']==d['stars'] and s['id']!=100]
        item=dict(name=d['name'],total=sum(d['stats']),stars=d['stars'],median=statistics.median(values) if values else None)
        if test:
            try:item['smoke']=simulate(project,d['id'],d['id'],4)['hp']
            except Exception as e:item['error']=str(e)
        results.append(item)
    return dict(valid=project['slug'] not in info['problems'] and not any('error' in r for r in results),
                diagnostics=info,dragons=results,note=SIM)
