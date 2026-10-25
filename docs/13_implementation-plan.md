# 13. 実装計画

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

## 現行工程：Step 4確定とStep 5A（2026-10-22）

Owner GOにより[Step 4契約](phase10-step4-contract.md)と[Step 5〜7 Acceptance](phase10-step5-7-plan.md)を確定文書化する。
基準mainはfec53bbf6138266ebe4877a2f40dd2e910bf4f96。Step 3Gはクローズ/統合済みで、以下の統合待ちは履歴である。
Step 5Aは[基準固定と静的検証準備](phase10-step5a-baseline.md)、5B〜5FはTask最小成熟化、Step 6はTop Action、Step 7は全体Gateとする。
5B以降の実装、Migration実行、commit/push/merge、Deploy、実Owner Data操作は今回許可に含まれない。
TaskはBlock理由/担当/固有の次行動とrevisionを追加予定。旧入力互換と閲覧時点CASの残存制約を明記する。
Subtask/Task間Blocking/Next Action直接判断を独立後続へ、Context Health品質判定をPhase 12へ移す。
未完了要件は削除せず、Step 4対応表の受入条件と追跡IDを維持する。
新30秒評価P10-01はStep 2 PASSとS3-16例外を流用しない。
S3-16は過去FAIL＋EXCEPTION_ACCEPTED、元30秒NOT_VERIFIEDを保持する。
S5/S6/P10は全件NOT TESTED、Phase 10全体は未完了である。

## Step 3G Owner正式クローズ（2026-10-21・現行）

**CLOSED／OWNER_APPROVED**。Ownerが最終監査GO提案を受けて正式クローズを承認。Acceptanceは **35 PASS／S3-16 過去FAIL＋EXCEPTION_ACCEPTED**、通常PASSへ変更しない。全面日本語化・日時表示修正・Owner UI承認・最終回帰を確定記録した。

[クローズ記録](phase10-step3g-close.md)・[正式Matrix](evidence/phase10-step3g/acceptance-matrix.md)・[警告491件の追跡](phase10-step3g-warnings.md)。Frontend82 PASS、Backend968 PASS、Ruffと実Edge回帰PASS。残存リスクと試験時点はクローズ記録参照。

GitHub main統合のcommit/push/mergeは別途Owner承認待ち。Deploy・実データMigrationは禁止。**Phase 10全体のCOMPLETEは宣言しない。** 過去節のNO-GO・Owner待ちは当時の履歴であり、現行状態は本記録。


## 最終Gate監査時点の記録（クローズ承認前の履歴）

監査提案は **GO（S3-16のOwner例外承認付きでクローズ可能）**。クローズ確定はOwner承認待ち。36項目は35 PASS／S3-16は過去FAIL＋EXCEPTION_ACCEPTED、通常PASSにしない。JP-G01〜05はPASS、JP-G06は日時修正後のOwner UI承認APPROVED。

監査再実行：Frontend82 PASS、Backend全体968 PASS／491 warnings、Ruff check・format PASS。実Edge native32画面／41計測、read・承認/復元E2E PASS。日時後書込とJP-F01取得/Token回帰は既存の最新PASS証拠を照合し、今回再実行と区別した。API/DB/MCP集合/権限境界は承認済み変更範囲を維持。

[監査報告](../../../outputs/step3g-final-audit-20261021/report.md)・[36項目](../../../outputs/step3g-final-audit-20261021/acceptance-matrix.md)・[日本語UI25分類](../../../outputs/step3g-final-audit-20261021/inventory.csv)・[残存英語と理由](../../../outputs/step3g-final-audit-20261021/residual-english.csv)。commit/push/merge・Deploy・実データMigrationを行わず、Phase 10 COMPLETEを宣言しない。


## 13.1 目的

本章では、01〜12で定義したAI Project OSの設計を、実装可能な開発PhaseとTaskへ分解する。

目的は以下である。

- 実装順序を固定する
- 依存関係を明確にする
- MVPに不要な機能の先行実装を防ぐ
- 各Phaseの完了条件を定義する
- Technical Spikeで高リスク要素を先に検証する
- 各Phase終了時点で動作確認可能な状態を維持する

---

# 13.2 基本方針

実装は以下の順序を基本とする。

