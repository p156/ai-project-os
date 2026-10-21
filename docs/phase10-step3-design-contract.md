# Phase 10 Step 3 Design Contract最終版

## Step 3G Owner正式クローズ（2026-10-21・現行）

**CLOSED／OWNER_APPROVED**。Ownerが最終監査GO提案を受けて正式クローズを承認。Acceptanceは **35 PASS／S3-16 過去FAIL＋EXCEPTION_ACCEPTED**、通常PASSへ変更しない。全面日本語化・日時表示修正・Owner UI承認・最終回帰を確定記録した。

[クローズ記録](phase10-step3g-close.md)・[正式Matrix](evidence/phase10-step3g/acceptance-matrix.md)・[警告491件の追跡](phase10-step3g-warnings.md)。Frontend82 PASS、Backend968 PASS、Ruffと実Edge回帰PASS。残存リスクと試験時点はクローズ記録参照。

GitHub main統合のcommit/push/mergeは別途Owner承認待ち。Deploy・実データMigrationは禁止。**Phase 10全体のCOMPLETEは宣言しない。** 過去節のNO-GO・Owner待ちは当時の履歴であり、現行状態は本記録。


## 最終Gate監査時点の記録（クローズ承認前の履歴）

監査提案は **GO（S3-16のOwner例外承認付きでクローズ可能）**。クローズ確定はOwner承認待ち。36項目は35 PASS／S3-16は過去FAIL＋EXCEPTION_ACCEPTED、通常PASSにしない。JP-G01〜05はPASS、JP-G06は日時修正後のOwner UI承認APPROVED。

監査再実行：Frontend82 PASS、Backend全体968 PASS／491 warnings、Ruff check・format PASS。実Edge native32画面／41計測、read・承認/復元E2E PASS。日時後書込とJP-F01取得/Token回帰は既存の最新PASS証拠を照合し、今回再実行と区別した。API/DB/MCP集合/権限境界は承認済み変更範囲を維持。

[監査報告](../../../outputs/step3g-final-audit-20261021/report.md)・[36項目](../../../outputs/step3g-final-audit-20261021/acceptance-matrix.md)・[日本語UI25分類](../../../outputs/step3g-final-audit-20261021/inventory.csv)・[残存英語と理由](../../../outputs/step3g-final-audit-20261021/residual-english.csv)。commit/push/merge・Deploy・実データMigrationを行わず、Phase 10 COMPLETEを宣言しない。


確定日：2026-10-14（Asia/Tokyo）
基準：p156/ai-project-os main、037e9cf04ba71fb1c2b72504d732d6f35f16ec49。
状態：D1〜D13と補完案1〜5はOwner承認済み、文書反映済み。
実装未着手、Migration 0008未作成、Acceptance全件NOT TESTED。
Step 3 COMPLETEおよびPhase 10 COMPLETEは未達。
今回の承認は文書編集のみであり、実装開始の承認ではない。

この最終版を現在の契約の正とする。
末尾の旧調査報告は履歴であり、旧「未承認」「判断待ち」、代替案、上限到達時拒否、旧APIは現在の契約に適用しない。
既存仕様の根拠と調査ファイルは履歴に保持する。
GitHub mainは前回のオンライン確認で基準SHAと一致した。
今回編集直前のローカルmainも同SHA、working tree cleanを確認した。

### 最新Owner決定：Phase 10アクセシビリティ検証方針（2026-10-16）

Windows Narratorを含むScreen reader実聴は、Phase 10の必須Gate、Acceptance、未完了項目、任意・推奨の検証予定から削除する。
Keyboard、Focus、ARIA、390px、実200%拡大、API、Security、Restore、Owner Review機能の要件は維持する。
第8節S3-13は実聴部分だけを削除し、その他の条件・番号は維持する。SEC01〜20および他のS3条件は変更しない。
Step 3F COMPLETEのOwner承認を維持する。Step 3Gの正式Acceptanceは今回開始せずNOT TESTEDのまま。
過去の検証結果と判断履歴は保持し、未実施をPASSへ変更しない。以下の先行決定は失効した監査履歴であり、現行要件ではない。

### 履歴：先行Owner決定（3FのみNon-blocking、現在は失効）

Screen reader（Windows Narrator）実聴はStep 3Fに限り任意・推奨（Non-blocking）とする。
確認済みの実聴範囲だけをPASS、未確認項目をNOT TESTED（Non-blocking）として記録し、ARIA検査で代替PASSにしない。
Keyboard、Focus、ARIA、390px、実200%、API、Security、Restore、Owner Review機能検証は引き続き3F必須。
第8節のSEC/S3に対応するStep 3G正式Acceptanceは省略・緩和しない。S3-13の正式Coverageも維持する。
D1〜D13、機能、API／Service、認可、Migration、依存関係を変更する決定ではない。
最新の3F証拠・候補判定は[Step 3F UI Gate](phase10-step3f-ui-gate.md)を参照する。
冒頭の実装未着手等の記載は2026-10-14の文書確定時点の記録であり、工程実績はTODO末尾の各記録と区別する。

## 1. Owner確定事項

| ID | 決定 | 正式契約 |
|---|---|---|
| D1 | B | Today専用bounded query。Dashboard20件を流用しない |
| D2 | B | Today参照表1つ。Migration 0008予定 |
| D3 | B | Owner-local timezone。初期Asia/Tokyo |
| D4 | A | Priority ASC。既存Dashboard順序は変更しない |
| D5 | B | BLOCKEDもToday選択可能 |
| D6 | C | DEFERREDは当日の取扱記録のみ |
| D7 | B | 完了操作は既存Task管理画面 |
| D8 | A | Owner ReviewはProposed Actionのみ。Next Action参照専用 |
| D9 | B | PENDING/DEFERREDは判断可能。ACCEPTED/MODIFIED/REJECTEDは確定 |
| D10 | B | ACTIVE/COMPLETED/FAILED/ABANDONEDの全AI_AGENT Sessionで判断可能 |
| D11 | B | Owner判断でSession.updated_atを変更しない |
| D12 | B | 判断履歴20件、Handoff全体65,536 bytes。超過拒否 |
| D13 | B | Step 3はTodayとOwner Reviewに限定 |

補完案1〜5（Today、API/DB、Owner部分更新、エラー/監査、Acceptance/作業分割と文書反映）も全件承認済み。
D1〜D13の再選択は求めない。

## 2. Todayの候補と日付

同Projectの非Archive TaskでTODO/IN_PROGRESS/BLOCKEDを対象とする。
単一のtimezone-aware nowを基準に、最初に一致した以下の区分へ分類する。

1. due_at <= now
2. Owner-local当日区間内に期限がある未来Task
3. IN_PROGRESS
4. その他のOpen Task

