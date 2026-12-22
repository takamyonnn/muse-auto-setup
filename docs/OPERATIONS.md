# 進捗の記録と再開

コマンドは操作を担当する側がリポジトリの先頭で実行します。Python 3.9以上の標準機能だけで使えます。Pythonがない環境では [手順一覧](MANUAL.md) で同じ確認を行います。

## 最初の1件

初回はどちらか一方で開始します。本人ごとに未使用の作業場所を選びます。標準は `runtime/` です。作業場所を変えるときは、全コマンドで環境変数 `MUSE_SETUP_HOME` を同じ新規専用フォルダに指定します。本人に合う非公開の保存先を使います。

```sh
python3 scripts/guide.py check
python3 scripts/guide.py start codex
```

Museで始める場合は最後を `python3 scripts/guide.py start muse` にします。初回は01aが出ます。先に [実行書](../RUNBOOK.md) を読み、[確認記録](EVIDENCE.md) に従って自動作成されたaudit.jsonを埋めます。実物を開いて確認したら、確認した場所と結果を8〜220字で記録します。以下の例は、実際に確認した内容で置き換えます。

```sh
python3 scripts/guide.py pass 01a '本人のメイン画面で既存の担当と予約一覧を照合'
```

次の1件が表示されます。01bでは [本人ごとの設定方法](PERSONAL.md) に沿って scope.json を作成します。選んだ仕事に応じて工程が増えます。

|操作|使いどころ|
|---|---|
|`next`|今できる最初の1件を確認|
|`pass ID '確認結果'`|実行して実物を確認した|
|`existing ID '確認結果'`|既存の設定で目的を満たすことを確認した|
|`hold 17a auth`|本人の認証を待ち、独立した仕事を表示|
|`resume 17a`|本人の認証後に同じ工程から再確認|
|`redo 19a`|範囲の誤りを直すとき、該当工程と依存する結果を未確認へ戻す。アプリ上の実物は残る|
|`expand`|scope.jsonに追加した、依頼範囲内の新しい仕事を反映|
|`switch codex` または `switch muse`|同じ作業場所で担当を変更。別端末への転送は行わない|
|`report`|完了、既存、保留、前提待ちを確認|

表の各操作の前に `python3 scripts/guide.py` を付けます。保留理由は auth（認証）、permission（許可）、feature（機能）、material（見本）、offline（接続）、failed（再試行）、scheduled（予約日待ち）、cost（費用）、conflict（矛盾）です。保留が解消したら明示的に再開します。無人で常駐するプログラムではありません。

31-01以降は実際のチャットを開き直し、重複しない識別子を記録します。参照先と対応する本人用の別名で構いません。

```sh
python3 scripts/guide.py existing 31-01 '一覧から既存の予約担当を再び開き、依頼範囲を照合' --chat C001
```

## LINEの書き出しを期間で絞る

19bで本人の許可した端末に保存済みのファイルだけを扱います。日本語のUTF-8テキストで、日付行が `2026/12/01(火)` など、各発言が時刻・表示名・本文のタブ区切りの形式に対応します。本人の表示名が途中で変わる、同名の人がいる、システム行を含むなど、正しく区別できない場合は画面で照合して個別に整えます。

1. 本人専用の `private/exports/T001.txt` に元の書き出し、`private/self.txt` に本人の表示名1行を置きます。T001は登録した番号に置き換えます。
2. `python3 scripts/import_line.py T001` を実行します。対象期間だけが `private/history/T001.jsonl` に保存されます。既存ファイルの上書きや自動の完了処理は行いません。
3. 画面と保存内容を見比べ、送信者、期間、欠け、件数を確認します。確認後にhistory.jsonを更新し、次のトークに移ります。期間外を含む一時ファイルは本人の保存方針に従います。

## 原画像の取り出し

02aで `python3 scripts/originals.py` を実行すると、ローカルの配布物から `private/originals/` へ番号別にコピーし、一致を調べます。異なる内容の既存画像は上書きしません。保存した画像を表示して確かめます。個別に保存する場合は [原画像専用ZIP](https://codeload.github.com/takamyonnn/muse-auto-setup/zip/refs/heads/photos-only) のJPEGを同じ場所に置けます。

`python3 scripts/pick.py G02-01` で場所を表示します。末尾に新規のJPEG保存先を付けると改変せずコピーし、内容の一致を確認します。番号は [素材一覧](../assets/README.md) から選びます。