```text
Phase 0   Technical Spike
Phase 1   Foundation / Core / Database
Phase 2   Project / Goal / Task
Phase 3   Decision / Context / Note / Artifact
Phase 4   Search / Context Engine
Phase 5   Web UI
Phase 6   MCP
Phase 7   Approval / Security
Phase 8   Backup / Recovery
Phase 9   Conversational Action Loop / AI Work Continuity
Phase 10  Daily Project Surface / Today / Resume UI
Phase 11  Local Markdown Source / External Context
Phase 12  Knowledge Lifecycle / Context Quality
Phase 13  Upgrade-safe Packaging / Operations
```

UIを先に完成させてBackendを後付けする方式は採用しない。

Core DomainとApplication Serviceを先に安定させ、REST API、UI、MCPをその上に構築する。

---

# 13.3 Dependency Overview

```text
Technical Spike
      │
      ▼
Foundation / Database
      │
      ├─────────────┐
      ▼             ▼
Project Core     Activity
      │             │
      ▼             │
Goal / Task         │
      │             │
      ▼             │
Decision / Context / Artifact
      │
      ▼
Search / Context Engine
      │
      ├───────────────┐
      ▼               ▼
REST / Web UI        MCP
      │               │
      └───────┬───────┘
              ▼
      Approval / Security
              │
              ▼
      Backup / Recovery
              │
              ▼
          Packaging
              │
              ▼
      Release Validation
```

---

# 13.4 Repository構成

初期候補：

```text
ai-project-os/
├─ backend/
│  ├─ app/
│  │  ├─ api/
│  │  ├─ application/
│  │  ├─ domain/
│  │  ├─ infrastructure/
│  │  ├─ mcp/
│  │  ├─ security/
│  │  └─ main.py
│  ├─ migrations/
│  ├─ tests/
│  └─ pyproject.toml
│
├─ frontend/
│  ├─ src/
│  ├─ public/
│  ├─ tests/
│  └─ package.json
│
├─ packaging/
│  ├─ pyinstaller/
│  └─ scripts/
│
├─ docs/
│
├─ scripts/
│
├─ .github/
│  └─ workflows/
│
├─ README.md
├─ LICENSE
└─ .gitignore
```

実装開始時にFramework固有構成へ調整する。

---

# 13.5 Phase 0 — Technical Spike

## 目的

本格実装前に、後戻りコストが高い技術要素を最小Prototypeで検証する。

## Task 0.1 Backend起動

最小FastAPI Applicationを作成する。

Endpoint：

```text
GET /health
```

期待：

```json
{
  "status": "ok"
}
```

---

## Task 0.2 SQLite

最小SQLite Databaseを作成する。

確認：

- File生成
- Transaction
- Foreign Key
- WAL
- 再起動後Data保持

---

## Task 0.3 Frontend Static Delivery

FrontendをBuildし、FastAPIからStatic Assetを配信する。

確認：

```text
GET /
→ Web UI表示
```

Development Serverを使わないRelease構成を確認する。

---

## Task 0.4 Browser Auto Open

Server Ready後に既定Browserを開く。

起動前にBrowserを開かない。

---

## Task 0.5 PyInstaller

FastAPI + SQLite + Static FrontendをOne-folderでPackagingする。

Clean Environmentで起動確認する。

---

## Task 0.6 Single Instance

Windows Mutex等で二重起動を検出する。

Second Instance起動時に既存UIを開く。

---

## Task 0.7 System Tray

Trayから：

- Open
- Exit

を実行できるPrototypeを作成する。

Packaging後も動作することを確認する。

---

## Task 0.8 MCP Spike

MCP SDKを利用して最小Toolを1つ実装する。

例：

```text
ping
```

または：

```text
get_app_info
```

stdio / Streamable HTTPのClient互換性を確認する。

---

## Task 0.9 User Data Directory

```text
%LOCALAPPDATA%\AIProjectOS
```

相当のDirectoryへSQLiteを書き込み、Packaging後も正常動作することを確認する。

---

## Phase 0 完了条件

以下が同時に成立すること。

1. EXEからFastAPIが起動する。
2. BrowserでFrontendが表示される。
3. SQLiteへ保存できる。
4. 再起動後もDataが残る。
5. 二重起動を防止できる。
6. Trayから終了できる。
7. MCP Clientから最小Toolを呼べる。
8. Python未導入環境で起動できる。
9. Node.js未導入環境で起動できる。

ここで成立しない要素があればArchitectureを修正してからPhase 1へ進む。

---

