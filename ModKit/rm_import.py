"""VX Ace data-only reader. Never deserialize Ruby classes or run scripts."""
import base64,re,struct
from pathlib import Path

class Reader:
    def __init__(self,data):
        self.b=data
        self.i=0
        self.refs=[]
        self.syms=[]
    def take(self,n):
        if n<0 or self.i+n>len(self.b):raise ValueError('文件截断')
        self.i+=n
        return self.b[self.i-n:self.i]
    def number(self):
        n=int.from_bytes(self.take(1),'little',signed=True)
        if n==0:return 0
        if n>4:return n-5
        if n< -4:return n+5
        return int.from_bytes(self.take(abs(n)),'little')-(1<<(-8*n) if n<0 else 0)
    def add(self,obj):
        self.refs.append(obj)
        return obj
    def read(self,depth=0):
        if depth>80 or len(self.refs)>200000:raise ValueError('地图结构过大')
        def val():return self.read(depth+1)
        t=self.take(1)
        if t==b'i':return self.number()
        if t in (b'T',b'F',b'0'):return {b'T':True,b'F':False,b'0':None}[t]
        if t==b':':
            self.syms.append(self.take(self.number()).decode())
            return self.syms[-1]
        if t==b';':return self.syms[self.number()]
        if t==b'@':return self.refs[self.number()]
        if t==b'"':return self.add(self.take(self.number()).decode('utf8','replace'))
        if t==b'I':
            obj=val()
            for _ in range(self.number()):val();val()
            return obj
        if t==b'u':
            name=val()
            return self.add((name,self.take(self.number())))
        if t==b'[':
            arr=self.add([])
            for _ in range(self.number()):arr.append(val())
            return arr
        if t in (b'{',b'o'):
            d=self.add({})
            if t==b'o':d['_class']=val()
            for _ in range(self.number()):
                key=val()
                d[key]=val()
            return d
        if t==b'f':return self.add(float(self.take(self.number())))
        raise ValueError('不支持的 Marshal 类型 '+repr(t))
    def root(self):
        if self.take(2)!=b'\x04\x08':raise ValueError('需要 VX Ace MapNNN.rvdata2')
        return self.read()

def safe_name(v):
    return isinstance(v,str) and len(v)<96 and not re.search(r'[\\/:*?"<>|\x00-\x1f]|\.\.',v)

def check_command(code,a):
    if type(a)!=list:return False
    if code in (0,115,123,214,221,222,230,402,403,404,411,412,201,111):
        if not all(type(x)==int or type(x)==str and len(x)<120 for x in a):return False
        if code==111:return len(a)==3 and a[0]==2 and a[1] in list('ABCD') and a[2] in (0,1)
        if code==123:return len(a)==2 and a[0] in list('ABCD') and a[1] in (0,1)
        if code==201:return len(a)==6 and all(type(x)==int for x in a) and a[0]==0 and a[4] in (0,2,4,6,8) and a[5] in (0,1,2)
        if code==230:return len(a)==1 and type(a[0])==int and 0<=a[0]<=3600
        if code==402:return bool(a) and type(a[0])==int
        return not a
    if code==101:return len(a)==4 and safe_name(a[0]) and all(type(v)==int for v in a[1:])
    if code==401:return len(a)==1 and isinstance(a[0],str) and len(a[0])<=500
    if code==102:return len(a)==2 and type(a[0])==list and 1<=len(a[0])<=4 and all(type(x)==str and len(x)<120 for x in a[0]) and type(a[1])==int
    return False

def validate_rm(m,maps):
    rm=m['rm']
    w,h=len(m['rows'][0]),len(m['rows'])
    if not isinstance(rm,dict) or set(rm)!={'tileset','source','tiles','events'} or type(rm['tileset'])!=int or not 1<=rm['tileset']<=999 or type(rm['source'])!=int:raise ValueError('RM 地图元数据错误')
    if len(base64.b64decode(rm['tiles'],validate=True))!=w*h*8:raise ValueError('地图图层尺寸不符')
    ids=set()
    for ev in rm['events']:
        n,x,y,pages=ev
        if not (type(n)==int and 1<=n<=99999 and n not in ids and 0<=x<w and 0<=y<h and pages):raise ValueError('RM 事件坐标或编号错误')
        ids.add(n)
        for page in pages:
            trigger,priority,graphic,index,direction,tile,letter,commands=page
            if not (trigger in (0,1,2) and priority in (0,1,2) and safe_name(graphic) and index in range(8) and direction in (2,4,6,8) and tile in range(8192) and letter in ('','A','B','C','D')):raise ValueError('RM 事件页错误')
            for code,indent,a in commands:
                if not check_command(code,a) or not 0<=indent<=32:raise ValueError('不支持的 RM 指令 '+str(code))
                if code==201:
                    dest=maps.get(a[1])
                    if not dest or not (0<=a[2]<len(dest['rows'][0]) and 0<=a[3]<len(dest['rows'])):raise ValueError('RM 传送目标不存在或坐标越界')
    return ids

