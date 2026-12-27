"""Run with python -B ModKit/test_modkit.py. Never touches real save slots or MOD files."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import project as ds
import contracts,rm_import,base64
import loader
import updates,io,hashlib
import ruby_check
import scripts
from unittest.mock import patch

class Tests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.temp=Path(self.folder.name)
        self.p=ds.blank('demo',3,'测试')
        for k in ('dragons','skills','talents','relics'):
            self.p[k]=[ds.record(k,1)]
        self.p['dragons'][0].update(skills=['@1',151,163,154,165,166,189,542,335,195],talents=['@1',4])
        self.p['stories'][0]['script']='询问 走吗？\n对战 1\n若胜利\n赠送 1\n结束\n否则\n返回\n结束'

    def test_validation(self):
        self.assertTrue(ds.validate(self.p))
        for kind,change in [('stories',dict(script='若胜利')),('stories',dict(script='赠送 4')),
                            ('stories',dict(script='调用 系统')),('stories',dict(x=10,y=11)),
                            ('skills',dict(cost=-1)),('talents',dict(direction='防守',percent=201)),
                            ('dragons',dict(skills=[1,2,3,'@3'])),('dragons',dict(talents=[4,'@9']))]:
            with self.subTest(change=change):
                bad=copy.deepcopy(self.p)
                bad[kind][0].update(change)
                with self.assertRaises(ValueError):ds.validate(bad)
        self.p['maps'][0]['rows'][12]='~'*20
        with self.assertRaisesRegex(ValueError,'无法到达'):ds.validate(self.p)

    def test_updates(self):
        with patch.object(updates,'request',side_effect=OSError('quota')),patch.object(updates,'public_release',return_value='fallback'):
            self.assertEqual(updates.latest(),'fallback')
        data=b'example'
        digest=hashlib.sha256(data).hexdigest()
        a=dict(name='DragonSpirits-ModKit-1.10.0.zip',size=len(data),state='uploaded',digest='sha256:'+digest)
        r=dict(tag_name='v1.10.0',assets=[a])
        with patch.object(updates,'VERSION','1.9.9'):
            release=updates.parse_release(r)
            self.assertTrue(release['newer'])
            self.assertFalse(updates.parse_release(dict(r,tag_name='v1.9.9'))['newer'])
            self.assertFalse(updates.parse_release(dict(r,tag_name='v1.8.9'))['newer'])
        for invalid in (dict(r,prerelease=True),dict(r,draft=True),dict(r,tag_name='../abc')):
            with self.assertRaises(ValueError):updates.parse_release(invalid)
        self.assertIsNone(updates.parse_release(dict(r,assets=[dict(a,digest=None)]))['asset'])
        with patch.object(updates,'request',return_value=io.BytesIO(b'changed')):
            with self.assertRaises(ValueError):updates.download(release['asset'],self.temp)
        self.assertEqual(list(self.temp.iterdir()),[])
        with patch.object(updates,'request',return_value=io.BytesIO(data)):
            out=updates.download(release['asset'],self.temp)
            self.assertEqual(out.read_bytes(),data)
            out.write_bytes(b'original')
            with self.assertRaises(ValueError):updates.download(release['asset'],self.temp)
            self.assertEqual(out.read_bytes(),b'original')

    def test_contracts(self):
        d=self.p['dragons'][0]
        for code in contracts.NAMES:
            args=[contracts.OPTIONS[k][0] if k in contracts.OPTIONS else (2 if k=='第二状态' else 1) for k in contracts.fields(code)]
            d['contract']=dict(code=code,args=args,description='测试')
            self.assertTrue(ds.validate(self.p))
        for code,args in [(99,[]),(4,[]),(2,['send',3]),(3,['>=',120]),(30,[99,5]),(34,[5])]:
            with self.assertRaises(ValueError):contracts.validate(dict(code=code,args=args,description=''))
        self.assertEqual(contracts.default(5)['args'],['<=',5])

    def test_import_guard(self):
        m=self.p['maps'][0]
        page=[0,1,'',0,2,0,'',[[201,0,[0,1,10,10,2,0]]]]
        m['rm']=dict(source=1,tileset=1,tiles=base64.b64encode(bytes(20*15*8)).decode(),events=[[1,4,4,[page]]])
        ds.validate(self.p)
        for code,args in [(201,[0,3,10,10,2,0]),(201,[1,1,2,3,2,0]),(355,['raise']),(111,[12,'true'])]:
            page[-1]=[[code,0,args]]
            with self.assertRaises(ValueError):ds.validate(self.p)
        with self.assertRaises(ValueError):rm_import.Reader(b'untrusted').root()

    def test_scripts(self):
        with patch.object(scripts,'LOCAL',self.temp.resolve()):
            for kind,h in scripts.HOOKS.items():
                self.assertGreaterEqual(len(h.examples),2)
                file=scripts.script_path('demo',kind,1)
                previous=None
                for name,body in h.examples.items():
                    with self.subTest(name=name):
                        self.assertIsNone(ruby_check.scan(body)[1])
                        self.assertEqual(ruby_check.format_body(body),body)
                        for on in (False,True):
                            previous=scripts.write_local(file,kind,body,on,previous)
                            self.assertEqual(scripts.read_local(file,kind),(body,on,previous))
                file.write_bytes(previous.replace(b'\nend\n',b'\n# edited\nend\n'))
                self.assertFalse(scripts.read_local(file,kind)[1])
                with self.assertRaises(ValueError):scripts.write_local(file,kind,body,True,previous)
            for args in [('demo','../maps',1),('../demo','skills',1),('demo','skills','1')]:
                with self.assertRaises(ValueError):scripts.script_path(*args)
        self.assertEqual(ruby_check.scan('x=1\nif x\n  1')[1].line,2)
        self.assertEqual(ruby_check.scan('x=1\ny=(2]')[1].line,2)
        self.assertEqual(scripts.suggested_example('skills',{'category':'辅助'}),'残血自愈')
        with self.assertRaises(ValueError):ruby_check.format_body('x = "first\n  second"')
        self.assertEqual(ruby_check.format_body('if ok\nuse\nelse\nskip\nend'),'if ok\n  use\nelse\n  skip\nend')
        with self.assertRaisesRegex(ValueError,'第 2 行'):
            ds.validate_story({'script':'说 你好\n若胜利','id':1},{})

    def test_install(self):
        file=self.temp/'loader.rb'
        original=b"require_relative 's/s001-party-effect.rb'\r\n"
        file.write_bytes(original)
        self.assertTrue(loader.change(True,file))
        self.assertFalse(loader.change(True,file))
        self.assertTrue(loader.change(False,file))
        self.assertEqual(file.read_bytes(),original)

    def test_stdio(self):
        dest=self.temp/'ModKit'
        dest.mkdir()
        for src in ['project.py','mcp_server.py','scripts.py','proposals.py','contracts.py','rm_import.py']:
            shutil.copyfile(ds.ROOT/'ModKit'/src,dest/src)
        (self.temp/'GameData').mkdir()
        for name in ('Skills','Talents','Creatures','HoldItems'):
            file=ds.ROOT/'GameData'/(name+'.rvdatax')
            shutil.copyfile(file,self.temp/'GameData'/file.name)
        for name in ('Battlers/d_2','System/DragonCards/c_2'):
            file=self.temp/'Graphics'/(name+'.png')
            file.parent.mkdir(parents=True)
            file.touch()
        proc=subprocess.Popen([sys.executable,'-B',str(dest/'mcp_server.py')],
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        def request(method,params=None):
            msg={'jsonrpc':'2.0','method':method,'params':params or {}}
            if not method.startswith('notifications/'):msg['id']=42
            proc.stdin.write((json.dumps(msg,ensure_ascii=False)+'\n').encode())
            proc.stdin.flush()
            if 'id' not in msg:return
            data=json.loads(proc.stdout.readline())
            self.assertEqual(data['id'],42)
            return data['result']
        def call(name,fail=False,**kw):
            r=request('tools/call',dict(name=name,arguments=kw))
            self.assertEqual(r['isError'],fail,r)
            if not fail:return json.loads(r['content'][0]['text'])
        try:
            self.assertIn('tools',request('initialize',{'protocolVersion':'2025-06-18'})['capabilities'])
            request('notifications/initialized')
            self.assertEqual({t['name'] for t in request('tools/list')['tools']},
                             {'mod_guide','list_mods','new_mod','read_mod','search_game',
                              'validate_mod','save_mod','set_mod_enabled','propose_code','ruby_api','make_relic_icon'})
            call('extract_image',True,kind='dragons',id=2)
            call('read_mod',True,slug='../Graphics/Battlers/d_2')
            call('read_mod',True,slug='../ModKit/LocalScripts/demo/skills_1')
            call('search_game',True,kind='dragons',path='Graphics/Battlers/d_2')
            call('search_game',True,kind='images')
            for row in call('search_game',kind='dragons')['records']:
                self.assertLessEqual(set(row),{'id','name','type','icon','category','power','sp_cost','stars','total','stats','skills','desc'})
            bad=copy.deepcopy(self.p)
            bad['skills'][0]['ruby']='run'
            call('save_mod',True,project=bad)
            self.assertIn('script',call('mod_guide')['templates']['stories'])
            self.assertEqual(call('list_mods'),[])
            call('new_mod',True,slug='../abc',title='no')
            self.assertFalse(call('new_mod',slug='abc',title='新岛')['enabled'])
            self.assertEqual(call('search_game',kind='skills',query='151')['records'][0]['id'],151)
            call('validate_mod',project=self.p)
            initial=call('save_mod',project=self.p)
            self.assertEqual(len(call('ruby_api')['hooks']),8)
            self.assertIn('contracts',call('mod_guide'))
            call('propose_code',slug='demo',kind='contracts',local=1,body='actions <= 3')
            self.assertTrue((dest/'Drafts/demo/contracts_1.txt').is_file())
            params=dict(slug='demo',kind='skills',local=1,body='raise "unreviewed"')
            call('propose_code',True,**params,enabled=True)
            call('propose_code',True,**dict(params,kind='../maps'))
            self.assertTrue(call('propose_code',**params)['pending'])
            self.assertFalse((dest/'LocalScripts').exists())
            self.assertEqual((dest/'Drafts/demo/skills_1.txt').read_text(),params['body'])
            call('make_relic_icon',slug='demo',local=1,rows=['a'*12]*12,palette={'a':'#ff8800'})
            self.assertTrue((self.temp/'Mods/demo/i_1.png').exists())
            call('make_relic_icon',True,slug='demo',local=1,rows=['x'],palette={})
            call('save_mod',True,project=self.p)
            call('save_mod',True,project=dict(self.p,slug='overlap'))
            call('set_mod_enabled',slug='demo',enabled=True,revision=initial['revision'])
            call('save_mod',True,project=self.p,revision=initial['revision'])
            data=call('read_mod',slug='demo')
            self.assertTrue(data['project']['enabled'])
            self.assertEqual(data['project']['stories'],self.p['stories'])
            self.assertEqual(len(list((self.temp/'Mods'/'backups').glob('*.json'))),1)
        finally:
            proc.stdin.close()
            proc.wait(timeout=5)
            proc.stdout.close()

if __name__=='__main__':
    unittest.main(verbosity=2)