# 13.6 Phase 1 — Foundation / Core / Database

## Task 1.1 Project Setup

- Python Project
- Dependency管理
- Test Framework
- Linter / Formatter
- Configuration
- Logging

---

## Task 1.2 Layer構成

最低限：

```text
domain
application
infrastructure
api
mcp
```

を分離する。

API / MCPからSQLiteを直接操作しない。

---

## Task 1.3 Database Engine

実装：

- SQLite Connection
- Foreign Keys ON
- WAL
- Transaction
- Migration基盤
- Schema Version

---

## Task 1.4 ID

UUID生成を共通化する。

EntityごとにID生成実装を重複させない。

---

## Task 1.5 Time

Database保存日時はUTCへ統一する。

UI表示時にLocal Timeへ変換する。

---

## Task 1.6 Base Repository

必要な範囲でRepository Patternを実装する。

過剰なGeneric Repositoryを作らず、Domain操作に必要なInterfaceを定義する。

---

## Task 1.7 Activity

Activity記録基盤を実装する。

WRITE時に：

- actor
- operation
- target
- before
- after
- request_id

を記録可能にする。

---

## Task 1.8 Error Model

共通Application Error：

- NOT_FOUND
- VALIDATION_ERROR
- CONFLICT
- INVALID_STATE
- STORAGE_ERROR
- INTERNAL_ERROR

を定義する。

---

## Task 1.9 API Foundation

- /api/v1
- Error Handler
- Request ID
- Validation
- /health
- /health/detail

---

## Phase 1 完了条件

1. Migrationで空Databaseを構築できる。
2. Transaction Testが通る。
3. Activityを記録できる。
4. API Error Formatが統一される。
5. Health Checkが成功する。
6. Unit Test基盤が動作する。

---

# 13.7 Phase 2 — Project / Goal / Task

## Task 2.1 Project Domain

実装：

- Create
- Read
- Update
- Archive
- Status

---

## Task 2.2 Project API

```text
GET    /projects
POST   /projects
GET    /projects/{id}
PATCH  /projects/{id}
POST   /projects/{id}/archive
```

---

## Task 2.3 Goal Domain

実装：

- Parent / Child
- Current State
- Completion Criteria
- Priority
- Archive

---

## Task 2.4 Goal Cycle Validation

以下を拒否する。

```text
A → B → C → A
```

自分自身をParentにする操作も拒否する。

---

## Task 2.5 Goal API

- List
- Tree
- Create
- Update
- Move
- Archive

---

## Task 2.6 Task Domain

実装：

- TODO
- IN_PROGRESS
- BLOCKED
- COMPLETED
- CANCELLED
- Priority
- Due Date

---

## Task 2.7 Task State Transition

不正遷移をDomain Ruleとして検証する。

具体的遷移表は実装時に確定しTestで固定する。

---

## Task 2.8 Task API

- List
- Create
- Get
- Update
- Complete
- Archive

---

## Task 2.9 Project Boundary

Goal / Taskが別Project Entityを参照できないことをTestする。

---

## Phase 2 完了条件

1. Project CRUD相当操作が可能。
2. Goal Treeを構築できる。
3. Goal循環を拒否する。
4. Taskを作成・更新・完了できる。
5. Project跨ぎRelationを拒否する。
6. 全WRITEがActivityへ記録される。

---

# 13.8 Phase 3 — Decision / Context / Note / Artifact

## Task 3.1 Decision

Status：

```text
DRAFT
ACTIVE
SUPERSEDED
REJECTED
```

MVPではACTIVE化の最終Security FlowはPhase 7で完成させる。

---

## Task 3.2 Decision History

Decision置換関係を保持する。

ACTIVE Decisionを内容上書きだけで履歴消失させない。

---

## Task 3.3 Context

実装：

- Type
- Title
- Content
- Source
- Goal Relation
- Task Relation
- Created By

---

## Task 3.4 Note

未整理情報を保存できる。

Inbox利用を前提とする。

---

## Task 3.5 Artifact Metadata

実装：

- Name
- Description
- Type
- MIME
- SHA-256
- File Size
- Current Version
- Goal / Task Relation

---

## Task 3.6 Artifact Storage

物理構成：

```text
artifacts/
└─ project-id/
   └─ artifact-id/
      ├─ v001/
      └─ v002/
```

PathはApplication側で生成する。

---

## Task 3.7 Artifact Version

