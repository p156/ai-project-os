# UI日本語化対象・監査結果

## Step 3G Owner正式クローズ（2026-10-21・現行）

**CLOSED／OWNER_APPROVED**。Ownerが最終監査GO提案を受けて正式クローズを承認。Acceptanceは **35 PASS／S3-16 過去FAIL＋EXCEPTION_ACCEPTED**、通常PASSへ変更しない。全面日本語化・日時表示修正・Owner UI承認・最終回帰を確定記録した。

[クローズ記録](phase10-step3g-close.md)・[正式Matrix](evidence/phase10-step3g/acceptance-matrix.md)・[警告491件の追跡](phase10-step3g-warnings.md)。Frontend82 PASS、Backend968 PASS、Ruffと実Edge回帰PASS。残存リスクと試験時点はクローズ記録参照。

GitHub main統合のcommit/push/mergeは別途Owner承認待ち。Deploy・実データMigrationは禁止。**Phase 10全体のCOMPLETEは宣言しない。** 過去節のNO-GO・Owner待ちは当時の履歴であり、現行状態は本記録。


## 最終Gate監査時点の記録（クローズ承認前の履歴）

監査提案は **GO（S3-16のOwner例外承認付きでクローズ可能）**。クローズ確定はOwner承認待ち。36項目は35 PASS／S3-16は過去FAIL＋EXCEPTION_ACCEPTED、通常PASSにしない。JP-G01〜05はPASS、JP-G06は日時修正後のOwner UI承認APPROVED。

監査再実行：Frontend82 PASS、Backend全体968 PASS／491 warnings、Ruff check・format PASS。実Edge native32画面／41計測、read・承認/復元E2E PASS。日時後書込とJP-F01取得/Token回帰は既存の最新PASS証拠を照合し、今回再実行と区別した。API/DB/MCP集合/権限境界は承認済み変更範囲を維持。

[監査報告](../../../outputs/step3g-final-audit-20261021/report.md)・[36項目](../../../outputs/step3g-final-audit-20261021/acceptance-matrix.md)・[日本語UI25分類](../../../outputs/step3g-final-audit-20261021/inventory.csv)・[残存英語と理由](../../../outputs/step3g-final-audit-20261021/residual-english.csv)。commit/push/merge・Deploy・実データMigrationを行わず、Phase 10 COMPLETEを宣言しない。

<details><summary>変更前のGate・計画・判断履歴（当時の状態）</summary>

# UI日本語化・現在の状態（2026-10-21）

Owner承認により、通常操作画面の全面日本語化をStep 3Gの追加完了条件として実装した。旧P1/P2は後続から今回へ繰り入れた。**Step 3GはNO-GO。最終Owner確認が残る。JP-F01はOwner追加承認で修正・再検証済み。**

メニュー、タイトル、一覧・詳細・作成編集、既知の状態・フィルター、補助説明、通知・エラー、確認画面、ARIA、承認・復元/再起動/復旧を表示層で日本語化。ACTIVE/PENDINGは対象ごとに意味を分ける。送信値、route/ID、内部Enum、原文を保持する。

25分類の実装・証拠台帳は作業成果物 inventory.csv。実DOMの残存英語はresidual-english.csvへ保存した。保持対象は利用者/AIの原文、ファイル名、固有名詞AI Project OS、ID/HTTP/IANA/JST/版番号、設定・診断情報、監査JSONの原文と未知識別子。通常操作の案内は日本語で付ける。

共通エラーは公開コード/HTTP状況から安全な日本語へ表示変換し、生の内部例外を転送しない。Request IDの内部受け渡しは維持し、通常表示は照会IDとする。競合の送信予定値も表示用コピーのみ変換し、送信JSONを変更しない。

成果物取得は実UI401を検出したが、JP-F01としてOwner追加承認を得て既存セッションの認証ヘッダー送信だけを修正した。現行/過去版と拒否・再起動後の認証回帰はPASS。初回FAILは履歴として保持。

最新のGateとS3-16例外承認は[Step 3G Final Gate](phase10-step3g-final-gate.md)を参照する。

<details><summary>承認までの調査・方針履歴（原文保持、現在の状態ではない）</summary>

# UI日本語化の対象一覧と優先順位

