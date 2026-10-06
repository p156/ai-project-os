# 05. データベース設計

## 5.1 目的

本章では、AI Project OS のMVPで使用するSQLite Databaseの論理・物理設計を定義する。

対象Entity：

- Project
- Goal
- Task
- Context
- Decision
- Artifact
- Artifact Version
- Note
- Activity
- Approval

前提：

- 完全個人利用
- SQLiteを使用
- ORMはSQLAlchemyを第一候補とする
- MigrationはAlembicを第一候補とする
- Artifact本体はDatabaseへ格納しない
- AIおよびWeb UIはDatabaseへ直接アクセスしない
- 重要な履歴を物理削除で失わない

---

## 5.2 基本方針

### DB-001 主キー

内部主キーにはUUIDを使用する。

SQLite上ではTEXTとして保存する。

例：

```text
550e8400-e29b-41d4-a716-446655440000
```

理由：

- Artifactのディレクトリ名等にも利用可能
- 将来Export / Importする際にID衝突を抑制できる
- Entity種別を跨いだ外部参照を扱いやすい

UUID Versionは実装開始時に確定する。

---

### DB-002 日時

日時はUTCを基準に保存する。

UI表示時にローカル時刻へ変換する。

推奨表現：

```text
ISO 8601
2026-09-24T12:34:56.123Z
```

ORM上の実装方式は使用するSQLite Driverとの整合性を確認して決定する。

---

### DB-003 論理削除

重要Entityは原則として物理削除しない。

基本方針：

- Project：Archive
- Goal：Archive
- Task：CANCELLEDまたはArchive
- Decision：状態遷移
- Artifact：削除要求をPROTECTED_WRITE化
- Activity：削除不可を基本
- Approval：履歴保持

必要なEntityには `archived_at` を設ける。

---

### DB-004 外部キー

SQLiteのForeign Key制約を有効化する。

起動時に以下相当を有効にする。

```sql
PRAGMA foreign_keys = ON;
```

---

### DB-005 WAL

通常運用ではWAL Modeを第一候補とする。

```sql
PRAGMA journal_mode = WAL;
```

実装時にBackup方式およびEXE終了処理との整合性を検証する。

---

## 5.3 ER概要

```text
Project
 │
 ├──< Goal
 │     │
 │     └──< Goal (self reference)
 │
 ├──< Task >── Goal
 │
 ├──< Context
 │
 ├──< Decision
 │
 ├──< Artifact
 │      │
 │      └──< ArtifactVersion
 │
 ├──< Note
 │
 ├──< Activity
 │
 └──< Approval

Goal
 ├──< Task
 ├──< Context
 ├──< Decision
 └──< Artifact

Task
 ├──< Context
 └──< Artifact

Decision
 └── Decision (supersedes)
```

MVPでは過度な汎用Relation Tableを導入せず、主要Relationを明示的なForeign Keyで表現する。

複雑な多対多Relationが必要になった場合のみ追加する。

---

# 5.4 projects

Projectのルート情報。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| name | TEXT | NO | | Project名 |
| description | TEXT | YES | | 説明 |
| status | TEXT | NO | | ACTIVE / PAUSED / COMPLETED / ARCHIVED |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |
| archived_at | TEXT | YES | | Archive日時 |

Index：

- idx_projects_status
- idx_projects_updated_at

制約：

```text
status ∈ ACTIVE, PAUSED, COMPLETED, ARCHIVED
```

---

# 5.5 goals

Project内の達成目標。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | NO | FK projects.id | 所属Project |
| parent_goal_id | TEXT | YES | FK goals.id | 親Goal |
| title | TEXT | NO | | Goal名 |
| description | TEXT | YES | | 説明 |
| current_state | TEXT | YES | | 現状 |
| completion_criteria | TEXT | YES | | 完了条件 |
| status | TEXT | NO | | PLANNED / ACTIVE / BLOCKED / COMPLETED / ARCHIVED |
| priority | INTEGER | NO | | 優先度 |
| sort_order | INTEGER | NO | | 同階層表示順 |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |
| completed_at | TEXT | YES | | 完了日時 |
| archived_at | TEXT | YES | | Archive日時 |

Index：

- idx_goals_project_id
- idx_goals_parent_goal_id
- idx_goals_status
- idx_goals_project_status

Rule：