VersionをImmutableとして保存する。

同一Versionを上書きしない。

---

## Task 3.8 Upload Validation

- Size
- Path
- Filename
- MIME
- Temporary File
- Cleanup

---

## Phase 3 完了条件

1. Decision Draftを作成できる。
2. Contextを登録できる。
3. Noteを登録できる。
4. ArtifactをUploadできる。
5. Version追加できる。
6. SHA-256を保存できる。
7. Path Traversal Testが通る。
8. Activityへ変更が記録される。

---

# 13.9 Phase 4 — Search / Context Engine

## Task 4.1 FTS

SQLite FTS5をPrototypeする。

日本語検索品質を実データで確認する。

---

## Task 4.2 Search Index

対象：

- Project
- Goal
- Task
- Decision
- Context
- Note
- Artifact Metadata

---

## Task 4.3 Global Search

```text
GET /search
```

を実装する。

---

## Task 4.4 Query Interpreter

MVP：

- Keyword
- Decision Hint
- Task Hint
- Artifact Hint
- Recent Hint

---

## Task 4.5 Candidate Retrieval

Entity Type別にCandidateを取得する。

---

## Task 4.6 Ranking

実装：

- Base Priority
- Text Relevance
- Goal Bonus
- Status Bonus
- Recency Bonus

---

## Task 4.7 Deduplication

MVP：

- Entity ID
- Source Relation
- Normalized Exact Text
- Hash

---

## Task 4.8 Budget

- max_items
- max_characters

を適用する。

---

## Task 4.9 Context Package

```text
build_context_package
```

Application Serviceを完成させる。

---

## Task 4.10 Debug Information

- Selection Reason
- Score
- Truncated
- Candidate Count

をDebug Modeで取得可能にする。

---

## Phase 4 完了条件

1. Project情報を検索できる。
2. ACTIVE DecisionがDRAFTより優先される。
3. Active Taskが完了Taskより優先される。
4. Goal指定がRankingへ反映される。
5. max_itemsを超えない。
6. max_charactersを超えない。
7. Context Packageを生成できる。
8. Selection Reasonを確認できる。

---

# 13.10 Phase 5 — Web UI

## Task 5.1 Frontend基盤

- Routing
- API Client
- Error Handling
- Loading
- Toast
- Layout

---

## Task 5.2 App Shell

- Sidebar
- Header
- Global Search
- MCP Status placeholder

---

## Task 5.3 Dashboard

表示：

- Recent Projects
- Active Tasks
- Blocked Tasks
- Pending Approval placeholder
- Recent Activity

---

## Task 5.4 Project List / Overview

Project作成・選択・概要表示。

---

## Task 5.5 Goal UI

- Tree
- Detail
- Create
- Edit
- Move

---

## Task 5.6 Task UI

- List
- Filter
- Create
- Edit
- Status変更

---

## Task 5.7 Decision UI

- ACTIVE / DRAFT / HISTORYを明確に分離する
- Decision Detailを表示する
- DRAFT Decisionを作成・編集できるようにする
- Decision Reviewを実装する
- Reason / Related Goal / Created Byを確認可能にする
- OwnerがWeb UIからDRAFT DecisionをACTIVE化できるようにする
- AI / MCPからの直接ACTIVE化はPhase 5では実装しない
- Approval WorkflowはPhase 5では実装しない

---

## Task 5.8 Context UI

- List
- Search
- Filter
- Detail

Context EditはBackend / APIで可能にする。

専用Context Edit UIはPhase 5 Gateの必須要件としない。

External Context SourceはPhase 5対象外とする。

---

## Task 5.9 Inbox

Note一覧・整理。

Convert機能は必要性に応じて後半へ回してよい。

---

## Task 5.10 Artifact UI

- List
- Upload
- Detail
- Current Version
- Add Version
- Version History
- Current Version Download
- Historical Version Download

Artifact Diffおよび高度なPreviewはPhase 5対象外とする。

---

## Task 5.11 Activity UI

- Timeline
- Filter
- Detail

---

## Task 5.12 Context Preview

AIへ渡されるContext Packageを表示する。

---

## Phase 5 完了条件

OwnerがMCPを使わなくてもWeb UIだけで主要Project Dataを管理できる。

---

# 13.11 Phase 6 — MCP

## Task 6.1 MCP Server Foundation

TransportをPhase 0の結果から確定する。

