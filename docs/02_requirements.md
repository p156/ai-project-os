# 02. 要求仕様

## 2.1 目的

本章では、AI Project OS が満たすべき要求を定義する。

本システムは、個人が複数の長期プロジェクトを管理し、人間と複数のAIエージェントが同一のプロジェクト情報を継続利用できる状態を実現することを目的とする。

---

## 2.2 設計原則

### RQ-P01 ローカルファースト
主要データはユーザー管理下の環境へ保存できること。初期版はWindows PC、将来はNAS上のDocker環境への移行を想定する。

### RQ-P02 AI非依存
特定のAIサービスをSource of Truthとしないこと。AIを変更してもProject情報を継続利用できること。

### RQ-P03 構造化された知識
重要情報をチャット履歴だけに残さず、Project / Goal / Task / Context / Decision / Artifact / Activity として管理すること。

### RQ-P04 人間による最終制御
AIによる重要な変更には承認境界を設けること。

### RQ-P05 追跡可能性
人間・AIの双方による重要な変更を追跡できること。

### RQ-P06 段階的拡張
MVPでは個人利用に必要な機能へ集中し、外部連携や高度な自動化は後から追加できる構造とすること。

---

## 2.3 想定利用者

MVPの利用者は単一ユーザーとする。

想定環境：

- Windows 11
- Webブラウザ
- Docker Desktop
- PostgreSQL
- ローカルファイルストレージ
- MCP対応AIエージェント

将来環境：

- NAS
- Docker / Docker Compose
- Obsidian
- Android端末
- 外部サービス連携

---

## 2.4 機能要求

要求IDは実装・テスト・Issue管理で継続利用する。

### FR-001 Project管理

システムはProjectを作成、参照、更新、アーカイブできること。

Projectは最低限以下を保持する。

- ID
- Name
- Description
- Status
- CreatedAt
- UpdatedAt
- ArchivedAt

Projectの物理削除は通常操作として提供せず、原則アーカイブを使用する。

### FR-002 Goal管理

Project配下にGoalを作成できること。

Goalは親Goalを持つことができ、任意階層のツリーを構成できること。

Goalは最低限以下を保持する。

- ID
- ProjectID
- ParentGoalID
- Title
- Description
- CurrentState
- CompletionCriteria
- Status
- Priority
- CreatedAt
- UpdatedAt

### FR-003 Task管理

GoalにTaskを関連付けられること。

Taskは最低限以下を保持する。

- ID
- ProjectID
- GoalID
- Title
- Description
- Status
- Priority
- DueDate
- CreatedAt
- UpdatedAt
- CompletedAt

Task Statusは最低限以下を持つ。

- TODO
- IN_PROGRESS
- BLOCKED
- COMPLETED
- CANCELLED

### FR-004 Context管理

Project、Goal、Task等にContextを登録できること。

ContextTypeは最低限以下を持つ。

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

Contextは全文検索対象とする。

### FR-005 Decision管理

意思決定を独立データとして保存できること。

Decisionは最低限以下を保持する。

- ID
- ProjectID
- GoalID
- Title
- Decision
- Reason
- Status
- DecidedAt
- SupersedesDecisionID
- CreatedBy
- CreatedAt
- UpdatedAt

Decision Statusは最低限以下を持つ。

- DRAFT
- ACTIVE
- SUPERSEDED
- REJECTED

過去のDecisionを上書きして履歴を失わないこと。

### FR-006 Artifact管理

Projectに成果物を登録できること。

Artifactは最低限以下を保持する。

- ID
- ProjectID
- GoalID
- TaskID
- Name
- Description
- ArtifactType
- MIMEType
- StoragePath
- Version
- Hash
- SearchEnabled
- CreatedBy
- CreatedAt
- UpdatedAt

ファイル本体とメタデータを分離して管理する。

### FR-007 Note管理

構造化前のメモ、アイデア、Inbox情報をNoteとして保存できること。

Noteは後からContext、Decision、Task等へ昇格・関連付けできる構造を想定する。

### FR-008 Activity管理

重要操作をActivityとして記録すること。