Owner決定：2026-10-17、強化改訂：2026-10-18。AI Project OSの主な利用言語は日本語とする。
通常操作のメニュー、画面タイトル、項目、ボタン、状態、説明、通知、エラー、確認ダイアログを原則日本語とし、英語が読めなくても操作の意味と結果が理解できる表現にする。一般的なカタカナ語は使える。
設定・開発者向け診断・技術情報では必要な英語を許容する。この例外を通常操作の通知やエラーへ広げない。
API、DB Schema、Enum内部値、MCP Tool名、route、IDは変更しない。
固有名詞、技術上必要な識別子、利用者・AIの入力本文は原文を保持する。

## 今回の実装範囲

S3-16に関係する概要／今日の作業／作業再開／提案の確認を優先した。
共通プロジェクト選択、該当ナビゲーション、確認dialogも含む。
他画面は本一覧を用いた別改善タスクとし、全画面翻訳は今回実装しない。

| 優先度 | 対象と旧英語表記の例 | 日本語の方向 | 今回の状態 |
|---|---|---|---|
| P0 | Resume / Resume Point / Next Action | 作業再開／再開地点／次にやること | 実装。再開地点を上部へ移動 |
| P0 | 概要の最新Resume／このSessionのResume | 前回の作業を再開／この作業の再開地点を見る | 実装。上部に既知作業記録への導線 |
| P0 | Today / Owner Review / Proposed Actions | 今日の作業／提案の確認／AIからの提案 | 実装 |
| P0 | 現在のGoal / Blocked Task / Pending Approval / Decision Draft | 現在の目標／対応待ちのタスク／承認待ち／決定の下書き | 概要・作業再開・今日の作業で実装 |
| P0 | Completed / Blocked / Decision needed | 完了したこと／進行を妨げていること／判断が必要なこと | 作業再開で実装 |
| P0 | ACTIVE / FAILED / PENDING / MISSING等の表示 | 進行中／失敗／未判断／参照先が見つかりません等 | 対象画面の表示だけ変換。内部Enumは維持 |
| P0 | position/state内のsummary/line | 中断した位置／状態／要約／行 | 対象画面で構造を展開表示。申告本文は翻訳しない |
| P0 | Snapshot / Freshness / Session更新時刻 | 表示情報の取得時点／作業記録の更新時刻 | 対象画面で実装。別取得・時刻の意味は維持 |
| P1 | 残るメニュー：Project / Goal / Task / Decision / Context / Inbox・Note / Artifact / Activity / Context Preview / Approvals / Backup | プロジェクト／目標／タスク／決定／参考情報／受信箱・メモ／成果物／活動／参考情報の確認／承認／バックアップ | 今回未実装。画面タイトルと同時に別タスクで統一 |
| P1 | Task・Goal等の一覧／詳細／作成編集dialog、フィルターのALL/TODO/IN_PROGRESS等 | 全件／未着手／進行中等。option.valueは不変 | 今回未実装 |
| P1 | Approval Review / Approve / Reject / PENDING / EXECUTED / CONFLICTED | 承認内容の確認／承認して実行／却下／承認待ち／実行済み／競合 | 今回未実装。承認と実行の意味をレビュー必須 |
| P1 | Backup / Restore / VALID_REQUIRES_MIGRATION / restart required / Recovery required等 | バックアップ／復元／更新が必要／再起動が必要／復旧が必要 | 今回未実装。復元遮断の意味と動作を保持 |
| P1 | 共通エラー：Request ID、Origin、Host、再起動・復旧画面 | 通常説明を日本語化し、必要な照会ID・技術識別子は保持 | 対象画面の説明を優先。全体は別タスク |
| P1 | Context / Note / Artifact / Version等の項目、Preview、検索の種別・説明 | 参考情報／メモ／成果物／版／確認 | 今回未実装 |
| P1 | Activityの操作名・actor名・対象種別 | 活動の説明／利用者・AI・システム／対象 | 今回未実装。監査コードと原値は内部で維持 |
| P1／例外 | 通常画面のBackend Online / Backend Offline、設定画面のruntime/config情報 | 通常画面は接続中／接続できません。設定・診断内の技術情報は必要な英語を許容 | 今回未実装。接続状態の意味を保持 |
| P1 | 残る入力検証・toast・削除/離脱確認の混在英語 | 日本語の処置と対象を明記 | 今回未実装。機能別に抽出して回帰 |
| 保持 | AI Project OS、HTTP、UUID、IANA、API、MCP、固有名詞、ID・path等 | 技術的に必要な表記を維持 | 翻訳対象から除外 |
| 保持 | 利用者のProject名、Task名、AIの申告・提案・修正文・任意JSON内の未知識別子 | 入力原文を保持 | 自動翻訳・書換えなし |

