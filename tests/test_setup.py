"""No network, no real accounts. The fixture ledger lives only in a temporary directory."""
from pathlib import Path
from contextlib import redirect_stdout
import datetime as dt
import unittest, json, sys, io, tempfile, shutil, re
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import guide as g
import line_check as line
import guards

class TestSetup(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp=Path(t.name)
        x=patch.multiple(g,WORK=self.tmp,STATE=self.tmp/'progress.json')
        x.start();self.addCleanup(x.stop)
    def call(self,*args):
        buf=io.StringIO()
        with redirect_stdout(buf):g.run(list(args))
        return buf.getvalue()
    def state(self):return json.loads(g.STATE.read_text())
    def test_all_modes(self):
        for profile,size in [('studio',114),('general',109)]:
            for mode in ['codex','muse']:
                with self.subTest(mode=mode,profile=profile):
                    sub=self.tmp/mode/profile
                    with patch.multiple(g,WORK=sub,STATE=sub/'progress.json'):
                        self.call('start',mode,profile)
                        plan=g.build(profile)
                        self.assertEqual(len(plan),size)
                        fixture=dt.datetime(2031,1,1,tzinfo=dt.timezone.utc)
                        for idx,(i,row) in enumerate(plan.items()):
                            self.assertEqual(self.state()['active'],i)
                            fmt=row['format'].replace('件数','1').replace('担当数',str(len(g.ROLES[profile]))).replace('C識別番号','C%03d'%idx)
                            when=fixture+dt.timedelta(days=idx*2)
                            fmt=fmt.replace('次回ISO日時',(when+dt.timedelta(hours=1)).isoformat()).replace('予約実行ISO日時',(when-dt.timedelta(hours=1)).isoformat())
                            if i=='52a':fmt='tool remote hashes31'
                            self.call('verify',i)
                            with patch.object(g,'now',return_value=when):
                                self.call('pass',i,*fmt.split())
                        self.assertEqual(len(self.state()['results']),size)
                        self.assertIn('対象工程の確認終了',self.call('report'))
    def test_no_skip_or_bare_success(self):
        self.call('start','codex','studio')
        for args in [('pass','01a','screen','checked'),('verify','03a'),('na','01a','no-device')]:
            with self.assertRaises(ValueError):self.call(*args)
        self.call('verify','01a')
        with self.assertRaises(ValueError):self.call('pass','01a','done')
        self.assertEqual(self.state()['active'],'01a')
    def test_hold_resume_switch(self):
        self.call('start','muse','studio')
        self.call('verify','01a');self.call('existing','01a','tool','checked')
        self.call('hold','01b','auth')
        self.assertEqual(self.state()['active'],'02a')
        self.call('switch','codex')
        self.assertEqual(self.state()['mode'],'codex')
        self.call('resume','01b')
        self.assertEqual(self.state()['active'],'01b')
        self.assertEqual(self.state()['results']['01a']['status'],'existing')
        with self.assertRaises(ValueError):self.call('start','codex','general')
    def test_auth_dependency(self):
        plan=g.build('studio')
        results={k:dict(status='done') for k in list(plan)[:list(plan).index('17a')]}
        results['17a']=dict(status='hold',reason='auth')
        self.assertEqual(g.selection(plan,results),'18a')
        for k in ['18a','18b','18c']:results[k]=dict(status='done')
        self.assertNotEqual(g.selection(plan,results),'18d')
        self.assertEqual(g.status({'results':results},plan,'18d')[0],'前提待ち')
        self.assertEqual(g.status({'results':results},plan,'52a')[0],'未着手')
        self.assertEqual(g.status({'results':results},plan,'30a')[0],'未着手')
    def test_duplicate_chats(self):
        s=dict(profile='studio',results={'31-01':dict(proof=['screen','opened','scope','C01'])})
        with self.assertRaises(ValueError):g.evidence(s,g.build('studio')['31-02'],['tool','opened','scope','C01'])
    def test_wrong_dates(self):
        s=dict(profile='studio',results={})
        with self.assertRaises(ValueError):g.evidence(s,g.build('studio')['34a'],['tool','one','enabled','2000-03-02T00:00:00Z'])
        s['results']['34a']=dict(proof=['screen','one','enabled','2026-02-02T00:00:00Z'])
        with self.assertRaises(ValueError):g.evidence(s,g.build('studio')['34c'],['tool','automatic','2026-02-01T00:00:00Z'])
    def test_na_video(self):
        plan=g.build('general')
        s=dict(profile='general',results={'59b':dict(status='na'),'60a':dict(status='done')})
        self.assertEqual(g.status(s,plan,'60b')[0],'未着手')
        with self.assertRaises(ValueError):g.evidence(s,plan['60b'],['screen','played','8s','vertical'])
    def test_missing_auth_remains_incomplete(self):
        self.call('start','muse','general');self.call('hold','01a','offline')
        self.assertIn('未完了',self.call('report'));self.assertIn('保留',self.call('report'))
    def test_real_assets_and_corruption(self):
        dest=self.tmp/'library'
        self.assertIn('31枠',self.call('copy-assets',str(dest)))
        with self.assertRaises(ValueError):self.call('copy-assets',str(dest))
        row=g.build('studio')['52a']
        g.evidence(dict(profile='studio'),row,['local',str(dest)])
        (dest/'girls/girl-01/01.jpg').write_bytes(b'broken fixture')
        with self.assertRaises(ValueError):g.evidence(dict(profile='studio'),row,['local',str(dest)])
    def test_links_and_files(self):
        for row in g.PLAN:self.assertTrue((g.ROOT/row['file']).is_file())
        for pattern in ['*.md','*.html']:
            for f in g.ROOT.rglob(pattern):
                if 'runtime' in f.parts:continue
                for ref in re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"',f.read_text()):
                    url=''.join(ref)
                    if not url.startswith(('https://','#')):self.assertTrue((f.parent/url).exists(),(f,url))
    def test_line_read_only(self):
        paths=[]
        def read(p):
            paths.append(p)
            if p=='/v1/accounts':return [dict(network='LINE',accountID='L',status='connected')]
            if p.startswith('/v1/chats?'):return dict(items=[dict(id='sample/a',accountID='L',network='LINE')])
            return dict(items=[dict(id='msg',timestamp='2026-01-01',accountID='L',chatID='sample/a',text='not-for-output')])
        self.assertEqual(line.check('messages',read),'LINE message 1')
        self.assertEqual(paths[-1],'/v1/chats/sample%2Fa/messages')
        self.assertIn('accountIDs=L',paths[1])
        self.assertEqual(len(paths),3)
    def test_wrong_network_and_false_success(self):
        for a in [[],[dict(network='X',accountID='x')],[dict(network='LINE',accountID='l',status='disconnected')],[dict(network='LINE',accountID='l')]*2]:
            with self.assertRaises(line.Unavailable):line.check('messages',lambda _:a)
        with self.assertRaises(ValueError):g.evidence(dict(profile='studio'),g.build('studio')['18i'],['api','LINE','message','0'])
    def test_other_conversation(self):
        seq=iter([[dict(network='LINE',accountID='L',status='connected')],[dict(id='A',accountID='L')],[dict(id='x',accountID='L',chatID='B',timestamp='2026-01-01')]])
        with self.assertRaises(line.Unavailable):line.check('messages',lambda _:next(seq))
    def test_guards(self):
        self.assertFalse(guards.allowed())
        self.assertFalse(guards.allowed(free=True,within_quota=True))
        e=dict(service='mock',key='1',action=True,approved=True)
        output,seen=guards.classify([e,e,dict(e,key='2',replied=True)],set())
        self.assertEqual(len(output),1)
        self.assertEqual(guards.classify([e],seen)[0],[])
    def test_pick_original(self):
        import pick
        out=self.tmp/'image.jpg'
        with redirect_stdout(io.StringIO()):pick.run(['G02-01',str(out)])
        self.assertEqual(out.read_bytes(),(g.ROOT/'assets/girls/girl-02/01.jpg').read_bytes())
        with self.assertRaises(FileExistsError):pick.run(['O11',str(out)])
        with self.assertRaises(ValueError):pick.choose('G99')
        self.assertIsNone(pick.choose('random')[0]['same_as'])
    def test_probe_records_only_success(self):
        self.call('start','muse','studio')
        with patch.object(line,'check') as guard:
            with self.assertRaises(ValueError):self.call('probe','18i')
            guard.assert_not_called()
        s=self.state()
        for k in list(g.build('studio')):
            if k=='18i':break
            s['results'][k]=dict(status='done',proof=['test'])
        s['active']='18i';g.save(s)
        with patch.object(line,'check',side_effect=line.Unavailable('empty')):
            with self.assertRaises(ValueError):self.call('probe','18i')
        self.assertNotIn('18i',self.state()['results'])
        with patch.object(line,'check',return_value='LINE message 1'):
            self.call('probe','18i')
        self.assertEqual(self.state()['results']['18i']['proof'],['api','LINE','message','1'])
if __name__=='__main__':unittest.main()
