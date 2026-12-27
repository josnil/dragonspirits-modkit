"""Install or remove only our own suffix, preserving the original loader bytes."""
import os
import sys
from pathlib import Path
from project import ROOT

LOADER=ROOT/'neoui'/'epatch'/'loader.rb'
MARK=b'# DragonSpirits ModKit v1'
SUFFIX=b"\r\n"+MARK+b"""
if File.file?('ModKit/runtime.rb') && File.file?('ModKit/story.rb')
  load 'ModKit/runtime.rb'
  load 'ModKit/story.rb'
end
""".replace(b'\n',b'\r\n')

def change(enable,path=LOADER):
    raw=path.read_bytes()
    if (enable and raw.endswith(SUFFIX)) or (not enable and MARK not in raw):
        return False
    if enable:
        if MARK in raw or b's001-party-effect.rb' not in raw:
            raise ValueError('Unrecognized game loader. No changes made.')
        updated=raw+SUFFIX
    else:
        if not raw.endswith(SUFFIX):
            raise ValueError('Loader changed. No changes made.')
        updated=raw[:-len(SUFFIX)]
    tmp=path.with_suffix('.dsmod-tmp')
    with tmp.open('xb') as f:
        f.write(updated)
    os.replace(tmp,path)
    return True

if __name__=='__main__':
    if sys.argv[1:] not in (['install'],['remove']):
        sys.exit('Usage: python -B ModKit/loader.py install|remove')
    print('Updated' if change(sys.argv[1]=='install') else 'Already set')
