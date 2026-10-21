# Phase 10 Step 3Bの準備と検証計画

## Step 3G Owner正式クローズ（2026-10-21・現行）

**CLOSED／OWNER_APPROVED**。Ownerが最終監査GO提案を受けて正式クローズを承認。Acceptanceは **35 PASS／S3-16 過去FAIL＋EXCEPTION_ACCEPTED**、通常PASSへ変更しない。全面日本語化・日時表示修正・Owner UI承認・最終回帰を確定記録した。

[クローズ記録](phase10-step3g-close.md)・[正式Matrix](evidence/phase10-step3g/acceptance-matrix.md)・[警告491件の追跡](phase10-step3g-warnings.md)。Frontend82 PASS、Backend968 PASS、Ruffと実Edge回帰PASS。残存リスクと試験時点はクローズ記録参照。

GitHub main統合のcommit/push/mergeは別途Owner承認待ち。Deploy・実データMigrationは禁止。**Phase 10全体のCOMPLETEは宣言しない。** 過去節のNO-GO・Owner待ちは当時の履歴であり、現行状態は本記録。


## 最終Gate監査時点の記録（クローズ承認前の履歴）

監査提案は **GO（S3-16のOwner例外承認付きでクローズ可能）**。クローズ確定はOwner承認待ち。36項目は35 PASS／S3-16は過去FAIL＋EXCEPTION_ACCEPTED、通常PASSにしない。JP-G01〜05はPASS、JP-G06は日時修正後のOwner UI承認APPROVED。

監査再実行：Frontend82 PASS、Backend全体968 PASS／491 warnings、Ruff check・format PASS。実Edge native32画面／41計測、read・承認/復元E2E PASS。日時後書込とJP-F01取得/Token回帰は既存の最新PASS証拠を照合し、今回再実行と区別した。API/DB/MCP集合/権限境界は承認済み変更範囲を維持。

[監査報告](../../../outputs/step3g-final-audit-20261021/report.md)・[36項目](../../../outputs/step3g-final-audit-20261021/acceptance-matrix.md)・[日本語UI25分類](../../../outputs/step3g-final-audit-20261021/inventory.csv)・[残存英語と理由](../../../outputs/step3g-final-audit-20261021/residual-english.csv)。commit/push/merge・Deploy・実データMigrationを行わず、Phase 10 COMPLETEを宣言しない。


作業日：2026-10-15（Asia/Tokyo）。
基準：p156/ai-project-os GitHub main `061a2aac09f37b0827f3d60b91e7d21fdccff086`。
正本：[Design Contract最終版](phase10-step3-design-contract.md)の第1〜10節。
文中の旧SHA 037e9cfは設計時の基準であり、今回の取得基準とは区別する。
D1〜D13と補完案1〜5を維持する。
Owner承認は本計画、新規Validator回帰テスト、TODOの3ファイル編集と隔離テストのみ。
Production Code、Migration 0008、commit、push、Merge、Deployは実施しない。
Step 3とPhase 10は未完了、S3-01〜16の機能Acceptanceは全件NOT TESTED。

### 最新Owner決定によるPhase 10検証区分（2026-10-16）

Windows Narratorを含むScreen reader実聴をPhase 10のGate・Acceptance・未完了項目・検証予定から削除する。
G01の実聴部分を3F／3Gとも削除し、正式S3-13の現行条件は実Edge100%／200%／390px、長文20件、Keyboard／ARIA／visible focusとする。
Focus、API、Security、Restore、Owner Review機能とその他のS3条件は維持する。SEC01〜20は変更なし。
Step 3F COMPLETEのOwner承認は維持。Step 3Gの正式Acceptanceは今回開始せず全件NOT TESTEDのまま。
実測や監査履歴は保持する。以下の先行決定は現在失効した履歴であり、検証を追加要求するものではない。

### 履歴：先行Owner決定（3FのみNon-blocking、現在は失効）

Screen reader（Windows Narrator）実聴はStep 3Fに限り任意・推奨（Non-blocking）へ変更する。
実施済み範囲はOwner報告に基づくPASS、未実施項目はNOT TESTED（Non-blocking）とし、機械的ARIA検査で代替しない。
Keyboard／Focus／ARIA／390px／実200%／API／Security／Restore／Owner Review機能検証は3F必須のまま。
G01の3F部分にのみ本区分を適用し、Step 3GのSEC01〜20／S3-01〜16の正式Acceptance、S3-13のCoverageは維持する。
過去の実測・STOP記録・未実施記録は当時の履歴として保持する。最新の3F評価は[3F UI Gate](phase10-step3f-ui-gate.md)を参照する。

## 1. 基準と既存実装の根拠

GitHub mainのHEAD一致を確認し、同SHAの正本とTODOを取得した。
元チェックアウト `D:/Git/ai-project-os` はmain、同SHA、cleanを読み取り確認した。
読み取り制限は承認された読み取りで解消し、元mainを変更せずチャットのworkへローカルcloneした。
作業ブランチは `phase10-step3b-preparation`、変更は未コミットで保持する。
基準ツリーにAGENTS.mdと0008は存在しない。

| 根拠ファイル | 確認内容と準備への影響 |
|---|---|
| backend/app/infrastructure/models.py | Taskの正は既存TaskRow。Today表なし。WorkSessionRowはHandoffとResume Pointを別JSONで保持 |
| backend/migrations/versions/0007_work_sessions.py | TEXT IDとUTC時刻、FK RESTRICTの既存規約。新Today表は後工程 |
| backend/app/domain/work_session.py | validate_proposed_actions、validate_handoff、validate_resume_point。5判断、20件、1000文字、64KiB、旧文字列互換 |
| backend/app/application/work_sessions.py | record_handoffはACTIVE限定でJSON全体とSession時刻を更新。新Owner専用Writeに流用しない。AI経路は元提案とOwner fieldsを保護 |
| backend/app/application/resume.py | PENDINGのみを表示。判断済みを返す専用Review DTOが必要。既存Resumeを変更しない |
| backend/tests/conftest.py | autouseでAI_PROJECT_OS_DATA_DIRをtmp_pathへ分離 |
| backend/tests/test_project_read_models.py | Case、固定NOW、clock呼出数、2 Project、SQLite実DB、Readモデル回帰 |
| backend/tests/test_work_session_write_boundary.py | writes fixture、実Session factory、AI偽装拒否、元提案保護、Activity失敗rollback、Backup/Restore |
| backend/tests/test_resume_point_contract.py | 旧形式、UTC正規化、UTF-8境界の基盤 |

Validatorは状態遷移、Client認可、CAS、永続化を検証しない。
既存Validatorは履歴の時刻省略やPENDING履歴を許容し、MODIFIED以外の修正文も単独では拒否しない。
新Writeの厳密入力と既存JSON互換を分け、既存Validatorの成功をOwner操作の成功と扱わない。

## 2. Today Schemaの準備仕様

以下は契約を既存SQLite規約へ具体化した3C用仕様であり、DDLは未作成。
表名候補は `today_task_selections`。命名とindexは3Cで既存repository規約に整合させる。