最低限以下を記録する。

- Actor
- ActorType
- Operation
- TargetType
- TargetID
- Before
- After
- Timestamp
- RequestID
- UserApproved

ActorTypeは最低限以下を持つ。

- USER
- AI_AGENT
- SYSTEM

### FR-009 横断検索

Project内の情報を横断検索できること。

検索対象：

- Project
- Goal
- Task
- Context
- Decision
- Artifact Metadata
- Note

MVPではキーワード全文検索を必須とする。

Semantic Search / Embeddingは将来拡張とする。

### FR-010 関連付け

各データ間の関連を保持できること。

最低限以下の関連を扱う。

- Project → Goal
- Goal → Goal
- Goal → Task
- Goal → Context
- Goal → Decision
- Goal → Artifact
- Task → Context
- Task → Artifact
- Decision → Artifact

将来的に汎用Relationモデルを導入可能な構造とする。

### FR-011 AI Context Package生成

ユーザー要求に応じ、AIへ渡す関連情報を選択・整形できること。

Context Packageには必要に応じて以下を含む。

- Project Summary
- Current Goal
- Relevant Goals
- Active Tasks
- Active Decisions
- Relevant Context
- Related Artifacts
- Recent Activity
- Open Questions

すべてのProjectデータを無条件にAIへ送信しないこと。

### FR-012 MCP接続

MCP対応AIからシステム機能を利用できること。

MVPで最低限提供するREAD系Tool：

- search_projects
- get_project
- list_goals
- get_goal
- list_tasks
- search_context
- list_decisions
- search_artifacts
- get_recent_activity
- build_context_package

MVPで最低限提供するWRITE系Tool：

- create_task
- update_task
- add_context
- create_decision_draft
- register_artifact
- add_note

Tool名称と引数はMCP設計章で確定する。

### FR-013 AI操作権限

AI操作を以下の3区分に分類する。

#### READ
参照操作。原則として事前承認不要。

#### WRITE
追記・通常更新。実行可能だがActivityを必ず残す。

#### PROTECTED_WRITE
重要な状態変更。ユーザー確認を必要とする。

PROTECTED_WRITE対象候補：

- Project削除
- Goal削除
- DecisionのACTIVE化
- ACTIVE Decisionの置換
- Artifact削除
- 大量更新
- 復旧困難な操作

### FR-014 AI Agent識別

AIからの操作時にAgentを識別できること。

Activityへ最低限以下を残す。

- Agent Name
- Client
- Operation
- Request ID

特定ベンダー固有IDを必須要件としない。

### FR-015 Web UI

ブラウザから主要機能を利用できること。

MVP画面：

- Dashboard
- Project List
- Project Detail
- Goal Tree
- Task List
- Context List
- Decision Log
- Artifact Browser
- Activity Timeline
- Search

詳細画面仕様はUI設計章で定義する。

### FR-016 ファイルストレージ

Artifact本体をファイルストレージへ保存できること。

MVPではローカルストレージを使用する。

保存先は設定により変更可能とし、将来的なNAS移行時にDB設計を変更しないこと。

### FR-017 Backup

DatabaseおよびArtifact Storageをバックアップできること。

最低限以下を対象とする。

- PostgreSQL
- Artifact
- 設定ファイル

バックアップ先と世代管理はインフラ設計章で定義する。

### FR-018 Obsidian連携

MVP必須要件とはしない。

将来、Markdownを介して以下を実現できる構造とする。

- Project情報の閲覧
- Note連携
- Context連携
- Markdown Export
- 必要に応じたImport

DatabaseとObsidianで競合した場合の正本はDatabaseとする。

---

## 2.5 非機能要求

### NFR-001 可搬性
Windows PCからNASへ移行できること。

アプリケーションはコンテナ化を前提とする。

### NFR-002 データ永続性
コンテナを削除・再作成しても永続データが失われないこと。

### NFR-003 復旧性
バックアップからDatabaseとArtifactを復旧できること。

### NFR-004 監査性
重要なAI操作およびユーザー操作をActivityから追跡できること。

