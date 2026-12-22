# 実行担当向け操作ガイド

Python 3.9以降の標準ライブラリで動きます。以下のコマンドは実行担当が展開フォルダ内で使います。利用者が一行ずつ入力する必要はありません。進捗は既定で runtime/ に置きます。更新する場合は、事前に環境変数 MUSE_SETUP_HOME を同じ本人専用フォルダに固定できます。配布元のZIPやGitHubに進捗を書き戻さないでください。

## 進行

1. 初回は `python3 scripts/guide.py start codex studio` または `python3 scripts/guide.py start muse studio`。汎用構成なら studio を general に変更。サイドチャットの既存名・番号が優先です。
2. 表示された1工程を実行します。確認に移るとき `python3 scripts/guide.py verify 01a`。実物を確認したら `python3 scripts/guide.py pass 01a screen checked`。過去の設定を今確認した場合は pass の代わりに existing を使います。以降は印字された工程IDと形式に置き換えます。
3. pass、existing、hold、na は保存して次の対象を表示します。出力を読み、その場で続行します。単に確認文字を入れて合格させないでください。プログラムは順番・形式・範囲を検証します。画面の事実は実行担当が確認します。
4. `python3 scripts/guide.py hold 17a auth` で本人確認待ちを記録すると、条件を満たした次の工程が出ます。ログインできたら `python3 scripts/guide.py resume 17a`。再確認して通れば依存する工程も解放されます。後続の進捗は維持され、総点検はやり直します。
5. `python3 scripts/guide.py next` は現在地、`python3 scripts/guide.py report` は状態一覧です。各操作後に runtime/report.md も更新します。保留か前提待ちが残っていれば未完了です。予約時刻までセッションを空回りさせないでください。
6. 同一対象で担当を交代するときは元の担当を終了し、進捗を本人専用の同一環境に引き継ぎ `python3 scripts/guide.py switch codex` または `switch muse`。対象を取り違えた可能性があれば引き継ぎません。

## 証拠の読み方

- screen は実画面、tool は実ツール、api は実際の応答。各手順の記載を実際の確認経路に置換します。checked は現物、reopened は再読、tested は動作検証です。
- 件数は実測した正の整数のみ。18i の 1 は対象メッセージ1件の存在確認です。19b の件数は許可範囲を照合済みの取得件数です。未読期間が残れば保留します。
- サイドチャットは本人用台帳で実際のチャットに C01 などの別名を一意に割り当てます。31z は studio なら15、general なら10です。名前や外部IDは進捗に含めません。
- 日時はタイムゾーン込みのISO形式で、例は 2030-01-08T09:00:00+09:00 です。次回予定は未来、実際の実行は登録時の次回日時以降かつ現在以前です。時刻変更時は実機と台帳の食い違いを報告します。
- 保留理由は auth 本人認証、permission 許可待ち、feature 機能なし、material 素材不足、offline 端末停止、failed 確認失敗、scheduled 予約待ち、cost 無料条件不明、conflict 既存設定との矛盾、restart 再起動待ちです。
- na は15aの端末不要、59bの元動画なし、60b・61bの制作未依頼だけです。動画が必要で素材がなければ material で保留します。対象外は成功に数えません。

## 素材のコピー

実行先から継続して使える未使用フォルダを選び、`python3 scripts/guide.py copy-assets 保存先` を実行します。確認済みの既存保存先があるときは再コピー不要です。52a の検証は `python3 scripts/guide.py pass 52a local 保存先` で別の保存先と全画像のSHA-256を再照合します。Muse側で展開した場合はその場所で `python3 scripts/guide.py check` を実行し、実ファイル一致の出力を確認した場合だけ remote 形式を使えます。保存場所は本人の非公開台帳に控えます。