| 列 | SQLite型 | NULL | 制約と値 |
|---|---|---|---|
| id | TEXT | 不可 | UUID、PK、Backend生成 |
| project_id | TEXT | 不可 | projects.id FK、ON DELETE RESTRICT |
| task_id | TEXT | 不可 | tasks.id FK、ON DELETE RESTRICT |
| plan_date | TEXT | 不可 | 検証済みYYYY-MM-DD、Owner-local日付 |
| timezone | TEXT | 不可 | 検証済みIANA名、初期Asia/Tokyo |
| state | TEXT | 不可 | CHECK SELECTED/DEFERRED/HELD/REMOVED |
| revision | INTEGER | 不可 | 正整数CHECK、初期1、変更時+1 |
| created_at | TEXT | 不可 | UTC timezone付きtimestamp |
| updated_at | TEXT | 不可 | UTC timestamp、no-opで維持 |

UNIQUE(project_id, plan_date, timezone, task_id)を設ける。
Task title、本文、priority、期限、statusは複製しない。
同Project所属、日付、timezone、Task時刻はApplicationで検証する。
上限はProject/date/timezoneごとに全4状態を含む20行。
上限確認とINSERTを同一書込みTransactionで直列化し、独立接続の並行21行目を拒否する。
REMOVEDとTask完了でも枠は回復しない。
Owner判断の専用表は追加せず、既存Handoff JSONの対象Owner fieldsを更新する。

## 3. DTOと検証責務

以下のfield配置は実装準備仕様であり、公開済みDTOではない。
正本がfield名を確定していないRead項目は、意味と上限をここで固定し、3D/3Eで名称を既存serializer規約へ合わせる。

| API | 入力 | 応答に必要な値 |
|---|---|---|
| GET /projects/{p}/today | date、timezone | Project、date、timezone、単一取得時刻snapshot、limit=20、truncated、候補、独立取得した保存行 |
| PUT /projects/{p}/today/{date}/tasks/{t} | timezone、state、expected_revision（未作成0）、Open変更時expected_task_updated_at | 保存後対象、revision、changed、Request ID、mutation時Activity ID |
| GET /projects/{p}/work-sessions/{s}/owner-review | pathのProjectとSession | Session ID/actor/status/目的、全提案最大20、各元proposal/判断/修正文/履歴/判断日時、handoff_revision、取得時刻 |
| POST /projects/{p}/work-sessions/{s}/owner-decisions | action_id、decision、modified_value、expected_handoff_revision | 保存後対象action、handoff_revision、判断日時、changed、Request ID、mutation時Activity ID |

Today行はID、選択state、revision、計画時刻とTaskの現在title/status/priority/due_at/completed_at/参照状態を区別する。
候補はTask IDと理由、BLOCKED、Staleを返し、Frontendで再分類しない。
savedとcandidatesは別取得し、上限外の保存対象を落とさない。
ProjectのPending ApprovalとDecision DraftはSession提案と別区画にし、各情報源の取得時刻を保持する。

Writeは未知Field、actor、proposal、history、decided_at、Session状態のClient指定を422で拒否する。
Todayのexpected_revisionは厳密な整数（boolを除く）。未作成は0、保存済み行のrevisionは正整数、初期1とする。
文字列（"0"/"1"を含む）、小数、bool、NULL、欠落、負数を422で拒否し、型変換しない。
Owner Reviewのhandoff_revisionとexpected_handoff_revisionは保存Handoff文字列に結び付く不透明な非空文字列とする。
整数、小数、bool、NULL、空文字、欠落、公開DTOの形式に合わない値は422で拒否する。形式に合うが現行内容と不一致の値は409 CONFLICT。
形式・長さは3D/3Eで既存serializer規約に合わせて明文化し、クライアントは解析・数値化しない。Todayの整数revisionと混用しない。
未知stateも422で拒否する。
action_idは非空最大64文字の既存規約を維持し、特殊文字をURL pathへ埋め込まない。
MODIFIEDのみ非空最大1000文字の修正文を要求し、他判断への修正文は入力で拒否する準備仕様とする。
修正文の自動trimによる業務値変更を避け、空白のみを拒否する。
古いrevisionの検査は同値no-op判定より先に行う。
no-opはchanged=false、Activity新規なし、revisionと時刻を維持する。

不存在404 NOT_FOUND、入力/所属/破損JSON422 VALIDATION_ERROR、revision/日付/上限409 CONFLICT、状態409 INVALID_STATE。
Securityの401/403/421、400/411/413、Restore遮断と共通Error Envelopeを維持する。
内部障害は内部情報を出さない500。

## 4. 状態遷移の全組合せ

表は所属、日付、revision、Task時刻、入力の検査を通った後の判定。
古いrevisionは同値でも409 CONFLICT。
不正所属と破損JSONは422、不存在は404とし、永続化とActivityを変更しない。

| Today現在 | SELECTED | DEFERRED | HELD | REMOVED |
|---|---|---|---|---|
| 未作成のOpen | 作成、revision1 | 409 INVALID_STATE | 409 INVALID_STATE | 409 INVALID_STATE |
| SELECTEDのOpen | no-op | 変更 | 変更 | 変更 |
| DEFERREDのOpen | 変更 | no-op | 変更 | 変更 |
| HELDのOpen | 変更 | 変更 | no-op | 変更 |
| REMOVEDのOpen | 変更 | 変更 | 変更 | no-op |
| 既存Archive/COMPLETED/CANCELLED行 | 409 INVALID_STATE | 409 INVALID_STATE | 409 INVALID_STATE | REMOVEDへ変更、既にREMOVEDならno-op |
| 未作成Archive/終端 | 409 INVALID_STATE | 409 INVALID_STATE | 409 INVALID_STATE | 409 INVALID_STATE |
| MISSING | 404、停止 | 404、停止 | 404、停止 | 404、停止 |
| 所属不整合 | 422、停止 | 422、停止 | 422、停止 | 422、停止 |

| Owner現在 | PENDINGへのWrite | ACCEPTED | MODIFIED | REJECTED | DEFERRED |
|---|---|---|---|---|---|
| PENDING | 入力422 | 変更 | 修正文付き変更 | 変更 | 変更 |
| DEFERRED | 入力422 | 変更 | 修正文付き変更 | 変更 | no-op |
| ACCEPTED | 入力422 | no-op | 409 INVALID_STATE | 409 INVALID_STATE | 409 INVALID_STATE |
| MODIFIED | 入力422 | 409 INVALID_STATE | 同修正文no-op、異修正文409 INVALID_STATE | 409 INVALID_STATE | 409 INVALID_STATE |
| REJECTED | 入力422 | 409 INVALID_STATE | 409 INVALID_STATE | no-op | 409 INVALID_STATE |

Ownerの表は全4 AI_AGENT Session状態で共通。
OWNER/SYSTEMは422、他Projectは422、action不存在は404。
通常判断のuser_approvedはNULLとし、採用をProtected Write承認に流用しない。

## 5. fixtureと検証ケース

新規の実行テストは純粋ValidatorのみでDBへ触れない。
既存tmp_path fixtureを維持し、将来のServiceテストは実factory/実Transactionを使う。
未実装Serviceの模倣、空assert、一括skipでAcceptanceをPASSにしない。