同一区分内はpriority ASC、due_at ASC（NULL後方）、sort_order ASC、created_at ASC、id ASC。
当日の00:00から翌日00:00までをUTC instantへ変換し、終端を含めない。
DSTでも1日を24時間固定にしない。
Staleは既存168時間境界、BLOCKEDは注意表示とする。
BLOCKED選択は実行可能性の保証ではなく、解消判断の対象を含む。

SQL LIMIT 21で取得し、候補最大20件とtruncatedを返す。
Frontendで候補を再分類、再ランキングしない。
保存対象は候補上限とは独立取得し、候補外でも表示を保持する。
既存Task一覧から見つけた同ProjectのOpen TaskもID参照で選択できる。

日付、timezone、Task title/現在状態/Priority/期限/理由、選択状態、取得時刻、上限を表示する。
Pending Approval、Decision Draft、Session提案は別区画に分け、SessionなしでもProject判断待ちを隠さない。
複数APIの情報はそれぞれの取得時刻を示し、単一snapshotと偽らない。
Task本文、タイトル、期限、優先度、状態をToday表へ複製しない。

保存時にServerのOwner-local現在日付を確認し、plan_date不一致なら409 CONFLICT。
翌日への自動転送、自動繰越、Task期限変更を行わない。
timezone変更後の別計画も自動移動しない。

## 3. Today状態と保存

| 現在状態 | 許可する変更 |
|---|---|
| 未作成 | SELECTEDのみ |
| SELECTED/DEFERRED/HELD/REMOVED | Open Taskなら4状態へ変更可能 |
| 同一状態 | 現行revisionの場合のみno-op |
| Archive/COMPLETED/CANCELLED | 既存行のREMOVED化のみ |
| MISSING/所属不整合 | 書き込み停止 |

Project/plan_date/timezoneごとに全4状態を含め最大20行。
REMOVEDでも枠は回復せず、Task完了でも行を削除しない。
上限確認と挿入を同じ書き込みTransactionで直列化し、並行21行目を拒否する。
DEFERRED/HELD/REMOVEDはTask本体の期限、優先度、状態を変更しない。

Task完了は対象ID付きで既存Task管理画面へ遷移して行う。
Today再取得でTaskの実Statusとcompleted_atを表示する。
Today独自のCOMPLETED値や完了APIは作らない。
再開されたTaskの現在状態にも追従し、計画日を完了日と推定しない。

予定表の列はid（UUID PK）、project_id/task_id（FK、削除RESTRICT）、plan_date、検証済みtimezone、state（4値CHECK）、revision（正整数、初期1）、created_at/updated_at（UTC timestamp）。
UNIQUE(project_id, plan_date, timezone, task_id)を設ける。
未作成のexpected_revisionは0、変更ごとにrevisionを増加させる。
同Project所属はApplicationで検証する。
Migration 0008は予定のみであり、今回は作成も実行もしない。

## 4. API契約

すべて既存/api/v1配下。以下は未実装の設計契約である。

| API | 入力と結果 |
|---|---|
| GET /projects/{p}/today | date、timezone。保存対象、候補最大20、truncated、snapshot |
| PUT /projects/{p}/today/{date}/tasks/{t} | timezone、state、expected_revision、必要時expected_task_updated_at |
| GET /projects/{p}/work-sessions/{s}/owner-review | 同Project AI_AGENTの全提案最大20、履歴、Session情報、handoff_revision、判断日時 |
| POST /projects/{p}/work-sessions/{s}/owner-decisions | Bodyにaction_id、decision、modified_value、expected_handoff_revision |

action_idは任意文字列の既存契約を保持し、URLパスへ埋め込まない。
proposal、actor、履歴、判断時刻、Session状態をClientから受け付けない。
未知Fieldを拒否する。
変更を伴う要求はServerで同Project所属、revision、状態を再確認する。
TodayのOpen状態への変更にはTask更新時刻も検証し、古い対象への保存を拒否する。
Archive/終端からの解除は既存計画行に限定する。

成功応答は保存後の対象値、revision、Request ID、changedを含む。
mutation時はActivity IDを返す。
no-opはchanged=falseでActivityを新規作成せず、revisionと時刻を進めない。
古いrevisionは同内容であっても409とし、revision検査を同値判定より先に行う。
通信断は結果不明と表示し、再送前にGETで対象を照合する。
Request IDはexactly-once保証や権限証明ではない。

## 5. Owner Reviewの状態と部分更新

PENDINGからACCEPTED/MODIFIED/REJECTED/DEFERREDへ変更可能。
DEFERREDからACCEPTED/MODIFIED/REJECTEDへ再判断可能。
ACCEPTED/MODIFIED/REJECTEDから異なる判断への変更は禁止。
現行revisionで同じ判断と同じ修正文ならno-op。
MODIFIEDのみ非空修正文を要求し、最大1000文字とする。
元proposalは不変。Next Actionは直接判断しない。
全4 Session状態を対象とするが、OWNER/SYSTEM Sessionは対象外。

handoff_revisionは保存中Handoff文字列に結び付く不透明な競合検出値。
比較、条件付き更新、Activityを同一Transactionで処理し、既存AI Writeと直列化する。
古いAI HandoffがOwner履歴を上書きできないことを回帰で検証する。
保存JSONを厳格に読み、対象actionのowner_decision、owner_modified_value、decision_historyだけを変更する。
Validatorの正規化結果で全体を置換せず、対象外HandoffとResume Pointの値を保持する。
JSONの符号化変更と業務フィールドの値変更を区別し、対象外の値不変を検証する。

判断成功ごとにBackend決定時刻をhistoryへ1件追加する。
更新後historyは20件以内、保存後Handoff全体はUTF-8で65,536 bytes以内。
既存Validatorの形状とサイズ検証も維持する。
上限ちょうどは許容し、超過だけ拒否する。
履歴を切り捨てず、失敗時は既存JSONとActivityを保持する。

Owner判断ではSession.updated_at、last_seen_at、completed_at、status、operation_id、resume_point_jsonを変更しない。
判断日時とrevisionはOwner Review専用応答に含める。
既存Resume Freshnessを判断の鮮度や競合revisionに流用しない。
判断済み、保留も新Reviewで表示し、PENDING専用ResumeのDTOを変更しない。
全Session横断InboxやSession一覧は追加しない。

## 6. 認可、エラー、監査

Bearer、Host/Origin検証、Restore lease、Request ID、共通Error Envelopeを維持する。
Originなしを許容する既存policyを独自変更しない。
Dashboard/ResumeはGET専用のまま、追加は独立画面への遷移リンク。
新Owner WriteをMCPへ公開せず、既存23 Tool/8 AI Action集合を維持する。
Proposal判断はTask作成、AI実行、Approval承認、Decision確定を自動実行しない。
既存Owner Direct ActionとAI Protected Writeの経路分離を維持する。

