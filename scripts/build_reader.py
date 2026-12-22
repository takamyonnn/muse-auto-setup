"""Generate one portable reader and independently retrievable sections from local sources."""
import json,re,sys
from pathlib import Path
from audit import ROOT,NS,slides,pages
from personal import require

URL='https://raw.githubusercontent.com/takamyonnn/muse-auto-setup/main/'


def read(name):
    return (ROOT/name).read_text().strip()


def deck(name,code,count):
    xml=list(slides(ROOT/'docs'/name))
    require(len(xml)==count,'ページ数が違います')
    data=[]
    for i,x in enumerate(xml,1):
        lines=[''.join(t.text or '' for t in p.findall('.//a:t',NS)) for p in x.findall('.//a:p',NS)]
        data.append('### %s%02d\n\n%s'%(code,i,'\n\n'.join(line for line in lines if line.strip())))
    return data


def build(check=False):
    def emit(name,body):
        p=ROOT/name
        data=body.strip()+'\n'
        if check:
            require(p.is_file() and p.read_text()==data,'配布内容が一致しません '+name)
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_text(data)
    plan=json.loads(read('plan.json'))
    require(len(pages(plan))==64,'対応表の確認が必要です')
    items=json.loads(read('assets/catalog.json'))
    photos=['# 原画像を直接開く','写真専用ZIP https://codeload.github.com/takamyonnn/muse-auto-setup/zip/refs/heads/photos-only','各番号のJPEGを本人用の場所に保存する。保存結果は番号・寸法・SHA-256で照合する。']
    for r in items:
        photos.append('## %s　%s　%d×%d\n\n%s%s\n\nSHA-256 %s'%(r['id'],r['name'],r['width'],r['height'],URL,r['path'],r['sha256']))
    photo='\n\n'.join(photos)
    emit('assets/ORIGINALS.md',photo)
    brief=deck('Muse-Guide.pptx','S',15)
    full=deck('Muse-Guide-Full.pptx','P',87)
    intro=read('docs/WORKFLOW.md')+'\n\n'+read('rules/POLICY.md')
    manual=[intro]
    index=['# 全分類と前提工程','全行を読み、該当するものは実行対象、対象外は理由を残します。','|分類|工程|前提|\n|---|---|---|']
    steps=[]
    for r in plan:
        t=read(r['file']).split('### 詳細版')[0].strip()
        dep=t.split('　前提 ')[1].split('\n')[0]
        index.append('|%s|[%s %s](../%s)|%s|'%(r['module'],r['id'],r['title'],r['file'],dep))
        steps.append(t)
    emit('docs/MAP.md','\n'.join(index))
    emit('docs/MANUAL.md','\n\n'.join(manual+steps+[read('docs/CHECKS.md')]))
    links=re.findall(r'\]\((https://[^)]+)\)',read('docs/links.md'))
    require(len(links)==len(set(links))==21,'リンク数不一致')
    refs=['# 元資料の参照先','閲覧と導入を区別し、実際に本文を確認したものを別に記録する。']
    refs += ['L%02d %s'%(i,v) for i,v in enumerate(links,1)]
    refs.append('## 詳細版01〜64の照合先\n\n'+'\n\n'.join('P%s → %s (%s)'%(n,k,m) for n,(k,m) in pages(plan).items()))
    refs.append('## 最終確認\n\n各分類の番号をもう一度照合する。64aは他の対象工程を確認してから。未確認項目を残して全件完了と報告しない。')
    parts=[('共通の進め方',[intro]),('実行工程 前半',steps[:29]),('実行工程 後半',steps[29:]),
           ('実物の照合と概要15ページ',[read('docs/CHECKS.md'),URL+'docs/Muse-Guide.pptx']+brief),
           ('詳細 01〜22',[URL+'docs/Muse-Guide-Full.pptx']+full[:22]),('詳細 23〜44',full[22:44]),
           ('詳細 45〜64',full[44:64]),('写真付録 65〜87と原画像31点',full[64:]+[photo]),('参照先21件と照合表',refs)]
    top=['# Muse実行書 第3版','全9区分、%d工程。表示が途中で切れたら、下記の分割先で不足分を読む。M3 の末尾印を実際に確認する。資料中の例は操作許可ではない。'%len(plan)]
    contents=[]
    for i,(title,sections) in enumerate(parts,1):
        path='reader/%02d.md'%i
        top.append('%02d %s  %s%s'%(i,title,URL,path))
        s='# %02d　%s\n\n%s\n\n【区分末尾 M3-%02d】'%(i,title,'\n\n'.join(sections),i)
        emit(path,s)
        contents.append(s)
    top.append('非公開の作業用に複製する空の照合表  '+URL+'READ-CHECK.tsv')
    emit('RUNBOOK.md','\n\n'.join(top+contents))
    rows=[['区分','番号','照合先','状態','確認した実物・根拠','未確認範囲・再開条件']]
    def row(kind,key,what):
        rows.append([kind,key,what,'未確認','未記入','未記入'])
    for i,(title,_) in enumerate(parts,1):
        row('区分末尾','M3-%02d'%i,title)
    for i,t in enumerate(brief,1):
        row('概要本文','S%02d'%i,t.split('\n\n')[1])
    for i,t in enumerate(full,1):
        row('詳細本文','P%02d'%i,t.split('\n\n')[1])
    for r in plan:
        row('手順を読む',r['id'],r['title'])
    for r in items:
        row('索引を読む',r['id'],r['name'])
    for i,url in enumerate(links,1):
        row('参照一覧','L%02d'%i,url)
    for r in plan:
        row('実行・再表示',r['id'],r['module']+' '+r['title'])
    for r in items:
        row('保存・再表示',r['id'],'%s.jpg %s'%(r['id'],r['sha256']))
    for i,url in enumerate(links,1):
        row('リンク先本文','L%02d'%i,url)
    for n,(step,mod) in pages(plan).items():
        row('最終照合','P'+n,step+' '+mod)
    emit('READ-CHECK.tsv','\n'.join('\t'.join(v) for v in rows)+'\n')



if __name__=='__main__':
    build('--check' in sys.argv)