### NFR-005 セキュリティ
認証情報、API Key、Token等をソースコードへ直接保存しないこと。

秘密情報は環境変数またはSecret管理機構を利用する。

### NFR-006 最小権限
AI Agentへ必要以上の権限を付与しないこと。

### NFR-007 データ整合性
Project配下の各Entityについて参照整合性を維持すること。

### NFR-008 拡張性
外部AI、ストレージ、検索方式を交換・追加できるよう境界を分離すること。

### NFR-009 保守性
Frontend、Backend、MCP、Database Migrationを論理的に分離すること。

### NFR-010 観測可能性
エラー、AI操作、主要なシステム処理をログから確認できること。

### NFR-011 性能
MVPでは個人利用規模を対象とする。

通常のProject閲覧・Task操作・検索について、ローカルLAN環境で実用上待たされない応答を目標とする。

具体的な性能閾値は実装技術確定後に設定する。

### NFR-012 データ所有
ユーザーがDatabaseおよびArtifactを自身でバックアップ・移行できること。

独自クラウドサービスへの恒久的ロックインを前提としない。

---

## 2.6 データ保護要求

以下のデータは削除より履歴保持を優先する。

- Decision
- Activity
- Artifact Version

重要な変更では可能な限りBefore / Afterを記録する。

物理削除が必要な機能はPROTECTED_WRITEとして扱う。

---

## 2.7 AI安全要求

AIが自律的にProject全体を書き換えないこと。

AIによる処理では以下を遵守する。

1. 必要な範囲だけ取得する。
2. 書き込み操作をActivityへ記録する。
3. 破壊的操作はユーザー承認を要求する。
4. AI生成情報と確定Decisionを区別する。
5. 推測だけで既存Decisionを変更しない。
6. Artifact上書き時はVersionまたは履歴を保持する。
7. 操作対象Projectを明示的に特定する。

---

## 2.8 MVPスコープ

### MUST

- Project
- Goal Tree
- Task
- Context
- Decision
- Artifact
- Activity
- Keyword Search
- Web UI
- Backend API
- MCP Server
- Context Package
- PostgreSQL
- Local Storage
- Docker
- Backup基本機能

### SHOULD

- Note
- Artifact Versioning
- Project Dashboard
- AI操作確認UI
- Export

### LATER

- Semantic Search
- Embedding
- Obsidian同期
- NAS正式対応
- Android連携
- 音声文字起こし
- Calendar連携
- Gmail連携
- 自動Inbox処理
- Template
- Routine
- 複数ユーザー
- RBAC
- Plugin System

---

## 2.9 MVP完了条件

以下をすべて満たした時点をMVP完成とする。

1. Web UIからProjectを作成できる。
2. Project内に階層Goalを作成できる。
3. GoalにTaskを登録し状態管理できる。
4. Contextを登録・検索できる。
5. Decisionを履歴付きで管理できる。
6. Artifactを登録しファイルを保存できる。
7. Activityを確認できる。
8. MCP経由でAIがProject情報を取得できる。
9. MCP経由でAIが許可された情報を追加・更新できる。
10. PROTECTED_WRITEを無承認で実行できない。
11. AI Context Packageを生成できる。
12. コンテナ再起動後もデータが保持される。
13. DatabaseとArtifactをバックアップできる。
14. AI Agentを変更しても同じProject情報を利用できる。

---

## 2.10 スコープ外

初期開発では以下を対象外とする。

- 一般公開SaaS
- 課金
- マルチテナント
- 企業向け組織管理
- CRM
- 会計
- 人事
- ビデオ会議
- 独自チャット
- 独自音声通話
- 高度なBI
- AIモデル自体のホスティング

---

## 2.11 要求トレーサビリティ

各機能要求ID（FR-xxx）および非機能要求ID（NFR-xxx）は、今後以下へ引き継ぐ。

- Architecture
- Database Design
- API Design
- MCP Tool Design
- UI Design
- Test Cases
- GitHub Issues

これにより「要求 → 設計 → 実装 → テスト」の対応関係を追跡可能にする。