| fixture | 具体的構成と用途 |
|---|---|
| 固定Clock | 2026-10-15T00:00:00Z、呼出数1。Tokyoの00:00前後、now同値、168時間±1µs、offset同instant、日跨ぎ |
| timezone | Asia/TokyoとAmerica/New_YorkのDST開始2026-03-08/終了2026-11-01、23/25時間、未知名。データ不足時STOP |
| Task | 同Projectと別Project、3 Open/2終端/Archive/MISSING、NULL期限、全tie-break同値、候補20/21と上限外高優先、保存対象候補外 |
| Session | Caseを再利用する設計。AI_AGENTの4状態、OWNER/SYSTEM、別Project、古いSessionと最新Session |
| Handoff | 特殊文字ID、他action、Next Action、全6リスト、旧Resume文字列/時刻省略/offset、保存原文とdeepcopy、対象外参照MISSING、破損JSON |
| 境界 | 修正文空白/1000/1001文字、各提案20/21、履歴20/21、正規化JSONと保存後JSONそれぞれ65,536/65,537 UTF-8 bytes |
| 競合 | file-backed SQLiteの独立接続2つ、barrierで順序固定。Owner/OwnerとAI/Ownerを両順序で実行し、busy/snapshot競合も確認 |
| 監査失敗 | 既存Activity失敗fixture方針を再利用し、実flush失敗でJSON/行とActivityの同時rollbackを確認 |

| ケース | 事前状態、操作、期待と不変条件 | Acceptance | 工程 |
|---|---|---|---|
| T01 日付と候補 | 固定now、期限の各境界とDST。4区分排他、priority ASC/NULL後方/全tie-break、SQL LIMIT21、最大20とtruncated、保存行独立 | S3-01/02 | 3C/3D |
| T02 永続化と枠 | 未作成0→SELECTED1、重複、REMOVED含む20行。21件目と並行追加は409、再起動後同じID参照、自動繰越なし | S3-03 | 3C/3D |
| T03 Today遷移 | 表の全組合せを実Serviceで実行。Task本文/期限/priority/status/completed_at不変、現行no-opの監査0、古いrevisionは409 | S3-04/09 | 3D |
| T04 完了と再開 | 対象IDで既存Task画面へ移動し完了/再開。Todayに実status/completed_at、計画日と完了日を混同しない | S3-05 | 3F/3G |
| O01 判断と境界 | Owner表の全組合せ、修正文と履歴、保存後bytesの境界。失敗で履歴切捨てなし、元proposal不変 | S3-06 | 3B部分/3D |
| O02 副作用と所属 | 全Session状態とactor/Project/action、特殊ID、偽装入力。Task/AI/Approval/Decision副作用0、Next Action参照専用 | S3-07/08 | 3D/3E |
| O03 部分更新 | 旧形式を含むHandoff。対象Owner fieldsのみ変更し、対象外action/全業務値/Resume Point、Session全時刻/status/operation_id保持 | S3-08/14 | 3D |
| O04 CASと監査 | 独立接続の両順序、古いAI Handoff、同値再送、Activity失敗。更新消失なし、変更1回に監査1件、no-op0件 | S3-09 | 3D |
| H01 認可 | 実HTTPでBearer/Host/Originなしを含む既存policy、Restore lease/旧Token、Request ID、400/411/413。MCP23/AI8集合完全一致 | S3-10 | 3E/3G |
| U01 世代と表示 | Project/route/同route復帰/再取得/Restoreの旧Read/Write成功/失敗/focus、日跨ぎ、未保存入力、通信断後GET照合 | S3-09/11/12 | 3F |
| U02 エラーと空状態 | 全空状態、保留/全判断済み、各HTTPエラー、上限/破損/結果不明。入力保持、内部情報非表示 | S3-12 | 3E/3F |
| G01 UI回帰 | 実Edge100%/200%/390px、長文20、Keyboard/ARIA/focusを3F／3Gで検証。既存全画面、Read DTO/分類/順序/重複/上限/GET-only維持 | S3-13/14 | 3F/3G |
| G02 DBと復元 | empty→0008、0007→0008、旧新Backup Restore、FK/integrity、Todayと判断JSON復元 | S3-15 | 3C/3G |
| G03 Owner評価 | Ownerが30秒で対象/理由/Blocked/判断待ち/再開地点を識別し、採用と実行/Decision確定を区別 | S3-16 | 3G |

### 5.1 権限の保証範囲と共通assert

以下は未実装の新経路を3D/3E/3Gで検証する計画であり、3Bでは全件NOT TESTED。
対象Sessionのactor_type=AI_AGENTは判断対象の条件であり、呼出者がOwnerである証明ではない。
認証済みOwner HTTP経路だけがToday更新とOwner判断を行い、actor=OWNERと判断時刻はBackendで決める。
AI_AGENTのApplication経路とMCP HandlerはOwner Direct Actionへ昇格できず、Owner承認済みという本文・引数を信用しない。
既存ローカルBearer資格情報を持つ任意プロセスとOwner本人を識別する新認証は追加しない。
Owner限定は既存Owner HTTP経路とAI/MCP経路の分離を意味する。本人・プロセス識別が必要なら別設計承認であり、この計画で保証したとしない。

各拒否ケースは操作前後に両Projectの業務DB値を比較する。
Today行、Handoff/Resume Point、Session全時刻/status/operation_id、Task、Approval、Decisionが不変で、Activity件数・内容も不変であることをassertする。
エラーは共通EnvelopeとRequest IDだけの安全な案内とし、別Projectのtitle/proposal/修正文/history、Secret、Token、SQL、内部Path、生JSONを返さない。
Restore試験はRestore自体の正当なDB切替と、拒否された要求による変更を分ける。停止したRestore境界で前後比較し、要求由来のDML/Activityがないことをassertする。
認証ケースは他の入力・Host・Restore状態を正常にして単独検証し、複数不正時のHTTP優先順は既存middleware順を維持する。

