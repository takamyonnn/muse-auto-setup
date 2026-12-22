# 確認結果を記録する

操作を担当するAIが記入します。Museだけで進める場合は [実行書](../RUNBOOK.md) の記録欄と同じ内容を本人専用のメモに残せます。以下はPythonを使う場合の書式です。ファイルはすべて専用の作業場所の `private/` に置きます。記録や履歴を公開しないでください。

## 01a　読む前に完了を付けない

`start` で作成される `audit.json` を更新します。空欄は未確認です。読み進むごとに番号を記録し、確認前に予定番号をコピーして埋めないでください。

- `parts` には各末尾を確認した順に M3-01〜M3-09 を記録し、照合時に番号順に並べます。
- `read` の brief、full、steps、index、links の各行に、実際に読んだ番号の配列 `opened`、未確認番号の配列 `missing`、末尾を確認したかを示す真偽値 `end` を記入。S01〜S15、P01〜P87、[全工程](MAP.md) の番号（31*を含む）、[素材番号](../assets/README.md)、L01〜L21が対象です。
- `pptx` に抽出本文のみか実ファイルの表示まで確認したか、`references` に外部資料の実際の閲覧範囲、`changes` に本人による依頼の変更履歴を書きます。初回ならその旨を記入します。
- `requested` は本人の依頼から拾った分類名の配列です。標準の起動文では最低でも kit、line、chats を含めます。coreは自動です。`excluded` は選択した分類の行を除き、それ以外の分類すべての対象外理由を記入します。依頼済みの作業を「環境がないから対象外」にしないでください。

## 01b　依頼を照合する

`scope.json` の標準例です。依頼が増えたら `modules` とauditの両方に追加します。既存作業の追加は `expand` で反映します。作業を減らす変更は本人の指示があった場合のみ認め、元の進捗を保管し新しい作業場所で既存結果を照合します。

```json
{
  "target":"本人のメイン",
  "request":"原画像を保存し、許可した履歴を確認して担当を整える",
  "modules":{
    "kit":{"source":"素材保存の依頼","purpose":"配布写真を登録","tool":"本人用の保存先"},
    "line":{"source":"本人からの依頼","purpose":"2か月分の確認","tool":"本人のLINE"},
    "chats":{"source":"担当の作成依頼","purpose":"業務別の担当を作成","tool":"Muse"}
  }
}
```

- 本人が標準の内容を変更した場合だけ、最上位に `profile` を custom として `custom_request` に本人の指定を記録します。[本人ごとの記入例](PERSONAL.md) を参照してください。
- LINEを使う他の分類には `uses_line` をtrue、Discordの結果を使うdispatchには `uses_discord` をtrueとします。他の前提は `after` に先行工程の番号を配列で記録します。Discordの `kinds` は dm、channels、audio のうち指定された範囲の配列です。syncの `direction` は forward、reverse、both から選び、先にcalendarを指定します。sheetsとexternalの `route` は直接連携ならdirect、画面操作ならbrowserです。
- 予約は1件ごとに管理します。scheduleの `job` は予約対象の分類名です。定期調査の例ならupdatesに `recurring` をtrue、scheduleのjobをupdatesとし、[予約の項目](PERSONAL.md) も記録します。手動試行を経てから登録します。後で追加された専用チャットは初期担当の10件と分けて確認します。

## 複数件ある作業

複数のファイル、検索結果、チャンネルなどの一括確認を依頼されたら、対象分類内の `batches` に該当する工程番号を配列で指定します。たとえばfilesなら `["12a"]` です。先に元の一覧を最後まで開き、`batches.json` へ予定番号を記入します。1件ずつ実物を開き、番号を追加します。次は未確認が残っていて先に進めない例です。

```json
{"12a":{"source":"指定フォルダの一覧","expected":["F01","F02"],"opened":["F01"],"missing":["F02"],"end":true}}
```

総数不明ならendはfalseのまま。対象が本当にゼロの場合は `empty_reason` に判定根拠を記録します。LINEと原画像には別途専用の確認があります。

## 画面の結果を照合する

`receipts.json` に下記の工程番号ごとにオブジェクトを追加します。各値は実物から確認した具体的な文字列です。番号・別名を使い、本文・秘密は転記しません。数値・配列・真偽値の指定は表を参照してください。

|番号|記録する値|
|---|---|
|20e|source、period、missing（未確認配列）、counts。countsにはkindsの種類ごとにtargetとopenedの件数、pendingの配列、0件の場合はempty_reason|
|24b|origin、target、trial、latency、verified（確認した方向の配列）、conflicts（配列）、duplicates（件数）、write_authorized（真偽値）|
|29b|route、sheet、cell、valueとreadback（入力と再取得を比較できる同じ表記の識別子）、formulas_ok（真偽値）、duplicates（件数）|
|32b|ticket、owner（31で確認した担当ID）、result、returned（戻った依頼のID）、no_deadline（期限なし確認の真偽値）、duplicates（件数）|
|34b|task、next（タイムゾーン付きISO日時）、destination（指定先と一致）|
|34c|task、run、at（実行日時）、trigger（予約起動ならscheduled）、result（実際の出力または通知不要の理由）|
|36a|destination、trial、decision（採否待ち）、scores（70〜100の整数の配列、1〜5件）|
|39a|index、findings、checked（確認件数）、opened（開いたL番号の配列）、end（末尾確認の真偽値）、pending（未確認URL番号の配列）|
|44a|route、service、result|
|49a・51a|format、copy、heading、body、reopened、pages（ページ数）、editable（真偽値）。formatがnativeならeditor、document、pptxなら試作はsample.pptx、納品時はfinal.pptxを保存|
|52a|original、saved、regenerated（真偽値）。同梱写真はoriginalとcatalog_idに同じ番号、sha256に実物の値を記入。原本はoriginals/番号.jpgに保存|
|55a|original（52aと同じ番号）、output、reopened|
|59a|source、input（videoまたはreference）。原画像を参照する場合はreference_confirmed（真偽値）|
|61a|file、playback、played_to_end（真偽値）|

LINEは [履歴の例](PERSONAL.md) を使います。coverageのkindはprior（開始より前の発言）、created（期間中の作成日）、export（対象開始まで含む正式な書き出し）。dateにその日付、sourceに確認した場所、firstとlastに保存した最古・最新の発言日、throughに確認終了日、gapsに未取得区間の配列を記入します。連携で取得できた最古の発言を会話の作成日とみなさないでください。本人が開始日の変更を明示したときだけ、元のstartは維持し、historyのrevisionにstart、reason、by_userをtrueとして記録します。

## 64a　依頼と照合する

`results.json` のpagesには[詳細版の対応表](PAGES.md)どおりに01〜64の各行を記入します。stateは「完了」「既存」「対象外」のいずれか、evidenceには確認場所と結果または対象外の具体的な理由を入れます。63行目は現在の最終照合です。remainingは未解決の番号の配列。jobsは依頼の分類名ごとにlocation、result、batch（一括確認ならtrue）を設定し、一括の場合はexpected、opened、missing、endも記録します。番号別に根拠がなければ保留です。

保存記録の例は実際に画面で確認した内容に差し替えます。検証は入力された情報と実ファイルの整合性を調べます。画面を見た事実や本人の許可の有無は操作者が確認します。
