# LINEの読み取り確認

[公式のアカウント追加ガイド](https://help.beeper.com/en_US/desktop/how-do-i-add-a-chat-network)と[Desktop API](https://developers.beeper.com/desktop-api/)を参照します。[紹介された構築ガイド](https://github.com/anri-station/muse-beeper-guide)は構成の参考です。ガイドのテスト送信、証明書チェックの無効化、サンドボックスの無効化は行いません。

1. 許可済みのLINE読取経路があれば再利用します。Beeperは第三者サービスです。未導入の場合はデータの扱いと権限を本人が理解して使うことが前提です。接続許可がなければBeeper経路を保留し、他の工程は続けます。
2. 対応環境の[公式配布](https://www.beeper.com/download)を使い、Beeperのアカウント追加でLINEを選択。本人が端末の案内に沿って認証します。既存端末の再認証・ログアウトの影響が表示された場合は勝手に続行しません。
3. Beeper Desktopの同期状況と対象トークの有無を確認します。設定から利用中の版のDesktop APIを確認し、必要な場合は本人が認可します。キーはチャットに貼らず、実行環境の秘密管理を使います。
4. Desktopと同じ端末でのみ、公式の環境変数 BEEPER_ACCESS_TOKEN または本人専用の既存ファイル ~/.config/beeper-api-token を使って、該当工程のコマンドを1つずつ実行します。別のVMの localhost は本人のMacを指しません。ポートを外部公開しないでください。

```sh
python3 scripts/line_check.py accounts
python3 scripts/line_check.py chats
python3 scripts/line_check.py messages
```

[アカウント](https://developers.beeper.com/desktop-api-reference/resources/accounts/methods/list/)でLINEの対象を1件に特定し、[トーク一覧](https://developers.beeper.com/desktop-api-reference/resources/chats/methods/list/)は対象を絞って最大5件、[メッセージ](https://developers.beeper.com/desktop-api-reference/resources/messages/methods/list/)は先頭の対象トークの先頭1ページだけを照合します。1ページに複数の本文が含まれる可能性があります。出力するのは成功種別と件数だけです。APIの返答やトーク内容は保存しません。送信、既読変更のリクエストは実装していません。

- 取得0件、別のトーク、別サービス、期限切れは合格にしません。HTTP 401/403 は認可、接続不可は起動・端末・ポートを確認します。
- 接続テストは全履歴の取得とは別です。直近2か月の取得は対象・期間・保存許可を確認し、利用中のLINEの正式な書き出し機能で確認できる範囲だけを扱います。取得できなかった期間を推測で補いません。
- 切断する場合は自分で作った定期読取を停止し、作成した接続の認可を本人の設定で解除。既存の他の連携は維持します。

### 取得結果を直接進捗へ記録する場合

Beeperと進捗管理が同じ端末で動き、利用者が読み取りを許可したときに使います。該当工程になったら個別テストと手動記録の代わりに `python3 scripts/guide.py probe 18g`、次の工程では `probe 18h`、メッセージ確認では `probe 18i` と進めます。現在のID以外では読み取りを開始しません。APIで実際に取得できたときだけ自動記録し、失敗時は同じ工程を維持します。本人確認が必要な場合は hold で独立作業に移ってください。