def convert(p,paths):
    from project import ROOT,record
    existing={m['id']:m for m in p['maps']}
    mapping={}
    pending=[]
    notes=[]
    used=set(existing)
    for path in map(Path,paths):
        match=re.fullmatch(r'Map(\d+)\.rvdata2',path.name,re.I)
        if not match or path.stat().st_size>8000000:raise ValueError('请选择 VX Ace MapNNN.rvdata2，每张不超过 8 MB')
        old=int(match[1])
        if old in mapping:raise ValueError('同批次源地图编号重复，请分批导入')
        local=next((i for i in range(1,100) if i not in used and not (ROOT/'Data'/f"Map{1000+p['slot']*100+i}.rvdata2").exists()),None)
        if not local:raise ValueError('地图编号已满')
        mapping[old]=local
        used.add(local)
        pending.append((path,old,local))
    result=[]
    for path,old,n in pending:
        src=Reader(path.read_bytes()).root()
        if src.get('_class')!='RPG::Map':raise ValueError('不是 VX Ace 地图')
        w,h=src['@width'],src['@height']
        if not (1<=w<=100 and 1<=h<=100):raise ValueError('当前支持最大 100×100 的地图')
        typ,data=src['@data']
        if typ!='Table' or struct.unpack('<5I',data[:20])!=(3,w,h,4,w*h*4) or len(data)!=20+w*h*8:raise ValueError('需要四层 VX Ace 图块数据')
        m=record('maps',n)
        events=[]
        m.update(name=(src.get('@display_name') or path.stem)[:36],x=w//2,y=h//2,rows=['.'*w]*h,
                 rm=dict(source=old,tileset=src['@tileset_id'],tiles=base64.b64encode(data[20:]).decode(),events=events))
        result.append(m)
        for eid,ev in src['@events'].items():
            pages=[]
            for idx,pg in enumerate(ev['@pages'],1):
                label=f'{path.stem} 事件 {eid} 第 {idx} 页'
                c=pg['@condition']
                if any(c.get('@'+key+'_valid') for key in ('switch1','switch2','variable','item','actor')):
                    notes.append(label+' 依赖外部开关或数据库，跳过该页')
                    continue
                trigger=pg['@trigger']
                if trigger>2:
                    notes.append(label+' 自动/并行改为确认触发')
                    trigger=0
                g=pg['@graphic']
                cmds=[]
                for cmd in pg['@list']:
                    code,a=cmd['@code'],cmd['@parameters']
                    if code in (108,408):continue
                    if not check_command(code,a):
                        notes.append(label+f' 指令 {code} 不受支持，跳过该页')
                        break
                    if code==201:
                        a=a.copy()
                        if a[1] not in mapping:
                            matches=[i for i,d in existing.items() if d.get('rm',{}).get('source')==a[1]]
                            if len(matches)!=1:raise ValueError(f'{label} 传送目标 Map{a[1]} 缺失或不唯一，请一起导入')
                            a[1]=matches[0]
                        else:a[1]=mapping[a[1]]
                    cmds.append([code,cmd['@indent'],a])
                else:
                    pages.append([trigger,pg['@priority_type'],g['@character_name'],g['@character_index'],g['@direction'],g['@tile_id'],c['@self_switch_ch'] if c.get('@self_switch_valid') else '',cmds])
            if pages:events.append([eid,ev['@x'],ev['@y'],pages])
        taken={(x,y) for _,x,y,_ in events}
        free=[(x,y) for x in range(w) for y in range(h) if (x,y) not in taken]
        if not free:raise ValueError('没有空余出生位置')
        m['x'],m['y']=min(free,key=lambda pt:abs(pt[0]-w//2)+abs(pt[1]-h//2))
    maps={**existing,**{m['id']:m for m in result}}
    for m in result:validate_rm(m,maps)
    return result,notes
