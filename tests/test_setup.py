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
import guards, audit, originals, shutil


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

    def read_all(self,names):
        a=p.load(self.f,'audit')
        a.update(parts=['M3-%02d'%i for i in range(1,10)],pptx='抽出本文で確認',references='一覧のURLを照合',changes='初回の依頼',
                 requested=list(names),excluded={k:'本人の指定範囲外' for k in a['excluded'] if k not in names})
        for k,ids in audit.expected_reads(g.PLAN).items():
            a['read'][k].update(opened=ids,end=True)
        self.save('audit',a)

    def final_record(self):
        s=self.state()
        data=p.load(self.f,'results')
        for key,(step,mod) in audit.pages(g.PLAN).items():
            data['pages'][key]=dict(state='対象外' if mod in s['audit']['excluded'] else '完了',evidence=key+'の照合結果')
        data['jobs']={name:dict(location='本人用の画面',result=name+'を確認',batch=False) for name in s['scope']['modules']}
        self.save('results',data)

    def record(self,k,**kwargs):
        data=p.load(self.f,'receipts')
        data[k]=kwargs
        self.save('receipts',data)

    def setup_jobs(self,*names,mode='codex',alt=False):
        self.call('start',mode)
        self.read_all(names)
        self.ok('01a')
        self.opt=dict(profile='custom',custom_request='選択した仕事のみ',target='本人用',request='受付を整備',modules={m:dict(source='直近の依頼',purpose=m+'の調整',tool='本人の環境') for m in names})
        if alt:self.opt.update(alternative_approved=True,alternative='本人の管理表')
        self.save('scope',self.opt)
        self.ok('01b')
        self.ok('03a')

    def history(self):
        for k in ('16a','17a','18i'):self.ok(k)
        d=date.fromisoformat(self.state()['end'])
        self.inv=dict(history_allowed=True,boundary='許可された全件',start=str(p.window(d)), end=str(d),
                      discovered=3,excluded={'期間外':1},unknown=[],enumerated=True,ids=['T001','T002'],total=2,checked=[],pending=['T001','T002'],counts={})
        self.save('history',self.inv)
        self.ok('19a')
        self.folder=self.f/'history'
        self.folder.mkdir()
        for key in self.inv['ids']:
            (self.folder/(key+'.jsonl')).write_text(json.dumps(dict(day=str(d),who='self',text='空き枠の案内')))
        self.inv.update(coverage={key:dict(first=str(d),last=str(d),through=str(d),gaps=[],kind='prior',date='2000-01-01',
                            source='画面の直前の発言') for key in self.inv['ids']},checked=self.inv['ids'],pending=[],counts={'T001':1,'T002':1})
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
        self.final_record()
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
        self.final_record()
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
        self.read_all(self.opt['modules'])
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
        for k in ('49a','51a'):
            self.record(k,format='native',copy='複製版',heading='表題を変更',body='本文を修正',reopened='保存後に再表示',pages=1,editable=True,editor='本人の環境',document='試作原稿')
        self.ok('49a')
        self.ok('50a')
        self.assertIn('52a',self.ok('51a'))

    def test_schedule_requires_request(self):
        with self.assertRaises(ValueError):self.setup_jobs('schedule')
        self.opt['schedule_requested']=True
        self.opt['modules']['schedule'].update(job='standalone',when='営業日の9時JST',destination='本人宛',quiet='変化なし')
        self.save('scope',self.opt)
        self.record('34b',task='task1',next='2024-04-01T09:00:00+09:00',destination='本人宛')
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

    def test_fourteen_is_not_all(self):
        self.call('start','muse')
        self.read_all([])
        data=p.load(self.f,'audit')
        data['read']['full']['opened']=data['read']['full']['opened'][:14]
        self.save('audit',data)
        with self.assertRaisesRegex(ValueError,'14/87'):self.ok('01a')
        self.assertFalse(self.state()['done'])
        self.read_all([])
        data=p.load(self.f,'audit')
        data['parts'].pop(3)
        self.save('audit',data)
        with self.assertRaises(ValueError):self.ok('01a')

    def test_end_marker_and_duplicate(self):
        ids=['T%03d'%n for n in range(1,32)]
        for seen,missing,end in [(ids[:14],[],True),(ids,[],False),(ids[:-1]+ids[:1],[],True),(ids,['T032'],True)]:
            with self.assertRaises(ValueError):audit.reconcile(ids,seen,missing,end)
        audit.reconcile(ids,ids[::-1],[],True)

    def test_missing_job_cannot_finish(self):
        self.call('start','codex')
        self.read_all(['line','chats','kit'])
        self.ok('01a')
        self.save('scope',dict(target='本人専用',request='設定一式',modules={}))
        with self.assertRaises(ValueError):self.ok('01b')
        self.read_all([])
        with self.assertRaises(ValueError):self.ok('01b')

    def test_originals_only_fourteen_and_later_loss(self):
        self.call('start','muse')
        self.read_all(['kit'])
        self.ok('01a')
        self.save('scope',dict(profile='custom',custom_request='原画像のみ',target='本人専用',request='保存テスト',
                               modules={'kit':dict(source='利用許可済み',purpose='原画像保存',tool='本人用のファイル')}))
        self.ok('01b')
        d=self.f/'originals'
        d.mkdir()
        for r in originals.CATALOG[:14]:
            shutil.copy(g.ROOT/r['path'],d/(r['id']+'.jpg'))
        with self.assertRaisesRegex(ValueError,'14/31'):self.ok('02a')
        originals.check(self.f,True)
        self.ok('02a')
        self.ok('03a')
        self.final_record()
        jpeg=d/'G02-01.jpg'
        jpeg.unlink()
        with self.assertRaisesRegex(ValueError,'G02-01'):self.ok('64a')
        originals.check(self.f,True)
        self.assertNotIn('未完了',self.ok('64a'))

    def test_synced_subset_rejected(self):
        self.setup_jobs('line','chats')
        self.history()
        good=self.inv['coverage']['T001']
        for bad in [dict(kind='limited'),dict(kind='export',date=self.inv['end']),
                    dict(first=self.inv['start']),dict(through=self.inv['start']),dict(gaps=['途中の欠け'])]:
            self.inv['coverage']['T001']=dict(good,**bad)
            self.save('history',self.inv)
            with self.assertRaises(ValueError):self.ok('19b')
        self.assertNotIn('30a',self.call('next'))

    def test_count_gap_and_revision(self):
        inv=dict(discovered=69,total=68,unknown=[],excluded={},start='2024-10-23',end='2024-12-23')
        with self.assertRaises(ValueError):audit.history(inv)
        inv.update(excluded={'対象期間外':1},unknown=['T070'])
        with self.assertRaises(ValueError):audit.history(inv)
        inv.update(unknown=[],revision=dict(start='2024-12-08',by_user=False,reason='本人による変更'))
        with self.assertRaises(ValueError):audit.history(inv)
        inv['revision']['by_user']=True
        self.assertEqual(audit.history(inv),'2024-12-08')

    def test_partial_discord(self):
        self.call('start','muse')
        s={'scope':{'modules':{'discord':{'kinds':['dm','channels','audio']}}}}
        data=dict(source='本人用の画面',period='指定範囲',missing=[],counts={'dm':dict(target=5,opened=5,pending=[])})
        self.record('20e',**data)
        with self.assertRaises(ValueError):audit.receipt('20e',self.f,s)
        data['counts'].update(channels=dict(target=49,opened=14,pending=[]),audio=dict(target=1,opened=0,pending=['A1']))
        self.record('20e',**data)
        with self.assertRaises(ValueError):audit.receipt('20e',self.f,s)
        data['counts']['channels']['opened']=49
        self.record('20e',**data)
        with self.assertRaises(ValueError):audit.receipt('20e',self.f,s)
        data['counts']['audio'].update(opened=1,pending=[])
        self.record('20e',**data)
        audit.receipt('20e',self.f,s)

    def test_flattened_slides(self):
        for name,n in [('Muse-Guide',15),('Muse-Guide-Full',87)]:
            audit.editable(g.ROOT/'docs'/(name+'.pptx'),n)
        flat=self.tmp/'image.pptx'
        with zipfile.ZipFile(flat,'w') as z:
            z.writestr('ppt/slides/slide1.xml','<sld><pic/></sld>')
        with self.assertRaises(ValueError):audit.editable(flat,1)

    def test_images_are_not_generated(self):
        self.setup_jobs('image')
        self.record('52a',original='G01-01',saved='本人の保存先',regenerated=True)
        with self.assertRaises(ValueError):self.ok('52a')
        self.record('52a',original='G01-01',saved='本人の保存先',regenerated=False,catalog_id='G01-01',sha256='wrong')
        with self.assertRaises(ValueError):self.ok('52a')

    def test_no_manual_as_scheduled(self):
        self.call('start','codex')
        state=dict(scope=dict(modules={}),receipts={'34b':dict(task='job1',next='2024-04-01T12:00:00+09:00')})
        data=dict(task='job1',run='run1',at='2024-04-01T12:01:00+09:00',trigger='scheduled',result='履歴と出力が一致')
        for bad in [dict(task='job2'),dict(trigger='manual'),dict(at='2024-04-01T11:59:00+09:00'),dict(at='2099-04-01T12:01:00+09:00')]:
            self.record('34c',**dict(data,**bad))
            with self.assertRaises(ValueError):audit.receipt('34c',self.f,state)
        self.record('34c',**data)
        audit.receipt('34c',self.f,state)

    def test_routes(self):
        self.call('start','muse')
        s=dict(scope=dict(modules={'sync':dict(direction='both'),'external':dict(route='direct'),'sheets':dict(route='direct')}))
        jobs={'24b':dict(origin='元の予定表',target='反映先',verified=['forward'],trial='案件1',latency='15分',duplicates=0,conflicts=[],write_authorized=True),
              '29b':dict(sheet='表1',cell='A1',value='23',readback='23',route='browser',duplicates=0,formulas_ok=True),
              '44a':dict(service='外部AI',route='browser',result='試験結果')}
        for name,data in jobs.items():
            self.record(name,**data)
            with self.assertRaises(ValueError):audit.receipt(name,self.f,s)
            if name=='24b':data['verified'].append('reverse')
            else:data['route']='direct'
            self.record(name,**data)
            audit.receipt(name,self.f,s)

    def test_64_pages_and_partial_batch(self):
        self.setup_jobs('files')
        self.ok('12a')
        with self.assertRaises(ValueError):self.ok('64a')
        self.final_record()
        data=p.load(self.f,'results')
        row=data['jobs']['files']
        row.update(batch=True,expected=['F%02d'%i for i in range(16)],missing=[],end=True)
        row['opened']=row['expected'][:14]
        self.save('results',data)
        with self.assertRaisesRegex(ValueError,'14/16'):self.ok('64a')
        row.update(opened=row['expected'])
        data['pages'].pop('64')
        self.save('results',data)
        with self.assertRaises(ValueError):self.ok('64a')

    def test_two_modes_full_standard(self):
        for mode in ['muse','codex']:
            with self.subTest(mode=mode),patch.object(g,'HOME',self.tmp/mode):
                self.f=g.HOME/'private'
                self.call('start',mode)
                names=['line','kit','chats']
                self.read_all(names)
                self.ok('01a')
                self.save('scope',dict(target='本人用',request='標準設定',modules={m:dict(source='本人依頼',purpose='本人用に設定',tool='本人の環境') for m in names}))
                self.ok('01b')
                originals.check(self.f,True)
                self.ok('02a')
                self.ok('03a')
                self.activate()
                self.save('roles',[role(),role('資料づくり')])
                self.ok('30a')
                self.call('hold','31-01','feature')
                self.assertIsNone(g.current(self.state()))
                self.call('resume','31-01')
                for i in (1,2):
                    self.call('pass','31-0'+str(i),'一覧から担当の役割を照合 '+str(i),'--chat','C'+str(i))
                self.ok('31z')
                self.ok('32a')
                self.final_record()
                self.assertNotIn('未完了',self.ok('64a'))

    def test_early_batch_before_next_step(self):
        self.call('start','codex')
        self.read_all(['files','library'])
        self.ok('01a')
        jobs={m:dict(source='利用者依頼',purpose='保存資料の整理',tool='本人の環境') for m in ['files','library']}
        jobs['files']['batches']=['12a']
        self.save('scope',dict(profile='custom',custom_request='書類確認のみ',target='本人用',request='全件読取',modules=jobs))
        self.ok('01b')
        self.ok('03a')
        ids=['file-%02d'%i for i in range(18)]
        data={'12a':dict(source='全資料の索引',expected=ids,opened=ids[:14],end=True,missing=[])}
        self.save('batches',data)
        with self.assertRaisesRegex(ValueError,'14/18'):self.ok('12a')
        self.assertIn('12a',self.call('next'))
        data['12a'].update(opened=ids)
        self.save('batches',data)
        self.assertIn('26a',self.ok('12a'))

    def test_changed_files_do_not_keep_old_completion(self):
        self.setup_jobs('files')
        self.ok('12a')
        self.final_record()
        self.ok('64a')
        (self.f/'results.json').unlink()
        self.assertIn('未完了',self.call('report'))
        self.assertNotIn('64a',self.state()['done'])
