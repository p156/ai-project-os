# Phase 10 Step 4確定契約

確定日：2026-10-22（Asia/Tokyo）。Owner判断：GO。
基準：p156/ai-project-os main `fec53bbf6138266ebe4877a2f40dd2e910bf4f96`。
承認対象は本契約、Step 5計画、文書保存とStep 5Aの調査である。
Step 5B以降の実装、Migration実行、commit/push/merge、Deploy、実Owner Data操作は今回承認に含まれない。
Phase 10全体は未完了である。

## 現行状態と履歴

Step 2のDashboard/Read-only Resumeと、Step 3のToday/Proposed Action Owner Reviewは実装済みである。
Step 3GはCLOSED/OWNER_APPROVEDで、基準commitでmain統合済み。
旧文書内の統合待ち、実装未着手、STOP、NO-GOは当時の履歴として保持する。
Step 3の設計契約D1〜D13を再選択せず、本契約は後続範囲だけを追加する。

S3-16は過去FAIL＋EXCEPTION_ACCEPTEDを保持する。
元の案内なし30秒達成はNOT_VERIFIEDであり、通常PASSへ変更しない。
35 PASS、Frontend82 PASS、Backend968 PASS、491 warningsはStep 3Gの過去証拠で、今回の実行結果ではない。
[正式クローズ](phase10-step3g-close.md)、[Matrix](evidence/phase10-step3g/acceptance-matrix.md)、[警告](phase10-step3g-warnings.md)を参照。
旧証拠のgit_integration等は保存時点の情報であり、現在の統合状態と区別する。

## C4確定事項

| ID | 契約 |
|---|---|
| C4-01 | Taskへblock_reason、ownership、next_actionを追加する |
| C4-02 | 担当はHUMAN/AI/UNASSIGNED。認可、作成者、Activity実行者とは独立 |
| C4-03 | 自由記述は各1,000文字かつUTF-8 4,096 bytesまで。超過は拒否 |
| C4-04 | Taskのnext_actionとHandoffのNext Actionは自動同期しない |
| C4-05 | Block解除後も理由を保持。再Block時は過去理由として提示し再確認を促す |
| C4-06 | 新3項目を含む更新はexpected_revision必須 |
| C4-07 | 旧更新、完了、Archive、既存MCP更新を含む全通常Task writerでrevisionを管理 |
| C4-08 | 古い期待revisionはno-opより先に拒否。TaskとActivityは同一Transaction |
| C4-09 | Top Actionは当日の有効なSELECTEDを既存保存順で選定。専用GETで表示時Writeなし |
| C4-10 | Dashboard/Resume Read-onlyと既存Today契約を維持 |
| C4-11 | Subtask/Task間Blocking/Next Action直接判断は独立後続、Context Health品質判定はPhase 12へ移管 |
| C4-12 | W01〜W03を独立保守で追跡。未完了要件と警告を削除しない |
| C4-13 | Step 7で新しい30秒評価。S3-16の過去FAIL、例外、NOT_VERIFIEDを保持 |

## Task保存契約

| field | DB型と初期値 | 入力 |
|---|---|---|
| block_reason | nullable TEXT、NULL | 1,000文字かつUTF-8 4,096 bytes |
| ownership | NOT NULL TEXT、UNASSIGNED | HUMAN/AI/UNASSIGNEDの3値 |
| next_action | nullable TEXT、NULL | 1,000文字かつUTF-8 4,096 bytes |
| revision | 正整数、1 | Server生成。期待値は別入力 |

PATCHの省略は保持、自由記述の明示NULLは消去とする。
自由記述は改行をLFに統一し、外側空白を除去して空ならNULL。
不正Unicodeと改行/タブ以外の制御文字は拒否し、翻訳、意味を変えるUnicode正規化、要約、切捨てを行わない。
文字数はUnicode code pointで数え、FrontendのUTF-16 code unit数とは混同しない。
正しいUnicodeで1,000文字以下ならUTF-8は最大4,000 bytesなので、4,096 bytes条件は追加の防御条件となる。
両上限は維持するが、文字数条件を満たす4,096 bytesちょうどの成功fixtureを捏造しない。
ownershipのNULLと未知値を拒否し、AI作成でも省略時はUNASSIGNEDとする。
新項目を含む要求の未知fieldを拒否する。
作成には期待revisionを要求せず、revision=1から開始する。

