# Phase 10 Step 3F UI 検証記録

作業日：2026-10-16（Asia/Tokyo）。
基準：p156/ai-project-os main `aa4a58253da2971a1cb1ddab5b55d55b595ab56c`。
隔離cloneの専用ブランチ：`phase10-step3f-ui`。
直前のOwner承認済みStep 3F計画と推奨案6項目を採用する。
Design Contract第1〜10節、既存3D/3EのDTO・認可・競合契約を維持する。

**最新状態：Step 3F COMPLETE（Owner承認を維持）。Step 3G正式Acceptanceは未開始。**

2026-10-16の最新Owner決定により、Screen reader実聴をPhase 10の必須Gate・Acceptance・未完了項目・任意を含む検証予定から削除した。
Keyboard、Focus、ARIA、390px、実200%、API、Security、Restore、Owner Review機能の必須要件は維持する。
実施済みのOwner確認結果と原因未確定の観察事項は下記の監査履歴に保持し、未実施をPASSへ変更しない。
以前の「条件付きGO／Owner実聴待ち」「COMPLETE候補」「3FのみNon-blocking」は先行判断の履歴であり、現行の残Gateではない。
先行の方針変更時はProduction Code・テスト実装・Security Boundaryを変更せず、テストを再実行していない。今回の最終統合前の再検証は末尾に記録する。Step 3G正式Acceptanceは未開始。
SEC01〜20、S3-01〜16の正式AcceptanceとStep 3G Final GateはNOT TESTEDのまま。
Step 3全体・Phase 10全体も未完了。

## 実装範囲

以下の8ファイルは先行実装時の変更範囲。今回のGate再評価では実装・テストを変更しない。

| ファイル | 内容 |
|---|---|
| frontend/app.js | Today、Owner Review、route、専用保存処理、Task ID遷移、画面世代、草稿、競合と結果不明 |
| frontend/index.html | Todayナビゲーション、Owner判断専用確認dialog |
| frontend/app.css | 長文、390px、200%、focus、入力・警告・確認dialog |
| frontend/tests/phase10-write-ui.test.cjs | 新規24テスト、複数条件の表形式ループを含む |
| frontend/tests/phase10-write-e2e.cjs | 実API・実Edgeと20提案、CAS、応答喪失、Keyboard、実200%、Restore |
| docs/09_ui.md | UI契約の追記 |
| docs/TODO.md | 条件付きGOと未完了記録 |
| docs/phase10-step3f-ui-gate.md | 本記録 |

今回の更新は本記録、TODO、09_ui、Design Contract、3B検証計画の5文書だけ。
従来の実装8ファイルに新たな2文書の差分を加え、隔離ブランチ全体の未コミット差分は計10ファイルとなる。

Backend API／Service／Repository、Migration、MCP、依存宣言・lockfileは変更しない。
Windowsローカル `D:\Git\ai-project-os` は使用しない。
commit、push、merge、Deploy、実データMigrationは未実施・未承認。
隔離テストの新規一時DB初期化は実データMigrationと区別する。

## UIと安全境界

`#/today` と `#/ownerReview?session_id=<UUID>` を追加する。
Dashboard／Resumeは遷移リンクだけを追加し、DTO、分類、順序、重複、上限、GET-onlyを維持する。
Session横断Inboxや新しいWork Session編集画面は作らない。
Today→`#/tasks?task_id=<UUID>`は既存GETで所属確認し、既存Task画面で明示完了する。
Task一覧の200件外の対象も既存単体GETで開く。

Todayは候補と保存行を独立表示し、Serverの候補順を再分類しない。
保存枠は全4状態を含む20件。REMOVED・完了で枠を回復させない。
BLOCKED、stale、期限、実completed_at、Task更新時刻と計画行更新時刻を区別する。
timezone初期値はAsia/Tokyo。変更時は未保存操作を確認して別計画を取得する。
旧Task queryや選択状態を新計画へ自動移動しない。
日跨ぎ時は保存を止め、Server409を最終判定にする。
整数revisionと取得したTask更新時刻を送り、同値no-opは「変更なし」と表示する。