## 調査根拠と後続作業

frontend/index.htmlのnav／共通dialog、frontend/app.jsのviewName、configurations、filterOptions、collection/detail/editor、approvalsPage/approvalDetail、Backup/Restore、settings/checkHealth、readValue／continuityRead／renderToday／renderOwnerReviewを確認した。
一覧はUIの表示カテゴリ単位であり、動的な利用者本文を翻訳対象の文字列として数えない。
後続実装時は各画面の固定文字列・Enum表示・空状態・エラー・label/ARIAを個別抽出し、操作意味を揃えたうえで検証する。

## S3-16の原因仮説と評価の扱い

旧画面は英語のResume／Resume Pointと、画面末尾の配置、多数の情報の先行表示、構造化値のJSON表示が重なっていた。
Ownerは4点を識別した後に再開地点を質問し、場所の案内後に確認した。英語による理解負荷は原因候補だが、それだけが原因だと切り分けた実験ではない。
今回は日本語化・配置・導線・構造表示をまとめて改善するため、再評価の成功が英語だけの因果を証明するわけではない。
同じOwnerが前回の案内を受けている学習効果もある。再評価は案内なし・別の架空データで行い、初回の履歴を消さない。
Ownerの再評価前にS3-16をPASSへ変更しない。Screen reader実聴はOwner決定により今回もGateへ追加しない。

## 最新方針と優先順位の再整理（2026-10-18）

P0は今回のS3-16の用語・説明・評価手順の修正だけ。
P1は通常操作画面の正式な日本語化開発タスク、P2は横断点検・品質改善・診断情報との境界整理とする。
従来P2としていたメモ・参考情報・成果物・検索・活動・接続通知・入力エラーも、通常操作で使うものはP1へ繰り上げる。
設定・開発者向けの技術情報は必要な英語を許容し、P2を「すべて強制翻訳する段階」とはしない。
**全画面の日本語化はStep 3Gの合格条件に追加しない。後続タスクの未実施をS3-16 FAILの新しい理由にしない。**

## 正式な段階的開発計画

| ID／順序 | 優先度 | 作業と成果物 | 検証と完了条件 | 現在 |
|---|---|---|---|---|
| JP-00 | P1・先行 | 全画面の固定文言を抽出。ファイル・行・画面・表示場面・通常操作/診断/原文/識別子の区分、現文、提案訳、変更理由、未対応理由を持つ台帳を作成。現在のカテゴリ一覧を個別文言へ展開 | 空状態・処理中・成功・失敗・確認・label/ARIAを含め、対象と例外に根拠を付ける。抽出しただけで翻訳完了にしない | 計画。カテゴリ調査は実施済み、個別台帳は未実施 |
| JP-01 | P1 | 用語と操作の対訳をレビュー。採用/承認/実行/保存/復元/再開/対応待ち/利用者の判断待ちを意味から定義。通常の通知・エラーと照会ID等の技術詳細を分ける | ラベルだけで操作結果を誤認しない。承認と実行、採用と実行を混同しない。未知の内部値や自由入力を自動翻訳しない | 計画 |
| JP-02 | P1 | 共通ナビゲーション、パンくず、共通ボタン、接続状態、通知、検証・エラー、確認文を画面タイトルと揃える | リンク・route・option.value・フォーム項目・API・エラーコード・原文は不変。Keyboard/Focus/ARIA、390px/実200%、失敗時の情報秘匿を回帰 | 計画 |
| JP-03 | P1 | プロジェクト/目標/タスク/決定の一覧・詳細・作成編集・状態フィルターを画面単位で修正 | exact payload、状態遷移、保存/取消、Task完了・再開、決定の下書き/確定の区別、一覧の順序・上限を回帰。状態原値を変更しない | 計画 |
| JP-04 | P1・安全性重点 | 承認確認、承認して実行/却下、バックアップ/復元、再起動・復旧画面を意味レビュー後に修正 | 承認の成功・拒否・競合・冪等性、復元確認・遮断・旧Token・再起動・失敗時の回復を隔離データで回帰。文言修正で確認や安全境界を省略しない | 計画 |
| JP-05 | P1 | 参考情報/受信箱・メモ/成果物・版/検索/参考情報の確認/活動の通常操作を画面単位で修正 | 入力本文・ファイル名・path・ID・監査原値を保持。検索/取得/preview、原文表示・XSS、Read-only境界、既存保存と権限を回帰 | 計画 |
| JP-06 | P2 | 通常画面の残存英語を台帳で再点検。長文、狭幅、用語一貫性、label/ARIA、キーボード導線を整える。設定/診断で英語を残す根拠を確認 | 日常シナリオのOwner確認とFrontend/関連Backend/実API・Edgeを記録。残存語ごとに修正済み/許容理由/未対応を明示。未実施をPASSにしない | 計画 |