| 条件 | HTTPとcode |
|---|---|
| 不存在 | 404 NOT_FOUND |
| 入力、未知Field、所属、JSON/履歴サイズ不正 | 422 VALIDATION_ERROR |
| revision、日付、20行上限、並行競合 | 409 CONFLICT |
| 確定状態変更、Task状態不正 | 409 INVALID_STATE |
| 認証/Origin/Host | 既存401/403/421 |
| Length不正/欠落、要求過大 | 既存400/411/413 |
| DB/内部障害 | 内部情報を出さない500 |

ActivityはOWNER、Project、対象ID、action_idまたは計画日、対象部分のbefore/after、Request IDを記録する。
通常判断のuser_approvedはNULL。Protected Write承認と混同しない。
Owner修正文の過去値はActivityで追跡し、Handoff全体を監査に複製しない。
Activity失敗時はmutationもrollbackし、no-opに監査を追加しない。
Secret、Token、SQL、内部Path、生の保存JSONをエラー表示しない。

## 7. UIと非対象

Project未選択、候補なし、選択なし、Sessionなし、提案なし、保留あり、全判断済みを区別する。
結果不明、競合、上限、破損JSONを表示し、競合後の入力を自動再送しない。
Project/route/再取得/同route復帰/Restoreを画面世代で検査し、旧応答と旧focusを拒否する。
Serverで成功したWriteを画面離脱だけで取消済みと表示しない。
未保存入力の離脱確認、保存中disabled、結果focus、エラー要約を設ける。
Keyboard、label、ARIA、visible focus、390px、実200%ズームをStep 3Fの必須検証とする。
アクセシビリティの検証対象はKeyboard、Focus、ARIA、390px、実200%とし、Screen reader実聴は現行のGate・Acceptance・未完了項目・検証予定に含めない。
AI本文はescapeし、自動リンク化や実行を行わない。

Next Action直接判断、Top Action、Task成熟化、Context Healthは後続Stepの未完了として維持する。
後続Step番号は固定しない。
自動繰越、Recurring、Task複製、AI実行、全Session Inbox、Team/RBAC、Cloud Syncは対象外。
Step 3部分GateとPhase 10全体Gateを分離する。

## 8. Acceptance Criteria

全16項目は未実行、NOT TESTED。以下は実装後の必須合格条件。

| ID | 最終Coverage |
|---|---|
| S3-01 | 日付/timezone表示、00:00/翌日境界、now同値、offset、168時間、DST、日跨ぎ保存拒否、timezone不明 |
| S3-02 | Open条件、区分排他順位、BLOCKED/Stale、NULL後方、全tie-break、LIMIT21/20件返却、上限外高優先Task、保存対象独立 |
| S3-03 | ID参照、再起動保持、unique、Project/date/timezone単位、REMOVED含む20行、枠非回復、並行21行目拒否、自動繰越なし |
| S3-04 | Today全状態遷移、現行revision同値no-op、Archive/終端から解除、MISSING/所属不整合Write停止、Task期限/優先度/状態不変 |
| S3-05 | 対象Task管理画面で完了、実completed_at、再開追従、Todayから直接完了APIなし、計画日を完了日と推定しない |
| S3-06 | Owner遷移、DEFERRED再判断、確定状態変更拒否、MODIFIED非空1000文字、元提案不変、履歴20成功/21拒否、65,536 bytes成功/超過rollback |
| S3-07 | Next Action参照専用、判断でTask/AI/Approval/Decision副作用ゼロ、既存Approval Review経路維持 |
| S3-08 | 全4 Session状態、AI_AGENT/所属/action検証、特殊文字action_id、入力偽装拒否、Session全時刻/状態不変、最新Session不変 |
| S3-09 | Owner/OwnerとAI/Ownerの両実行順、条件付き更新、古いrevision409、現行revision同値no-op、結果不明GET照合、Activity失敗rollback、監査重複なし |
| S3-10 | Bearer/Host/Origin/Restore lease/旧Token/Request ID、400/411/413、MCP新Owner Write非公開、23 Tool/8 AI Action集合維持。未登録ToolだけTOOL_NOT_FOUND、isError=true、固定文言、Body/_meta同一Request ID |
| S3-11 | Project/route/再取得/同route復帰/Restoreの旧Read/Write成功/失敗/focus拒否、日跨ぎ、未保存入力、離脱でServer成功取消と誤表示しない |
| S3-12 | 全空状態、保留/全判断済み、上限、破損JSON、結果不明、入力保持、全HTTPエラー、内部情報非公開 |
| S3-13 | 実Edge100%/200%/390px、長文20件、Keyboard/ARIA/visible focus |
| S3-14 | Dashboard/Resume DTO/分類/順序/重複/上限/GET-only、全既存画面回帰、対象外Handoff/Resume Point不変、Freshness非流用 |
| S3-15 | empty→0008、0007→0008、旧新Backup Restore、FK/integrity、判断JSONとToday選択復元。必須であり条件付きではない |
| S3-16 | Ownerが30秒以内に今日の対象/候補理由/Blocked/判断待ち/再開地点を識別し、採用と実行/正式Decision確定を区別 |

## 9. 実装準備とSTOP条件

A 文書確定 → B Schema/DTO/遷移テスト準備 → C 0008/Today repository → D Service → E HTTP → F UI → G 全回帰と部分Gate。
今回はAの指定文書編集だけで停止する。
B以降は別途実装開始承認が必要。
Cはempty/upgrade/FK/上限、Dは競合/rollback/時刻/JSON、EはSecurity/Restore、Fは旧応答/focus、Gは実API/UI/Backup/Restore/Owner評価を検証する。

STOP条件：基準main差分未確認、0008使用済み、timezoneデータ不足、JSON破損/所属不整合、対象外値変更、競合更新消失、21行目保存、MCP Owner Write到達、Step 2回帰、必須Restore/Accessibility失敗。
STOP時に既存データを補正、復元、削除、履歴切捨てしない。
今回の文書編集前はmain/SHA一致、clean、文書所在確認済み。
文書後検証はdiff --check、対象2文書のみ、D1〜D13/補完1〜5、Markdown、履歴、未完了表示を確認する。

## 10. 設計確定判定

D1〜D13と補完1〜5は承認済み。再選択や未承認スコープ追加はない。
設計上はGO。実装開始は未承認であり、Step 3 COMPLETEではない。
実装上のリスクは競合、timezoneデータ、JSON上限、Today枠非回復、旧Backup Migration、画面拡大等の環境検証。
これらは上記AcceptanceとSTOP条件で検証し、現時点の実証を主張しない。

# 履歴：承認前の調査報告

以下は2026-10-14の承認前調査をそのまま保持した履歴である。
現在の契約は先頭の最終版を参照する。

# Phase 10 Step 3の調査報告とDesign Contract

作成日：2026-10-14（Asia/Tokyo）
対象：p156/ai-project-os
基準Commit：`037e9cf04ba71fb1c2b72504d732d6f35f16ec49`
状態：設計提案、Owner未承認、実装未開始
判定：**GO WITH CHANGES**（設計レビューへ進行可能。実装開始には第10節の判断が必要）

