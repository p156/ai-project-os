# Phase 10 Step 5〜7実装計画とAcceptance

## 最新Owner承認：Phase 10正式COMPLETE（2026-10-28）

[Phase 10正式完了記録](phase10-complete.md)を現在状態の正とする。
Owner本人の実用性評価に基づく正式承認と、完了記録のcommitおよびGitHub origin/mainへの通常pushを承認済み。
7Dの30秒評価FAIL／EXCEPTION_ACCEPTED、有人未検証、既知の留保は原記録のまま保持する。
以下の未完了、判断待ち、Git未承認表示は保存当時の履歴であり、全P10項目を通常PASSへ変更しない。
公開、Deploy、実Owner Data／Backup変更、環境削除は未承認。

## 最新Owner承認：Phase 10 Step 6 COMPLETE（2026-10-25）

Ownerの直接承認によりStep 6全体をCOMPLETEとする。S6-01〜S6-10は全件PASS。
[Step 6完了承認記録](phase10-step6-complete.md)を現在状態の正とする。
以降のStep 5承認時点の「Step 6未着手・実装未承認」「S6 NOT TESTED」やGit未承認表示は当時の履歴として保持する。
Step 6-1 GateおよびE2E JSONの固定scope/step6_3 NOT TESTEDも保存時点の証拠であり、書き換えない。
今回の承認は完了記録更新とStep 6差分のcommit・GitHub mainへの安全な統合/pushを含む。統合結果は別途実行証跡で確認する。
Phase 10全体は未完了。Step 7/P10-01〜P10-10と新30秒評価は未着手・NOT TESTED、Deployは禁止。
S3-16の過去FAIL＋EXCEPTION_ACCEPTED、元の案内なし30秒条件NOT_VERIFIEDを維持し、Step 7へ転用しない。

## 最新Owner承認：Phase 10 Step 5 COMPLETE（2026-10-24）

OwnerがStep 5全体のCOMPLETEを承認した。Step 5B・5C・5D・5E・5FはCOMPLETE、S5-01〜S5-16は個別にPASS。
本節を現在状態とし、以降の2026-10-22以前の「未着手」「NOT TESTED」「STOP/NO-GO」および許可範囲は当時の履歴として保持する。
設計契約C4-01〜C4-13の変更ではない。

| 最終確認 | 結果 |
|---|---|
| Backend全回帰 | 1,199 PASS、FAIL/ERROR/skip 0（専用7件を含む） |
| Frontend全回帰 | 109 PASS、FAIL/skip 0 |
| Ruff check / format、構文、差分 | PASS（format対象148ファイル） |
| Backup/Restore | Schema 0007・0008・0009 → 0009 PASS。新3項目/revision・既存ID/関連/時刻保持、復元後HTTP/MCP更新、CONFLICT/no-op/Activity原子性を確認 |
| Owner実機 | Edge実200%、409競合・入力保持/比較/上書き防止、Keyboard/Focus PASS。390px/ARIA等は変更のないStep 5Eブラウザー証跡を再利用 |
| 公開境界 | MCP 23 Tool、Session 8 AI Actionを維持 |

警告は504→528件。W01 Alembic 502→526件は専用試験のMigration実行による既存警告24件の増加。W02 websockets 1件、W03 uvicorn 1件は不変。
既存ファイル別件数と警告種別に変化なし。警告を抑制せず、W01〜W03は未修正の独立保守作業として保持する。
旧Clientの閲覧時点からの厳密CASを保証しない残存制約を維持する。
過去の確認ダイアログ早期閉鎖原因は未特定だが、失効処理・回帰試験・Owner実機承認によりStep 5完了の阻害事項とは判定しない。
S3-16の過去FAIL＋EXCEPTION_ACCEPTED、元の30秒達成NOT_VERIFIEDを変更しない。

検証コード基準HEADは4bbc00a36604716a6e99830565978eba8daf5277。既存28ファイル＋Step 5F専用試験1ファイルは最終ハッシュ照合済み。
本記録の承認はGit統合・Deploy・実データMigrationの承認を含まない。隔離DBと合成データのみで検証し、実Owner Dataは操作していない。
Step 6は未着手・実装未承認、S6-01〜S6-10およびStep 7/P10-01〜P10-10はNOT TESTED。Phase 10全体は未完了。

証跡は作業環境内のGit管理外ファイル。cloneを移動する際は別途引継ぎが必要で、今回のcommit候補には含めない。

