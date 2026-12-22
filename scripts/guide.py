#!/usr/bin/env python3
"""One local operator per ledger. UI work is performed by Codex or Muse."""
import argparse
from datetime import date
import json
import os
from pathlib import Path
import sys
import personal as p
import audit, originals
from personal import require, meaningful

ROOT = Path(__file__).resolve().parents[1]
PLAN = json.loads((ROOT / 'plan.json').read_text())
MODULES = {r['module'] for r in PLAN}
HOME = Path(os.environ.get('MUSE_SETUP_HOME', ROOT / 'runtime')).expanduser().resolve()
HOLD = dict(auth='本人認証', permission='権限', feature='操作機能', material='見本・資料',
            offline='接続', failed='再試行', scheduled='初回の予約実行', cost='利用料金', conflict='設定の照合')
MODES = ['codex', 'muse']


def save(s):
    temp = HOME / '.progress.new'
    temp.write_text(json.dumps(s, ensure_ascii=False, indent=2) + '\n')
    temp.replace(HOME / 'progress.json')


def verify_assets():
    items = json.loads((ROOT/'assets/catalog.json').read_text())
    require(len(items) == len({r['id'] for r in items}) == 31, '画像索引の件数が違います')
    for r in items:
        require(p.digest(ROOT/r['path']) == r['sha256'], '原画像が変わっています')


def plan(s):
    options = s.get('scope', {}).get('modules', {})
    result = []
    for base in PLAN:
        mod, code = base['module'], base['id']
        if mod != 'core' and mod not in options:
            continue
        deps = base['needs'][:]
        if code == '30a' and 'line' in options:
            deps.append('20b')
        if mod not in ('line','core') and 'line' in options and (options[mod].get('uses_line') or 'line' in options[mod]['tool'].lower()):
            deps.append('20b')
        for dep in options.get(mod, {}).get('after', []):
            deps.append(dep)
        if code=='33a':
            job=options['schedule'].get('job')
            if job and job!='standalone':
                parents=[r['id'] for r in result if r['module']==job]
                require(parents,'予約対象を先に検証してください')
                deps.extend(parents)
        if code=='32b' and 'discord' in options and options[mod].get('uses_discord'):
            deps.append('20e')
        if code=='52a' and 'kit' in options:
            deps.append('02a')
        if code == '31*':
            for i, role in enumerate(s.get('roles', []), start=1):
                result.append(dict(base, id='31-%02d' % i, title=role['name'], role=role, needs=['30a'] if i==1 else ['31-%02d'%(i-1)]))
            continue
        if code == '31z':
            deps = ['30a'] + [r['id'] for r in result if r.get('role')]
        if code == '64a':
            deps = [r['id'] for r in result]
        require(set(deps) <= {r['id'] for r in result}, '前提工程が範囲外か順序が逆です ' + code)
        result.append(dict(base, needs=deps))
    for mod,job in options.items():
        allowed={r['id'] for r in result if r['module']==mod and r['id']!='31*' and not r['id'].startswith('31-')}
        require(set(job.get('batches',[]))<=allowed,'一括照合する工程番号が不正です')
    return result


def current(s):
    for r in plan(s):
        k = r['id']
        if k not in s['done'] and k not in s['hold'] and set(r['needs']) <= set(s['done']):
            return r
    return None


def report(s):
    rows = plan(s)
    for r in rows:
        k = r['id']
        status = s['done'].get(k, {}).get('status') or HOLD.get(s['hold'].get(k)) or (
            '前提待ち' if set(r['needs']) - set(s['done']) else '未実行')
        print(k, status, r['title'])
    if 'audit' in s:
        print('対象外',len(s['audit']['excluded']),'件',s['audit']['excluded'])
        print('資料の実態',s['audit']['pptx'],s['audit']['references'],'範囲変更',s['audit']['changes'])
    if s.get('inventory',{}).get('revision'):
        print('本人による期間変更。元の2か月全件とは異なります',s['inventory']['revision'])
    if '30a' in s['done']:
        statuses = [v['status'] for k,v in s['done'].items() if k.startswith('31-')]
        print('担当',len(s['roles']),'新規',statuses.count('完了'),'再利用',statuses.count('既存'),'未確認',len(s['roles'])-len(statuses))
    print('確認済み %d / %d' % (len(s['done']),len(rows)), '完了' if '64a' in s['done'] else '未完了')