| ID | 条件・操作 | 期待結果と追加assert | Acceptance | 工程 |
|---|---|---|---|---|
| SEC01 | 正常Bearer/Host/Origin、同Project、現行revisionでOwner HTTP PUT/POST | 契約の許可遷移だけ成功。変更対象のみ保存、OWNER Activity1件、user_approved=NULL。AI_AGENT対象Sessionの全4状態で判断可能 | S3-07/08/10 | 3D/3E/3G |
| SEC02 | Owner HTTP入力にactor/actor_type/user_approved/proposal/history/decision_history/decided_at/Session状態を各々追加 | 未知Fieldとして422 VALIDATION_ERROR。Client指定のOwner権限・時刻を採用せず共通拒否assert | S3-08/10 | 3D/3E |
| SEC03 | AI_AGENT経路で新提案にACCEPTED/修正文/履歴を指定、既存Owner fieldsを変更、本文でOwner承認済みと主張 | 既存AI WriteのValidationError（HTTP adapterがあれば既存422）で拒否。新PENDING提案は既存許可範囲を維持。拒否後共通assert | S3-07/08/10 | 3D/3G |
| SEC04 | MCPのTool一覧、AI Action一覧、未登録のToday Write/Owner判断名への呼出、既存Toolへ権限偽装引数 | 23 Tool/8 AI Actionの名称集合が基準と完全一致。未登録呼出はisError=true／ok=false／TOOL_NOT_FOUND（固定message、recoverable=true）、contentとstructuredContentの同一エラー、Bodyと_metaの同一request_idを返す。名前・引数・内部例外は反射しない。偽装引数は既存schema拒否。HandlerからOwner Direct Actionに接続しないことを確認し共通拒否assert | S3-10 | 3E/3G |
| SEC05 | 新4 APIのBearer欠落 | 401 UNAUTHORIZED、共通拒否assert | S3-10 | 3E/3G |
| SEC06 | 新4 APIのBearer不正・形式不正 | 401 UNAUTHORIZED、共通拒否assert。資格情報はログ・出力へ出さない | S3-10 | 3E/3G |
| SEC07 | 新4 APIのHost不正 | 421 INVALID_HOST、共通拒否assert | S3-10 | 3E/3G |
| SEC08 | 新PUT/POSTのOrigin不正 | 403 INVALID_ORIGIN、共通拒否assert | S3-10 | 3E/3G |
| SEC09 | 新PUT/POSTのOrigin欠落・正しいOrigin | 他条件正常なら契約どおり成功。Originなしを許容する既存policyを維持。GETにはWrite用Origin拒否を追加せず、GET認証・Hostは必須 | S3-10 | 3E/3G |
| SEC10 | Restore実行中/busy、recovery markerあり、Restore後の旧process generationでrestart required | 新GET/PUT/POSTはlease取得時409 CONFLICT、要求由来のDML/Activityなし。既存leaseが解放されるまでRestoreが待つことも確認 | S3-10/15 | 3E/3G |
| SEC11 | 再起動完了後、Restore遮断解除済みの新processへ旧Bearer TokenでGET/PUT/POST | 401 UNAUTHORIZED、共通拒否assert。新Tokenは通常契約へ戻る。遮断中の旧Tokenはmiddleware順による409/401を既存回帰と照合し、成功しないことを確認 | S3-10/15 | 3E/3G |
| SEC12 | JSON Length不正/欠落/過大をそれぞれ単独送信 | 400 INVALID_CONTENT_LENGTH/411 LENGTH_REQUIRED/413 REQUEST_TOO_LARGE、共通拒否assertとRequest ID | S3-10/12 | 3E/3G |
| SEC13 | Today GETに別ProjectのTaskを候補・保存fixtureへ混入、PUTのTask IDを別Projectの実在IDにする | Readは候補から除外、保存行の所属不整合は422で停止。PUTは422 VALIDATION_ERROR。別Project値非公開、共通拒否assert。別Project自身の正規URLをOwnerが使うことは禁止しない | S3-08/10/14 | 3D/3E/3G |
| SEC14 | Project Aのowner-review GET/owner-decisions POSTにProject BのSessionを指定 | 422 VALIDATION_ERROR、別Project内容非公開、共通拒否assert。OWNER/SYSTEM対象Sessionも422 | S3-08/10 | 3D/3E/3G |
| SEC15 | A/BのSessionに同じaction_idを置き、A対象で判断。Bだけに存在するaction_idも指定 | 同名IDはAのSession内だけで解決しB不変。BだけのIDは404 NOT_FOUND。Review GETは対象Sessionの提案だけ返す。別Project値非公開・拒否時共通assert | S3-08/10 | 3D/3E/3G |
| SEC16 | Today整数revisionのbool/文字列/小数/負数/NULL/欠落、Handoff文字列revisionの整数/bool/小数/空/NULL/欠落/不正形式 | 各々422、暗黙変換なし。未作成Todayの整数0だけ作成条件として許可。古い有効revisionは同値でも409、共通拒否assert | S3-09/12 | 3D/3E |
| SEC17 | Owner判断ACCEPTEDを保存し、既存Approval/Decision/TaskとAI実行を観測 | 判断以外の副作用ゼロ。ApprovalはPENDING、DecisionはDRAFT、Task不変、AI/shell実行なし。通常判断のuser_approved=NULL、Next Action参照専用 | S3-07/08 | 3D/3E/3G |
| SEC18 | AI/MCPからDecision ACTIVE化・Supersede等のProtected Operationを直接要求、判断ACCEPTEDを承認根拠に利用 | Approval迂回不可。直接要求の拒否は対象Decision/Approval不変。既存Approval経路の許可/拒否、payload fingerprint不一致でCONFLICTEDとなる既存動作、Owner Direct Actionの明示操作を別ケースで回帰。判断ACCEPTEDで権限昇格しない | S3-07/10/14 | 3E/3G |
| SEC19 | Dashboard/Resumeおよび新Today/ReviewのGETを通常・空・繰返し条件で実行 | 業務DB/Activity/Session全時刻/revision不変、DMLなし。既存DTO/分類/順序/上限/Session選択不変。UIからDashboard/Resume取得にWriteを発生させない | S3-14 | 3D/3E/3F/3G |
| SEC20 | Owner/Owner、AI/Ownerを独立接続で両順序実行、現行同値再送、Activity flush失敗 | CAS条件付き更新、更新消失なし。古いrevision同値409、no-opはrevision/Activity/Session時刻不変。変更と監査は同一transaction、監査失敗時全rollback | S3-09/14 | 3D/3G |

SEC18の拒否コードと各Protected Operationの対象は既存Approval/Decision契約のテストへ対応付け、独自の権限・HTTP規則を追加しない。
既存ServiceやMCPの正常なAI監査を一律禁止せず、拒否されたOwner権限偽装要求に由来する変更・監査追加がないことを比較する。

## 6. 3Bの実行範囲と後工程

`test_phase10_contract_baseline.py` は既存Validatorの25ケースを実行する。
5判断の形状、特殊IDと重複、提案20/21、履歴20/21、MODIFIED空白/1000/1001、未知Field/不正時刻、UTC正規化、旧Resume補完、正規化JSONのbyte境界と入力不変を対象とする。
S3-06/08/14の材料の一部を固定するが、機能AcceptanceはPASSに変更しない。

正規化JSONの65,536 bytes成功でも、既存Applicationのdefault separatorsによる保存は同上限を超えうる。
3Dでは実際に保存する文字列のUTF-8サイズを独立に検査し、超過時rollbackを実証する。
Validatorの戻り値はResume補完と時刻正規化を含むため、全体置換せず対象外業務値の不変を独立検証する。

| 工程 | 必須検証と現在状態 |
|---|---|
| 3B | 契約対応、既存Validator回帰、関連既存テスト、静的検査、3ファイル限定。実測は次節 |
| 3C | 0008とToday repository、empty/upgrade/FK/UNIQUE/CHECK/上限競合。未実施、別承認 |
| 3D | 実Serviceで遷移/CAS/no-op/rollback/部分更新/時刻/副作用。未実施、別承認 |
| 3E | HTTP入力/認可/Restore/共通エラー/MCP非公開。未実施、別承認 |
| 3F | UI旧応答/focus/入力保持/結果不明/日跨ぎ。未実施、別承認 |
| 3G | 全回帰、実API/UI、Backup/Restore、Accessibility、Owner評価と部分Gate。未実施、別承認 |

## 7. 隔離環境と初回準備の実測記録

チャットworkの `step3b-venv` にPython 3.12.0のvenvを作成した。
既存backend/.venv/Lib/site-packagesを.pthで読み取り利用し、依存の追加/更新はしない。
依存は共有読み取りであり、完全に独立した依存インストールの環境ではない。
実装は隔離cloneのbackendをPYTHONPATHに固定する。
PYTHONDONTWRITEBYTECODE=1、キャッシュ無効、basetempとAI_PROJECT_OS_DATA_DIRをチャットworkに分離する。
既存autouse fixtureは各テストのデータをtmp_pathへ上書き分離する。