- parent_goal_idのGoalは同一project_idでなければならない
- 自分自身をparent_goal_idに指定できない
- 循環参照をApplication Layerで禁止する

SQLiteの単純FKだけでは同一Project制約および循環検出を十分表現できないため、Application Layerでも検証する。

---

# 5.6 tasks

具体的作業。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | NO | FK projects.id | 所属Project |
| goal_id | TEXT | YES | FK goals.id | 関連Goal |
| title | TEXT | NO | | Task名 |
| description | TEXT | YES | | 詳細 |
| status | TEXT | NO | | TODO / IN_PROGRESS / BLOCKED / COMPLETED / CANCELLED |
| priority | INTEGER | NO | | 優先度 |
| due_at | TEXT | YES | | 期限 |
| sort_order | INTEGER | NO | | 表示順 |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |
| completed_at | TEXT | YES | | 完了日時 |
| archived_at | TEXT | YES | | Archive日時 |

Index：

- idx_tasks_project_id
- idx_tasks_goal_id
- idx_tasks_status
- idx_tasks_project_status
- idx_tasks_due_at

Rule：

- goal_id指定時は同一Project内のGoalであること
- COMPLETEDへ遷移した場合completed_atを設定
- COMPLETEDから戻した場合のcompleted_at処理はApplication Layerで統一する

---

# 5.7 contexts

AIおよびOwner向けの構造化Context。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | NO | FK projects.id | 所属Project |
| goal_id | TEXT | YES | FK goals.id | 関連Goal |
| task_id | TEXT | YES | FK tasks.id | 関連Task |
| type | TEXT | NO | | Context Type |
| title | TEXT | NO | | タイトル |
| content | TEXT | NO | | 本文 |
| source | TEXT | YES | | 情報源メモ |
| created_by | TEXT | NO | | OWNER / AI / SYSTEM |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |
| archived_at | TEXT | YES | | Archive日時 |

Context Type：

- REQUIREMENT
- CONSTRAINT
- BACKGROUND
- RESEARCH
- CHARACTER
- WORLD_SETTING
- TECHNICAL
- REFERENCE
- SUMMARY
- OTHER

Index：

- idx_contexts_project_id
- idx_contexts_goal_id
- idx_contexts_task_id
- idx_contexts_type
- idx_contexts_updated_at

---

# 5.8 decisions

確定事項およびDecision Draft。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | NO | FK projects.id | 所属Project |
| goal_id | TEXT | YES | FK goals.id | 関連Goal |
| title | TEXT | NO | | Decision名 |
| decision | TEXT | NO | | 決定内容 |
| reason | TEXT | YES | | 理由 |
| status | TEXT | NO | | DRAFT / ACTIVE / SUPERSEDED / REJECTED |
| supersedes_decision_id | TEXT | YES | FK decisions.id | 置換元Decision |
| created_by | TEXT | NO | | OWNER / AI |
| decided_at | TEXT | YES | | ACTIVE化日時 |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |

Index：

- idx_decisions_project_id
- idx_decisions_goal_id
- idx_decisions_status
- idx_decisions_supersedes

Rule：

- Decision作成時はDRAFTを基本とする
- AI / MCPがDecisionを直接ACTIVE化してはならない
- AI / MCPからのACTIVE化要求はPROTECTED_WRITEとして扱い、Approvalを経由する
- OwnerがWeb UIから明示的に行うDRAFT → ACTIVEはOwner操作として直接実行可能とする
- ACTIVE化時にdecided_atを設定する
- ACTIVE Decisionの内容を単純上書きせず、重要な方針変更は新しいDecisionによる置換を基本とする
- supersedes_decision_idは同一Project内のDecisionのみ指定可能とする
- 置換時は旧ACTIVE DecisionをSUPERSEDEDへ変更する
- Decisionの履歴を物理削除しない

# 5.8.1 approval_requests (Phase 7)

Protected Decision操作の要求と実行結果を監査する。`target_fingerprint`は要求時点の
Canonical Decision JSONに対するSHA-256であり、承認時に不一致なら`CONFLICTED`として
Decision変更を実行しない。承認によるDecision変更とApproval更新は同一Transactionで行う。

---

# 5.9 artifacts

