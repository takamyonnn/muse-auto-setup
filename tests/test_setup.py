"""Offline checks with invented conversations, settings and simulated app responses."""
from pathlib import Path
from contextlib import redirect_stdout
from datetime import date
import unittest, json, sys, io, tempfile, re, zipfile, hashlib
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import guide as g
import line_check as line
import personal as p
import import_line
import guards


def role(title='予約照会', ref='T001'):
    return dict(name=title, refs=[ref], request=title+'の依頼', output=title+'の案内', exclude='送信禁止',reason='直近も継続')


class TestSetup(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp=Path(tmp.name)
        home=patch.object(g,'HOME',self.tmp/'runtime')
        home.start()
        self.addCleanup(home.stop)
        self.f=g.HOME/'private'

    def call(self,*args):
        buf=io.StringIO()
        with redirect_stdout(buf):
            g.main(list(args))
        return buf.getvalue()

    def save(self,name,obj):
        (self.f/(name+'.json')).write_text(json.dumps(obj))

    def state(self):
        return json.loads((g.HOME/'progress.json').read_text())

    def ok(self,k):
        return self.call('pass',k,k+'の実物を開き元の依頼と照合')

    def setup_jobs(self,*names,mode='codex',alt=False):
        self.call('start',mode)
        self.ok('01a')
        self.opt=dict(target='本人用',request='受付を整備',modules={m:dict(source='直近の依頼',purpose=m+'の調整',tool='本人の環境') for m in names})
        if alt:self.opt.update(alternative_approved=True,alternative='本人の管理表')
        self.save('scope',self.opt)
        self.ok('01b')
        self.ok('03a')

    def history(self):
        for k in ('16a','17a','18i'):self.ok(k)
        d=date.fromisoformat(self.state()['end'])
        self.inv=dict(history_allowed=True,boundary='許可された全件',start=str(p.window(d)), end=str(d),
                      enumerated=True,ids=['T001','T002'],total=2,checked=[],pending=['T001','T002'],counts={})
        self.save('history',self.inv)
        self.ok('19a')
        self.folder=self.f/'history'
        self.folder.mkdir()
        for key in self.inv['ids']:
            (self.folder/(key+'.jsonl')).write_text(json.dumps(dict(day=str(d),who='self',text='空き枠の案内')))
        self.inv.update(checked=self.inv['ids'],pending=[],counts={'T001':1,'T002':1})
        self.save('history',self.inv)

    def activate(self):
        self.history()
        self.ok('19b')
        self.save('review',dict(T001=dict(kind='active',work='受付業務',basis='予約依頼の継続'),T002=dict(kind='private')))
        self.ok('20a')
        self.ok('20b')

    def test_end_to_end_ten(self):
        self.setup_jobs('line','chats')
        self.activate()
        self.save('roles',[role('担当'+str(i)) for i in range(10)])
        self.ok('30a')
        for i in range(1,11):
            k='31-%02d'%i
            self.call('existing' if i<4 else 'pass',k,'再表示して内容を照合 '+k,'--chat','C'+str(i))
        self.ok('31z')
        self.ok('32a')
        final=self.ok('64a')
        self.assertIn('新規 7 再利用 3 未確認 0',final)
        self.assertIsNone(g.current(self.state()))

    def test_muse_other_job_no_padding(self):
        self.setup_jobs('chats',mode='muse',alt=True)
        self.save('roles',[role('応募への返信','ALT')])
        text=self.ok('30a')
        self.assertIn('応募への返信',text)
        self.assertNotIn('予約照会',text)
        self.assertIn('31z',self.call('pass','31-01','新規の応募窓口を再度開いた','--chat','A1'))
        self.ok('31z')
        self.ok('32a')
        self.assertNotIn('未完了',self.ok('64a'))

    def test_auth_continues_and_switch(self):
        self.setup_jobs('line','chats','mail','reply',mode='muse')
        self.ok('16a')
        self.assertIn('10a',self.call('hold','17a','auth'))
        self.ok('10a')
        self.ok('22a')
        self.assertIsNone(g.current(self.state()))
        self.assertIn('未完了',self.call('report'))
        with self.assertRaises(ValueError): self.ok('30a')
        self.call('switch','codex')
        self.assertIn('codex 17a',self.call('resume','17a'))

    def test_line_dependency(self):
        self.setup_jobs('line','reply','slides')
        s=self.state()
        s['scope']['modules']['reply']['uses_line']=True
        g.save(s)
        self.assertIn('48a',self.call('hold','16a','permission'))
        with self.assertRaises(ValueError):self.ok('22a')

    def test_incomplete_history(self):
        self.setup_jobs('line','chats')
        self.history()
        for field,bad in [('pending',['T002']),('checked',['T002']),('counts',dict(T001=2,T002=1)),('total',3),('start','2000-01-01'),('history_allowed',False)]:
            self.save('history',dict(self.inv,**{field:bad}))
            with self.assertRaises(ValueError):self.ok('19b')
        self.save('history',self.inv)
        (self.folder/'T001.jsonl').unlink()
        with self.assertRaises(ValueError):self.ok('19b')

    def test_review_required(self):
        self.setup_jobs('line','chats')
        self.history()
        self.ok('19b')
        self.save('review',dict(T001=dict(kind='unknown')))
        with self.assertRaises(ValueError):self.ok('20a')
        self.save('review',dict(T001=dict(kind='unknown'),T002=dict(kind='private')))
        self.ok('20a')
        self.ok('20b')
        self.save('roles',[role()])
        with self.assertRaises(ValueError):self.ok('30a')

    def test_duplicate_and_invalid_jobs(self):
        self.setup_jobs('line','chats')
        self.activate()
        for roles in [[],[role(),role()],[role(ref='T002')],[role(str(i)+'担当') for i in range(11)]]:
            self.save('roles',roles)
            with self.assertRaises(ValueError):self.ok('30a')
        self.save('roles',[role(),role('精算業務')])
        self.ok('30a')
        with self.assertRaises(ValueError):self.ok('31-01')
        self.call('existing','31-01','一覧で予約担当を確認しました','--chat','C01')
        with self.assertRaises(ValueError):self.call('pass','31-02','一覧で精算担当を確認しました','--chat','C01')
        self.call('redo','19a')
        self.assertNotIn('roles',self.state())
        self.assertNotIn('31-01',self.state()['done'])

    def test_no_default(self):
        self.setup_jobs('files')
        self.assertEqual(set(x['module'] for x in g.plan(self.state())),{'core','files'})
        self.opt['modules']['social']=dict(source='採用稿',purpose='募集案の作成',tool='投稿アプリ')
        self.save('scope',self.opt)
        self.call('expand')
        self.assertIn('38a',self.ok('12a'))

    def test_wait_for_slides(self):
        self.setup_jobs('slides','image')
        with self.assertRaises(ValueError):self.ok('48a')
        self.assertIn('52a',self.call('hold','48a','material'))
        self.call('resume','48a')
        spec=dict(tool='普段のツール',reader='利用者',purpose='料金比較',layout='右に料金',typography='太字の見出し',
                  spacing='余白広め',images='店舗写真',omit='前置き',change='新料金',examples=[dict(alias='春の案内',opened=False,observed='本文を閲覧')])
        self.save('design',spec)
        with self.assertRaises(ValueError):self.ok('48a')
        spec['examples'][0]['opened']=True
        self.save('design',spec)
        self.ok('48a')
        self.ok('49a')
        self.ok('50a')
        self.assertIn('52a',self.ok('51a'))

    def test_schedule_requires_request(self):
        with self.assertRaises(ValueError):self.setup_jobs('schedule')
        self.opt['schedule_requested']=True
        self.opt['modules']['schedule'].update(when='営業日の9時JST',destination='本人宛',quiet='変化なし')
        self.save('scope',self.opt)
        for k in ('01b','03a','33a','34a','34b'):self.ok(k)
        self.assertIn('未完了',self.call('hold','34c','scheduled'))
        with self.assertRaises(ValueError):self.ok('64a')

    def test_no_skip(self):
        self.call('start','muse')
        with self.assertRaises(ValueError):self.call('pass','01a','完了')
        with self.assertRaises(ValueError):self.ok('03a')
        with self.assertRaises(ValueError):self.call('start','codex')
        with patch.object(line,'check') as probe:
            with self.assertRaises(ValueError):self.call('probe','18i')
            probe.assert_not_called()

    def test_probe(self):
        self.setup_jobs('line')
        self.ok('16a')
        self.ok('17a')
        with patch.object(line,'check',side_effect=[('L','x'),('L','y')]):
            with self.assertRaises(ValueError):self.call('probe','18i')
        with patch.object(line,'check',return_value=('L','x')):
            self.assertIn('19a',self.call('probe','18i'))

    def test_window_and_filter(self):
        d=date(2024,4,30)
        self.assertEqual(p.window(d),date(2024,2,29))
        self.assertEqual(p.window(date(2026,1,31)),date(2025,11,30))
        rows=import_line.parse(['2024/02/28','9:00\t同僚\t前日','2024/02/29(木)','9:00\t本人\t確認','続き','2024/04/30','11:30\t同僚\t返信','2024/05/01','10:00\t同僚\t期間外'],'本人',p.window(d),d)
        self.assertEqual([r['who'] for r in rows],['self','other'])
        self.assertEqual(rows[0]['text'],'確認\n続き')
        with self.assertRaises(ValueError):import_line.parse(['形式不明'],'本人',p.window(d),d)

    def test_local_import(self):
        self.setup_jobs('line')
        self.history()
        self.inv.update(checked=['T002'],pending=['T001'])
        self.save('history',self.inv)
        (self.f/'exports').mkdir()
        (self.f/'self.txt').write_text('本人')
        (self.f/'exports/T001.txt').write_text(self.inv['end']+'\n10:00\t本人\t確認')
        (self.folder/'T001.jsonl').unlink()
        with redirect_stdout(io.StringIO()):import_line.run('T001')
        with self.assertRaises(FileExistsError):import_line.run('T001')
        with self.assertRaises(ValueError):self.ok('19b')

    def test_guide_and_slides(self):
        self.call('check')
        for file,number in [('Muse-Guide',15),('Muse-Guide-Full',87)]:
            with zipfile.ZipFile(g.ROOT/('docs/'+file+'.pptx')) as z:
                self.assertEqual(len([x for x in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+.xml',x)]),number)
                if number==87:
                    hashes={hashlib.sha256(z.read(x)).hexdigest() for x in z.namelist() if x.startswith('ppt/media/')}
                    self.assertTrue(all(r['sha256'] in hashes for r in json.loads((g.ROOT/'assets/catalog.json').read_text())))
        for f in g.ROOT.rglob('*.md'):
            if 'runtime' in f.parts or '.git' in f.parts:continue
            for url in re.findall(r'\]\(([^)]+)\)',f.read_text()):
                if not url.startswith('https://'):self.assertTrue((f.parent/url).exists(),str(f)+url)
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