---

## Task 6.2 READ Tools

実装：

1. search_projects
2. get_project
3. get_project_state
4. get_goal
5. list_tasks
6. search_knowledge
7. list_decisions
8. search_artifacts
9. get_recent_activity
10. build_context_package

---

## Task 6.3 WRITE Tools

実装：

11. create_task
12. update_task
13. add_context
14. add_note
15. create_decision_draft
16. register_artifact

---

## Task 6.4 Activity Integration

AI WRITEへ：

```text
actor_type = AI_AGENT
```

を記録する。

---

## Task 6.5 Schema Validation

全Tool Inputを厳格にValidationする。

---

## Task 6.6 MCP UI Status

- Enabled
- Transport
- Last Request
- Last AI Write

表示可能な範囲で実装する。

---

## Phase 6 完了条件

AI ClientからProject Contextを取得し、Task / Context / Note / Decision Draftを安全に更新できる。

---

# 13.12 Phase 7 — Approval / Security

## Task 7.1 Approval Domain

Status：

```text
PENDING
APPROVED
REJECTED
EXECUTED
CONFLICTED
```

実際のSchemaとの整合を確認し、必要なら既存Status定義をMigrationする。

---

## Task 7.2 Protected Operation

AI / MCPから要求される以下の操作をApproval経由にする。

- Decision Activation
- Decision Supersede

Owner本人がWeb UIから明示的に行うDRAFT → ACTIVEはOwner Direct Actionとして扱い、Approvalを必須としない。

AI / MCPからOwner Direct Actionを直接実行できない権限境界を維持する。
---

## Task 7.3 MCP Protected Tools

17. request_decision_activation
18. request_decision_supersede

を実装する。

---

## Task 7.4 Approval UI

- List
- Review
- Before / After
- Approve
- Reject

---

## Task 7.5 Stale Approval

FingerprintまたはEntity Version方式を実装する。

---

## Task 7.6 Replay Protection

同一Approvalの二重実行を拒否する。

---

## Task 7.7 Local API Security

Phase 0〜6の実装構成に合わせて：

- Loopback
- Session Token
- Origin
- Host
- CSRF

を完成させる。

---

## Task 7.8 XSS / Output Safety

AI生成文章を含む全表示箇所を確認する。

---

## Task 7.9 Limits

- Request Size
- Upload Size
- Search Limit
- Context Limit

を適用する。

---

## Task 7.10 Security Tests

10_security.mdのTest Caseを実装する。

---

## Phase 7 完了条件

AIがProtected Operationを直接実行できず、Owner承認なしにDecision確定状態を変更できない。

---

# 13.13 Phase 8 — Backup / Recovery

## Task 8.1 SQLite Snapshot

SQLite Backup API等を利用する。

---

## Task 8.2 Backup Package

- Database
- Artifact
- Recovery Settings
- Manifest

---

## Task 8.3 Hash Verification

Database / ArtifactのSHA-256を検証する。

---

## Task 8.4 Backup UI

- Create
- List
- Status
- Verification Result

---

## Task 8.5 Pre-Migration Backup

Restoreでは検証済みEmergency Backupを作成してからWorking DBだけをMigrationする。
一般Launcher UpgradeへのPre-Migration Backup統合は未実装としてUpgrade工程へ残す。

---

## Task 8.6 Restore Validation

Step 3のApplication Service・Archive Security・Current Data非変更Testを実装。
実装詳細は[Restore Validation](phase8-restore-validation.md)を参照。Step 4 CoreとStep 5 Owner APIから利用する。

- Format
- Schema
- Hash
- Integrity
- Disk Space

---

## Task 8.7 Emergency Backup

Restore前にCurrent StateをBackupする。

Step 4で準備前と切替直前のEmergency Packageを作成し、検証後もbackups/emergencyへ保持する。

---

## Task 8.8 Controlled Restore

Working Areaで検証後に切り替える。

Step 4でCoreと失敗注入Testを実装。[Restore Core](phase8-restore-core.md)を参照。
Step 5でRestore API、Review、Owner Confirmation、Restart / Recovery Blocking UIを追加。
自動Restartは提供しない。
Step 6で250 MiB実測、6地点のProcess強制終了、実Launcher再起動を含むBrowser E2Eを確認した。
実電源断耐久性の完全保証は対象外であり、証跡は[Final Gate](phase8-backup-restore.md)へ整理する。