backendを作業ディレクトリとし、Pythonは `../../step3b-venv/Scripts/python.exe` を使用する。

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:AI_PROJECT_OS_DATA_DIR = Join-Path (Get-Location).Path '..\..\step3b-data'
& '..\..\step3b-venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider tests\test_phase10_contract_baseline.py --basetemp=..\..\step3b-tmp-baseline
& '..\..\step3b-venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider tests\test_work_sessions.py tests\test_resume_point_contract.py tests\test_work_session_write_boundary.py tests\test_project_read_models.py --basetemp=..\..\step3b-tmp-related
& '..\..\step3b-venv\Scripts\python.exe' -m ruff check .
```

新規テスト：25 passed in 0.14s、exit 0。
最終再実行：25 passed in 0.10s、exit 0（65,537 bytesを独立に計測するassert追加後）。
関連既存テスト：181 passed, 4 warnings in 32.54s、exit 0。
警告4件は既存Alembic configのpath_separator未設定に関するDeprecationWarning。
backend全体の `ruff check .`：All checks passed、exit 0。
最終Ruff再実行もPASS、新規テストの `ruff format --check` は1 file already formatted。
`git diff --check` はexit 0、変更対象は承認済み3ファイルのみ（新規2、本TODO1）。
終了時もGitHub mainと元チェックアウトmainは基準SHA一致、元チェックアウトはclean。
全backend/Frontend suite、実画面、0008、将来Service、Acceptanceは未実施。
関連既存テスト内の既存0007までの隔離DBとBackup/Restore検証は、0008の作成/実行とは区別する。

### 指摘修正後の検証記録（2026-10-15）

今回変更したリポジトリファイルは本計画とTODOのみ。新規Validatorテストは初回提出から変更なし。
既存隔離cloneとstep3b-venvを再利用し、依存の追加・更新は行わない。
以下は隔離backendを作業ディレクトリとした今回の実行コマンド。第7節と同じ共有読み取り依存の限界がある。

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:AI_PROJECT_OS_DATA_DIR = 'C:\Users\yuuic\Documents\Codex\2026-10-15\referenced-chatgpt-conversation-this-is-an-6\work\step3b-revision-data'
& '..\..\step3b-venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider tests/test_phase10_contract_baseline.py --basetemp=C:\Users\yuuic\Documents\Codex\2026-10-15\referenced-chatgpt-conversation-this-is-an-6\work\step3b-revision-baseline
& '..\..\step3b-venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider tests/test_work_sessions.py tests/test_resume_point_contract.py tests/test_work_session_write_boundary.py tests/test_project_read_models.py --basetemp=C:\Users\yuuic\Documents\Codex\2026-10-15\referenced-chatgpt-conversation-this-is-an-6\work\step3b-revision-related
& '..\..\step3b-venv\Scripts\python.exe' -m ruff check .
& '..\..\step3b-venv\Scripts\python.exe' -m ruff format --check tests/test_phase10_contract_baseline.py
```

| 今回の実測 | 結果 |
|---|---|
| 既存Validator回帰 | 25 passed in 0.11s |
| 関連既存4ファイル | 181 passed, 4 warnings in 31.97s |
| Ruff check | All checks passed |
| Ruff format check | 1 file already formatted |

警告は初回と同じ既存Alembic path_separatorのDeprecationWarning。
これらは既存処理だけの検証であり、SEC01〜20、新HTTP/Service、0008、S3-01〜16をPASSにしない。
文書の最終差分、パッチ逆適用check、ZIP/検証計画コピー一致は提出時に確認し、最終報告へ結果を記載する。
修正後成果物は今回チャットのoutputsへ保存し、初回提出outputsは比較用に保持する。
Step 3B最終完了とGitHub反映はOwnerの別承認待ち。

## 8. STOP条件と判定

main HEAD不一致、正本取得不能、0008使用済み、契約矛盾、承認外変更が必要な場合はSTOPする。
後工程ではtimezone不足、破損JSON/所属不整合、対象外変更、更新消失、21行目保存、MCP Owner Write到達、Step 2回帰、必須Restore/Accessibility失敗をSTOPとする。
既存データの補正/削除/復元、履歴切捨て、依存追加を無断で行わない。
Step 3B再レビュー候補：GO。最終完了とGitHub反映はOwnerの別承認待ち。
最終差分と成果物コピーはチャットoutputsへ保存する。
3C以降の実装開始は別承認待ちであり、Step 3/Phase 10 COMPLETEとはしない。


## 9. 最終レビューと現在状態（2026-10-15）

Ownerの明示承認に基づき最終レビューPASS、Step 3BのみCOMPLETE。第1〜8節の承認範囲・未コミット・反映待ちの記載は各準備時点の履歴とする。今回の承認は許可済み3ファイルのcommitとGitHub main反映まで。
今回再実行はValidator25件と関連既存181件の計206 PASS、27.43s、既存警告4件。Ruff check/formatとgit diff --checkはPASS。修正版ZIP/計画コピー一致、提出パッチ逆適用checkもPASS。
SEC01〜20とS3-01〜16は全件NOT TESTED。Production Code、0008、3C以降の実装、Deployは実施しない。Step 3とPhase 10全体は未完了。

## Step 3C 隔離実装の停止記録（2026-10-15）

判定：STOP。Step 3Cは未完了。Owner承認内の未コミット実装を隔離cloneへ保持する。
開始時・停止時のGitHub main、およびclone HEADは ad0e13b8a050247568c6d032fdf26ed00ea852d7。
ブランチ：phase10-step3c-implementation。Windowsローカルチェックアウトにはアクセスしていない。
0008、TodayTaskSelectionRow、Today Repository、専用Read/Write UoW、テストを追加したが、動作合格は未確認。

実行環境：Python 3.12.0、既存グローバルsite-packages、依存追加/更新なし。
PYTHONPATHは隔離clone/backend、PYTHONDONTWRITEBYTECODE=1、AI_PROJECT_OS_DATA_DIRとbasetempはchat/work内。
既存autouse fixtureで各テストのデータをtmp_pathへ分離する。

実行コマンド（隔離clone/backend）：
```powershell
python -m ruff format app/infrastructure/today.py app/infrastructure/models.py migrations/versions/0008_today_task_selections.py tests/test_migration_0008.py tests/test_today_repository.py tests/test_today_backup_restore.py tests/test_migration_0007.py tests/test_restore_core.py
python -m pytest -q -x -p no:cacheprovider tests/test_migration_0008.py tests/test_today_repository.py tests/test_today_backup_restore.py tests/test_migration_0007.py tests/test_restore_core.py --basetemp=..\..\step3c-tmp-targeted
```
format：6 files reformatted、2 files left unchanged、exit 0。
pytest：1 failed、1 warning、2.11s、exit 1。-xにより最初の失敗で停止。
empty→0008のFK反映検査でSQLAlchemy InspectorのoptionsにondeleteがなくKeyError。
FK制約不備かInspector検査方法の問題かは未確定。修正・再実行はしていない。
独立接続競合、rollback、Project分離、候補順序/完全tie-break、UTC/DST、旧新Backup/Restore、既存全回帰はNOT TESTED。
Ruff lint/check、全体format checkはNOT TESTED。git diff --check：停止記録を含む差分でPASS（exit 0）。
SEC01〜20、S3-01〜16は全件NOT TESTED。Step 3/Phase 10 COMPLETEではない。
実データMigration、3D以降、commit/push、Merge、Deployは未実施。
停止理由：承認時の検証失敗STOP条件。再開にはFK検査の切り分け・修正と残検証が必要。

