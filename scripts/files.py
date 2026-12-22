"""Rebuild a public distribution index from staged paths. Never scan user directories."""
import hashlib, pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]


def listing():
    paths=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().strip('\0').split('\0')
    lines=['# 配布ファイルの確認表','この索引自身を含めて計%dファイルです。ファイル単位で全件を依頼されたときは、実際に開いた番号と未確認の番号を別々に記録します。索引だけで本文を確認したことにはなりません。'%len(paths),
           '本文・実行・保存の照合には [確認表](READ-CHECK.tsv) を使います。同じ資料の分割版や抽出本文の重複を別の成果物として数えません。',
           '|番号|ファイル|バイト数|SHA-256|','|---|---|---:|---|']
    for i,name in enumerate(paths,1):
        assert not name.startswith(('runtime/','private/','.env'))
        if name=='FILES.md':
            size,sha='—','索引自身'
        else:
            b=(ROOT/name).read_bytes()
            size,sha=str(len(b)),hashlib.sha256(b).hexdigest()
        lines.append('|F%03d|[%s](%s)|%s|%s|'%(i,name,name,size,sha))
    return '\n\n'.join(lines[:3])+'\n\n'+'\n'.join(lines[3:])+'\n'


if __name__=='__main__':
    index=ROOT/'FILES.md'
    if '--check' in sys.argv:
        if index.read_text()!=listing():sys.exit('配布索引が一致しません')
    else:
        index.write_text(listing())