---

## Task 8.9 NAS

MVPに含める場合：

- Backup Root設定
- UNC Path
- Copy Failure
- Network Disconnect

を検証する。

---

## Phase 8 完了条件

Backup Packageを作成し、別の空環境へRestoreして同一Project DataとArtifactを復旧できる。

---

# 13.14 Phase 9 — Conversational Action Loop / AI Work Continuity

2026-10-06: **Phase 9 COMPLETE**。Step 6で実stdio、Owner Approval、Process Restart、別環境Restore後のResumeと既存Browser回帰を確認した。Backend 451 passed、Frontend Unit22 passed、実Edge PASS。証跡とScopeは[Phase 9 Final Gate](phase9-final-gate.md)を正とする。次工程はPhase 10。

Step 5は3 MCP ToolをApplicationへの薄いAdapterとして公開した。公開数23、WriteはStep 5Aの8 Actionのみ。Migration Headは0007を維持する。

Step 5Aは[Write Contracts](phase9-work-session-write-contracts.md)とApplication Boundary補強、既存MCPのRequest ID整合を行った。新3 Toolの公開はStep 5、End-to-End AcceptanceはStep 6で完了。

Phase 9 Step 3Aの[Read Model Contracts](phase9-read-model-contracts.md)をRead Model実装の正とする。Step 3Aは契約補完とResume Point Validator修正、Step 3はRead Model、Step 4はHTTP Read、Step 5はMCP公開である。Phase 10 UIは未実装。

Work Session Write HTTP APIは契約のみで今回のFinal Gate対象外。一般Launcher UpgradeのPre-Migration BackupはPhase 8.8の未完了項目をPhase 13.1で回収し、Phase 9 COMPLETEを理由に完了扱いにしない。

Phase 9では、Project Overview、Resume Package、Work Session、Handoff、Proposed Actionを既存のApplication / Activity / Approval / MCP境界へ追加する。Work Session Status、Resume Point、JSON上限、3 MCP Tool、Project Boundary、Backup / Restore契約は各設計章を正とする。

## Phase 9 完了条件

- Project OverviewとResume Packageの固定上限付きRead Modelがある
- Work SessionのStatus遷移と異常終了時のRecovery Policyが検証されている
- Handoff / Proposed ActionがOwner確定事実と分離されている
- Activity / Request ID / Operation ID / Work Session IDを追跡できる
- Approval BoundaryとMCP safeguardsが回帰していない
- Phase 8 Backup / Restoreで新Schemaを検証できる

# Phase 10 — Daily Project Surface / Today / Resume UI

Phase 10はPhase 9のOverview、Resume Package、Handoff APIを利用するDashboard、Today、Resume UIを実装する。Work SessionのDomain契約やMCP ToolをPhase 10で再定義しない。

## Phase 10 Step 2 の部分完了（2026-10-14）

Step 2は既存Overviewを用いたDashboardとRead-only Resume UIを先行実装する工程とする。
S2-01〜12はPASS、Backend451（再起動後の既存検証）、Frontend42（P1修正後の最終再実行）、実Edge200%と390px、既存Browser回帰、Owner30秒評価を確認した。
Frontend以外の実装変更はなく、Migration0007とMCP23を維持する。
P1の旧Context遅延応答を共通画面世代で拒否し、S2-05・S2-10を再検証してPASS。
Focus Raceの旧FAILは1440pxで非表示のメニューボタンへのfocusを前提にした試験誤りだった。表示中のProject選択欄にfocusが成立したことをassertし、旧成功・失敗後の保持を確認した。
実Edge100%/200%、390px、Keyboard/Focus/ARIA、既存Backup/RestoreのEdge回帰も最終コードでPASS。
Backendは今回再実行していない。Backend/API/Domain/Schema/Migration/MCPの差分なし。
証拠と残る範囲は[Step 2 Gate](phase10-step2-read-ui-gate.md)に記録した。
Phase 10全体COMPLETEではなく、実装は未Commitの作業ブランチに保持している。

後工程はToday/Task/Owner判断の契約確定、必要なSchema、Service、HTTP、Write UI、Phase 10全体Gateの順に進める。
Schema先行の旧Step 2案は後工程へ移す。
Step 2にTodayの選択や実行、判断保存、新API、Session一覧を含めない。

# Phase 11 — Local Markdown Source / External Context