- [最終監査・S5個別判定](../../../outputs/phase10-step5f/final-audit.json)
- [Backend全回帰](../../../outputs/phase10-step5f/backend-full.log)・[Frontend全回帰](../../../outputs/phase10-step5f/frontend-full.log)
- [最終29ファイルのハッシュ](../../../outputs/phase10-step5f/final-source-hashes.json)・[終了確認](../../../outputs/phase10-step5f/cleanup.json)
- [Step 5Eブラウザー証跡とOwner評価の区別](../../../outputs/phase10-step5f/evidence-provenance.json)。自動記録の200% NOT VERIFIEDは履歴のまま保持し、Owner実機PASS・完了承認を本節で追記した。

2026-10-22。Owner承認済み計画。基準main：fec53bbf6138266ebe4877a2f40dd2e910bf4f96。
[確定契約](phase10-step4-contract.md)を併読する。
2026-10-22の初期承認範囲は文書化と5A静的調査だけで、当時の機能Acceptanceは全件NOT TESTEDだった。
現在のStep 5判定は冒頭のOwner完了承認と下表を正とし、Step 6/7はNOT TESTEDを維持する。

## Step 5の分割

| 工程 | 内容 | 次工程条件 |
|---|---|---|
| 5A | main/checkout/全writer/no-op/Migration/allowlist/隔離計画の固定 | 静的報告とOwner判断 |
| 5B | Migration、Metadata、Domain、入出力前の保存表現と検証 | 隔離Schema/Domain検証（実行は別承認） |
| 5C | Task専用UoW、全writer CAS、部分更新、revision、Activity | 独立接続競合/失敗注入 |
| 5D | HTTP/MCP DTOと期待revision、旧入力互換、Read出力 | 実API/実stdio |
| 5E | Task編集/詳細、再Block確認、409比較、結果不明GET照合 | UI/実API結合 |
| 5F | 旧新Backup/Restore、全回帰、実Edge、差分監査 | Step 5 Owner判定 |

既存PATCH同値更新と再完了/再Archiveのno-opを区別する。
5BでTask dataclassに項目を追加する際はRepositoryの往復変換も最小限追従させ、旧writerで新値を消さない。
外部APIへの新項目公開は5D、CAS機能Acceptanceは5C以降とし、5BのSchema合格と混同しない。
5B単独の配布/統合は行わず、全writer保護が揃う前に実データへ適用しない。

## Step 5 Acceptance

| ID | 合格条件 | 状態 |
|---|---|---|
| S5-01 | 全Task writerとHTTP/MCP/Service/Repository対応表があり、revision迂回writerがない | PASS |
| S5-02 | 空DBと0008 upgradeでSchemaを構築し既存値/時刻保持 | PASS |
| S5-03 | 省略/NULL/空白/型/Enum/1,000文字/4,096 bytes/Unicode境界 | PASS |
| S5-04 | ownershipが認可/実行者/Owner判断/Approval/Sessionへ副作用なし | PASS |
| S5-05 | 新項目更新の期待revision必須、古い版を同値より先に409/MCP CONFLICT | PASS |
| S5-06 | 旧更新/完了/Archiveの成功書込でrevision増加、省略項目保持 | PASS |
| S5-07 | 既存PATCH、再完了/再Archive、新項目だけの同値no-opを区別し維持 | PASS |
| S5-08 | Owner/Owner、Owner/AI、更新/完了/Archiveを独立接続で両順序。Server snapshot由来Lost Update防止 | PASS |
| S5-09 | 競合、Task保存、Activity flush/commit失敗で全体rollback、秘匿、接続解放 | PASS |
| S5-10 | 解除後理由保持、再Blockの過去理由表示/再確認、理由なしBLOCKED許容 | PASS |
| S5-11 | 再確認表示/選択/取消でWrite/状態変更/理由消去/Activityなし。明示保存だけ一体更新 | PASS |
| S5-12 | 旧Client再Blockでも保持理由を現在有効と断定しない | PASS |
| S5-13 | 未保存入力/409比較/結果不明GET/離脱/旧応答/Restore遮断、自動再送なし | PASS |
| S5-14 | Today順位/日別revision/Task時刻/20枠/状態/日跨ぎ回帰 | PASS |
| S5-15 | 旧新Backupの隔離Restore、新値/revision保持、復元後更新 | PASS |
| S5-16 | 全Backend/Frontend/Ruff、関連Security、実HTTP/stdio/Edge、390px/実200%/Keyboard/Focus/ARIA | PASS |

S5-08の合格は、旧Clientの閲覧後に同一fieldを明示上書きする残存制約の解消を意味しない。
単体件数、全回帰件数、Owner評価は別記録にし、重複加算しない。

## Step 6 Acceptance

専用Top Action GETとDashboard表示を実装する。
既存Overview collectionの分類/順序/上限を変更しない。

