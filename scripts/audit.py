"""Check local evidence. This cannot observe a live account or grant permission."""
from datetime import date, datetime
from pathlib import Path
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from personal import require, fields, meaningful, load, digest

ROOT = Path(__file__).resolve().parents[1]
NS = {'p':'http://schemas.openxmlformats.org/presentationml/2006/main',
      'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}


def slides(path):
    require(path.is_file() and not path.is_symlink(), '編集元のPPTXを確認してください')
    try:
        with zipfile.ZipFile(path) as deck:
            ids = sorted(int(m.group(1)) for n in deck.namelist()
                         for m in [re.fullmatch(r'ppt/slides/slide(\d+)\.xml', n)] if m)
            require(ids and len(ids) == len(set(ids)), 'スライド構成が不正です')
            for i in ids:
                yield ET.fromstring(deck.read('ppt/slides/slide%d.xml' % i))
    except (ET.ParseError,zipfile.BadZipFile):
        raise ValueError('PPTXを開けません')


def editable(path, pages):
    items = list(slides(path))
    require(len(items) == pages,'納品ページ数が一致しません')
    for i, root in enumerate(items, 1):
        boxes = [''.join(e.text or '' for e in shape.findall('.//a:t', NS)).strip()
                 for shape in root.findall('.//p:sp/p:txBody', NS)]
        require(any(boxes), '編集できる文字がありません %dページ' % i)
    return digest(path)


def template(modules):
    return dict(parts=[], requested=[], excluded={m:'' for m in sorted(modules-{'core'})},
                pptx='', references='', changes='')


def reading(folder, modules):
    x = load(folder,'audit')
    require(x['parts'] == ['M3-%02d'%i for i in range(1,10)],'実行書01〜09の末尾を確認してください')
    fields(x, 'pptx references changes')
    require(isinstance(x['requested'],list) and len(set(x['requested']))==len(x['requested'])
            and set(x['requested']) <= modules-{'core'}, '依頼一覧を確認してください')
    return x


def scope(folder, data, modules):
    x = reading(folder,modules)
    selected = set(data['modules'])
    if data.get('profile','standard')=='standard':
        require({'kit','line','chats'}<=selected,'標準起動文の原画像・LINE・担当が抜けています')
    else:
        require(data.get('profile')=='custom' and meaningful(data.get('custom_request')),'変更した依頼が必要です')
    require(set(x['requested']) == selected, '依頼と実行対象が一致しません')
    require(set(x['excluded']) == modules - {'core'} - selected and
            all(meaningful(v) for v in x['excluded'].values()), '未分類の作業があります')
    for name, row in data['modules'].items():
        if name != 'line' and (row.get('uses_line') or 'line' in row['tool'].lower()):
            require('line' in selected,'LINEに依存する作業です')
        if 'batches' in row:
            require(isinstance(row['batches'],list) and row['batches'] and len(set(row['batches']))==len(row['batches']),'一括処理の番号を確認してください')
        if row.get('recurring'):
            require('schedule' in selected and name!='schedule' and name==data['modules']['schedule'].get('job'),
                    '定期実行と元の作業を対応させてください')
    if 'schedule' in selected:
        job=data['modules']['schedule'].get('job')
        require(job in selected-{'schedule'} or job=='standalone','定期対象の分類が必要です')
    if 'discord' in selected:
        kinds=data['modules']['discord'].get('kinds')
        require(isinstance(kinds,list) and kinds and set(kinds)<={'dm','channels','audio'},'Discordの取得範囲が必要です')
    for module in ('sheets','external'):
        if module in selected:
            require(data['modules'][module].get('route') in ('direct','browser'), '操作経路を指定してください')
    if 'sync' in selected:
        require(data['modules']['sync'].get('direction') in ('forward','reverse','both'),'同期方向を指定してください')
    return x


def natural(n):
    return type(n) is int and n >= 0


def history(inv):
    excluded=inv.get('excluded')
    require(isinstance(excluded,dict) and all(meaningful(k) and natural(v) for k,v in excluded.items())
            and natural(inv.get('discovered')) and inv.get('unknown') == [] and
            inv['discovered']==inv['total']+sum(excluded.values()),'一覧総数・除外理由・未分類を確認してください')
    start=inv['start']
    if 'revision' in inv:
        rev=inv['revision']
        fields(rev,'start reason')
        require(rev.get('by_user') is True and start < date.fromisoformat(rev['start']).isoformat() <= inv['end'],
                '本人の期間変更を確認してください')
        start=rev['start']
    return start


def boundary(inv, key, days):
    start=history(inv)
    proof=inv['coverage'][key]
    fields(proof,'source')
    require(proof['first']==days[0] and proof['last']==days[-1] and days==sorted(days) and
            proof['through']==inv['end'] and proof['gaps']==[],key+' の日付・欠落を照合してください')
    limit=date.fromisoformat(proof['date']).isoformat()
    valid={'prior':limit < start, 'created':start<=limit<=days[0], 'export':limit<=start}
    require(valid.get(proof['kind']) and proof['source'].strip() not in ('同期済み','取得済み'),
            key+' の開始境界が未確認です')


RECEIPTS={
    '20e':'source period', '24b':'origin target trial latency',
    '29b':'sheet cell value readback route', '32b':'ticket owner result returned',
    '34b':'task next destination', '34c':'task run at result',
    '36a':'destination trial decision', '39a':'index findings',
    '44a':'route service result', '49a':'format copy heading body reopened',
    '51a':'format copy heading body reopened', '52a':'original saved',
    '55a':'original output reopened', '59a':'source input', '61a':'file playback'
}


def receipt(k,folder,s):
    x=load(folder,'receipts')[k]
    jobs=s['scope']['modules']
    fields(x,RECEIPTS[k])
    if k=='20e':
        require(set(x['counts'])==set(jobs['discord']['kinds']) and x['missing']==[],
                'Discordの確認範囲が不足しています')
        for kind,row in x['counts'].items():
            require(natural(row['target']) and natural(row['opened']) and row['target']==row['opened'] and row['pending']==[],
                    kind+' の確認が残っています')
            if not row['target']:
                fields(row,'empty_reason')
    if k in ('24b','32b','29b'):
        require(x.get('duplicates')==0,'重複が残っています')
    if k=='24b':
        require(x['origin']!=x['target'] and x['conflicts']==[] and x.get('write_authorized') is True,
                '同期対象か権限が不明です')
        directions=jobs['sync']['direction']
        require(set(x['verified'])==({'forward','reverse'} if directions=='both' else {directions}),
                '未確認の同期方向があります')
    if k=='32b':
        require(x['owner'] in {r['chat'] for r in s['done'].values() if r['chat']} and
                x['ticket']==x['returned'] and x['no_deadline'] is True,'担当からの戻りを確認してください')
    if k in ('29b','44a'):
        require(x['route']==jobs['sheets' if k=='29b' else 'external']['route'],'依頼と操作経路が異なります')
        if k=='29b':
            require(x['value']==x['readback'] and x['formulas_ok'] is True,'再取得値・数式を確認してください')
    if k=='34b':
        require(datetime.fromisoformat(x['next']).tzinfo and x['destination']==jobs['schedule']['destination'],
                '予約日時・通知先を確認してください')
    if k=='34c':
        old=s['receipts']['34b']
        at=datetime.fromisoformat(x['at'])
        require(x.get('trigger')=='scheduled' and old['task']==x['task'] and at.tzinfo
                and datetime.fromisoformat(old['next']) <= at <= datetime.now().astimezone(),
                '実行予定と自動実行の履歴を照合してください')
    if k=='36a':
        require(x['decision']=='採否待ち' and 1<=len(x['scores'])<=5 and
                all(type(v)==int and 70<=v<=100 for v in x['scores']),'提案の条件を確認してください')
    if k=='39a':
        reconcile(['L%02d'%i for i in range(1,22)],x['opened'],x['pending'],x['end'])
        require(x['checked']==len(x['opened']),'未読の参照先があります')
    if k in ('49a','51a'):
        require(x['format'] in ('pptx','native') and x['heading']!=x['body']
                and natural(x['pages']) and x['pages']>=1 and x.get('editable') is True,'編集テストが必要です')
        if x['format']=='pptx':
            x['digest']=editable(folder/('sample.pptx' if k=='49a' else 'final.pptx'),x['pages'])
        else:
            fields(x,'editor document')
    if k=='52a':
        require(x.get('regenerated') is False, '再生成した素材は使えません')
        if re.fullmatch(r'(?:G[0-9]{2}-[0-9]{2}|O[0-9]{2}|V01)',x['original']):
            require(x.get('catalog_id')==x['original'],'配布素材の番号が必要です')
        if 'catalog_id' in x:
            import pick
            item,_=pick.choose(x['catalog_id'])
            saved=folder/'originals'/(item['id']+'.jpg')
            require(not saved.parent.is_symlink() and saved.is_file() and not saved.is_symlink()
                    and digest(saved)==item['sha256'],'保存先の実ファイルを照合してください')
            require(item['id']==x['catalog_id'] and item['id']!='V01' and
                    x['original']==item['id'] and x['sha256']==item['sha256'],'原画像の番号を照合してください')
    if k=='55a':
        require(s['receipts']['52a']['original']==x['original'],'使用した画像が一致しません')
    if k=='59a':
        require(x['input'] in ('video','reference') and x['source']!='V01' and
                (x['input']=='video' or x.get('reference_confirmed') is True),'動画・原画像の入力を確認してください')
    if k=='61a':
        require(x.get('played_to_end') is True,'動画を最後まで確認してください')
    return x


def reconcile(expected, opened, missing, end):
    require(isinstance(expected,list) and isinstance(opened,list) and isinstance(missing,list)
            and all(meaningful(k) for k in expected+opened+missing), '番号別の照合が必要です')
    require(end is True and len(set(expected))==len(expected), '総数または末尾が未確認です')
    require(len(set(opened))==len(opened) and set(opened)<=set(expected), '重複か対象外の番号があります')
    gap=sorted(set(expected)-set(opened))
    require(not gap and not missing,'確認 %d/%d 未確認 %s'%(len(opened),len(expected),' '.join((gap+missing)[:25])))


def expected_reads(plan):
    return {'brief':['S%02d'%i for i in range(1,16)],
            'full':['P%02d'%i for i in range(1,88)],
            'steps':[r['id'] for r in plan],
            'links':['L%02d'%i for i in range(1,22)],
            'index':[r['id'] for r in json.loads((ROOT/'assets/catalog.json').read_text())]}


def readcheck(folder,plan):
    x=load(folder,'audit')
    for key,ids in expected_reads(plan).items():
        row=x['read'][key]
        reconcile(ids,row['opened'],row['missing'],row['end'])
    return x['read']


def pages(plan):
    by_id={r['id']:r['module'] for r in plan}
    rows=re.findall(r'^\|(\d\d)\|[^|]+\|\[([^]]+)\]',(ROOT/'docs/PAGES.md').read_text(),re.M)
    return {n:(step,by_id[step]) for n,step in rows if int(n)<=64}


def results(folder,s,plan):
    x=load(folder,'results')
    require(set(x['pages'])=={'%02d'%i for i in range(1,65)},'01〜64の照合結果が必要です')
    mapping=pages(plan)
    for key,row in x['pages'].items():
        step,mod=mapping[key]
        fields(row,'evidence')
        require(row['state'] in ('完了','既存','対象外'),key+' が未解決です')
        if row['state']=='対象外':
            require(mod in s['audit']['excluded'], key+' の対象外理由を確認してください')
        else:
            valid=step in s['done'] or (step=='31*' and '31z' in s['done']) or step=='64a'
            require(valid,key+' の実行結果がありません')
    require(x['remaining']==[] and set(x['jobs'])==set(s['scope']['modules']), '依頼に未確認項目があります')
    for key,row in x['jobs'].items():
        fields(row,'location result')
        require(type(row.get('batch')) is bool,'一括作業かどうかを明記してください')
        if s['scope']['modules'][key].get('batches'):
            require(row['batch'] is True,'一括操作の結果が必要です')
        if row['batch'] or 'expected' in row:
            reconcile(row['expected'],row['opened'],row['missing'],row['end'])
    return x