Phase 11はRead-onlyのLocal Markdown SourceとExternal Contextを追加する。External ContentはUntrusted Dataとして既存Context Engineへ統合する。

# Phase 12 — Knowledge Lifecycle / Context Quality

Phase 12はContextのLifecycle、Freshness、品質評価を追加する。Embedding / Vector DBは実測に基づく後続判断とし、Phase 9では導入しない。

# Phase 13 — Upgrade-safe Packaging / Operations

## Task 13.2 Release Frontend Build

Static Assetを生成する。

---

## Task 13.3 PyInstaller

One-folder Packageを生成する。

---

## Task 13.4 Launcher

- Single Instance
- Port
- Server
- Browser
- Tray
- Shutdown

を統合する。

---

## Task 13.5 User Data

%LOCALAPPDATA%相当へDataを保存する。

---

## Task 13.6 Diagnostics

- Version
- Commit
- Schema
- Data Directory
- Backup
- MCP

---

## Task 13.7 ZIP Release

例：

```text
AIProjectOS-v0.1.0-win-x64.zip
```

を生成する。

---

## Task 13.8 SHA-256

Release Package Hashを生成する。

---

## Phase 13 完了条件

Clean Windows EnvironmentでZIP展開後、EXEを起動するだけで利用できる。

---

## Task 13.9 Fresh Install

Python / Node.jsなし環境で確認する。

---

## Task 13.10 Persistence

- Project作成
- Exit
- Restart
- Data確認

---

## Task 13.11 Core Workflow

実際に：

```text
Project
→ Goal
→ Task
→ Decision Draft
→ Context
→ Artifact
```

を作成する。

---

## Task 13.12 AI Workflow

AI Clientから：

```text
search_projects
→ get_project_state
→ build_context_package
→ create_task
→ create_decision_draft
```

を実行する。

---

## Task 13.13 Approval Workflow

```text
AI request
→ Pending Approval
→ Owner Review
→ Approve
→ Decision ACTIVE
```

を確認する。

---

## Task 13.14 Backup / Restore

作成したProjectをBackupし、空環境へRestoreする。

---

## Task 13.15 Upgrade

旧Version Dataから新VersionへMigrationする。

---

## Task 13.16 Failure Tests

最低限：

- Kill Process
- Port Conflict
- Disk Full Simulation
- Missing Artifact
- Invalid Backup
- Stale Approval
- Invalid MCP Input

---

## Phase 13 Release Validation 完了条件

主要User FlowとRecovery FlowがClean Environmentで再現可能であり、Critical Bugが残っていないこと。

---

# 13.16 Test Strategy

## Unit Test

対象：

- Domain Rule
- Validation
- Ranking
- Deduplication
- Path
- Hash
- Approval

## Integration Test

対象：

- Repository
- SQLite
- API
- Artifact Storage
- Backup
- Migration

## End-to-End Test

対象：

- Browser UI
- Core Workflow
- Approval
- Backup / Restore

## MCP Integration Test

対象：

- Tool Schema
- READ
- WRITE
- Protected Write Request

---

# 13.17 Test Data

固定Fixtureを用意する。

例：

```text
Project A
├─ Goal A1
├─ Goal A2
├─ Task TODO
├─ Task IN_PROGRESS
├─ Decision ACTIVE
├─ Decision DRAFT
├─ Context
├─ Note
└─ Artifact

Project B
└─ Cross Project Validation用
```

Context Engine用に大量Dataset Generatorも用意する。

---

# 13.18 Definition of Done

各TaskはCodeを書いただけで完了としない。

最低条件：

1. 実装
2. Validation
3. Error Handling
4. Test
5. Activity連携（該当時）
6. Security確認（該当時）
7. Documentation更新（仕様変更時）
8. Manual Smoke Test（UI等）

---

# 13.19 実装中の仕様変更

設計と実装が食い違った場合、Codeだけを正として放置しない。

手順：

```text
Issue発見
   │
   ▼
設計変更が必要か判断
   │
   ├─ No → Code修正
   │
   └─ Yes
        │
        ▼
      docs更新
        │
        ▼
      Code実装
        │
        ▼
       Test
```

仕様書と実装の乖離を継続させない。

---

# 13.20 Issue運用

実装TaskはGitHub Issueへ分解可能とする。

Label候補：

