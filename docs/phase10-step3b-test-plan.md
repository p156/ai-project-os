# Phase 10 Step 3Bの準備と検証計画

作業日：2026-10-15（Asia/Tokyo）。
基準：p156/ai-project-os GitHub main `061a2aac09f37b0827f3d60b91e7d21fdccff086`。
正本：[Design Contract最終版](phase10-step3-design-contract.md)の第1〜10節。
文中の旧SHA 037e9cfは設計時の基準であり、今回の取得基準とは区別する。
D1〜D13と補完案1〜5を維持する。
Owner承認は本計画、新規Validator回帰テスト、TODOの3ファイル編集と隔離テストのみ。
Production Code、Migration 0008、commit、push、Merge、Deployは実施しない。
Step 3とPhase 10は未完了、S3-01〜16の機能Acceptanceは全件NOT TESTED。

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
| G01 UI回帰 | 実Edge100%/200%/390px、長文20、Keyboard/ARIA/focus/Screen reader実聴。既存全画面、Read DTO/分類/順序/重複/上限/GET-only維持 | S3-13/14 | 3F/3G |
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
| SEC04 | MCPのTool一覧、AI Action一覧、未登録のToday Write/Owner判断名への呼出、既存Toolへ権限偽装引数 | 23 Tool/8 AI Actionの名称集合が基準と完全一致。未登録呼出はMCPの既存unknown-toolエラー、偽装引数は既存schema拒否。HandlerからOwner Direct Actionに接続しないことを確認し共通拒否assert | S3-10 | 3E/3G |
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