成果物の論理情報。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | NO | FK projects.id | 所属Project |
| goal_id | TEXT | YES | FK goals.id | 関連Goal |
| task_id | TEXT | YES | FK tasks.id | 関連Task |
| name | TEXT | NO | | 表示名 |
| description | TEXT | YES | | 説明 |
| artifact_type | TEXT | NO | | 種別 |
| current_version | INTEGER | NO | | 最新Version番号 |
| search_enabled | INTEGER | NO | | 0 / 1 |
| created_by | TEXT | NO | | OWNER / AI / SYSTEM |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |
| archived_at | TEXT | YES | | Archive日時 |

Index：

- idx_artifacts_project_id
- idx_artifacts_goal_id
- idx_artifacts_task_id
- idx_artifacts_type

---

# 5.10 artifact_versions

Artifactの物理Version情報。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| artifact_id | TEXT | NO | FK artifacts.id | Artifact |
| version | INTEGER | NO | | Version番号 |
| file_name | TEXT | NO | | 元ファイル名 |
| mime_type | TEXT | YES | | MIME Type |
| storage_path | TEXT | NO | | Storage Rootからの相対Path |
| size_bytes | INTEGER | NO | | File Size |
| sha256 | TEXT | NO | | SHA-256 |
| created_by | TEXT | NO | | OWNER / AI / SYSTEM |
| created_at | TEXT | NO | | UTC |

Constraint：

```text
UNIQUE(artifact_id, version)
```

Index：

- idx_artifact_versions_artifact_id
- idx_artifact_versions_sha256

Rule：

- storage_pathは絶対PathではなくStorage Rootからの相対Pathを原則とする
- current_versionはartifact_versionsに存在するVersionを指す
- Version更新はTransactionとStorage操作の整合性を考慮する

---

# 5.11 notes

未整理情報。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | NO | FK projects.id | 所属Project |
| title | TEXT | YES | | タイトル |
| content | TEXT | NO | | 本文 |
| status | TEXT | NO | | INBOX / ORGANIZED / ARCHIVED |
| created_by | TEXT | NO | | OWNER / AI |
| created_at | TEXT | NO | | UTC |
| updated_at | TEXT | NO | | UTC |
| archived_at | TEXT | YES | | Archive日時 |

Index：

- idx_notes_project_id
- idx_notes_status
- idx_notes_updated_at

NoteからContext / Task / Decision等へ整理した場合でも、元Noteを残せる設計とする。

---

# 5.12 activities

監査・作業履歴。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | YES | FK projects.id | 関連Project |
| actor_type | TEXT | NO | | OWNER / AI_AGENT / SYSTEM |
| actor_name | TEXT | YES | | Agent等の表示名 |
| operation | TEXT | NO | | 操作種別 |
| target_type | TEXT | YES | | Entity Type |
| target_id | TEXT | YES | | Entity ID |
| before_json | TEXT | YES | | 変更前JSON |
| after_json | TEXT | YES | | 変更後JSON |
| request_id | TEXT | YES | | Correlation ID |
| user_approved | INTEGER | YES | | 0 / 1 / NULL |
| created_at | TEXT | NO | | UTC |

Index：

- idx_activities_project_id
- idx_activities_created_at
- idx_activities_target
- idx_activities_request_id

Rule：

- Activityは原則更新・削除しない
- API Key等のSecretをbefore_json / after_jsonへ記録しない
- 大容量Artifact本文をActivityへ複製しない

---

# 5.13 approvals

PROTECTED_WRITEの承認要求。

| Column | Type | Null | Constraint | Description |
|---|---|---:|---|---|
| id | TEXT | NO | PK | UUID |
| project_id | TEXT | YES | FK projects.id | 関連Project |
| requested_by_type | TEXT | NO | | AI_AGENT / SYSTEM |
| requested_by_name | TEXT | YES | | Agent名 |
| operation | TEXT | NO | | 要求操作 |
| target_type | TEXT | YES | | 対象Entity |
| target_id | TEXT | YES | | 対象ID |
| payload_json | TEXT | NO | | 実行予定内容 |
| reason | TEXT | YES | | AI等が提示した理由 |
| status | TEXT | NO | | PENDING / APPROVED / REJECTED / CANCELLED / EXPIRED |
| requested_at | TEXT | NO | | UTC |
| resolved_at | TEXT | YES | | UTC |
| executed_at | TEXT | YES | | 実行日時 |
| activity_id | TEXT | YES | FK activities.id | 結果Activity |