## Step 3C 最小修正・再検証 2026-10-15 — STOP

前回ブランチphase10-step3c-implementationと未コミット10ファイルを保持。開始時に前回ZIP10ファイルとのバイト一致を確認。
開始・終了時のGitHub mainとclone HEADはad0e13b8a050247568c6d032fdf26ed00ea852d7。
Design ContractはHEADと一致。3B計画とTODOの既存差分は前回停止記録のみと照合。

原因はテスト前提：SQLAlchemy 2.0.51 / SQLite 3.42.0でinline REFERENCESのInspector optionsが空。
実sqlite_master DDLとPRAGMA foreign_key_listでは両FKがRESTRICT。
使用中SQLiteDialect.get_foreign_keysのソースでinline制約のoptionsを解析しないことも確認。
Migration・製品コードは今回変更しない。
今回の変更：
- test_migration_0008.py：Inspector参照先、PRAGMAのFK2本・参照先・on_delete=RESTRICT、実DDL、foreign_keys=ONを厳密照合。既存参照先削除拒否試験を維持。
- test_today_backup_restore.py：0007 BackupはVALID_REQUIRES_MIGRATION、0008はVALIDへ期待値を修正（正本計画準拠）。
- test_today_repository.py：競合の両実行順、先行rollback、busy、UPDATE後例外・flush失敗rollbackを追加。
- TODOと3B計画に本記録を追記。前回記録は履歴として保持。

実測：
- 修正前単独再現：1 failed、1 warning、1.41s。
- FK修正後単独：1 passed、1 warning、0.78s。
- 初回対象再実行：18 passed、1 failed、19 warnings、4.50s（0007 Backup期待値）。
- 追加Repository検証：12 passed、10 warnings、1.60s。
- 最終対象5ファイル：62 passed、167 warnings、24.03s。
  empty/0007→0008、DB制約/RESTRICT、Repository、並行21件目、rollback、UTC/DST、旧新Backup/Restore、既存0007/Restore試験。
- Backend全体回帰（-x）：88 passed、1 failed、5 warnings、19.29s。
  tests/test_migration_0005.py:115がhead更新後に0007を期待し、実0008と不一致。
  承認10ファイルの範囲外なので未変更、STOP。全体回帰PASSではない。
- Ruff check：PASS。format --check：130 files already formatted。git diff --check：PASS。
- sandbox内の対象/全回帰2実行は出力停止により中断（exit 1、集計なし）。PASSに数えずsandbox外で再実行。
- 警告はAlembic path_separator未設定のDeprecationWarning。

残課題：test_migration_0005.pyの期待値修正は範囲追加の承認が必要。その後全体回帰再実行。
全tie-break/マイクロ秒、同一自然キーの独立接続競合、MISSING/所属不整合の保存読取など、計画全ケースの網羅は未完了。
SEC01〜20、S3-01〜16は全件NOT TESTED。Step 3C、Step 3、Phase 10は未完了。
D:\Git\ai-project-osアクセス、実データMigration、3D以降、承認外編集、依存追加、commit/push、Merge、Deployは未実施。

## Step 3C 再開・完了検証（2026-10-15）

判定：Step 3C範囲 GO。隔離clone HEAD/branchとGitHub mainはad0e13b8a050247568c6d032fdf26ed00ea852d7 / phase10-step3c-implementation。
開始時の未コミット15ファイルは前回manifestと全件SHA-256一致。既存差分を保持。
jsdomは既存package.json/lockfileに宣言済みで、npm ci --ignore-scripts --no-audit --no-fundにより隔離frontendへ39 packagesを復元。宣言・lockfile無変更、node_modulesは既存ignore対象。
製品コード・Migrationの追加変更なし。承認済みtest_today_repository.pyへ全tie-break、µs/当日終端、SQL LIMIT21と上限外高優先Task、同一自然キー独立接続競合、MISSING/所属不整合保存参照の5ケースを追加。
Backend全体回帰：501 passed、466 warnings、190.54秒、exit 0。
全体回帰のcollection後に追加した5ケースは対象5ファイルで独立実行し、最終対象は67 passed、172 warnings、28.69秒、exit 0。既存62件も再検証。製品コードは両実行で同一。
Frontend全体：42 pass、fail/skip/cancel 0、4249.8708ms、exit 0。実ブラウザE2Eは未実行。
Ruff check/formatとgit diff --check：PASS。警告は既存Alembic path_separator未設定。
empty/0007→0008、DB制約、20行上限、独立接続21件目/両順序/rollback、Project分離、候補SQL/UTC/DST、旧新Backup/Restoreと全体回帰を確認。
本記録以前のSTOPとNOT TESTEDは当時の履歴。本記録でStep 3C対象のみ更新する。
SEC01〜20/S3-01〜16は全件NOT TESTED。Service/HTTP/UI/認可の新機能Acceptanceは後工程であり、Step 3/Phase 10全体は未完了。
D:\Git\ai-project-osアクセス、実データMigration、Step3D以降の実装、新規依存追加・lockfile変更、commit/push、Merge、Deployは未実施。差分は未コミット15ファイルで保持する。
成果物：本チャットoutputsの報告・実測log/XML・patch・15ファイルZIP・SHA-256 manifest。


## Step 3C 最終レビュー・完了（2026-10-15）

**Step 3C COMPLETE / GO。** Ownerは最終レビュー、発見不具合の最小修正、全条件PASS時のGitHub main反映まで明示承認済み。
基準SHA：ad0e13b8a050247568c6d032fdf26ed00ea852d7。隔離branch：phase10-step3c-implementation。開始時にmain/HEAD一致、15ファイルの前回manifest/ZIP/patch一致を確認。

独立検証で候補の不正due_at/created_atが共通SQL変換によりNULL扱いされ、計画の停止条件を満たさない不具合を再現（3 PASS/2 FAIL）。Ownerの継続修正指示後、Today Repositoryで同じsnapshotの候補母集団にEXISTS検査を追加し、並べ替えとLIMIT21より前にValidationErrorで停止するよう修正した。共通read_time.py・既存Dashboard/Resumeは無変更。
上限外の不正時刻、timezoneなし時刻、実在しない日付、他Project/Archive/終端の除外を18ケース追加。修正前の独立テストは変更せず5 PASSとなった。
初回の独立検証にはdefault値の引用符表記とWITHOUT ROWID表に関する検証スクリプト側の2失敗もあったが、意味同値の正規化と全行比較へ修正して製品問題と切り分けた。Migration/Metadata実体の不一致はない。

最終実測：
- Backend全体：524 passed, 489 warnings in 155.19s (0:02:35)、exit 0。対象5ファイル85 PASSをこの全体実行に含む（別加算しない）。
- 独立検証：5 PASS、6 warnings、1.41秒、exit 0。実Migration/Metadata、PK/NOT NULL、全表読取不変性、不正時刻停止。
- Frontend全体：42 PASS、fail/skip/cancel 0、4399.3599ms、exit 0。frontendのコード・依存宣言・lockfileは基準SHAと同一。
- Ruff check/format：PASS（130 files already formatted）。git diff --check：PASS。
- empty/0007→0008、DB制約、REMOVED含む20行上限、独立接続21件目/両順序/先行rollback、条件付きUPDATE、Project分離、SQL完全順序/LIMIT21、UTC/DST、旧新Backup/Restoreを確認。