## 1. 調査条件と確認結果

`D:/Git/ai-project-os`を読み取り専用で調査した。
HEAD、ローカルのorigin/main参照は基準Commitと一致し、現在ブランチはmain、開始時のworking treeはcleanだった。
remote URLは`https://github.com/p156/ai-project-os.git`である。
remoteへのfetchは実施していないため、origin/main参照をGitHubの現在HEADと同一だとは主張しない。
ローカル読み取りは既定sandboxでPermission deniedとなった後、承認された読み取り専用実行で成功した。
リポジトリ内のAGENTS.mdはファイル一覧検索で検出されなかった。

Production Code、リポジトリ文書、DB、Git設定を変更していない。
本成果物だけをこのチャットのoutputsへ保存した。
Commit、Push、Merge、Deploy、依存更新、アプリ起動、テスト実行は行っていない。

### 調査ファイルと根拠

以下のパスはすべて基準Commitのリポジトリ相対パスである。
長い文書は対象節を、実装は対象サービスと関連処理を読み、テストは関連ケースの定義と必要な本文を確認した。
全ファイルの全行を監査した意味ではない。

| ファイル | 確認した内容 |
|---|---|
| docs/TODO.md（1537〜1599行） | Step 2 COMPLETE、10.1〜10.4の未完了項目、Phase 10 Gate |
| docs/13_implementation-plan.md（1131〜1172行） | Phase 9完了、UI先行Step 2、契約→Schema→Service→HTTP→Write UI→全体Gateの順序 |
| docs/phase10-step2-read-ui-gate.md | 最新42件のFrontend記録、旧Context遅延応答対策、GET-only、200%、390px、履歴と最終証拠の区別 |
| docs/phase9-read-model-contracts.md | 上限、UTC時刻、Session選択、判断待ち4区画、参照状態、空状態、エラー |
| docs/phase9-work-session-write-contracts.md | 8 AI Action、元提案保護、Owner履歴保護、正式Owner UI/APIの後工程化 |
| docs/05_database.md（5.6、5.29） | Taskの既存列、Handoff JSON、既存履歴とサイズ上限 |
| docs/06_api.md（Decision、Approval、6.34） | Owner Direct Action、既存HTTP Read、Work Session Writeの契約のみの記述 |
| docs/09_ui.md（Decision、Approval、Phase 9追記） | 正式DecisionとDraftの区別、Before/After Review、継続情報の位置づけ |
| docs/10_security.md（Approval、Phase 9追記） | Single Owner、AIの承認主張を不信任、提案判断とDecision Activationの分離 |
| backend/app/application/project_overview.py | 11 Collection、最新AI Session、Question探索範囲 |
| backend/app/application/resume.py | PENDING提案だけの返却、Sessionなし時の判断待ち空配列、Next Action独立性 |
| backend/app/application/read_models.py | 20/10件、Question20件/Session10件、Stale168時間、保存JSONの厳格読み取り |
| backend/app/infrastructure/project_reads.py | 単一snapshot、SQL LIMIT N+1、所属検証、実際の分類と順序 |
| backend/app/domain/work_session.py | OwnerDecisionの5値、Action ID、元提案、修正文、最大20履歴、1000文字/64KiB |
| backend/app/application/work_sessions.py | ACTIVE向けHandoff更新、AI経路の元提案/Owner判断/削除防止 |
| backend/app/application/approvals.py | fingerprint、不一致時CONFLICTED、PENDINGのみ実行、同一transaction監査 |
| backend/app/domain/task.py | 実Task完了、取消、再開、Archive禁止、Today固有列の不存在 |
| backend/app/application/work.py、infrastructure/work.py | Task Service、Owner/AI actor、UoW監査、一覧取得 |
| backend/app/application/activity.py | actor、target、before/after、Request ID、Secretキーのmask、巨大文字列制限 |
| backend/app/api/continuity.py、work.py、phase5.py | Read公開、Task操作、Approval Review経路、Owner判断専用APIの不存在 |
| backend/app/api/middleware.py、security/session.py | Bearer、Host、Write Origin、JSON上限、Restore lease、Request ID |
| backend/app/mcp/server.py | Overview/Resumeの薄いRead adapter、record_work_sessionからAI entryへの接続、Tool登録の所在 |
| backend/migrations/versions/0007_work_sessions.py | Schema head候補0007、Sessionと関連表、Today表の不存在 |
| frontend/app.js、index.html | hash遷移、Overview/Resume、共通画面世代、Project切替、Restore遮断、Approval操作 |
| backend/tests/test_continuity_api.py | DTO/認証/Host/明示Session/不正データ/共通エラーの既存ケース |
| backend/tests/test_work_session_write_boundary.py | AI偽装防止、Owner履歴保護、所属、atomicity、Restore/Resume回帰の既存ケース |
| backend/tests/test_approval_api.py、frontend/tests/continuity.test.cjs | 既存Approval一覧テストと継続画面回帰の所在 |

オンライン資料やライブラリAPIの新規仕様は設計根拠に使っていない。
調査対象は既存リポジトリの業務仕様と境界であり、Context7によるライブラリ調査の対象ではない。

## 2. 既存仕様として確認できたこと

以下を**既存仕様**として扱う。
第4節以降の値やEndpoint候補は、別途明記しない限り新規提案である。

1. Phase 10の目的は、現在状況、今日の作業、再開地点を短時間で理解できる画面である。
2. Step 2はDashboard Overviewと読み取り専用Resumeに限定され、Today選択、判断保存、新API、Session一覧を含めない。
3. Todayは候補ルール、Priority/Due/Blocked/Stale、Owner選択、Task複製防止、完了/延期/保留の記録を要求する。
4. Resumeには採用/修正/保留とActivity/Work Sessionへの記録が後工程として残る。
5. Task成熟化にはBlock理由、Human/AI ownership、次の行動、最小Subtask、単純Blockingが残る。
6. OverviewのOpenは非ArchiveのTODO/IN_PROGRESS/BLOCKED、Dueは期限<=取得時刻、Staleは更新<=取得時刻-168時間である。
7. 各Attention分類は重複を許し、運用20件、Recent10件、Questions20件、探索AI Session10件の上限を持つ。
8. 最新AI Sessionは全4 Statusを同順位としてupdated_at DESC/id DESCで選ぶ。
9. Resumeは選択SessionのPENDING提案を返す。Pending ApprovalとDraftはProject全体の現在値であり、選択Sessionの成果とは限らない。
10. Next Actionは文字列で、Action IDを持たない。Proposed ActionにはSession内で一意のaction_idがあるがTask/Decision参照を持たない。
11. OwnerDecisionはPENDING/ACCEPTED/MODIFIED/REJECTED/DEFERRED。MODIFIEDは修正文必須で、履歴は最大20件である。
12. 元proposalの上書き、既存提案の削除、AIによるOwner判断の変更を既存Applicationが拒否する。
13. Handoff全体は64KiB、提案/修正文は各1000文字。history要素はstatusと任意decided_atだけである。
14. 提案採用はDecision Activationや任意操作実行を意味しない。AI由来のProtected Writeは既存Approval境界へ進む。
15. OwnerのWeb UIでの明示的なDecision Direct Actionは既存経路で認められる。Step 3はその別経路を追加しない。
16. Local HTTPはBearerとHostを検査し、WriteはOriginも検査する。Originなしは既存policyで許容される。
17. actor区分はApplication/MCP経路の分離による。BearerはSingle Ownerローカル利用の境界であり、複数ユーザーのRBACではない。
18. 共通画面世代とroute/Project/Restore状態で旧応答とfocusを拒否するStep 2対策がある。