Owner ReviewはAI_AGENTのACTIVE／COMPLETED／FAILED／ABANDONEDを対象にする。
PENDING／DEFERREDと確定3判断を分け、Next Actionは参照専用。
MODIFIEDだけ非空・最大1000コードポイントの修正文を送り、原文の空白を自動trimしない。
他判断ではmodified_value自体を送らない。
action_idは原値をJSON本文へ送り、URLやCSS selectorへ直接埋め込まない。
草稿は正確なaction_idへ結び付け、再取得時の並べ替え・削除で別提案へ転用しない。
Handoff全体の不透明revisionを使い、同Sessionの保存は直列化する。
履歴を切り捨てず、現在修正文と判断履歴を別表示する。

保存前確認はProject／Session／action_id／原提案／現在判断／記録後判断／修正文を表示する。
Task作成、AI開始、Approval承認、Decision確定を行わない旨を明示する。
汎用編集dialogの保存後一覧遷移は流用しない。

409や保存失敗後は入力を保持し、GETで現在値を再取得して比較する。
通信断・読み取れない成功応答は結果不明として再送を止める。
GETの一致は元要求のexactly-once成功証明とはしない。
失敗時は既知のHTTP状態と固定文言、安全なRequest IDだけを表示する。
SQL、内部Path、Token、生のBackend messageは表示しない。
AI本文・修正文・IDはescapeし、自動リンク化・HTML実行・操作生成をしない。

Project／route／再取得／同route復帰／Restoreの世代を検査する。
旧Read／Writeの成功・失敗・focusを現在画面へ反映しない。
Serverで完了した保存を画面離脱だけで取消済みとは表示しない。
草稿・処理中要求はメモリ内だけで管理し、離脱確認・beforeunloadを設ける。
Restore遮断は既存blocking画面へ統合し、確認dialogも閉じる。

## 先行実装時の実測と今回の証拠再照合

今回テストは再実行していない。以下は先行実装時の保存ログ・JSONの実測であり、新しい実測として扱わない。
今回の文書更新前に、実装・テストが提出時のSHA-256と一致することを確認し、実測の対象コードと現在コードの同一性を照合した。
後に作成してOwner指示で撤去した追加fixtureの検証結果は、今回の必須Gate判定根拠に加えない。

| 検証 | 実測結果 |
|---|---|
| Frontend全体 | 66 PASS、fail/skip/cancel=0、4568.4292ms |
| 新規DOMテスト | 24件を上記66件に含む。別加算しない |
| Backend全体 | 923 PASS、491 warnings、239.58秒、fail/error/skip=0 |
| Step 3F実API／実Edge | 13検証グループPASS。独立したテスト件数とは換算しない |
| 既存Dashboard／Resume実API／実Edge | PASS。既存画面遷移、検索、Preview、Approval Review、遅延応答、390px、200%を含む |
| 既存Backup／Restore実API／実Edge | PASS。置換・再起動遮断・旧Token拒否・復元Entity・Artifact版本・Emergency Backupを含む |
| Keyboard／ARIA | PASS。390pxでdialogのEnter／Tab／Escape／保存・結果focus、label／describedbyを確認 |
| 実200% | Today／Reviewともheaded EdgeでDPR=2、innerWidth=708、scrollWidth=700。CSS zoom代替ではない |
| Ownerの過去の読み上げ確認結果 | Todayの確認済み範囲のみPASSとして下記の監査履歴に保持。現行Gateの項目ではない |

Backend警告は既存Alembic path_separatorとwebsockets関連のDeprecationWarning。
最初のsandbox内Backend実行は進行せず中断し、PASS扱いしない。
実API launcherもsandbox内では起動確認できず中断した。
同じ隔離cloneからsandbox外で各々別の一時データを使い、上記実測を取得した。
Frontend依存は既存lockfileの39 packagesを復元しただけで、追加・更新はない。

実API試験では通常保存、Task完了、上限外Task選択、全4 Session状態と20提案、特殊ID、MODIFIED原文保持を確認した。
実CAS409→GET比較→再確認、Server保存後に応答だけを失う条件→GET照合を実行した。
timezone切替の取消・承諾、未保存状態非転送、HTTPエラー秘匿、Restore markerによる実API409・reload遮断も確認した。
日跨ぎは新規DOMの固定Clockと既存Backend固定Clock回帰による検証で、実時計の深夜待機はしていない。
新規DOMでは20行枠・終端行解除・no-op・再順序・欠落提案・旧応答・処理中再入場・破損成功応答を含む。

## 修正履歴

