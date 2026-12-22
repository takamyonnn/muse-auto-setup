#!/usr/bin/env python3
"""Convert one authorized, already exported Japanese tab-separated LINE file locally."""
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import sys
import guide
import personal as p


def parse(lines, me, start, end):
    day = None
    last = None
    previous = None
    messages = []
    for i, line in enumerate(lines, 1):
        line = line.rstrip('\r\n')
        d = re.fullmatch(r'(\d{4})[./-](\d{1,2})[./-](\d{1,2})(?:\s*[（(][月火水木金土日][)）])?', line)
        if d:
            day = date(*map(int, d.groups()))
            p.require(previous is None or day >= previous.date(), '日付の順序が不明です')
            last = None
        elif day is None:
            p.require(not line.strip() or line.startswith(('[LINE]', '保存日時', '保存日：')), '想定外の見出しです。画面と書式を確認してください')
        elif re.match(r'^\d{1,2}:\d{2}\t',line):
            parts = line.split('\t', 2)
            p.require(len(parts)==3 and all(x.strip() for x in parts), '未対応の発言形式があります')
            time, author, text = parts
            moment = datetime.combine(day, datetime.strptime(time,'%H:%M').time())
            p.require(previous is None or moment >= previous, '発言の時刻が前後しています')
            previous = moment
            last = dict(day=str(day), time=time, who='self' if author == me else 'other', text=text)
            if start <= day <= end:
                messages.append(last)
        elif line.strip():
            p.require(last is not None and '\t' not in line and not re.match(r'^\d{1,2}:\d{2}',line),
                      '行%dの形式は自動判定できません' % i)
            last['text'] += '\n' + line
        elif last is not None:
            last['text'] += '\n'
    p.require(messages, '期間内の発言がありません')
    for m in messages:
        m['text'] = m['text'].rstrip('\n')
    return messages


def run(key):
    os.umask(0o077)
    root = guide.HOME
    private = root/'private'
    s = json.loads((root/'progress.json').read_text())
    p.require((guide.current(s) or {}).get('id') == '19b', '19bでのみ実行できます')
    end = date.fromisoformat(s['end'])
    inv = p.inventory(private,end)
    p.require(key in inv['ids'] and key in inv['pending'] and key in s['inventory']['ids'], '未確認の対象を指定してください')
    source = private/'exports'/(key+'.txt')
    p.require(not source.is_symlink() and not source.parent.is_symlink(), '保存場所を確認してください')
    me = (private/'self.txt').read_text().strip()
    p.require(me and '\n' not in me,'本人の表示名を確認してください')
    with source.open(encoding='utf-8-sig') as f:
        import audit
        rows = parse(f,me,date.fromisoformat(audit.history(inv)),end)
    folder = private/'history'
    p.require(not folder.is_symlink(),'保存先を確認してください')
    folder.mkdir(exist_ok=True)
    with (folder/(key+'.jsonl')).open('x',encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False)+'\n')
    print(key, len(rows), '件を変換。本人の区分と期間を元の画面で確認してください')


if __name__ == '__main__':
    try:
        p.require(len(sys.argv)==2, 'トークの匿名番号を1件指定してください')
        run(sys.argv[1])
    except (ValueError, OSError, KeyError, TypeError) as err:
        sys.exit('変換できません。入力形式と保存先を確認してください。')
