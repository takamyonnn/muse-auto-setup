"""Copy only the 31 catalog JPEGs from the local package without changing them."""
from pathlib import Path
import json, os, sys
from personal import digest, require

ROOT=Path(__file__).resolve().parents[1]
CATALOG=json.loads((ROOT/'assets/catalog.json').read_text())


def check(private, copy=False):
    folder=private/'originals'
    require(not folder.is_symlink() and not private.is_symlink(),'専用の保存先を使ってください')
    if copy:
        folder.mkdir(mode=0o700,exist_ok=True)
    verified={}
    missing=[]
    for item in CATALOG:
        key=item['id']
        src=ROOT/item['path']
        target=folder/(key+'.jpg')
        if copy and not target.exists() and not target.is_symlink():
            require(digest(src)==item['sha256'],key+' の配布元が異なります')
            with target.open('xb') as stream:
                stream.write(src.read_bytes())
        if target.is_symlink() or not target.is_file() or digest(target)!=item['sha256']:
            missing.append(key)
        else:
            verified[key]=item['sha256']
    require(not missing,'原画像の保存を確認 %d/31 未確認 %s'%(len(verified),' '.join(missing)))
    return verified


if __name__=='__main__':
    import guide
    os.umask(0o077)
    try:
        s=json.loads((guide.HOME/'progress.json').read_text())
        require((guide.current(s) or {}).get('id')=='02a','02aでのみ取り込めます')
        check(guide.HOME/'private',copy=True)
        print('保存先で31/31の内容一致。次に各JPEGを開いて表示と番号を照合してください')
    except (ValueError,OSError,KeyError) as e:
        sys.exit(str(e))