Index：

- idx_approvals_status
- idx_approvals_project_id
- idx_approvals_requested_at

重要：

Approvalの承認と実処理を分離する。

```text
PENDING
   │
   ├── APPROVED ──> Execute ──> executed_at
   ├── REJECTED
   ├── CANCELLED
   └── EXPIRED
```

APPROVEDであっても実行に失敗する可能性があるため、`executed_at` を別管理する。

---

# 5.14 Settings

MVPでは設定値のすべてをDatabaseへ入れる必要はない。

以下のようなMachine固有設定はConfig Fileを優先する。

- HTTP Port
- Artifact Root
- Backup Root
- Browser起動設定
- Log Level

ProjectデータとMachine設定を分離する。

SecretはSettings Tableへ平文保存しない。

---

# 5.15 全文検索

MVPではSQLite FTS5の採用を第一候補とする。

検索対象：

- projects.name
- projects.description
- goals.title
- goals.description
- tasks.title
- tasks.description
- contexts.title
- contexts.content
- decisions.title
- decisions.decision
- decisions.reason
- artifacts.name
- artifacts.description
- notes.title
- notes.content

実装方式はDatabase実装時に検証する。

候補：

```text
search_index (FTS5 virtual table)
```

検索IndexにはEntity Type / Entity ID / Project IDを紐付ける。

Artifactファイル本文の抽出・Index化はMVP必須としない。

---

# 5.16 汎用Relationについて

初期設計では以下のような万能Relation Tableを作らない。

```text
entity_relations
source_type
source_id
target_type
target_id
relation_type
```

理由：

- Referential Integrityが弱くなる
- Queryが複雑化する
- MVPでは主要Relationが明確

ただし将来、以下が必要になった場合は導入を検討する。

- Context同士の関連
- Artifactと複数Decisionの関連
- 任意Entity間のReference
- Knowledge Graph

---

# 5.17 Cascade方針

重要データの意図しない連鎖削除を避ける。

原則：

```text
ON DELETE RESTRICT
```

または論理削除を使用する。

Artifact Version等、親Artifactの完全削除が明示承認された場合のみ一括削除可能とする。

Project削除は通常UIではArchiveを使用する。

---

# 5.18 JSON Column方針

SQLiteではJSONをTEXTとして保持可能だが、主要Domain DataをJSON Blobへ押し込まない。

JSON利用対象：

- Activity before / after
- Approval payload
- 将来の可変Metadata

通常検索・Relationに使用する項目は通常Columnとして定義する。

---

# 5.19 Transaction境界

以下は単一Transactionとして扱う。

例：Task更新

```text
BEGIN

UPDATE task
INSERT activity

COMMIT
```

例：Decision置換

```text
BEGIN

UPDATE old_decision -> SUPERSEDED
UPDATE new_decision -> ACTIVE
INSERT activity

COMMIT
```

Artifact登録はファイルシステムとDatabaseの両方を使用するため、単純なDB TransactionだけではAtomicにならない。

推奨：

1. Temporary PathへFile保存
2. Hash検証
3. DB Transaction開始
4. Artifact Metadata作成
5. Final Pathへ安全に移動
6. DB Commit
7. 失敗時Cleanup

詳細はArtifact設計で確定する。

---

# 5.20 Integrity Check

起動時またはMaintenanceで以下を確認可能にする。

- SQLite integrity_check
- Foreign Key violations
- Artifact MetadataとFile存在確認
- Artifact SHA-256確認
- current_version整合性

毎起動時に全Artifact Hashを計算すると重くなるため、Hash全検査は手動Maintenanceまたは必要時に実行する。

---

# 5.21 Migration

Schema変更にはMigration Versionを使用する。

候補：

```text
Alembic
```

アプリ更新時：

```text
起動
 ↓
現在Schema Version確認
 ↓
Backup
 ↓
Migration
 ↓
Migration成功
 ├─ Yes → 起動継続
 └─ No  → Rollback / 起動停止
```

破壊的Migration前にはBackupを作成する。

---

# 5.22 初期Schema作成順

Foreign Key依存を考慮し、概ね以下の順とする。

1. projects
2. goals
3. tasks
4. contexts
5. decisions
6. artifacts
7. artifact_versions
8. notes
9. activities
10. approvals
11. search index