### ロードマップ上の位置づけと文書の不整合

Step 3の詳細な番号付き契約は現在の文書にない。
本依頼のStep 3を「TodayとOwner判断の契約確定」と位置づけることは、implementation-planの後工程順序に整合する。
SchemaやWrite UIをこの調査工程の完了条件にしない。

TODOとGateには統合前の未Commit記述が残る。
現在のmain/HEADが基準Commitに一致することと、文書中の当時の状態を区別する。
実装時の文書更新で統合後注記を追加し、過去の検証履歴を削除しない。
42 Frontend/451 Backend等は既存Gateの記録であり、今回のテスト結果ではない。

## 3. 最小構成の決定方針

**新規提案**：TodayはTaskへの日別参照を保存する独立画面とし、Owner判断は独立したReview画面に保存する。
既存DashboardとResumeはGET-onlyのまま維持し、追加するのは遷移リンクだけとする。
AI起動、自動Task作成、Protected Write実行を提案採用に結び付けない。

今日の候補とOwnerが選択済みの対象を別区画にする。
候補はBackendで決定し、Ownerの選択を「Owner確定の今日の対象」と表示する。
既存Overviewの上限付き20件を全件候補として再ランキングする方式は採らない。
例えば優先度の高い21件目を見落とすためである。
専用のbounded queryを用意し、Overview自身の分類や順序は保持する。

## 4. Todayの表示契約

### 日付と候補

日付はOwnerのローカル日付と明示timezoneの組で扱う。
画面に日付とtimezoneを表示し、当日の00:00から翌日00:00までをUTC instantへ変換してBackendが判定する。
APIはtimezone-awareの単一nowでsnapshotを生成する。
Asia/Tokyoを全利用者へ固定せず、このOwnerの初期提案値とする。
timezone入力を検証し、DSTのある地域の1日を24時間固定で計算しない。
日付境界を跨いでも自動Writeや翌日への繰越を行わず、再取得を案内する。

候補は同Project、非Archive、TODO/IN_PROGRESS/BLOCKEDを対象とする。
期限到達、選択日内の期限、IN_PROGRESS、未更新、その他Openを候補理由として返す。
候補順位は「期限到達→選択日内期限→IN_PROGRESS→その他」とし、同順位はpriority ASC、due_at ASC（NULL last）、sort_order ASC、created_at ASC、id ASCを提案する。
priorityの大小の意味はOwner承認事項であり、既存Overviewがpriority順だとは扱わない。
Blockedは理由と状態を表示し、「解消の判断をする対象」として選択可能にする。
実行可能であることを意味する表示は付けない。
Staleの判定は既存168時間境界を再利用する。

候補は最大20件、SQL LIMIT 21でtruncatedを返す。
未表示Taskを選びたい場合は既存Task一覧で探し、明示的なTask ID参照として追加する。
全件数や全Projectの完了率は新設しない。

### 区画と情報

| 区画 | 表示情報と操作 |
|---|---|
| 今日の対象 | Task title、現在Status、Priority、期限、候補理由、日別選択状態、選択時刻、Task管理への遷移 |
| 今日の候補 | 同じTask metadata、複数理由、選択ボタン、上限到達表示。AI提案採用済みと混同しない |
| 注意事項 | Blocked、期限到達、Staleを文字で表示。Block理由は既存列がないため推測せず「未記録」とする |
| 判断待ち | ProjectのPending Approval/Draftと、Session指定のAI提案を別表示し、既存Review/新Owner Reviewへ移動 |
| 継続情報 | Session ID、Status、Next ActionのAI推奨ラベル、Resumeへの遷移。SessionなしでもApprovalを隠さない |
| Snapshot | generated_at、表示対象のsource_updated_at、timezone、上限。複数APIを読む場合は取得時刻を別々に表示 |

初期実装はTask一覧の複製を避け、編集フォームをTodayに再実装しない。
Top Actionは「Ownerが選択した先頭の有効Task」とする案を残すが、Dashboardへの反映と並べ替えUIは後工程に分離する。

### 選択、延期、保留、完了

日別状態はSELECTED/DEFERRED/HELD/REMOVEDを提案する。
同じProject/date/timezone/task_idに1行だけ保存し、同一日の重複選択を防ぐ。
選択上限は20件で、再選択も含む更新は明示操作にする。
延期と保留は当日の取り扱いの記録であり、Task.due_atやTask.statusを変更しない。
延期は翌日への自動登録を伴わず、「今日は延期」と表示する。
翌日指定の予約は初期対象外とする。
解除はREMOVEDとして履歴をActivityへ残し、Task自体をArchiveしない。

Task完了は既存Task管理画面の明示完了経路を使う。
Todayの「Taskを開いて完了を記録」から対象Taskを選択した画面へ遷移できるよう、既存の単なる一覧リンクを対象ID付き遷移へ拡張する。
Todayへ戻って再取得すると、Taskの実Statusとcompleted_atを表示する。
Today用COMPLETED値を作らず、完了の正はTaskと既存TASK_COMPLETE Activityに置く。
選択時の日付を「完了日」と推定しない。
Taskが再開された場合も現在状態を表示し、監査上の過去完了を消さない。

この方式で「完了を記録」は既存機能の再利用として満たす。
Today内ワンクリック完了を必須とする場合は、Task mutationとToday監査を同じtransactionで扱うService契約を別途追加する必要があり、初期案の採否とは別のOwner判断とする。

## 5. Owner判断の対象と操作契約

### 対象の分離

| 対象 | 初期操作 | 保存または遷移 | 権限の意味 |
|---|---|---|---|
| Proposed Action | 採用、修正、却下、保留 | 新Owner判断Service→既存Sessionの該当actionとActivity | 提案についての意思決定のみ |
| Next Action | 参照、Resumeを開く | 初期案では判断保存しない | 安定したAction IDがないため提案と同一視しない |
| owner_judgement_needed/Handoff、Open Questions | 参照 | 必要なら既存Task/Decisionを明示的に作成 | 保存済み文字列を操作命令と解釈しない |
| Pending Approval | Reviewへ移動 | 既存Approval ReviewとAPI | ACTIVATE/SUPERSEDEの既存Protected Write |
| Decision Draft | Decisionを開く | 既存Decision編集/明示Activate | Proposal ACCEPTEDとは別操作 |