def show(s):
    r = current(s)
    if not r:
        report(s)
        return
    print(s['mode'], r['id'], r['title'])
    options = s.get('scope',{}).get('modules',{})
    if r['module'] in options:
        print(json.dumps(options[r['module']], ensure_ascii=False))
    if 'role' in r:
        print(json.dumps(r['role'], ensure_ascii=False))
    if r['id'] == '19a':
        end = date.fromisoformat(s['end'])
        print('期間', p.window(end), '〜', end)
    print(r['action'])
    print('確認事項',r['check'])


def batch(s, private, k):
    job=next((v for v in s.get('scope',{}).get('modules',{}).values() if k in v.get('batches',[])),None)
    if job is not None:
        data=p.load(private,'batches')[k]
        p.fields(data,'source')
        audit.reconcile(data['expected'],data['opened'],data['missing'],data['end'])
        if not data['expected']:
            p.fields(data,'empty_reason')
        if k in s['batches']:
            require(s['batches'][k]==data,'一覧の件数が変わりました。該当工程を再確認してください')
        s['batches'][k]=data


def proof(s, k, private, ref):
    batch(s,private,k)
    if k == '01a':
        audit.reading(private,MODULES)
        s['read']=audit.readcheck(private,PLAN)
    if k == '01b':
        s['scope'] = p.scope(private, MODULES)
        s['audit']=audit.scope(private,s['scope'],MODULES)
        plan(s)
    if k=='02a':
        originals.check(private)
    if k in audit.RECEIPTS:
        s['receipts'][k]=audit.receipt(k,private,s)
    if k == '19a':
        s['inventory'] = p.inventory(private, date.fromisoformat(s['end']))
    if k == '19b':
        inv = p.inventory(private, date.fromisoformat(s['end']))
        require(all(inv.get(a) == s['inventory'].get(a) for a in ('ids','total','start','end','boundary','revision','discovered','excluded')), '対象が変わっています。19aから再確認してください')
        s['files'] = p.archive(private, inv)
        s['inventory']=inv
    if k == '20a':
        inv = p.inventory(private, date.fromisoformat(s['end']))
        require(inv==s['inventory'] and s['files'] == p.archive(private, inv), '保存済みデータが変わりました')
        s['active'] = p.review(private, s['files'])
    if k == '30a':
        s['roles'] = p.roles(private, s.get('active', ['ALT']))
    if k == '31z':
        require(len({v['chat'] for i,v in s['done'].items() if i.startswith('31-')}) == len(s['roles']), '担当の件数が一致しません')
    if k.startswith('31-'):
        require(meaningful(ref) and not any(v.get('chat') == ref for v in s['done'].values()), '別々の実在するチャットの識別子が必要です')
    if k == '48a':
        s['design'] = p.design(private)
    if k in ('49a','50a','51a'):
        require(s['design'] == p.design(private), '途中で見本が変わりました。48aから再確認してください')

    if k=='64a':
        require(audit.readcheck(private,PLAN)==s['read'] and p.scope(private,MODULES)==s['scope']
                and audit.scope(private,s['scope'],MODULES)==s['audit'],'依頼範囲か読了記録が変わりました')
        if '02a' in s['done']:
            originals.check(private)
        if '19b' in s['done']:
            proof(s,'20a',private,None)
        if '30a' in s['done']:
            require(p.roles(private,s.get('active',['ALT']))==s['roles'],'担当の根拠が変わりました')
        if '48a' in s['done']:
            require(p.design(private)==s['design'],'参照資料が変わりました')
        for key in list(s['batches']):
            batch(s,private,key)
        for step,record in s['receipts'].items():
            require(record==audit.receipt(step,private,s),step+' の実物を再確認してください')
        audit.results(private,s,PLAN)


