# 02. 要求仕様

## 2.1 前提
本システムは1名の所有者だけが使用する完全個人用Windowsアプリケーションとする。

商用SaaS、組織利用、共同編集、複数アカウント、課金は対象外とする。

## 2.2 実行・配布要求

### FR-001 Windows単体起動
最終的にWindows EXEから起動できること。

利用者がPython、Node.js、PostgreSQL、Docker等を個別インストールしなくても基本機能を利用できる配布形態を目標とする。

### FR-002 ローカルサーバー
アプリ起動時にlocalhostへローカルHTTPサーバーを起動し、Web UIとAPIを提供できること。

標準では外部インターフェースへListenせず、localhostのみを使用する。

### FR-003 終了処理
アプリ終了時にローカルサーバーを正常終了し、書き込み中データを破損させないこと。

## 2.3 データ要求

### FR-010 Project
Projectを作成、参照、更新、アーカイブできること。

### FR-011 Goal
Project配下に階層Goalを作成できること。

### FR-012 Task
GoalへTaskを関連付け、TODO / IN_PROGRESS / BLOCKED / COMPLETED / CANCELLEDを管理できること。

### FR-013 Context
前提、制約、背景、調査、技術情報等をContextとして登録・検索できること。

### FR-014 Decision
意思決定をDRAFT / ACTIVE / SUPERSEDED / REJECTEDとして管理し、過去履歴を失わないこと。

### FR-015 Artifact
成果物のメタデータとファイル本体を管理できること。ファイル本体はDatabaseへ直接格納せずファイルストレージを使用する。

### FR-016 Note
未整理のメモ・アイデアを保存できること。

### FR-017 Activity
人間、AI、システムによる重要操作を記録できること。

### FR-018 Search
Project / Goal / Task / Context / Decision / Artifact Metadata / Noteをキーワード検索できること。

## 2.4 AI要求

### FR-020 Context Package
要求に関連するGoal、Task、Decision、Context、Artifact、Activityを選択しAI向けContext Packageを生成できること。

### FR-021 MCP
MCP対応AIからProject情報を参照・更新できること。

READ系の最低限の機能：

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

WRITE系の最低限の機能：

- create_task
- update_task
- add_context
- create_decision_draft
- register_artifact
- add_note

### FR-022 AI操作安全性
AI操作をREAD / WRITE / PROTECTED_WRITEへ分類すること。

PROTECTED_WRITEにはDecision確定、重要情報の削除、大量更新等を含め、ユーザー承認なしで実行しないこと。

## 2.5 UI要求

### FR-030 Web UI
ローカルWeb UIから以下を操作できること。

- Dashboard
- Project List
- Project Detail
- Goal Tree
- Task List
- Context
- Decision Log
- Artifact Browser
- Notes
- Activity Timeline
- Search
- Settings

UIはlocalhost上でブラウザ表示できること。将来的にアプリ内WebViewへ変更可能な構造とする。

## 2.6 Storage要求

### FR-040 SQLite
MVPの構造化データ保存にはSQLiteを採用する。

完全個人利用でサーバーDBを必要としないため、PostgreSQLはMVP要件から除外する。

### FR-041 Artifact Storage
Artifactはローカルディレクトリへ保存する。

保存先は設定可能とし、将来的にNAS上のフォルダを指定可能とする。

### FR-042 Backup
SQLite Database、Artifact、設定をバックアップできること。

### FR-043 Export
ユーザーが自身のデータを取り出せること。少なくともDatabaseとArtifactをユーザー管理下でコピー可能にする。

## 2.7 非機能要求

### NFR-001 インストール容易性
通常利用で開発環境を要求しないこと。

### NFR-002 ローカル完結
基本的なProject管理機能は外部クラウドサービスなしで利用できること。

外部AIを利用する場合の通信はそのAI連携部分に限定する。

### NFR-003 セキュリティ
ローカルHTTPサーバーは標準で127.0.0.1へBindする。

API KeyやTokenをソースコードへ保存しない。

### NFR-004 データ永続性
アプリ更新や再起動でユーザーデータを失わないこと。

実行ファイルとユーザーデータ保存先を分離する。

### NFR-005 可搬性
ユーザーデータを別PCへ移行可能にする。

### NFR-006 監査性
重要なAI操作をActivityから追跡可能にする。

### NFR-007 AI非依存
特定AIの会話履歴をSource of Truthとしない。

### NFR-008 保守性
UI、Application Service、Database、MCP、Context Engine、Storageの責務を分離する。

## 2.8 推奨技術構成

MVPの第一候補：

- Python 3.x
- FastAPI
- Uvicorn
- SQLite
- SQLAlchemy
- Alembic
- MCP Python SDK
- HTML/CSS/JavaScript または軽量Frontend
- PyInstaller または NuitkaによるEXE化

Frontend技術はUI設計時に確定する。

## 2.9 ディレクトリ方針

```text
AI Project OS/
├─ AIProjectOS.exe
└─ data/
   ├─ project_os.db
   ├─ artifacts/
   ├─ backups/
   └─ logs/
```

実際のWindows標準データ保存先は実装設計時に確定する。EXEとDatabaseを同一ファイルへ埋め込まない。

## 2.10 MVP完了条件
1. EXEから起動できる。
2. localhostでUIを表示できる。
3. Project、Goal、Taskを管理できる。
4. Context、Decision、Noteを管理・検索できる。
5. Artifactを保存できる。
6. Activityを確認できる。
7. MCP経由でAIが情報を取得できる。
8. 許可されたWRITE操作をMCP経由で実行できる。
9. PROTECTED_WRITEにユーザー承認を要求できる。
10. Context Packageを生成できる。
11. アプリ再起動後もデータが保持される。
12. バックアップできる。
13. 別AIクライアントから同じProject情報を利用できる。

## 2.11 対象外
以下は現在および将来の基本設計対象から除外する。

- 複数ユーザー管理
- Organization
- Team
- Workspace共有
- RBAC
- Invitation
- Multi-Tenant
- Subscription / Billing
- SaaS提供
- CRM
- 会計
- 人事

NASはユーザーデータの保存先・バックアップ先として拡張可能とするが、MVPではNASサーバー運用を必須としない。