TODOの「Next Actionの採用/修正/保留」をProposed Actionだけに限定する案は、既存予定範囲の縮小になる。
そのためOwner承認を必須とし、未対応項目を完了扱いにしない。
直接Next Actionを判断したい場合は、安定ID付きの提案化契約を追加する別案を選ぶ。
AIの自由文から既存proposalへ自動照合する案は採用しない。

### 状態遷移とReview

PENDINGからACCEPTED/MODIFIED/REJECTED/DEFERREDへ、DEFERREDからACCEPTED/MODIFIED/REJECTEDへ遷移可能とする。
ACCEPTED/MODIFIED/REJECTEDからの再判断は初期対象外とする。
修正はowner_modified_valueへ保存し、元proposalを保持する。
MODIFIEDは非空、最大1000文字、その他状態では新しい修正文を受け付けない。
履歴に決定状態とBackendのdecided_atをappendする。
履歴20件または全体64KiBに達する場合は保存を拒否し、履歴を切り捨てない。

ReviewにはProject、Session ID/Status/目的、action_id、元提案、現在判断、修正文、時刻と履歴、保存後の影響を表示する。
ボタン名は「採用を記録」「修正して記録」「却下を記録」「保留を記録」とし、「実行」や「承認」を流用しない。
保存前に「判断を記録する。Task作成、AI開始、Decision確定は行わない」を表示する。
保存成功後は状態と修正文を表示し、別途のTask/Approval操作が必要なら遷移を案内する。

PENDINGだけを返すResumeでは採用済みやDEFERREDを再表示できない。
新Owner Reviewは明示Sessionの全proposed_actions（最大20件）を読む専用DTOを用意し、判断済みと保留も表示する。
Session一覧や全Session横断の判断Inboxは追加しない。
最新Sessionと既知Sessionリンク、現在のReview URLから対象を選ぶ。
古いSessionの判断を網羅する画面ではないことを表示する。

### Session更新時刻への影響

Owner判断でSession.updated_atを更新すると、古いSessionが最新AI Sessionに選ばれる。
Step 2の選択契約を壊さない推奨案は、Owner判断だけではupdated_at/last_seen_at/completed_at/statusを変更せず、判断時刻をJSON historyとActivityへ記録することである。
新Owner Reviewのsource_updated_atは判断履歴時刻を含む専用の定義とし、既存Overview/ResumeのFreshness契約を変更しない。
既存Resumeは常に再取得したPENDING値を返すが、Session.updated_atだけではOwner判断の鮮度を表せないことを制限として明記する。
更新時刻を全mutation時刻へ統一する別案は、最新AI作業時刻用の列とMigration、Read選択契約変更が必要になるため初期案では選ばない。

## 6. Read/Writeと永続化の提案

以下は公開済みAPIではなく、実装用の候補契約である。
Prefixは既存`/api/v1`を用いる。

| API候補 | 区分 | 契約 |
|---|---|---|
| GET /projects/{p}/today?date=YYYY-MM-DD&timezone=… | Read | 有効選択、当日の取扱記録、候補20、generated_at、timezone、参照状態、上限 |
| PUT /projects/{p}/today/{date}/tasks/{t} | Write | timezone、state、expected_revision、expected_task_updated_at。対象所属とOpen状態を検証 |
| GET /projects/{p}/work-sessions/{s}/owner-review | Read | AI_AGENTかつ同Projectの全提案、現在判断、履歴、Session metadata、handoff_revision |
| POST /projects/{p}/work-sessions/{s}/proposed-actions/{a}/owner-decision | Write | decision、modified_value、expected_handoff_revision。actorと時刻はBackendが設定 |

Todayは最小の参照表を1つ追加する案とする。
列候補はid/project_id/task_id/plan_date/timezone/state/revision/created_at/updated_atで、unique(project_id,plan_date,timezone,task_id)とProject/Task FKを設ける。
title、priority、due_at、Task status、AI proposal本文を複製しない。
作成時revision=1、未作成のexpected_revision=0、更新時revisionを増加させる。
計画日別の上限はSELECTED/DEFERRED/HELD/REMOVEDを含む20件とし、無制限の解除済み行を作らない。
過去日履歴はDBとActivityに残り、初期Today GETは現在日だけを操作可能とする。
timezone変更後の別計画を自動移動しない。
表追加が承認された場合のMigration候補は0008であり、今回作成しない。

Owner判断は既存handoff_jsonの形式を維持するため専用表を追加しない。
generic record_handoffをHTTPへそのまま公開せず、action単位のOwner専用Application entryを作る。
ACTIVE/COMPLETED/FAILED/ABANDONEDの全AI Sessionで判断記録を許し、SessionのStatus遷移とは分離する。
元HandoffはBackendで読み、対象Owner fieldsのみを変更して既存Validatorの形状/サイズ検証を適用する。
無関係なHandoff参照が後からMISSINGになった場合も、Owner fieldsだけの判断で新規参照を書き込まない。
保存済みJSON自体が破損している場合は拒否する。
この狭い更新は、全Handoffを差し替えるAI Writeの参照検証契約を緩めない。

## 7. 認可、監査、競合と安全境界

### 認可と監査

新HTTP APIは既存Bearer/Host/Origin/JSON上限/Restore lease/Request IDの適用対象にする。
actor、user_approved、decision_history、decided_at、proposal全文をClientが指定することを禁止し、未知Fieldを拒否する。
同ProjectのSession/Task/ActionであることをApplicationで検証する。
Owner判断ServiceとToday WriteをMCPへ登録しない。
MCP公開23 Toolと8 AI Actionの集合を維持し、AIの承認済み主張を権限情報にしない。
実HTTPへローカル資格情報でアクセスできる任意プロセスを識別する新しい認証方式までは追加しない。

mutationとActivityは同一transactionで成功またはrollbackする。
operation候補はTODAY_SELECT/TODAY_DEFER/TODAY_HOLD/TODAY_REMOVE/PROPOSAL_OWNER_DECISIONである。
ActivityにOWNER、Project、TaskまたはSession target、action_id、日付/timezone、before/afterの対象部分、Request IDを残す。
user_approvedはProposal ACCEPTEDとProtected Write承認を混同させないため、通常判断ではNULLとする案を推奨する。
提案履歴の上限で修正文の旧版をJSON historyへ保持できないため、修正文before/afterはActivityで追えるようにする。
Handoff全体、Secret、Token、Artifact本文を監査へ複製しない。

### 競合と結果不明

handoff_revisionは保存Handoff文字列のSHA-256など、内容に結び付く不透明revisionとして返す。
Owner保存はrevision確認と条件付きUPDATEで行い、read→check→無条件saveにしない。
AIが同時にHandoffへ提案を追加した場合も古いOwner保存を409で拒否する。
比較と更新、Activityの書込みを同一transactionで行い、SQLiteのbusy/snapshot競合も安全な競合エラーへ変換する。
AI pathは既存Owner fieldsとの同値検証を維持し、Owner判断後の古いAI Handoffが履歴を上書きできないことを回帰で証明する。