```text
phase:0-spike
phase:1-core
phase:2-project
phase:3-content
phase:4-context
phase:5-ui
phase:6-mcp
phase:7-security
phase:8-backup
phase:9-packaging
phase:10-release

type:feature
type:bug
type:test
type:docs
type:security
```

個人開発なのでProject Management自体を複雑化しすぎない。

---

# 13.21 Branch方針

個人開発MVPでは単純な運用を推奨する。

例：

```text
main
feature/<name>
fix/<name>
```

大規模Git Flowは不要。

mainは可能な限り起動可能な状態を維持する。

---

# 13.22 Commit方針

例：

```text
feat: add project creation
fix: prevent goal cycle
test: add approval replay tests
docs: update MCP design
build: add pyinstaller config
```

Conventional Commits互換の簡潔な形式を候補とする。

---

# 13.23 CI

初期CI：

```text
Backend Test
Frontend Test
Lint
Build Check
```

Packaging Buildは安定後に追加する。

Release時：

```text
Test
→ Frontend Build
→ Package
→ Smoke Test
→ Hash
→ Release
```

---

# 13.24 実装優先順位

優先度A：

- Data Integrity
- Project / Goal / Task
- Decision
- Context
- Artifact
- Activity
- Search
- Context Package
- MCP
- Approval
- Backup

優先度B：

- Dashboard改善
- Inbox Convert
- Tray補助機能
- NAS Backup
- Automatic Backup

優先度C：

- Dark Theme
- Kanban
- Advanced Analytics
- Auto Update
- Installer
- Semantic Search

UI装飾よりData IntegrityとAI連携を優先する。

---

# 13.25 MVPから除外

実装中に要求が膨らまないよう明示する。

- 独自AI Chat
- AI Model Hosting
- Team
- Account
- Cloud Sync
- Billing
- Subscription
- Mobile App
- Workflow Builder
- Vector Database
- Embedding
- Knowledge Graph
- Plugin Marketplace
- Public REST API
- Remote Web Access
- Automatic Code Execution
- Generic Shell Agent

---

# 13.26 MVP Acceptance Scenario

最終的に以下が成立すれば、AI Project OSの基本価値を確認できる。

### Step 1

OwnerがEXEを起動する。

### Step 2

BrowserでProjectを作成する。

### Step 3

Goal / Task / Decision / Context / Artifactを登録する。

### Step 4

AI ClientからMCP接続する。

### Step 5

Owner：

```text
このプロジェクトの続きをやって
```

### Step 6

AI：

```text
search_projects
get_project_state
build_context_package
```

を利用し、Projectの現在状態を取得する。

### Step 7

AIがTaskやContextを追加する。

### Step 8

AIがDecision Draftを作成する。

### Step 9

AIがActivationを要求する。

### Step 10

OwnerがWeb UIで内容を確認しApproveする。

### Step 11

次回別のAI SessionでもACTIVE Decisionを含むContext Packageを取得できる。

### Step 12

Backupを作成し、別環境へRestoreできる。

これをMVPのEnd-to-End Acceptance Scenarioとする。

---

# 13.27 最初に実装するIssue候補

実装開始時は以下の順で着手する。

```text
#1  Initialize backend project
#2  Add GET /health
#3  Add SQLite spike
#4  Add minimal frontend
#5  Serve frontend from FastAPI
#6  Add Windows user data directory
#7  Package spike with PyInstaller
#8  Add browser auto-open
#9  Add single-instance spike
#10 Add system tray spike
#11 Add MCP ping spike
#12 Validate clean-machine execution
```

これらはPhase 0であり、本体機能を大量実装する前に完了させる。

---

# 13.28 実装開始判定

以下が揃った時点で設計フェーズを一旦完了とみなす。

- Product Scope
- Architecture
- Domain / Database
- REST API
- MCP
- Context Engine
- UI
- Security
- Backup / Recovery
- Packaging
- Implementation Plan

未確定事項は実装SpikeまたはIssueとして明示し、設計段階で無理に推測して固定しない。

---

# 13.29 次の作業

設計書作成後は、追加の抽象設計書を増やすよりPhase 0へ進む。

最初の実装目標：

```text
AIProjectOS.exe
      │
      ▼
FastAPI
      │
      ├─ GET /health
      └─ Static Frontend
              │
              ▼
          Browser表示

SQLite
└─ Test Data保存

MCP
└─ ping Tool
```

このTechnical Spikeが成功した時点で、本体実装を開始する。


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