既存Task状態遷移を維持する。
Block化、解除、完了、取消、再開、Archiveで3項目を自動消去しない。
理由の入力だけではBLOCKEDにしない。
非Archiveの完了/取消済みTaskの項目編集だけでは再開しない。
Archive済み編集禁止と既存完了時刻の扱いを維持する。

## revisionと互換性

新3項目が要求に1つでも含まれれば、同値やNULLでもexpected_revisionを必須とする。
既存fieldだけのHTTP/MCP更新、完了、Archiveでは期待revision省略を許容する。
新Frontendは編集、完了、Archiveで取得revisionを送信する。
bool、文字列、少数、0、負数の期待revisionを拒否する。
正しい型の古い期待revisionはHTTP 409 CONFLICT、MCPはCONFLICTで拒否する。
認証、不在、不正入力は各既存分類を維持し、MCP stdioにHTTP statusを付けたとは説明しない。

Task専用の書込ロック取得後に現在値を読み、期待revision、状態、no-opを順に検証する。
最新値へ指定fieldだけを適用し、読取revisionを条件とするUPDATEでrevisionを1増加する。
条件付きUPDATE不一致、競合、監査保存失敗はrollbackし、自動再送や自動マージを行わない。
旧Clientの保存も同じ境界を通し、省略fieldや新項目を古いsnapshotで上書きしない。
GoalのTransaction契約まで変更しない。

既存PATCHは同値でも時刻とTASK_UPDATEを更新する契約を維持し、revisionも増加する。
既存fieldを含む混合PATCHもこの挙動を維持する。
新3項目だけの同値更新は、期待revision一致後にno-opとし時刻/revision/Activity不変。
既存の再完了/再Archiveは、現行条件でno-opなら時刻/revision/Activity不変。
古い期待revisionはこれらのno-opより先に拒否する。
Today行のrevisionとexpected_task_updated_atを新Task revisionで置き換えない。

### 保証範囲と残存制約

Serverが古いTask snapshotで他更新を消すLost Updateを、ロックと条件付き保存で防ぐ。
旧Clientには閲覧時点からの厳密なCASを保証できない。
旧画面が同じfieldの古い値を明示送信した場合は、その意図が古いとServerは判断できず、後の更新が反映され得る。
CAS試験のPASSを、この残存制約の解消と報告しない。
全旧入力への期待revision必須化は互換性変更としてOwnerの追加承認を要する。

## Block理由の再確認

解除後の理由は「保持している過去のBlock理由」と表示する。
非BLOCKEDからBLOCKEDへ変更する編集では、保存理由を「過去に記録した理由」として提示する。
「現在も有効か確認してください」と案内し、使う/修正/理由なし/取消を選べるようにする。
理由なしBLOCKEDは許容する。
確認表示、選択、取消だけではAPI、状態変更、理由消去、Activity作成を行わない。
最後の明示保存時だけ、状態と理由を一体として送信する。
旧HTTP/MCP入力に確認操作を必須化しない。
確認済みフラグや確認履歴列は追加しないため、再取得後に「現在有効と確認済み」と断定しない。
再Block保存は状態と理由を含むActivityで追跡し、確認画面の閲覧を更新監査にしない。

## Activityと復元

既存TASK_CREATE/TASK_UPDATE/TASK_COMPLETE/TASK_ARCHIVEを使用し、新項目とrevisionをbefore/afterに含める。
TaskとActivityを同一Session/Transactionでcommitし、flush/commit失敗で全体rollbackする。
actor_typeは経路から決定し、ownershipから生成しない。user_approvedは設定しない。
共通の秘匿処理を維持し、履歴配列や履歴切捨てを新設しない。
Migrationは既存値/ID/時刻を保持して新初期値を追加する。既存Migrationは編集しない。
Restoreでは復元したrevisionを保持し、通常Task更新として全行のrevision/Activityを増加させない。
旧新Backup、復元後更新、Restart/旧Token拒否を隔離検証する。

## Top Action表示契約