差分は既存15ファイルの範囲内。最終レビューで更新したコードはtoday.pyとtest_today_repository.pyのみ。既存Migration履歴、共通時刻処理、Service/API/MCP、既存Frontend、依存は変更しない。
候補20件/truncated、入力・業務状態遷移・Task更新時刻・revision/no-op判断・Activity原子性は3D、Owner認可/HTTPは3Eの責務として保持。Repositoryの条件付きUPDATEをService/HTTP Acceptanceの合格とは扱わない。
SEC01〜20およびS3-01〜16は全件NOT TESTED。実ブラウザ/Accessibility/Owner評価は未実施。Step 3全体・Phase 10全体は未完了。
実データMigration、Step3D以降の実装、Deployは実施しない。先行する未着手・STOP・未コミット保持・反映未承認の各記載は当時の履歴であり、本節をStep3Cの現在状態とする。
本節はcommit直前の完了記録で、push成功自体を先取りしない。反映Commit、remote SHA、push後cleanの実測は提出する最終報告に記録する。


## Step 3D Application Service 完了検証（2026-10-15）

判定：Step 3D範囲 GO。基準main/隔離clone HEAD：bb1de6f8c17b2d3c88f5b89d8780785a94489e4d。branch：phase10-step3d。
Owner確定6判断に従い、TodayService.read/write、OwnerReviewService.read/decide、厳密入力、revision/no-op、原文Handoff CAS、Activity原子性を実装。
全Handoff writerを列挙し、record_handoffとrecord_ai_action(HANDOFF)の両経路をロック後検証・Owner履歴保護・保存UTF-8上限検査で保護。初期Session生成はHandoffなし。
Todayは既存3C UoW/Repositoryを利用し、Migration/Metadata/Repository/DB leaseの既存実装は変更しない。
Owner判断はhandoff_jsonのみ条件付きUPDATE。Session全時刻/status/operation_id/resume_point_json、他actionと対象外JSON値を保持。
Backend全体：692 passed, 489 warnings in 210.49s (0:03:30)。新規Service 168件を全体に含む。別実行168 PASSを重複加算しない。
Frontend全体：42 PASS、fail/skip/cancel 0、5649.4402ms。既存lockfileどおり39 packages復元、依存宣言・lockfile無変更。
Ruff check/format（135 files）とgit diff --check：PASS。
初回新規テスト4失敗は終端Session完了時刻と正規化サイズを含まないfixtureが原因。fixtureを契約どおり修正し、制約・assert・上限検査を維持。追加テストのimport不足も修正。
sandbox内Backend全体は最初のAPI試験で進行せず中断、exit1・集計なし。sandbox外で同一隔離cloneと別一時DBを使って再実行し上記結果。中断をPASS扱いしない。
新Migration/依存/lockfile/認証境界変更、実データ操作、対象外Production Code変更なし。既存テストの削除/skip/弱体化なし。
差分は未コミットで保持。commit/push、Merge、Deployは禁止に従い未実施。
3E HTTP/Owner認証ルーティング、3F UI、3G機能Acceptance、MCP公開変更は未実施。
SEC01〜20/S3-01〜16は全件NOT TESTED。既存回帰PASSを新機能Acceptance PASSへ置き換えない。Step 3/Phase 10全体は未完了。
初回全体683 PASS/9 FAILは、PYTHONPATH不足によるsubprocess7件と旧Owner fixture2件が原因。参照パスを明示し、既存2テストのfixtureだけ実Owner Serviceへ変更して全回帰を再実行。元assertと拒否検査を維持。
詳細実測・変更一覧は今回outputs/phase10-step3d-report.md、log/XML/patch/ZIP/manifestへ記録。


## Step 3D 最終独立レビュー・完了（2026-10-15）

**Step 3D COMPLETE / GO。** Ownerは最終レビュー、承認済み範囲の修正、全条件PASS時のGitHub mainへのcommit/pushを今回明示承認した。
開始時のGitHub mainと隔離clone HEADはbb1de6f8c17b2d3c88f5b89d8780785a94489e4d、branchはphase10-step3d。未コミット10ファイルを前回manifest/ZIP/patchと全件照合し一致、追加変更混入なし。
正本Design Contract/3B計画/TODO、3C Repository/Migration、全Handoff writer、Activity、Validator/Read Model、Approval/Decision/MCP/DB leaseとテストを実装差分からレビューした。
独立6ケースは修正前1 PASS/5 FAIL。既存Validatorが許容するproposed_actions:nullでTypeErrorになる互換性不具合と、未知DB障害がSQL/内部情報付き例外のままService外へ出る不具合を再現した。
前者は既存Validatorの意味に従い、読取り時だけ空提案として扱う。保存原文のnullは読取りや拒否時に変更しない。従来/AI writerの既存raw比較も同じ扱いにした。
後者は既知SQLite BUSY/RECOVERY/SNAPSHOT/TIMEOUTだけConflictError、それ以外のSQLAlchemy障害は安全なInternalErrorへ変換。Readにも適用し、再送なし。HTTP/認証/MCPの公開境界は変更しない。
回帰12ケースを承認済みtest_phase10_services.pyへ追加。既存未知DB障害の期待を安全なInternalErrorへ厳密化し、秘密文字列非公開のassertを追加。テスト削除/skip/弱体化なし。
最終Backend全体：704 passed, 489 warnings in 197.96s (0:03:17)、fail/error/skip=0。Service180件を含み重複加算しない。
独立6件を含む対象再実行：186 PASS、34.61秒。Frontend全体：42 PASS、fail/skip/cancel=0、4536.2038ms。
Ruff check/format（135 files）とdiff --check、最終10ファイル/ZIP/SHA-256/patchの整合性検査：PASS。
全Handoff writerでOwner判断/原proposal保持、原文CAS、Session保護列/対象外値不変、Activity原子性、独立接続の両順序、DB leaseを確認した。
新Migration/0008変更/依存/lockfile/範囲外Production Code変更はない。Frontend/Router/MCP公開/Approval/Decision/旧Read Model/DB leaseは基準SHAと同一。
本節はcommit直前の完了記録。push成功を先取りせず、反映Commit/remote SHA/内容一致/cleanは今回outputs/phase10-step3d-final-review-report.mdへ実測で記録する。
過去の未コミット保持/反映禁止/Step3D未着手は当時の履歴であり、今回承認と本節をStep3Dの現在状態とする。
SEC01〜20/S3-01〜16は全件NOT TESTED。Step3E以降、実データMigration、Deployは未実施、別承認。Step3/Phase10全体は未完了。


## Step 3E HTTP APIとSecurityの完了検証（2026-10-16）

**Step 3E COMPLETE / GO（HTTPと承認済みSecurity修正の範囲）。**
基準mainと隔離clone HEADは61150d359937aeb231fb9535a37963576755035b。
branchはphase10-step3e-http-security。
開始時と完了前のremote mainを照合し、基準SHAと一致した。
D:\Git\ai-project-osは使用していない。

Today GET/PUT、Owner Review GET、Owner Decisions POSTの4 APIを既存Serviceへ接続した。
成功とno-opは200、GET date必須、未知queryと重複queryは422とする。
厳密DTO、nullと欠落、Task時刻、revision、opaque Handoff CASを維持する。
入力と未知例外の秘匿処理は新APIに限定する。
Service、Repository、既存認証policy、MCP公開集合は変更していない。

