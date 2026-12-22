#!/usr/bin/env python3
"""Return a real, unchanged catalog file by its ID or choose a unique photo."""
from pathlib import Path
import json,hashlib,random,sys,shutil
ROOT=Path(__file__).resolve().parents[1]
def choose(key):
    items=json.loads((ROOT/'assets/catalog.json').read_text())
    if key in ('random','outfit'):
        group='G' if key=='random' else 'O'
        item=random.choice([r for r in items if r['id'].startswith(group) and not r['same_as']])
    else:
        item=next((r for r in items if r['id']==key),None)
    if not item:raise ValueError('この番号は登録されていません。生成せずに終了します')
    p=ROOT/item['path']
    if hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('元素材と不一致')
    return item,p
def run(args):
    if len(args) not in (1,2):raise ValueError('番号またはrandomまたはoutfit、必要なら新規保存先を指定してください')
    item,p=choose(args[0])
    if len(args)==2:
        dest=Path(args[1]).expanduser()
        if dest.suffix.lower() not in ('.jpg','.jpeg'):raise ValueError('JPEGのまま保存してください')
        with dest.open('xb') as out,p.open('rb') as src:shutil.copyfileobj(src,out)
        if hashlib.sha256(dest.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('コピー不一致')
        p=dest
    print(item['id'],p)
if __name__=='__main__':
    try:run(sys.argv[1:])
    except (ValueError,OSError) as err:sys.exit(str(err))