1. 初回DOM実行21件はテストfixtureがconst関数の再代入を試みて失敗。ClockをDate fixtureへ変更し、assertは維持した。
2. 続く20 PASS／1 FAILでRestore遮断後の直接画面呼出しがloadingへ戻る不具合を検出。両画面入口へRestoreチェックを追加した。
3. 実API E2Eで検証側のApproval詳細URLが404。既存の`/approval-requests/{id}`へ修正した。Backend変更なし。
4. 草稿を配列位置で管理すると再順序で別提案へ移るリスクを修正。action_idによる対応付けと消えた提案の入力保持を追加した。
5. 保存中の離脱・再入場後に再取得buttonが無効のまま残る問題を修正。旧応答を描画に使わず、明示再取得を可能にした。
6. 別取得Overviewの遅延描画でfocusや入力を失わないよう保持処理を追加した。
7. 200%の中間幅でもナビゲーションを折り畳み、確認用画像はbounded CDP captureを使った。
8. PENDING／DEFERRED件数、保留あり／全件判断済み、Today SELECTEDなしの表示を追加した。

テスト削除、skip、assert弱体化は行っていない。
初回依存復元失敗・sandbox中断・fixture失敗・404を最終PASSへ混ぜない。

## 監査履歴：実施済みOwner実聴記録と観察事項

根拠はこのチャットにおけるOwner本人の報告。Windows 11／Narratorで実施。
Windowsビルド、Narrator設定、ブラウザーバージョン、各操作の実施日時は未記録。
「PASS」はOwnerが確認した範囲に限り、未報告の操作へ拡張しない。この節は履歴であり、追加検証や未完了項目を定めない。

| 項目 | 状態・範囲 |
|---|---|
| TodayのTabによるfocus移動 | PASS（Owner報告） |
| Tab移動時の項目名・内容の読み上げ | PASS（Owner報告） |
| Todayの通常保存 | PASS（Owner報告） |
| timezone変更の取消・承諾 | PASS（Owner報告） |
| 未保存変更を別timezone計画へ引き継がない | PASS（Owner報告） |
| 通常画面情報 | Ownerが確認した部分はPASS。「おおむね正常」という報告であり、全項目の確認済みを意味しない |
| クリック位置と読み上げ範囲の不一致、「計画日、4の1」 | 過去の観察事項。原因未確定・解決済みではない。未完了Gateや今後の検証予定には登録しない |

## Step 3F必須Gateの再評価（2026-10-16）

| 必須Gate | 証拠と保証範囲 | 判定 |
|---|---|---|
| Today機能 | 新規DOM、実API／Edge、Task対象遷移・実完了時刻・候補外選択、Owner通常保存・timezone報告 | PASS |
| Owner Review機能 | DOMとBackendの状態・入力・no-op検証、実API／Edgeの全4 Session状態・20提案・特殊ID・MODIFIED原文保護・確定判断・DEFERRED再判断。Owner本人の実聴とは別 | PASS |
| 確認／取消／保存／二重送信 | 専用dialog、取消とfocus復帰、正確なPOST、直列化、同期busy検査。新規DOM／Edge記録 | PASS |
| CAS／結果不明／日跨ぎ | 実409→GET比較→再確認、保存後応答喪失→GET照合、固定Clockによる日跨ぎ。自動再送なし | PASS |
| 画面世代／未保存入力 | Project／route／同route復帰／再取得／Restoreの旧成功・旧失敗・focus、草稿のaction_id対応、離脱確認。DOMとEdge回帰 | PASS |
| Keyboard／Focus／ARIA | 390pxでEnter／Tab／Escape／保存・結果focus、label／describedby、200%でKeyboard再取得。OwnerのToday Tab実聴も限定的に補足 | PASS |
| 390px／実200% | Today／Reviewの長文20件、実Edge、200%はDPR2・width708／scroll700、横overflowなし。200%の全操作組合せを網羅したという意味ではない | PASS |
| API／Security | Backend全体923 PASS、HTTP両パーサー・認可・入力秘匿・CAS・副作用保護、UIのescape・安全なエラー・MCP集合回帰 | PASS |
| Restore | 新画面のdialog遮断・実marker409／reload遮断、既存実Backup／Restore・旧Token拒否・再起動遮断のEdge記録 | PASS |
| 既存UI回帰 | Frontend66 PASS、既存Dashboard／Resume・Task等の実API／Edge、DTO分類・順序・GET-only境界 | PASS |
| 変更範囲と証拠整合 | 実装・テストの提出時ハッシュ一致。今回5文書のみ更新。機能・テスト・Security契約変更なし | PASS |