Migration Toolが依存関係を管理するため、実際のMigration Fileでは必要に応じて調整する。

---

# 5.23 Repository Interface

Application LayerはORM Sessionを直接操作せず、RepositoryまたはQuery Service経由を基本とする。

例：

```python
ProjectRepository
    get(project_id)
    search(query)
    save(project)

GoalRepository
    get(goal_id)
    list_tree(project_id)
    save(goal)

TaskRepository
    get(task_id)
    list_by_goal(goal_id)
    list_active(project_id)
    save(task)

DecisionRepository
    get(decision_id)
    list_active(project_id)
    save(decision)
```

具体的なPython Interfaceは実装設計で定義する。

---

# 5.24 Database FileとBackup

Phase 8 Step 3では検証専用DBをread-onlyで開き、Current DBへ接続もMigrationも行わない。
Revision Graph互換性とArtifact三者整合の実装詳細は[Restore Validation](phase8-restore-validation.md)を参照。

Step 4は[Restore Core](phase8-restore-core.md)としてWorking DBだけをMigrationし、検証後にdata Directory全体をControlled Switchする。
SQLAlchemy Current Connectionは跨Process LeaseとNullPoolで管理し、Markerのある間は新規接続を拒否する。
新TableとMigration 0007は追加しない。
Step 6でFresh DBから0006までのMigration、別の空DB環境へのRestore、全Domain TableとArtifact全Versionの復元を確認した。
一般Launcher Upgrade時のPre-Migration Backupは未実装であり、RestoreのWorking DB限定Migrationと区別する。
最終検証は[Phase 8 Final Gate](phase8-backup-restore.md)を参照。

標準例：

```text
%LOCALAPPDATA%\AIProjectOS\
├─ data\
│  └─ project_os.db
├─ artifacts\
├─ backups\
└─ logs\
```

Backup時にWAL Modeを使用している場合、DB本体だけを不用意にコピーしない。

SQLite Backup API等を利用して整合したDatabase Backupを作成する。

---

# 5.25 ER詳細イメージ

```text
projects
  │
  ├── 1:N ── goals
  │             │
  │             └── self 1:N
  │
  ├── 1:N ── tasks
  ├── 1:N ── contexts
  ├── 1:N ── decisions
  ├── 1:N ── artifacts
  │             │
  │             └── 1:N ── artifact_versions
  │
  ├── 1:N ── notes
  ├── 1:N ── activities
  └── 1:N ── approvals

goals
  ├── 1:N ── tasks
  ├── 1:N ── contexts
  ├── 1:N ── decisions
  └── 1:N ── artifacts

tasks
  ├── 1:N ── contexts
  └── 1:N ── artifacts

decisions
  └── self reference: supersedes
```

---

# 5.26 将来拡張候補

MVP後に必要性が確認された場合のみ追加する。

- tags
- entity_tags
- entity_relations
- artifact_text
- embeddings
- saved_searches
- templates
- routines
- external_sources
- obsidian_sync_state

現段階ではSchemaへ先回りして追加しない。

---

# 5.27 設計上の注意点

1. Goal Treeの循環を必ずApplication Layerで防止する。
2. Goal / Task / Context等が異なるProjectを跨いで誤関連しないよう検証する。
3. ActivityへSecretを保存しない。
4. Artifact Path Traversalを防止する。
5. Artifact VersionのHashを保持する。
6. AI作成DecisionはDRAFTから開始する。
7. ACTIVE Decision置換をTransaction化する。
8. Approval Payloadを実行時に再検証する。
9. SQLite DBを標準ではNAS共有へ直接置かない。
10. Schema Migration前にBackup可能な構造を維持する。

---

# 5.28 次章への引き継ぎ

06 API設計では、本章のEntityを直接公開するのではなくApplication ServiceをHTTP APIとして公開する。

API設計で確定する項目：

- Endpoint
- Request Schema
- Response Schema
- Pagination
- Error Format
- Validation
- Protected Write Request
- Artifact Upload / Download
- Search API
- Context Package API

# 5.29 Phase 9 Work Session Contract

Phase 9ではAIとの継続作業を`work_sessions`として保存する。Activityは個別変更の監査記録であり、Work Sessionは複数のRequest / Operation / Activityを束ねる作業単位である。

## 5.29.1 Status

