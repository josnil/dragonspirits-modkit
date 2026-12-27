"""Compile a local function using the game's own Ruby VM, without running it."""
import re
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# This is the entire script list of the checker. The user input stays in a
# separate data file and is never inserted into the launch script.
CHECKER = rb'''
begin
  text=File.open('input.rb','rb'){|f|f.read}.force_encoding('UTF-8')
  result=begin
    RubyVM::InstructionSequence.compile(text,'input.rb','input.rb',1)
    "OK"
  rescue SyntaxError => e
    "Syntax: "+e.message
  end
rescue Exception => e
  result="Checker: "+e.inspect
end
File.open('result.txt','wb'){|f| f.write(result)}
exit
'''

def archive():
    # Ruby Marshal 4.8, [[1,"Check",deflated_source]]
    code=zlib.compress(CHECKER)
    size=1 if len(code)<256 else 2
    return b'\x04\x08[\x06[\x08i\x06"\x0aCheck"'+bytes([size])+len(code).to_bytes(size,'little')+code

class Diagnostic(ValueError):
    def __init__(self,message,line=1):
        self.line=max(1,line)
        super().__init__(f'第 {self.line} 行附近  {message}')

TOKENS=re.compile(r'''(?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(?P<comment>\#.*)|(?P<word>[:@$\w]+)|(?P<punct>[^\s])''')
OPENERS={'def','class','module','if','unless','case','begin','while','until','for','do'}
MID={'else','elsif','when','rescue','ensure'}
KEYWORDS=OPENERS|MID|set('end return true false nil next break yield self and or not then in super'.split())
PAIRS={'(':')','[':']','{':'}'}

def scan(source):
    """Indentation and approximate diagnostics. Only the VM decides syntax."""
    stack=[]
    depths=[]
    problem=None
    for n,line in enumerate(source.split('\n'),1):
        tokens=[m.group() for m in TOKENS.finditer(line) if m.lastgroup!='comment']
        first=tokens[0] if tokens else ''
        depth=len(stack)-int(first in MID or first in ('end',')',']','}'))
        depths.append(max(0,depth))
        for i,t in enumerate(tokens):
            if t in ('"',"'"):
                problem=problem or Diagnostic('检查字符串引号是否成对',n)
                break
            if t in PAIRS:
                stack.append((n,PAIRS[t]))
            elif t in OPENERS:
                if t=='do' and first in ('for','until','while'):continue
                if t in ('if','unless','while','until') and i>0 and tokens[i-1] not in ('=','(','[',';','return','then'):continue
                stack.append((n,'end'))
            elif t in (')',']','}','end'):
                if not stack or stack[-1][1]!=t:
                    problem=problem or Diagnostic('没有匹配的起始符，检查 '+t,n)
                else:stack.pop()
        if first in ('if','unless','elsif','while','until') and len(tokens)==1:
            problem=problem or Diagnostic('条件表达式不能为空',n)
        if tokens and tokens[-1]=='=' and (len(tokens)<2 or tokens[-2] not in ('<','>','!','=')):
            problem=problem or Diagnostic('赋值号后缺少表达式',n)
    if stack and not problem:
        problem=Diagnostic('检查此处是否缺少 '+stack[-1][1],stack[-1][0])
    return depths,problem

def format_body(body):
    # Leading spaces may be part of a Ruby string. Never reindent such lines.
    if re.search(r'<<[-~]?\s*["\x27]?\w|%[qQwWrx]?[^\w\s]|^=(begin|end)\b',body,re.M) or any(
            m.lastgroup=='punct' and m.group() in ('"',"'","`")
            for line in body.splitlines() for m in TOKENS.finditer(line)):
        raise ValueError('可能有多行文本或未闭合引号，已保留原缩进。可手动调整后按 F5。')
    depths,_=scan(body)
    return '\n'.join(('  '*d+line.strip()) if line.strip() else ''
                     for line,d in zip(body.split('\n'),depths)).rstrip()

def compile_only(wrapped,body,root=ROOT):
    if not body.strip():raise Diagnostic('请先输入代码或载入示例')
    if len(wrapped.encode('utf-8'))>65536:raise Diagnostic('单个函数上限为 64 KB')
    if '\0' in body or '\x1a' in body:raise Diagnostic('含有无法解析的控制字符')
    with tempfile.TemporaryDirectory(prefix='ds_syntax_') as folder:
        tmp=Path(folder)
        for file in ('Game.exe','System/RGSS300.dll'):
            shutil.copyfile(root/file,tmp/Path(file).name)
        (tmp/'Game.ini').write_text('[Game]\nRTP=\nLibrary=RGSS300.dll\nScripts=Check.rvdata2\nTitle=DS Syntax\n',encoding='ascii')
        (tmp/'Check.rvdata2').write_bytes(archive())
        (tmp/'input.rb').write_bytes(wrapped.encode('utf-8'))
        info=subprocess.STARTUPINFO()
        info.dwFlags|=subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow=subprocess.SW_HIDE
        try:
            res=subprocess.run([str(tmp/'Game.exe')],cwd=tmp,stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                               startupinfo=info,timeout=12)
        except subprocess.TimeoutExpired:
            raise RuntimeError('Ruby 检查器超时，请确认游戏引擎可运行。') from None
        if res.returncode or not (tmp/'result.txt').exists():
            raise RuntimeError('未获得 Ruby 检查结果，请检查 Game.exe 和 RGSS300.dll。')
        msg=(tmp/'result.txt').read_text(encoding='utf-8',errors='replace').strip()
    if msg=='OK':return
    if not msg.startswith('Syntax:'):raise RuntimeError(msg)
    match=re.search(r'input\.rb:(\d+):\s*(.+)',msg)
    if match:raise Diagnostic(match[2],int(match[1])-2)
    _,problem=scan(body)
    if problem:raise problem
    raise ValueError('Ruby 语法错误，编译器未报告行号。请检查表达式和标点。')