3F必須Gateの未完了・未解決失敗は、保存証拠と同一コードの照合上なし。
今回のOwner決定に従いStep 3F COMPLETEのOwner承認を維持する。GitHub反映は別承認とし、今回実施しない。
SEC01〜20／S3-01〜16とStep 3G Final GateはNOT TESTEDのまま。S3-13の実聴部分だけを削除し、残りの正式Acceptanceは維持する。
Step 3全体・Phase 10全体は未完了。commit／push／merge、Deploy、実データMigrationは未実施。

## 最新Owner決定の適用範囲とAcceptance差分（2026-10-16）

- S3-13：Screen reader実聴だけを削除。実Edge100%／200%／390px、長文20件、Keyboard／ARIA／visible focusは維持する。
- G01：3F／3GのUI回帰計画から実聴部分を削除。S3-13／14への対応、既存画面とRead境界の検証は維持する。
- SEC01〜20：実聴依存項目なし。全20項目とも変更なし。
- S3-01〜12、S3-14〜16：変更なし。特にS3-16の30秒Owner評価は維持する。
- 実聴のNon-blocking未実施一覧と今後の実聴手順は現行計画から削除し、過去の結果や観察を合格へ書き換えない。

この文書の実測数値・修正履歴・Ownerが確認した各PASSは保持する。
この方針変更はアクセシビリティ全般の完全準拠や未実施検証の成功を宣言するものではない。


## 最終統合前検証・COMPLETE確定（2026-10-16）

Ownerの最終統合指示によりStep 3F COMPLETEとGitHub mainへのcommit・統合・通常Pushを承認済み。
上記各節の「今回再実行なし」「GitHub反映は別承認」「未承認・未実施」は、それぞれ先行作業時点の履歴である。
最終確認時のorigin/mainは基準aa4a58253da2971a1cb1ddab5b55d55b595ab56cと一致し、基準以降の変更はない。
実装・テスト5ファイルは提出時のSHA-256と一致し、方針変更済み5文書も最終実測追記前に提出時ハッシュと一致した。
差分はFrontend3・テスト2・文書5の計10ファイル。Backend/API/Service/Repository、Migration、依存宣言・lockfile、MCP公開集合に変更なし。

| 今回再実行した検証 | 実測結果 |
|---|---|
| Frontend全体 | 66 PASS、fail/skip/cancel=0、4452.2721ms |
| Backend pytest全体 | 923 PASS、491 warnings、246.48秒、失敗なし |
| Ruff check / format --check | PASS / 139 files already formatted |
| Today / Owner Review 実API・実Edge E2E | 13検証群 PASS。20提案・4 Session状態・MODIFIED原文保護・CAS409・結果不明GET照合・timezone別計画・安全なHTTPエラー・Restore遮断 |
| Keyboard / Focus / ARIA、390px、実200% | PASS。実EdgeのDPR2、viewport幅708、scroll幅700。長文20件・dialog取消/保存・focus復帰・結果通知を検証 |
| 既存Dashboard / Resume / Task等の実API・Edge回帰 | PASS。既存画面遷移・検索・Preview、Read境界、390px、実200%を確認 |
| 既存Backup / Restore実API・Edge回帰 | PASS。承認確認・不正要求拒否・再起動遮断・旧Token拒否・復元entityとbinary・緊急snapshot・390px/Keyboard |
| 変更範囲・Acceptance差分・git diff --check | PASS。SEC全20行不変、S3全16行のうちS3-13の実聴部分だけ変更 |

隔離テスト専用データを使用し、起動中のOwner環境とそのDBは操作していない。
実日跨ぎの深夜待機は行わず、固定ClockによるDOMとBackend回帰を根拠とする。
過去のOwner実聴PASSは今回の再実施ではなく監査履歴のみ。実聴は現行Gate・Acceptanceに含めない。
E2E JSONの既存screen_reader欄に残る「Owner listening pending」は旧メタデータであり、現行の残Gate・検証予定を示さない。テスト実装は変更しない。
全3F必須Gate PASS、Owner承認に基づきStep 3F COMPLETE、統合GO。
統合・Pushの実結果と最終Commit SHAは作業出力の最終報告へ記録する。
SEC01〜20／S3-01〜16の正式AcceptanceとStep 3G Final GateはNOT TESTED。Step 3全体・Phase 10全体は未完了。
本番Deploy、実データMigration、実Owner Data操作は行わない。
