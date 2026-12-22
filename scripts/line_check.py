#!/usr/bin/env python3
"""Explicit read-only check for the user's local Beeper Desktop. No persistent logs."""
import sys, os, json, http.client, urllib.parse
from pathlib import Path
class Unavailable(Exception):pass
def token():
    value=os.environ.get('BEEPER_ACCESS_TOKEN','')
    if not value:
        p=Path.home()/'.config/beeper-api-token'
        if p.is_symlink() or not p.is_file() or p.stat().st_uid!=os.getuid() or p.stat().st_mode & 0o077:
            raise Unavailable('認可済みのローカル接続が必要です')
        value=p.read_text().strip()
    if not value or not value.isprintable() or not value.isascii():raise Unavailable('認可情報を確認してください')
    return value
def get(path):
    c=http.client.HTTPConnection('127.0.0.1',23373,timeout=8)
    try:
        c.request('GET',path,headers={'Authorization':'Bearer '+token(),'Accept':'application/json'})
        r=c.getresponse()
        if r.status!=200:raise Unavailable('HTTP '+str(r.status))
        buf=r.read(2_000_001)
        if len(buf)>2_000_000:raise Unavailable('応答上限超過')
        return json.loads(buf)
    finally:c.close()
def rows(obj):
    items=obj.get('items') if isinstance(obj,dict) else obj
    if not isinstance(items,list) or any(not isinstance(r,dict) for r in items):raise Unavailable('形式が異なります')
    return items
def check(phase,read=get,identity=False):
    if phase not in ('accounts','chats','messages'):raise Unavailable('accounts / chats / messages から選択')
    a=[a for a in rows(read('/v1/accounts')) if (a.get('network') or (a.get('bridge') or {}).get('type') or '').strip().lower()=='line' and a.get('accountID') and a.get('status','connected')=='connected']
    if len(a)!=1:raise Unavailable('LINE接続が未確認または複数あります')
    if phase=='accounts':return 'LINE account 1'
    aid=a[0]['accountID']
    chats=rows(read('/v1/chats?'+urllib.parse.urlencode({'accountIDs':aid,'limit':5})))
    valid=[c for c in chats[:5] if c.get('accountID')==aid and c.get('id') and c.get('network','LINE').lower()=='line' and not c.get('isMerged')]
    if not valid:raise Unavailable('対象LINEのトークを確認できません')
    if phase=='chats':return 'LINE chat '+str(len(valid))
    cid=valid[0]['id']
    messages=rows(read('/v1/chats/'+urllib.parse.quote(cid,safe='')+'/messages'))
    if not any(m.get('id') and m.get('timestamp') and (m.get('text') or '').strip() and m.get('accountID')==aid and m.get('chatID')==cid for m in messages):
        raise Unavailable('同じLINEトークのメッセージが確認できません')
    return (aid,cid) if identity else 'LINE message 1'
if __name__=='__main__':
    try:print(check(sys.argv[1] if len(sys.argv)==2 else ''))
    except Unavailable as e:sys.exit(str(e))
    except Exception:sys.exit('取得不可。Desktopの起動状態、認可、応答形式を確認してください。')
