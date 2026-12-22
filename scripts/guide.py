#!/usr/bin/env python3
"""Single-operator, offline workflow ledger. No UI, network, or secret handling."""
import sys, os, json, hashlib, shutil, datetime as dt, re
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
WORK=Path(os.environ.get('MUSE_SETUP_HOME',ROOT/'runtime')).expanduser().resolve()
STATE=WORK/'progress.json'
ROLES=json.loads((ROOT/'templates/roles.json').read_text())
PLAN=json.loads((ROOT/'plan.json').read_text())
HOLD={'auth':'本人認証後に接続を再確認','permission':'必要な許可が得られたら再確認','feature':'操作できる環境で再確認','material':'素材を受け取ったら再確認','offline':'オンライン復帰後に再確認','failed':'不合格箇所を直して再試行','scheduled':'次回の予約実行後に履歴を確認','cost':'無料枠を確認して再試行','conflict':'対象または既存設定の矛盾を確認','restart':'自然な再起動後に再確認'}
COMPLETE=('done','existing')
def now():
    return dt.datetime.now(dt.timezone.utc)
def ensure(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def check_assets(folder):
    items=json.loads((ROOT/'assets/catalog.json').read_text())
    ensure(len(items)==31 and len(set(r['sha256'] for r in items))==30,'カタログ構成が違います')
    ensure(sha(folder/'catalog.json')==sha(ROOT/'assets/catalog.json'),'カタログが一致しません')
    for r in items:
        p=folder/Path(r['path']).relative_to('assets')
        ensure(p.is_file() and sha(p)==r['sha256'],'素材不一致 '+r['id'])
    return '31枠 / 30種類 / SHA-256一致'
def build(profile):
    todo={}
    for raw in PLAN:
        row=dict(raw)
        if row['kind']=='chat':
            seq=int(row['extra'])
            if seq>=len(ROLES[profile]): continue
            role=ROLES[profile][seq]
            row['title']=role['number']+' '+role['name']
            row['brief']=role['brief']
        if row['kind']=='roster':
            row['needs']=[i for i in todo if todo[i]['kind']=='chat']
        ensure(set(row['needs'])<=set(todo) and row['id'] not in todo,'工程表の欠番・重複・循環')
        todo[row['id']]=row
    return todo
def ready(k,dependency,results):
    status=results.get(dependency,{}).get('status')
    return status in COMPLETE or (k=='60b' and dependency=='59b' and status=='na')
def selection(plan,results):
    for i,s in plan.items():
        if i not in results and all(ready(i,d,results) for d in s['needs']):
            return i
def version():
    return [sha(ROOT/'plan.json'),sha(ROOT/'templates/roles.json')]
def state_check(s):
    ensure(s.get('version')==version(),'工程表が変更されました。旧版で完了するか別の進捗領域を使ってください')
    ensure(s['profile'] in ROLES and s['mode'] in ['codex','muse'],'対象が不正です')
    plan=build(s['profile'])
    ensure(set(s['results'])<=set(plan),'不明な工程があります')
    keys=set()
    for i,r in s['results'].items():
        ensure(r['status'] in ('done','existing','hold','na'),'状態不正')
        if r['status']=='hold':
            ensure(r['reason'] in HOLD,'保留理由不明')
        elif r['status'] in COMPLETE:
            ensure(all(ready(i,n,s['results']) for n in plan[i]['needs']),'前提が未確認です')
            ensure('proof' in r and r['proof'],'根拠不足')
            if plan[i]['kind']=='chat':
                ensure(r['proof'][-1] not in keys,'同一チャットの重複')
                keys.add(r['proof'][-1])
    return plan
def iso(date):
    val=dt.datetime.fromisoformat(date.replace('Z','+00:00'))
    ensure(val.tzinfo,'タイムゾーンを含めてください')
    return val
def evidence(record,row,proof):
    key=row['kind'];id=row['id'];profile=record['profile']
    ensure(proof,'実際の観測結果が必要です')
    def number(x,low=1):
        return re.fullmatch('[0-9]{1,8}',x) and int(x)>=low
    way=proof[0]
    observed=way in ['screen','tool','api']
    if key in ['view','optional']: ok=observed and proof[1:]==['checked']
    elif key=='test': ok=observed and proof[1:]==['tested']
    elif key=='saved': ok=observed and proof[1:]==['reopened']
    elif key=='chat':
        ok=observed and len(proof)==4 and proof[1:3]==['opened','scope'] and re.fullmatch('C[0-9]{2,4}',proof[-1])
        ensure(not any(q.get('proof',[''])[-1]==proof[-1] for q in record['results'].values()),'チャット識別ラベルが重複しています')
    elif key=='roster': ok=observed and proof[1:]==[str(len(ROLES[profile])),'unique']
    elif key=='line':
        route={'18g':'account','18h':'chat','18i':'message'}[id]
        ok=observed and len(proof)==4 and proof[1:3]==['LINE',route] and number(proof[-1])
    elif key=='reboot': ok=observed and proof[1:]==['LINE','restart','read']
    elif key=='history': ok=observed and len(proof)==3 and proof[1]=='covered' and number(proof[2])
    elif key=='task':
        ok=observed and len(proof)==4 and proof[1:3]==['one','enabled'] and iso(proof[3])>now()
    elif key=='scheduled':
        base=record['results'][row['extra']]['proof'][3]
        ok=observed and len(proof)==3 and proof[1]=='automatic' and iso(base)<=iso(proof[2])<=now()
    elif key=='video':
        if id=='60b':ensure(record['results']['59b']['status'] in COMPLETE,'基準動画が未確認です')
        ok=observed and proof[1:]==(['played','8s','vertical'] if id=='60b' else ['played'])
    elif key=='assets':
        check_assets(ROOT/'assets')
        if way=='local' and len(proof)==2:
            target=Path(proof[-1]).expanduser().resolve()
            ensure(target!=(ROOT/'assets').resolve(),'配布元ではなく保存先を指定してください')
            check_assets(target);proof=['local','verified31']
            ok=True
        else: ok=way=='tool' and proof[1:]==['remote','hashes31']
    else: ok=False
    ensure(ok,'合格条件・証拠形式が不正です。次の工程には進めません')
    return proof
def apply(record,cmd,args):
    plan=state_check(record);out=record['results'];i=selection(plan,out)
    ensure(args and args[0] in plan,'工程IDを指定してください')
    k,*rest=args
    if cmd=='resume':
        ensure(not rest and out.get(k,{}).get('status')=='hold','保留中の工程だけ再開できます')
        del out[k]
        if k!='64a':out.pop('64a',None)
    else:
        ensure(i==k,'現在の対象は '+str(i)+' です')
        entry={'time':now().isoformat()}
        if cmd=='hold':
            ensure(len(rest)==1 and rest[0] in HOLD,'無効な保留理由')
            entry.update(status='hold',reason=rest[0])
        elif cmd=='na':
            allow={'15a':'no-device','59b':'no-video','60b':'not-requested','61b':'not-requested'}
            ensure(k in allow and rest==[allow[k]],'この工程は対象外にできません')
            entry.update(status='na',reason=rest[0])
        else:
            ensure(cmd in ('pass','existing'),'コマンド不明')
            entry.update(status='done' if cmd=='pass' else 'existing',proof=evidence(record,plan[k],rest))
        out[k]=entry
    record['active']=None;record['stage']='ready'
    state_check(record)
def status(s,plan,k):
    out=s['results'];r=out.get(k,{})
    if r:
        if r['status']=='hold':return '保留',HOLD[r['reason']]
        if r['status']=='na':return '対象外',r['reason']
        return ('完了' if r['status']=='done' else '既存確認済み'),' '.join(r['proof'])
    missing=[n for n in plan[k]['needs'] if not ready(k,n,out)]
    if missing:return '前提待ち',' '.join(missing)
    if k==s.get('active'):return ('検証中' if s.get('stage')=='verify' else '実行中'),''
    return '未着手',''
def report(s):
    plan=state_check(s);cnt=Counter();lines=[]
    for k,v in plan.items():
        name,why=status(s,plan,k);cnt[name]+=1
        lines.append('| '+k+' '+v['title']+' | '+name+' | '+why+' |')
    left=len(plan)-sum(cnt[i] for i in ['完了','既存確認済み','対象外'])
    headline=('未完了 '+str(left)+' 件' if left else '対象工程の確認終了')+' ／ 全'+str(len(plan))+'工程'
    return '\n'.join(['# '+headline,'','、'.join(f'{k} {v}' for k,v in cnt.items()),'','各結果は実行担当の観測記録です。本人用に保管してください。','','|工程|状態|根拠の種別・再開条件|','|---|---|---|',*lines])+'\n'
def write(path,text):
    tmp=path.with_suffix('.tmp');tmp.write_text(text,encoding='utf-8');tmp.replace(path)
def save(s):
    report_text=report(s)
    write(STATE,json.dumps(s,ensure_ascii=False,indent=2)+'\n');write(WORK/'report.md',report_text)
def current(s):
    plan=state_check(s);i=selection(plan,s['results'])
    if not i:
        print(report(s).splitlines()[0],'／ report.md を確認。保留は解消後に resume ID。');return
    if i=='64a':print(report(s))
    if s.get('active')!=i:
        s.update(active=i,stage='work');save(s)
    row=plan[i]
    print('現在の工程',i,row['title'],'／',s['mode'],'／',s['profile'])
    print((ROOT/row['file']).read_text())
    if row['kind']=='line':print('Beeperと同じ端末から認可済みAPIで確認する場合は、手動記録の代わりに python3 scripts/guide.py probe '+i+' を1回だけ実行。成功時は自動記録。')
    print('許可された通常操作はそのまま進める。設定案や返答だけで終えず、実物を確認。第三者送信・課金なし。')
    if s['mode']=='codex':
        print('Museに依頼が必要な場合の文面 ／ 今回は次の1工程だけを実行して、確認できた結果を示してください。'+row['act']+' 確認条件 ／ '+row['check']+' 本人以外が実行できない操作のみを明記し、後続の手順には進まないでください。')
    else:
        print('自分の利用可能な機能で上の作業を実行し、操作結果を再確認してください。')
    if 'brief' in row:print('今回の担当名と冒頭文\n'+row['title']+'\n'+row['brief'])
    if row['kind']=='task':print((ROOT/('templates/tasks/'+row['extra']+'.md')).read_text())
def run(argv):
    cmd,*args=argv or ['next']
    if cmd=='check':
        print(check_assets(ROOT/'assets'))
        for p in ROLES:print(p,len(build(p)))
        return
    if cmd=='copy-assets':
        ensure(len(args)==1 and not Path(args[0]).expanduser().exists(),'未使用の保存先を1つ指定してください')
        dest=Path(args[0]).expanduser().resolve()
        ensure(ROOT/'assets' not in dest.parents,'配布元の中へ複製できません')
        check_assets(ROOT/'assets');shutil.copytree(ROOT/'assets',dest)
        print(check_assets(dest));return
    WORK.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=WORK/'.lock'
    try:lock.mkdir()
    except FileExistsError:raise ValueError('進捗を使用中。重複起動を確認してください')
    try:
        if cmd=='switch':
            ensure(len(args)==1 and args[0] in ('muse','codex') and STATE.exists(),'切替先を指定してください')
            s=json.loads(STATE.read_text());state_check(s)
            s.update(mode=args[0],active=None,stage='ready');save(s)
        elif cmd=='start':
            ensure(len(args)==2 and args[0] in ('muse','codex') and args[1] in ROLES,'start codex|muse studio|general')
            if STATE.exists():
                s=json.loads(STATE.read_text())
                ensure([s['mode'],s['profile']]==args,'既存進捗を保護。next または別の保存先を使ってください')
            else:
                s=dict(mode=args[0],profile=args[1],version=version(),results={},active=None,stage='ready')
                save(s)
        else:
            ensure(STATE.is_file(),'先に start を実行してください')
            s=json.loads(STATE.read_text());plan=state_check(s)
            if cmd=='report':print(report(s));return
            if cmd=='probe':
                ensure(len(args)==1 and args[0] in ('18g','18h','18i') and args[0]==s.get('active')==selection(plan,s['results']),'対象のLINE確認工程でのみ使えます')
                import line_check
                phase={'18g':'accounts','18h':'chats','18i':'messages'}[args[0]]
                s['stage']='verify';save(s)
                try:
                    result=line_check.check(phase)
                except line_check.Unavailable as err:
                    raise ValueError('未完了 ／ '+str(err)) from None
                except Exception:
                    raise ValueError('未完了 ／ 接続と応答を確認してください') from None
                apply(s,'pass',[args[0],'api',*result.split()]);save(s)
                print('実読テスト成功',result)
            elif cmd=='verify':
                ensure(args==[selection(plan,s['results'])] and s.get('active')==args[0],'現在のIDのみ指定できます')
                s['stage']='verify';save(s)
            elif cmd not in ('next',):
                if cmd in ('pass','existing'):ensure(s.get('stage')=='verify' and args[:1]==[s.get('active')],'先に verify ID で検証へ移動してください')
                apply(s,cmd,args);save(s)
        current(s)
    finally:lock.rmdir()
if __name__=='__main__':
    try:run(sys.argv[1:])
    except (KeyError,ValueError,TypeError,OSError,IndexError) as e:
        sys.exit('停止 ／ '+str(e))
