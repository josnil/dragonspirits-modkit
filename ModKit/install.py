"""Install an explicit manifest; retain existing MODs and roll back failed copies."""
from pathlib import Path
import sys
import os
import shutil
import tempfile
import time
import loader

SOURCE=Path(__file__).resolve().parent.parent
MODULES='潮汐战术.dsplugin library.py packages.py extensions.rb studio.py combat.py updates.py bestiary.py code_page.py contracts.py contracts.rb editor.py gridtools.py loader.py mcp_server.py project.py proposals.py rm_import.py rm_import.rb ruby_check.py runtime.rb scripts.py story.rb test_modkit.py 使用指南.md 澜灯龙美术说明.md check_env.py install.py setup.ps1 runtime.ps1 net.cs'.split()
FILES=['ModKit/'+name for name in MODULES]+['龙魂MOD工坊.cmd','Setup.cmd']
SAMPLE=['Mods/tidepool.json']+['Mods/tidepool/'+name+'.png' for name in ('c_1','d_1','i_1','i_2')]

def replace(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as stream:
        tmp=Path(stream.name)
    try:
        shutil.copyfile(src,tmp)
        os.replace(tmp,dst)
    finally:tmp.unlink(missing_ok=True)

def install(root):
    root=root.resolve(strict=True)
    hook=root/'neoui/epatch/loader.rb'
    if not (root/'Game.exe').is_file() or hook.resolve()!=hook or not hook.is_file():
        raise ValueError('游戏目录无效或加载器是链接')
    files=list(FILES)
    if not (root/'Mods/tidepool.json').exists() and not (root/'Mods/tidepool').exists():
        import json
        taken=False
        for project in (root/'Mods').glob('*.json'):
            try: taken |= json.loads(project.read_text('utf-8-sig'))['slot']==1
            except (OSError,ValueError,KeyError,TypeError):taken=True
        if taken:print('槽位 1 已使用或项目不可读取，跳过示例。')
        else:files.extend(SAMPLE)
    else:print('保留已有回潮屿和素材。')
    backup=root/'ModKitBackups'/str(time.time_ns())
    if backup.resolve()!=backup:raise ValueError('备份目录不能使用链接')
    changed=[]
    try:
        for rel in files:
            src,dst=SOURCE/rel,root/rel
            if dst.resolve()!=dst or not src.is_file():raise ValueError('无法安全安装 '+rel)
            if src==dst or (dst.exists() and src.read_bytes()==dst.read_bytes()):continue
            prev=backup/rel if dst.exists() else None
            if prev:replace(dst,prev)
            replace(src,dst)
            changed.append((dst,prev))
        if not hook.read_bytes().endswith(loader.SUFFIX):
            replace(hook,backup/'neoui/epatch/loader.rb')
        loader.change(True,hook)
    except Exception:
        for dst,prev in reversed(changed):
            if prev:replace(prev,dst)
            else:dst.unlink(missing_ok=True)
        raise
    if backup.exists():print('已备份原有文件到',backup)
    print('工坊与游戏接口已安装。')

if __name__=='__main__':
    try:install(Path(sys.argv[1]))
    except Exception as exc:
        print('无法完成安装，已尝试恢复原文件。',exc)
        sys.exit(1)