専用API案：GET /projects/{project_id}/top-action?date=YYYY-MM-DD&timezone=...。
Today保存行をcreated_at ASC, id ASCで検証し、SELECTEDかつ非ArchiveのTODO/IN_PROGRESS/BLOCKEDから先頭1件を選ぶ。
候補順位、priority、期限、Task sort_orderで再ランキングしない。
再選択でも元の保存位置を維持し、同時刻はID順なので厳密なクリック順とも説明しない。
表示は「今日の対象から先頭を表示」「優先順位の指定ではありません」とする。
BLOCKEDも含め、解消判断の対象であり実行可能とは断定しない。

SELECTEDなしと、SELECTED全件が完了/取消/Archiveの場合を区別する。
無効な先頭は保存行を変更せず次の有効行へ進む。DEFERRED/HELD/REMOVEDは対象外。
候補を自動採用せず、参照欠損/別Project/不正値/保存上限不整合は空成功にしない。
保存最大20行を検証し、不整合を切り捨てない。
応答にProject、計画日、timezone、取得時刻、選定方式、対象かNULL、空理由を含める。
対象にTaskの新項目/revision/更新時刻、Today行ID/revision/保存時刻を含める。

Server単一nowによる当日と指定日が異なれば409。既存Todayの過去日GETは変更しない。
初期timezoneはAsia/TokyoでTodayと同じ選択値を使い、新しい設定永続化は追加しない。
日跨ぎ後は前日カードを当日対象として使わず再取得を案内する。
Top Action内部は同一snapshot、Overviewは別取得時刻として表示する。
旧応答、Project/timezone切替、Restore、同一route復帰から本文とfocusを保護する。
Dashboard上はGET再取得とToday/Taskへの遷移だけとし、自動保存、AI開始、完了、判断記録を行わない。

## 残件と移管

| 元要件 | 現行状態と移管先 | 理由 | 将来の受入条件 |
|---|---|---|---|
| Today/Owner Review | Step 3完了、後続回帰対象 | 旧未選択TODOと実装を区別 | 正式Step 3G Matrixを保持 |
| Task最小成熟化 | Step 5未着手 | 日常作業に必要な3項目 | S5-01〜16 |
| Dashboard Top Action | Step 6未着手 | 保存選択から行動へ移動 | S6-01〜10 |
| Phase 10全体Gate | Step 7未着手 | 部分Gateだけでは全体評価にならない | P10-01〜10 |
| Subtask（TX-01） | 未完了、独立Task拡張バックログ | 親子管理を分離 | 所属、自己参照/循環、深さ、移動、完了/Archive、CAS、監査、Restore |
| Task間Blocking（TX-02） | 未完了、独立Task拡張バックログ | BLOCKED状態と依存関係は別 | 方向、重複、循環、別Project、依存先終端、手動理由、自動遷移の制御 |
| Next Action直接判断（NA-01） | 未完了、独立後続設計 | 自由文に安定IDがない | 元文/版、ID、判断履歴、AI競合、Proposed Actionとの差、実行分離 |
| Context Health品質判定（CH-01） | 未完了、Phase 12 | Lifecycle/Freshness/品質評価へ集約 | 根拠、閾値、未評価、欠損、古さ、出典、過大保証防止 |
| W01（MT-W01） | 未修正、独立保守 | 設定互換性を分離 | 警告比較、Migration、Backup/Restore、MCP回帰 |
| W02/W03（MT-W02/03） | 未修正、独立保守 | 依存互換性を分離 | 起動/HTTP/依存/MCP回帰、filterで隠さない |

移管IDは本書内の追跡IDで、GitHub Issue作成を意味しない。
元要件は実装済みチェックへ変更せず、未完了と移管先を保持する。
Phase 10に健康度スコアを新設せず、既存取得時刻/参照状態を維持する。
Recurring TaskはPhase 10対象外を維持する。

## 後続工程とGate

[Step 5〜7計画](phase10-step5-7-plan.md)をAcceptanceの正とする。
Step 5は本契約、Step 6はStep 5のDTO、Step 7はStep 5/6と移管確定に依存する。
Step 7の30秒評価は新しいP10-01であり、Step 2 PASSもS3-16例外も流用しない。
全体Gate承認は将来のOwner判断であり、本契約のGOはPhase 10 COMPLETEを意味しない。