Todayはrow revisionとTask updated_atを検査し、所属、Archive、終端Statusを再検証する。
上限20件の確認と新規挿入を直列化し、別タブから21件目を作れないことを確認する。
同じ内容への再送は現在値と一致する場合だけno-op成功にしてActivityを重複記録しない。
異なる値または古いrevisionは409とし、自動上書きしない。

保存中は対象操作をdisabledにするが、二重防止の保証はServer側に置く。
通信断では「保存結果を確認できません」を表示し、再POSTより先に同じ対象をGETして照合する。
判断済み値と修正文が一致する場合は現在状態を示す。どの要求が成功したかの厳密な証明が必要ならRequest IDのActivityを確認する。
未知の結果を成功/失敗へ断定しない。
旧応答は現在画面を更新しないが、Serverで完了したWriteを画面離脱で取消済みと表示しない。

## 8. 空状態、エラー、操作性

Project未選択、候補なし、選択なし、AI Sessionなし、Sessionに提案なし、PENDINGなし、保留あり、全件判断済みを別表示する。
SessionなしでもProjectのApprovalとDraftを表示できるよう、Today側はOverview由来の別区画にする。
選択後のTaskがArchive/終端状態になった場合は理由を表示して新規選択を止め、解除記録は可能にする。
MISSINGは参照不可として保持し、別Taskへ自動差し替えしない。

401は再起動後Token等の認証案内、403/421はOrigin/Hostの安全な案内、404は対象なし、422は入力/保存形式不正、409は競合またはRestore遮断、500は取得/保存失敗として表示する。
共通error.code、HTTP status、Request IDを使い、SQL、内部Path、保存JSON、未知の生messageを表示しない。
TodayとReviewの保存フォームはエラー時も入力を保持する。
競合後は再取得して差分を確認し、修正文を自動送信しない。
Restore busy/restart/recovery時は閲覧とWriteを既存遮断へ統合し、旧Tokenと旧ページからのmutationを拒否する。

ナビゲーションは概要→Today→Task管理、Resume→Owner判断Review、Today/Resume→既存Approval Reviewとする。
Project切替でSession/Task queryと入力中Reviewを破棄する前に未保存内容の確認を出す。
同じrouteへ戻ったときも新しい画面世代を使う。
旧成功、旧失敗、旧focus、保存後再取得のすべてでroute/Project/generation/Restore状態を検査する。

Keyboardだけで選択、Review、入力、保存、取消を操作可能にする。
保存後のfocusは対応する結果または操作元へ戻し、エラー時はエラー要約へ移す。
label、見出し階層、aria-describedby、status/alert、busy表示を付ける。
状態は色だけで伝えず、複数理由を文字で示す。
100%/実200%/390px、長い日本語、UUID、URL、20項目と長文で検証する。
Screen readerの実聴は今回NOT TESTEDであり、実装Gateで確認を追加する。
AI本文やURLはescapeし、自動リンク化、HTML実行、shell実行を行わない。

## 9. 既存機能への影響と非対象範囲

Dashboard/ResumeのDTO、分類、collection順、重複、全field、上限、明示Session選択を変更しない。
Resumeにmutationボタンを埋め込まず、Owner Reviewへのリンクだけを追加する。
Taskの現行完了と監査を再利用するため、Todayの選択がTask Priority/期限/状態へ暗黙反映されることはない。
Owner判断後もApprovalはPENDINGのままであり、DecisionはDRAFTのままである。
Session Status、AI Actor、原提案、MCP公開数を維持する。

Today表を追加する場合、Backup/RestoreのDB snapshot、empty migration、0007→0008 upgrade、0008 BackupのRestore、旧0007 BackupのMigration、FKとintegrityを再検証する。
一般Launcher UpgradeのPre-Migration Backupは既存のPhase 13未完事項であり、Step 3で完了としない。

初期実装の非対象はAI実行、shell/コード実行、自動Task化、自動繰越、Recurring、AI提案の自動ランキング、全Session Inbox、Session一覧選択、Next Actionの安定ID追加、Context Health、Block理由等のTask成熟化、Subtask/依存関係、drag並べ替え、Cloud Sync、Team/RBACである。
これらを除外してもPhase 10全体のTODOは残る。
Today/Owner判断の部分GateをPhase 10 COMPLETEと同一視しない。

## 10. Owner承認が必要な未決事項

次の推奨案をセットとして承認するか、変更する箇所を指定する。
この文書作成は承認待ちの実装開始を意味しない。

| ID | 選択肢 | 推奨と理由 | 未決の影響 |
|---|---|---|---|
| D1 | Overview20件から候補/専用bounded Today query | 専用query。上限外の高優先Taskを見落とす再ランキングを避ける | 候補Readの実装範囲 |
| D2 | Today一時選択/参照表への保存 | 参照表1つ、0008。再起動後保持、Activityだけから計画を再構築しない | Migration/Backup Gateが必要 |
| D3 | UTC日/Owner timezoneの日 | Owner timezone、初期Asia/Tokyo。timezoneを明示 | 日付/DST/変更時の分離 |
| D4 | priority小ほど先/大ほど先/priorityを順位に使わない | 小ほど先を新Todayだけに明文化。既存Overviewは変更しない | 候補順のAcceptance |
| D5 | Blocked選択不可/解消対象として選択可 | 選択可、実行可能と誤認させない | 今日の意味 |
| D6 | 延期でTask期限変更/翌日登録/当日取扱だけ記録 | 当日取扱だけ記録。Taskの正を維持する | 「延期」の期待との一致 |
| D7 | Today内完了/既存Task画面で完了 | 既存画面へ対象遷移し実Statusを再取得。操作と監査を二重化しない | ワンクリック完了は対象外 |
| D8 | Proposed Actionだけ判断/Next Actionも安定ID化して判断 | Proposed Actionだけを初期実装。Next Action予定項目は未完のまま | TODO 10.3の範囲縮小承認が必要 |
| D9 | PENDINGのみ/DEFERRED再判断/全状態再判断 | DEFERREDのみ再判断可、全状態Read可 | 保留が不可視にならない |
| D10 | ACTIVEだけ/全StatusでOwner判断 | 全Status、作業Sessionの状態は保持 | 完了Sessionの提案を処理可能 |
| D11 | 判断でupdated_at更新/維持/AI作業時刻列追加 | updated_at維持、history+Activity時刻。既存最新Session選択を保持 | 既存Freshnessの制限を明記 |
| D12 | history切捨て/20件で拒否/履歴表追加 | 20件と64KiBで拒否。Activityも残す | 将来の再判断拡張 |
| D13 | Top Action/Task成熟化/Context Healthも同時実装/後工程 | 後工程へ分離し各TODOを残す | Phase 10全体Gateは後続 |