| ID | 合格条件 | 状態 |
|---|---|---|
| S6-01 | 有効なSELECTED先頭1件をcreated_at/id順で返す | NOT TESTED |
| S6-02 | 候補上限外保存Task、同時刻tie-break、再選択を検証しpriority/期限で再順位化しない | NOT TESTED |
| S6-03 | 未選択と全件無効、完了/取消/Archive/各Today状態を区別 | NOT TESTED |
| S6-04 | BLOCKED理由か未記録を表示し実行可能と断定しない | NOT TESTED |
| S6-05 | timezone/DST/日跨ぎ/遅延到着で前日対象を当日扱いしない | NOT TESTED |
| S6-06 | 内部snapshotとOverview別取得時刻を確認 | NOT TESTED |
| S6-07 | 欠損/別Project/不正値/上限不整合/通信失敗を空成功にしない | NOT TESTED |
| S6-08 | 表示/再取得前後のDB/Activity不変、AI開始などmutationなし | NOT TESTED |
| S6-09 | 旧応答/route再入場/Project/timezone/Restoreで本文とfocus保護 | NOT TESTED |
| S6-10 | 長文日本語/XSS/390px/実200%/Keyboard/Focus/ARIA、Dashboard/Resume回帰 | NOT TESTED |

## Step 7全体Gate

| ID | 合格条件 | 状態 |
|---|---|---|
| P10-01 | 新しい30秒評価を実施し計測値と全設問結果を記録 | NOT TESTED |
| P10-02 | 候補/選択済みを発見し対象なしと取得失敗を区別 | NOT TESTED |
| P10-03 | Blocked/Approval/AI作業/利用者の提案判断待ちを区別 | NOT TESTED |
| P10-04 | Today選択→Task編集/完了→再取得→Dashboard整合 | NOT TESTED |
| P10-05 | 提案判断記録とTask実行/AI開始/正式Decision確定を区別 | NOT TESTED |
| P10-06 | 最新/明示SessionからResume Point/次の行動を発見し対象へ移動 | NOT TESTED |
| P10-07 | 空/上限/競合/通信/日跨ぎ/Restore/Restart/旧Tokenを横断 | NOT TESTED |
| P10-08 | Dashboardに対象/理由/担当/行動導線があり件数だけでない | NOT TESTED |
| P10-09 | 最終SHAで全回帰、関連Migration/Backup/Restore/HTTP/実stdio/実Edge証拠 | NOT TESTED |
| P10-10 | 残件/移管/警告/例外/NOT TESTED/実行時点を対応付けOwner判断へ提出 | NOT TESTED |

### P10-01の計測

実Owner Dataを使わず、期待回答を持つ隔離Fixtureを事前固定する。
通常表示で対象ProjectのDashboard取得が完了し、Ownerへ操作を渡した時点から計測する。
読み込み時間、画面倍率、Fixture、開始条件は別記録する。
案内やヒントなしで30秒以内に次の全5項目を指し示し意味を説明できることをPASS条件とする。

1. 現在の目標と作業状況。
2. 今日の先頭対象と、保存順による選定理由。
3. Blocked対象と実行可能とは限らないこと。
4. ApprovalとAI提案に対する利用者判断待ち。
5. 前回の再開地点と次の行動。

操作の意味はP10-05でも別評価する。
ヒント、誤答、超過、中断を記録し、案内後理解は別結果とする。
再試行は別Fixtureを用い、初回結果を消さない。
経験済みOwnerの評価であり、初見利用者への一般化は主張しない。
390px/実200%は必須別検証とし、30秒計測へ混在させない。
P10-01 PASSでもS3-16の過去FAIL/EXCEPTION_ACCEPTED/元30秒NOT_VERIFIEDを書き換えない。
P10-01 FAILなら改善再試行または新しいOwner例外判断が必要で、過去例外を自動適用しない。
Screen reader実聴をGateへ復活させない。

## STOP条件と承認境界

基準差分/checkout/未commit/allowlist不明、Migration head競合、writer漏れ、古いrevision成功、更新消失、部分commitでGate進行を停止する。
再確認だけのWrite、理由の現在有効断定、旧入力破壊、ownership認可化、Handoff自動同期、既存値/時刻破壊、Restore不成立も停止条件。
Security/Today/Owner Review/Dashboard/Resume/MCP集合/必須UIの回帰を残して進めない。
テスト削除/skip/assert弱体化/未実施PASS化を行わない。
承認範囲内の不具合は分析、最小修正、再検証まで行い、合格前に次Gateへ進まない。
旧入力CAS必須化、状態遷移変更、確認履歴列、新API追加、共通基盤/依存/検索変更は追加Owner承認を要する。
実装、文書反映、Git反映、Deploy、実データ操作は各回の許可範囲を守る。
2026-10-22時点では5B以降もcommit/push/mergeも未承認だった。現行の工程状態は冒頭を参照し、commit/push/mergeは引き続き未承認。