先行試験でContent-Length過少申告、負数、Request ID不正値を再現し、Ownerから共通Middlewareの最小修正承認を得た。
実受信bytesの事前上限検査、Lengthの厳密検証と実長照合、不正Request IDの安全なUUID置換を実装した。
正規multipartの既存例外を維持し、JSON parameterへのmultipart文字列偽装は例外としない。
Bearer、Host、Origin policyと1 MiB上限を維持する。
実HTTPパーサーはLengthで要求を区切るため、過少申告時にASGIが受信していない余剰bytesまで同一要求とみなす保証はしない。
前回のauto指定試験はhttptoolsであり、Length:1から下流へ渡る本文は1 byteだった。
前回のh11表記は今回の最終独立レビューで訂正した。

実測Backend全体：865 passed、fail/error/skip=0、181.378秒。
新HTTP API 143件とSecurity 18件を含む（別加算しない）。
Frontend全体：42 PASS、fail/skip/cancel=0、4339.7574ms。
Ruff check、format --check（139 files）、git diff --checkはPASS。
既存MCP 23 ToolとAI 8 Actionを名称集合で検証し、新Owner操作は公開していない。
実Service HTTP、実HTTPサーバー4 API、攻撃入力、独立SQLite接続競合、20行上限、Activity flush/commit rollback、HTTP/DB lease、Restore marker/世代拒否、別プロセス旧Token拒否を確認した。
最終レビューで深いJSONが共通Envelopeを返さない不具合を再現（5 PASS/1 FAIL）し、新API内で修正後6 PASS、最終全体回帰で再確認した。

変更は上記APIとMiddleware、対応3テストと3文書の計11ファイル。
Migration、依存宣言、lockfile、Service、Repository、Frontend、MCP公開に差分なし。
commit/push/Merge/Deployは禁止どおり未実施で、隔離ブランチに未コミット差分を保持する。
SEC01〜20/S3-01〜16は全件NOT TESTED。
3F UI、3G Final Gate、実データMigration、Deployは未実施。
Step 3全体とPhase 10全体は未完了。
過去のSTOP記録は当時の履歴であり、今回の承認と検証でStep 3E対象のみ更新する。


## Step 3E 最終独立レビューと反映承認（2026-10-16）

**Step 3E COMPLETE / GO。**
Ownerは今回、最終レビュー、承認済み範囲の最小修正、全条件PASS時のGitHub mainへのcommit/pushを明示承認した。
開始時remote main、隔離branch phase10-step3e-http-securityのHEADは61150d359937aeb231fb9535a37963576755035b。
前回manifest/ZIPと未コミット11ファイルをすべて照合し一致した。
未承認ファイルの混入なし。D:\Git\ai-project-osは使用していない。

契約第1〜10節、Service、HTTP差分、共通Security、lease、MCP集合とテスト内容を独立レビューした。
前回報告のh11表記は誤りで、autoが選んだ実装はhttptoolsだった。
今回両パーサーを明示指定し、4 API、サイズ、chunked、Request IDを検証した。
Length:1と大量の余剰bytesに対しhttptoolsは本文1 byteを処理し、h11は今回の試験で前段400を返した。
ASGIに届かない余剰bytesをMiddlewareが413にする保証とは区別する。
前段の拒否Status、header正規化、アプリEnvelope/Request IDが付かない応答をMiddlewareの保証へ含めない。

異常認証入力2件で未処理例外を再現した。
非ASCIIのBearer値によるTypeError、構文不正OriginのURL parser ValueErrorを同じMiddleware内で扱い、既存の401/403拒否policyを維持した。
正常Bearer/Host/Originの許可条件、Origin欠落許容、GETのOrigin非検査、session.pyは変更していない。
再現2 FAIL→修正後2 PASS、両実HTTPパーサーを含む14件もPASS。
子プロセス試験のimportパス依存も、同じテストファイルで明示PYTHONPATHを設定して修正した。
既存assertを削除せず、元のhttptools期待値を維持してh11用の前段拒否期待と下流bytes検査を追加した。

最終Backend全体：923 passed, 491 warnings in 287.96s (0:04:47)、fail/error/skip=0。
HTTP API148件、共通Security71件を上記に含む（別加算しない）。
Frontend全体：42 PASS、fail/skip/cancel=0、20005.2613ms。
分割受信の1 MiB境界、実bytes超過と不正Lengthで下流未呼出し、正常本文のbyte同一性、切断時未実行を独立検証した。
GET/POST/PUTの正常/早期拒否のRequest ID、Activityへ安全な値だけが渡ることも確認した。
既存API、CAS/rollback、HTTP/DB Restore lease、旧Token、MCP23/AI8名称集合の回帰はPASS。
Ruff check/format（139 files）、git diff --check、許可11ファイル集合、ZIP/SHA-256/patchの整合性を確認した。

新規Migration、依存宣言、lockfile、Service/Repository、MCP公開、Frontendに差分なし。
本節はcommit直前の完了記録であり、push成功を先取りしない。
反映Commit、push後remote main、内容一致、cleanの実測は今回outputs/phase10-step3e-final-review-report.mdへ記録する。
過去の反映禁止や未コミット保持は当時の履歴であり、今回承認と本節を現在状態とする。
SEC01〜20/S3-01〜16は全件NOT TESTED。
Step 3F UI、3G Final Gate、実データMigration、Deployは未実施。
Step 3全体とPhase 10全体は未完了。

## Step 3G SEC04／S3-10 専用分類修正・再検証（2026-10-17）

Owner承認の修正案2に従い、未登録ToolだけをTOOL_NOT_FOUNDへ分類する。
登録名の存在で判定し、例外文字列を公開応答へ転送しない。
固定message、isError=true、ok=false、recoverable=true、content/structuredContent同一本文、Body/_meta同一Request IDを契約とする。

未登録Tool3件を単体と実stdioで確認。正常Tool、引数Validation、登録済みToolの内部例外秘匿、Request ID、Tool公開23／AI Action8、AI_AGENTのOwner判断禁止、HTTP認証／Restore／body境界を再検証した。
修正前の専用分類試験は4 FAIL。修正後の重点回帰367 PASS、Backend全体968 PASS／491 warnings、fail/error/skip=0。Ruff check／format 140 files、git diff --checkはPASS。
重点回帰はBackend全体に含むため別加算しない。実SDK ClientSession stdioはPASS、実ChatGPT／Codex／Claudeアプリからの接続はNOT TESTED。

SEC04とS3-10をPASSへ更新する。初回FAIL、Finding、Matrix、Owner評価は保存履歴を維持し、今回の成功へ書き換えない。
S3-16は今回の変更対象外としてFAILを維持し、全36項目は35 PASS／1 FAIL、Step 3G全体NO-GOとPhase 10未完了を維持する。
変更はMCP correlation、関連試験3、文書3の計7ファイル。Backend HTTP API、Schema、Migration、公開Tool集合、認証認可、Owner判断権限、Frontend、依存関係は変更していない。
隔離clone／専用DBのみ使用。commit／push／merge、Deploy、実Owner Data操作、実データMigrationは実施していない。
詳細なログ／XML／差分／互換性評価は作業成果物outputs/step3g-sec04-fix/report.mdを参照する。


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