Statusは`ACTIVE`、`COMPLETED`、`FAILED`、`ABANDONED`とする。遷移は`ACTIVE`から終端Statusへの一方向遷移のみ許可する。`completed_at`は終端Statusで必須、`ACTIVE`ではNULLとする。`last_seen_at`はAI ClientまたはApplicationが最後にSessionの存在を確認したUTC時刻であり、完了判定ではない。

MCP切断・AI Process異常終了・期限超過だけでは自動的に`FAILED`へ変更しない。Stale ACTIVEは検出してOwnerまたは明示的なRecovery処理へ提示し、Recovery時に理由をActivityへ記録して`ABANDONED`へ変更する。新Session開始時も旧ACTIVEを自動終了しない。既存Sessionを再開するのは同じ作業目的・Project・Owner判断文脈を継続し、明示的なSession IDが指定された場合に限る。それ以外は新Sessionとする。

## 5.29.2 Tables

### work_sessions

| Column | Type | Nullable | Constraint / Meaning |
|---|---|---:|---|
| id | TEXT | NO | PK |
| project_id | TEXT | NO | FK projects.id, ON DELETE RESTRICT |
| actor_type | TEXT | NO | AI / OWNER等 |
| actor_name | TEXT | YES | Client識別子 |
| purpose | TEXT | NO | 最大200文字 |
| input_query | TEXT | YES | 最大4000文字、Untrusted Text |
| status | TEXT | NO | CHECKで4 Statusに限定 |
| started_at | TEXT | NO | UTC ISO-8601 |
| last_seen_at | TEXT | NO | UTC ISO-8601 |
| completed_at | TEXT | YES | 終端Statusで必須 |
| result_summary | TEXT | YES | 最大4000文字、Untrusted Text |
| open_questions_json | TEXT | YES | Version付きHandoff JSON |
| handoff_json | TEXT | YES | Version付きHandoff JSON |
| resume_point_json | TEXT | YES | Resume Point JSON |
| operation_id | TEXT | YES | Session開始Operation |
| created_at | TEXT | NO | UTC ISO-8601 |
| updated_at | TEXT | NO | UTC ISO-8601 |

Indexは`(project_id,status)`、`(project_id,updated_at)`、`(project_id,last_seen_at)`、`operation_id`を作成する。JSONはSQLiteで自由検索せず、Application層でSchema Versionと上限を検証する。

### work_session_context_items

`work_session_id`と`context_id`の複合PKとし、両方を各親へ`ON DELETE RESTRICT`で関連付ける。`selection_reason`は最大500文字、`freshness`は生成時のUTC時刻または明示的な鮮度ラベル、`selected_at`はUTC時刻とする。

### work_session_entity_changes

`id`をPKとし、`work_session_id`、`project_id`、`entity_type`、`entity_id`、`operation`、`activity_id`、`created_at`を持つ。Session、Project、Activityは`ON DELETE RESTRICT`とし、Entity自体への汎用FKは作らない。EntityのProject所属はApplication層で検証する。

## 5.29.3 JSON limits

Resume Pointは[Phase 9 Read Model Contracts](phase9-read-model-contracts.md)のOption C（position / stateの必須summaryと固定任意キー）に従う。全体4096 bytes、最大object depth 2。Step 2文字列はsummary objectへ正規化する。TEXT列の互換変更でありMigrationは0007のまま。

HandoffはSchema Version `1`を持ち、Completed / Changed / Decision Needed / Blocked / Owner Judgement Needed / Open Questionsは各20件、各項目最大1000文字とする。JSON全体は64 KiB以下とする。Proposed ActionはAction IDを持つ配列要素として保存し、Owner Decisionの履歴を保持する。Resume PointはEntity IDを必須とせず、Entityなしの場合は`entity_type`と`entity_id`をNULLにし、`position`と`state`を構造化して保存する。Step 5A以降のWriteではEntity不存在・未知Type・別Project参照を保存前に拒否する。保存後にEntityが失われた既存データのReadではMISSING、Archive済みではARCHIVEDを返す。存在する同ProjectのArchive済み参照はWrite可能。詳細は[Write Contracts](phase9-work-session-write-contracts.md)を正とする。

07 MCP設計でも同じApplication Serviceを利用し、HTTP APIとMCPでBusiness Ruleを二重実装しない。