def main(args=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['check','start','switch','next','report','pass','existing','hold','resume','probe','expand','redo'])
    parser.add_argument('id', nargs='?')
    parser.add_argument('note', nargs='?')
    parser.add_argument('--chat')
    opt = parser.parse_args(args)
    cmd,k = opt.command,opt.id
    statefile = HOME / 'progress.json'
    private = HOME / 'private'
    if cmd == 'check':
        verify_assets()
        import build_reader
        build_reader.build(check=True)
        require(len(PLAN) == len({r['id'] for r in PLAN}), '工程番号重複')
        for r in PLAN:
            txt = (ROOT / r['file']).read_text()
            require(r['action'] in txt and r['check'] in txt, r['id'] + 'の内容不一致')
        plan({'scope':{'modules':dict.fromkeys(MODULES-{'core'}, {'tool':'check'})}})
        print('工程',len(PLAN),'種と画像31点を確認')
        return
    if cmd == 'start':
        require(k in MODES, 'codex または muse を選んでください')
        require(not statefile.exists(), '進捗があります。next または switch を使ってください')
        require(not private.exists(), '専用フォルダに既存データがあります。別の保存先を選んでください')
        private.mkdir(parents=True,mode=0o700)
        HOME.chmod(0o700)
        a=audit.template(MODULES)
        a['read']={k:dict(opened=[],missing=[],end=False) for k in audit.expected_reads(PLAN)}
        for name,data in [('audit',a),('receipts',{}),('batches',{}),('results',dict(pages={'%02d'%i:{} for i in range(1,65)},remaining=[],jobs={}))]:
            (private/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        s = dict(version=3, mode=k, end=str(date.today()), done={}, hold={}, receipts={}, batches={})
        save(s)
        return show(s)
    require(statefile.exists(), 'start codex または start muse から開始してください')
    s = json.loads(statefile.read_text())
    require(s.get('version') == 3, '旧版の進捗を保管し、新しい保存先で開始してください')
    if '64a' in s['done'] and cmd in ('next','report'):
        try:
            proof(s,'64a',private,None)
        except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as e:
            s['done'].pop('64a')
            save(s)
            print('最終確認を解除。実物の再照合が必要です',str(e))
    if cmd == 'report':
        return report(s)
    if cmd == 'next':
        return show(s)
    if cmd == 'switch':
        require(k in MODES, 'codex または muse を選んでください')
        s['mode'] = k
    elif cmd == 'resume':
        require(k in s['hold'], '保留中の番号を指定してください')
        del s['hold'][k]
    elif cmd == 'expand':
        new = p.scope(private, MODULES)
        old = s['scope']
        require(all(new.get(a)==v for a,v in old.items() if a!='modules') and
                all(new['modules'].get(a)==v for a,v in old['modules'].items()), '既存の範囲を削除・変更できません')
        require('line' in old['modules'] or 'line' not in new['modules'] or 'chats' not in old['modules'], '担当の根拠を再設定してください')
        s['audit']=audit.scope(private,new,MODULES)
        s['scope'] = new
        s['done'].pop('64a', None)
        for row in plan(s):
            if row['id'] in s['done']:
                require(set(row['needs'])<=set(s['done']),'追加した前提を先に照合してください')
    elif cmd == 'redo':
        require(k in s['done'] and k not in ('01a','01b'), '再確認する完了済みの作業番号を指定してください')
        affected = {k}
        for row in plan(s):
            if set(row['needs']) & affected:
                affected.add(row['id'])
        for key in affected:
            s['done'].pop(key,None)
            s['receipts'].pop(key,None)
            s['batches'].pop(key,None)
            s['hold'].pop(key,None)
        if '30a' in affected:
            s.pop('roles',None)
    else:
        row = current(s)
        require(row and k == row['id'], 'next に表示された工程だけを実行してください')
        if cmd == 'hold':
            require(opt.note in HOLD, '保留理由を指定してください')
            s['hold'][k] = opt.note
        else:
            note = opt.note
            if cmd == 'probe':
                require(k == '18i', '接続テストは18iのみです')
                import line_check
                try:
                    first = line_check.check('messages', identity=True)
                    require(first == line_check.check('messages', identity=True), '同じトークを再確認してください')
                    note = '同じLINEトークで本文と日時を2回取得'
                except Exception:
                    raise ValueError('読み取り未確認。権限と接続先を確認してください')
            require(meaningful(note) and len(note.strip()) >= 8 and len(note) <= 220 and
                    all(v['proof'] != note for v in s['done'].values()), '確認した場所と結果を短く具体的に記録してください')
            proof(s,k,private,opt.chat)
            s['done'][k] = dict(status='既存' if cmd=='existing' else '完了',proof=note,
                                chat=opt.chat if k.startswith('31-') else None)
    save(s)
    show(s)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as e:
        sys.exit('未記録 ' + str(e))