JP-00/01の後、JP-02〜05を小さい画面単位の変更として進める。高リスク画面はJP-04の意味レビューを先行してよい。
各段階で差分範囲と実施試験を記録し、変更に関係しない試験の過去PASSと今回の再実行を区別する。
既存の権限・保存・承認・復元の契約変更が必要なら翻訳へ紛れ込ませず、別のOwner判断へ戻す。
この計画は後続実装のタスク化であり、今回の全画面翻訳、公開、実データ操作を行う指示には置き換えない。

## 表現の判断例

- 「採用」は判断の記録。承認/実行/正式な決定の確定と区別し、意味を通常画面にも示す。
- 承認後に実行する操作は、単に「OK」へ置換せず「承認して実行」のように結果を明記する。
- 復元でデータを置換する操作は、その対象と影響を説明し、再起動・復旧の警告を弱めない。
- 「対応待ちのタスク」と「利用者の判断待ち」を画面と評価の両方で使い分ける。
- 通常操作のエラーは日本語で対処を示し、HTTP/Request ID等の必要な識別子は技術情報として保持する。生の内部例外を訳して公開しない。

今回のS3-16では見出しを「利用者の判断待ち」に揃え、採用の説明を作業再開と提案の確認の通常表示へ追加した。
[改訂評価手順](phase10-step3g-owner-evaluation.md)で評価用語・計測・案内後の扱いを統一する。新しいOwner評価は未実施で、既存のFAILとNO-GOを維持する。


## 最新Owner決定・実装承認（2026-10-21）

通常操作画面の全面日本語化（従来のP1/P2）をStep 3Gの追加完了条件へ組み込む。
過去の「後続タスク」「Step 3Gへ追加しない」は当時の履歴として保存し、この決定を現行方針とする。
S3-16の実測FAILを保持し、Ownerの受容はEXCEPTION_ACCEPTEDとして別記する。30秒以内の全条件達成はNOT_VERIFIEDであり、通常PASSには変更しない。
UI改善・質問/操作段階の問題・自己申告時間・案内後の発見・学習効果を区別する。
日本語化、回帰、最終Owner実画面確認が揃うまでStep 3G NO-GO、Phase 10未完了を維持する。
API/DB/Enum/MCP/route/ID/送信値/入力原文、Approval/Restore安全性、Dashboard/Resume Read-only、SEC04/S3-10を維持する。
実装は表示層と関連試験・文書に限定。commit/push/merge、Deploy、実Owner Data、実データMigrationは禁止。
Screen reader実聴は必須Gateへ戻さない。
追加条件・実施状況は[Step 3G Final Gate](phase10-step3g-final-gate.md)を参照。


</details>


## 2026-10-21 日時修正後のOwner承認（最新）

Owner回答「今回のUIを承認する」を記録。JP-G06のOwner実画面確認はAPPROVED。前回のNEEDS_CHANGESと日時指摘は履歴として保持する。36項目は35 PASS、S3-16は元実測FAIL＋EXCEPTION_ACCEPTEDを維持し、通常PASSへ変更しない。

全面日本語化・追加修正・Owner実画面確認は承認済み。GitHub統合・Deploy・Phase 10 COMPLETEの承認は含まれない。これまでのStep 3G NO-GOを自動的にGOへ変更せず、最終Gate判定・クローズはOwnerの次の判断待ちとする。確認用環境は停止する。


</details>