最小案でもD2、D8、D11は永続化、予定範囲、既存時刻の意味に関わるため、実装者の暗黙判断で固定しない。

## 11. 実装順序の提案

1. D1〜D13をOwnerが判断し、TODO/implementation-plan/API/UI/Securityの差分予定を確定する。Step 2統合後注記を含める。
2. Today参照、Owner判断の遷移、revision、時刻、上限、エラー、ActivityのApplication契約をテストケースとして確定する。
3. 必要な0008 MigrationとToday repositoryを実装し、既存Work Session JSONは一括書換しない。
4. Today Read/WriteとOwner専用Read/Write Serviceを実装する。CAS、rollback、上限並行処理を先に確認する。
5. HTTP adapterを追加する。認証、所属、Restore、共通エラーを検証し、MCPには登録しない。
6. Today、Owner Review、対象Taskへの遷移を追加する。Step 2のRead画面には遷移リンクだけ追加する。
7. 隔離fixtureで全回帰、実API、実Edge、Keyboard、Screen reader、Backup/Restoreを実施する。
8. Today/Owner判断の部分Gateを記録し、残るPhase 10項目と全体Gateを別判定する。

## 12. Acceptance Criteria

実装後の部分Gateは次の全項目PASSを条件とする。
今回の状態は全項目**NOT TESTED**であり、以下は予定条件である。

| ID | 検証可能な合格条件 |
|---|---|
| S3-01 | Todayの日付/timezoneを表示。ローカル00:00/翌日00:00、期限now同値、offset同instant、Stale168時間、DSTを固定Clockで検証 |
| S3-02 | Open条件、Blocked複数理由、候補順同値ID tie-break、20/21件、Overview上限外の高優先Task、空候補を検証。候補をFrontendで再分類しない |
| S3-03 | 選択がTask ID参照として再起動後保持。同Task重複、全20件/21件、別タブ同時追加、timezone変更、日跨ぎ自動Writeなしを確認 |
| S3-04 | 延期/保留/解除がActivityへ残る。Task期限、Status、Priorityを変更せず、翌日自動登録もない。Archive/終端/MISSINGを説明して処理 |
| S3-05 | 対象Taskを既存管理画面で完了し、Today再取得で実COMPLETEDとcompleted_atを確認。Today選択日を完了日と誤表示しない。再開状態も追従 |
| S3-06 | 4判断の正しい遷移、MODIFIED非空/1000文字、元proposal不変、history20/21件、64KiB境界、DEFERRED再判断、判断済みReadを確認 |
| S3-07 | Owner判断の保存はTask/Decision/Approval/AI実行を発生させない。Next Actionは参照のみ。Approval実行は従来Reviewを通る |
| S3-08 | 全4 Session Statusで判断可能、Owner/別Project Session拒否、action不存在拒否、未知Field/actor/時刻/履歴偽装拒否。古いSession判断で最新AI Sessionが変わらない |
| S3-09 | Owner/Owner、AI/Owner同時更新、古いrevision、通信断後GET照合、同値no-op、Activity失敗のrollbackを検証。mutation成功時だけ1件の監査 |
| S3-10 | Bearer、Host、Origin、JSON上限、Request ID、Restore lease、旧Tokenを回帰。MCPから新Owner Write不可、公開23/AI8集合維持 |
| S3-11 | Project/route/再取得/同route復帰/Restoreの旧成功/旧失敗/旧focus/旧Write後Readを拒否。保存完了を画面離脱だけで取り消したとは表示しない |
| S3-12 | 空状態区分、401/403/404/409/421/422/500、保存結果不明、入力保持、上限、破損JSONを検証。内部情報を出さない |
| S3-13 | 実Edge100%/200%/390px、長文20件、Keyboard/ARIA/visible focus、Screen reader実聴でTask選択とOwner Reviewを操作可能 |
| S3-14 | 既存Dashboard/ResumeのDTO/分類/順序/重複/上限/Session選択/GET-onlyを回帰。Approval/Task/Search/Artifact/Settings/Backup/Restoreに回帰なし |
| S3-15 | 新Schemaを採る場合empty→head、0007→0008、旧/新Backup Restore、FK/integrity、Owner判断JSONとToday選択の復元を隔離環境で確認 |
| S3-16 | Ownerが30秒以内に「今日の対象、候補理由、Blocked、判断待ち、再開地点」を識別し、「採用」が実行や正式Decision確定を意味しないと説明できる |

## 13. リスクと最終判定

主なリスクは、予定範囲のNext Action判断を縮小すること、Owner判断時刻と最新AI Session時刻を分離すること、日別計画のtimezone変更、競合によるJSON上書き、上限外候補の欠落、保留の不可視化である。
専用Read、全提案Review、CAS、独立した日別参照、既存Read境界維持を推奨しているが、実装での証明は未実施である。

静的調査と基準Commit照合はPASS。
Step 2 COMPLETEは既存文書と依頼条件で確認した。
テスト、実画面、実DB、remote最新HEAD、Screen reader、将来Migrationは今回NOT TESTED。
Production Code変更、Commit、Push、Merge、Deployは未実施。

**GO WITH CHANGES**：調査に必要な実装根拠は確認でき、Design Contractレビューへ進める。
D1〜D13、特にD2/D8/D11をOwnerが確定するまでは実装開始を保留する。
選択肢を承認した後も、Phase 10全体の完了判定は残るTask成熟化、Context Health等の契約とGateに従う。

基準資料：[対象Commit](https://github.com/p156/ai-project-os/commit/037e9cf04ba71fb1c2b72504d732d6f35f16ec49)、[TODO](https://github.com/p156/ai-project-os/blob/037e9cf04ba71fb1c2b72504d732d6f35f16ec49/docs/TODO.md)、[実装計画](https://github.com/p156/ai-project-os/blob/037e9cf04ba71fb1c2b72504d732d6f35f16ec49/docs/13_implementation-plan.md)、[Step 2 Gate](https://github.com/p156/ai-project-os/blob/037e9cf04ba71fb1c2b72504d732d6f35f16ec49/docs/phase10-step2-read-ui-gate.md)。

## Step 3G SEC04／S3-10 Owner承認済み修正（2026-10-17）

初回Acceptanceで、未登録Toolが公開境界でINTERNAL_ERRORへ正規化される差を確認した。Ownerは専用分類を導入する修正案2を承認した。未登録ToolだけTOOL_NOT_FOUNDへ変更し、正常Tool／引数Validation／内部例外／23 Tool／8 AI Action／Owner判断権限は維持する。公開契約の詳細は07_mcp.mdの同日追記を正とする。過去の初回FAILを保持し、再検証結果はStep 3Gの隔離検証報告へ別記する。S3-16は別作業、Step 3G全体NO-GOとPhase 10未完了を維持する。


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
