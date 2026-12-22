"""Validate locally held evidence. Reading the UI and interpreting the work belong to the agent."""
import calendar
from datetime import date
import hashlib
import json
import re


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def meaningful(value):
    return isinstance(value, str) and len(value.strip()) >= 2 and value.strip().lower() not in {
        'なし', '未確認', '不明', '仮', 'todo', 'tbd', 'ok', '完了', '確認済み', '成功', 'test', '見本', '未定', '省略'}


def fields(item, names):
    require(isinstance(item, dict), 'JSONの項目を確認してください')
    for name in names.split():
        require(meaningful(item.get(name)), name + ' に具体的な内容が必要です')


def load(folder, name):
    path = folder / (name + '.json')
    require(path.is_file() and not path.is_symlink(), 'private/' + name + '.json が必要です')
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scope(folder, available):
    data = load(folder, 'scope')
    fields(data, 'target request')
    selected = data['modules']
    require(isinstance(selected, dict) and set(selected) <= available - {'core'}, '分類を確認してください')
    for job in selected.values():
        fields(job, 'source purpose tool')
    for child, parent in [('booking', 'calendar'), ('library', 'files'), ('sync','calendar'), ('dispatch','chats')]:
        require(child not in selected or parent in selected, child + 'には' + parent + 'が必要です')
    if 'chats' in selected and 'line' not in selected:
        fields(data, 'alternative')
        require(data.get('alternative_approved') is True, 'LINEを使わない場合は別の根拠を本人が指定する必要があります')
    if 'schedule' in selected:
        require(data.get('schedule_requested') is True, '定期実行の依頼が必要です')
        fields(selected['schedule'], 'when destination quiet')
    return data


def window(end):
    year, m = divmod(end.year * 12 + end.month - 3, 12)
    return date(year, m+1, min(end.day, calendar.monthrange(year, m+1)[1]))


def inventory(folder, anchor):
    data = load(folder, 'history')
    fields(data, 'boundary')
    require(data.get('history_allowed') is True, '履歴取得の範囲と保存許可を確認してください')
    require(data['start'] == str(window(anchor)) and data['end'] == str(anchor), '2か月の対象期間を確認してください')
    import audit
    audit.history(data)
    ids = data['ids']
    require(data.get('enumerated') is True and isinstance(ids, list) and ids and
            all(isinstance(k, str) and re.fullmatch(r'T[0-9]{3,}', k) for k in ids)
            and len(set(ids)) == len(ids) == data['total'], '一覧の末尾、件数、匿名番号の重複を確認してください')
    return data


def archive(folder, inventory):
    import audit
    start=audit.history(inventory)
    ids = inventory['ids']
    require(set(inventory.get('coverage',{}))==set(ids)==set(inventory['counts']),'期間の根拠か対象範囲が不足しています')
    require(inventory.get('pending') == [] and sorted(inventory['checked']) == sorted(ids),
            '未取得か期間を未確認のトークがあります')
    root = folder / 'history'
    require(root.is_dir() and not root.is_symlink(), '履歴の保存先を確認してください')
    files = {}
    for key in ids:
        f = root / (key + '.jsonl')
        require(f.is_file() and not f.is_symlink(), key + ' の保存ファイルがありません')
        count = 0
        days=[]
        with f.open(encoding='utf-8') as stream:
            for row in stream:
                obj = json.loads(row)
                day = date.fromisoformat(obj['day']).isoformat()
                days.append(day)
                require(start <= day <= inventory['end'] and obj['who'] in ('self','other','system')
                        and isinstance(obj['text'], str) and obj['text'].strip(), key + ' の期間・発言形式を確認してください')
                count += 1
        require(count and count == inventory['counts'][key], key + ' の件数が一致しません')
        audit.boundary(inventory,key,days)
        files[key] = digest(f)
    return files


def review(folder, ids):
    rows = load(folder, 'review')
    require(set(rows) == set(ids), '判定の漏れか対象外の番号があります')
    ongoing = []
    for key, row in rows.items():
        require(row['kind'] in ('active','closed','private','unknown'), '判定区分を確認してください')
        if row['kind'] == 'active':
            fields(row, 'work basis')
            ongoing.append(key)
    return ongoing


def roles(folder, valid_ids):
    rows = load(folder, 'roles')
    require(isinstance(rows, list) and 1 <= len(rows) <= 10, '根拠のある担当を1〜10件に絞ってください')
    seen = set()
    for r in rows:
        fields(r, 'name request output exclude reason')
        refs = r['refs']
        require(isinstance(refs, list) and refs and set(refs) <= set(valid_ids), '担当の根拠が継続中の仕事と一致しません')
        for field, value in [('name',r['name']), ('job', r['request'] + r['output'])]:
            key = (field, re.sub(r'\s+', '', value).casefold())
            require(key not in seen, '担当名か仕事内容が重複しています')
            seen.add(key)
    return rows


def design(folder):
    spec = load(folder, 'design')
    fields(spec, 'tool reader purpose layout typography spacing images omit change')
    examples = spec['examples']
    require(isinstance(examples, list) and 1 <= len(examples) <= 3, '普段使う見本を1〜3件指定してください')
    for item in examples:
        fields(item, 'alias observed')
        require(item.get('opened') is True and 'examples.html' not in item['alias'], '本人の資料を実際に開いてください')
    return spec
