# 04. アーキテクチャ設計

## 4.1 目的

本章では、AI Project OS のMVPを実装するためのソフトウェア構成、プロセス構成、責務境界、依存方向および配布方式を定義する。

前提：

- 完全個人利用
- Windowsを主要実行環境とする
- 最終配布形態はEXEを目標とする
- 通常利用時にPython等の開発環境を要求しない
- 構造化データはSQLiteへ保存する
- Artifact本体はファイルシステムへ保存する
- UIはローカルWeb UIとする
- AI連携はMCPを主要方式とする
- 外部クラウドをCore機能の必須依存にしない

---

## 4.2 アーキテクチャ方針

MVPでは分散システムを採用しない。

1台のWindows PC上で動作するモジュラーモノリスを基本とする。

```text
┌──────────────────────────────────────┐
│            AIProjectOS.exe           │
│                                      │
│  ┌──────────────┐                    │
│  │ App Launcher │                    │
│  └──────┬───────┘                    │
│         │                            │
│  ┌──────▼─────────────────────────┐  │
│  │      Python Application        │  │
│  │                                │  │
│  │  Web / API                     │  │
│  │  Application Services          │  │
│  │  Domain                        │  │
│  │  AI Context Engine             │  │
│  │  MCP Adapter                   │  │
│  │  Persistence                   │  │
│  │  Storage                       │  │
│  └──────┬───────────────┬─────────┘  │
└─────────┼───────────────┼────────────┘
          │               │
          ▼               ▼
       SQLite          File System
```

MVP段階で以下を分離プロセス・外部サーバー化しない。

- Database Server
- Search Server
- Artifact Server
- Authentication Server
- Message Broker
- Worker Cluster

必要性が発生した場合のみ将来分離する。

---

## 4.3 論理レイヤー

### 4.3.1 Presentation Layer

責務：

- Web UI表示
- Owner入力
- 入力Validation
- API呼び出し
- 承認ダイアログ
- エラー表示

Business LogicをFrontendへ持たせすぎない。

---

### 4.3.2 API Layer

第一候補：

- FastAPI

責務：

- HTTP Endpoint
- Request / Response Schema
- Validation
- Application Service呼び出し
- HTTP Error変換
- Local API境界

API LayerからSQLiteへ直接SQLを発行しない。

---

### 4.3.3 Application Layer

ユースケース単位の処理を担当する。

例：

- CreateProject
- CreateGoal
- UpdateTask
- ApproveDecision
- RegisterArtifact
- BuildContextPackage
- CreateBackup

責務：

- Transaction境界
- Domain処理の組み合わせ
- Permission判定
- Repository呼び出し
- Activity記録
- PROTECTED_WRITE制御

---

### 4.3.4 Domain Layer

プロジェクト管理に関する中核ルールを保持する。

主要Domain：

- Project
- Goal
- Task
- Context
- Decision
- Artifact
- Note
- Activity
- Approval

Domain LayerはFastAPI、SQLite、MCP等のInfrastructure詳細へ依存しないことを目標とする。

---

### 4.3.5 AI Context Engine

AI向けContext Packageを構築する独立モジュール。

責務：

- Project特定補助
- Query解析
- Entity候補収集
- Relevance評価
- Context選択
- Token/サイズ制御
- Context Package生成

MVPでは複雑なLLMベース検索を必須にしない。

初期方式：

1. Projectを明示的に特定
2. Entity Typeを絞る
3. SQLite全文検索またはキーワード検索
4. Active Decisionを優先
5. Active Goal / 未完了Taskを優先
6. Recent Activityを限定件数取得
7. Context Packageへ整形

Semantic Searchは後から追加する。

---

### 4.3.6 MCP Adapter

外部AI AgentとApplication Layerを接続する。

```text
AI Agent
   │
   │ MCP
   ▼
MCP Adapter
   │
   ▼
Application Services
   │
   ├─ READ
   ├─ WRITE
   └─ PROTECTED_WRITE
```

MCP AdapterがDatabaseへ直接アクセスしてはならない。

Web UIとMCPは同じApplication Serviceを利用する。

これによりUIとAIでBusiness Ruleが分岐することを防止する。

---

### 4.3.7 Persistence Layer

SQLiteとのデータアクセスを担当する。

候補：

- SQLAlchemy
- Alembic

責務：

- Repository実装
- ORM Mapping
- Transaction
- Migration
- Query

Database固有処理をDomain Layerへ漏らさない。

---

### 4.3.8 Storage Layer

Artifactファイルを管理する。

責務：

- ファイル保存
- ファイル取得
- Hash計算
- Version管理
- Path正規化
- Backup対象列挙
- 削除制御

Storage Interfaceを設け、将来的にローカルフォルダからNASパスへ変更できるようにする。

---

## 4.4 依存方向

基本依存方向：

```text
Presentation
     │
     ▼
API / MCP Adapter
     │
     ▼
Application
     │
     ▼
Domain

Infrastructure
├─ SQLite Repository ──implements──> Domain/Application Interface
├─ File Storage ───────implements──> Storage Interface
└─ Backup ─────────────implements──> Backup Interface
```

Domainから以下へ直接依存しない。

- FastAPI
- MCP SDK
- SQLite
- SQLAlchemy
- Windows API
- Browser
- NAS

---

## 4.5 実行プロセス

MVPでは原則として1アプリケーションプロセスで構成する。

```text
AIProjectOS.exe
│
├─ Main Thread
│
├─ Local HTTP Server
│
├─ MCP処理
│
└─ Background Tasks
    ├─ Backup
    ├─ Cleanup
    └─ Maintenance
```

MCP SDKの実装方式やクライアント要件によりstdio接続が必要な場合は、MCP entry pointのみ別プロセス化できる設計とする。

その場合もCore Application Logicは共有する。

---

## 4.6 起動シーケンス

```text
Owner
  │
  │ AIProjectOS.exe
  ▼
Launcher
  │
  ├─ Data Directory確認
  ├─ Settings読込
  ├─ Lock取得
  ├─ DB存在確認
  ├─ Migration確認
  ├─ Storage確認
  └─ HTTP Port確保
       │
       ▼
Application起動
       │
       ▼
127.0.0.1:<port>
       │
       ▼
Browser / WebView起動
       │
       ▼
Dashboard
```

二重起動を検出した場合、原則として既存InstanceのUIを開き、新しいApplication Instanceは起動しない。

---

## 4.7 Local HTTP Server

標準Bind：

```text
127.0.0.1
```

以下を標準では使用しない。

```text
0.0.0.0
```

理由：

- LAN上の他端末へ意図せず公開しない
- 個人ローカルアプリとしてAttack Surfaceを減らす

Portは固定値に依存せず、設定値または利用可能Portを使用可能とする。

---

## 4.8 UI配信方式

MVPではPython Applicationから静的Frontendを配信する方式を第一候補とする。

```text
GET /
GET /assets/*
GET /api/*
```

選択肢：

### Option A: HTML + CSS + JavaScript

利点：

- Build工程が軽い
- EXEへの同梱が容易
- Node.js依存を減らせる

### Option B: TypeScript + SPA

利点：

- UI規模拡大時に保守しやすい
- Component化しやすい

欠点：

- Frontend Build工程が増える

MVPではOption Aまたは軽量なTypeScript構成を優先し、UI要件確定後に最終決定する。

---

## 4.9 Database

MVP：

```text
SQLite
```

理由：

- 単一ユーザー
- ローカルアプリ
- DB Server不要
- EXE配布と相性が良い
- Backupが比較的容易
- Python標準環境との親和性が高い

Database File例：

```text
%LOCALAPPDATA%/
└─ AIProjectOS/
   └─ data/
      └─ project_os.db
```

実際の保存Pathは実装時に確定する。

EXEと同一ディレクトリへの固定保存は避ける。

---

## 4.10 SQLite運用

以下を検討対象とする。

- Foreign Keys有効化
- WAL Mode
- Busy Timeout
- Transaction管理
- Migration Version管理

アプリケーション終了前にDatabaseを単純コピーする方式だけに依存せず、安全なBackup APIまたは整合性を確保したBackup方式を使用する。

---

## 4.11 Artifact Storage

推奨構造：

```text
data/
└─ artifacts/
   └─ <project-id>/
      └─ <artifact-id>/
         ├─ v001/
         │  └─ original.ext
         └─ v002/
            └─ original.ext
```

ユーザーが同名ファイルを登録しても内部IDで衝突を防止する。

Databaseには物理ファイル本体ではなくMetadataを保存する。

---

## 4.12 User Data Directory

実行ファイルとユーザーデータを分離する。

概念構成：

```text
Application
└─ AIProjectOS.exe

User Data
└─ AIProjectOS/
   ├─ data/
   │  └─ project_os.db
   ├─ artifacts/
   ├─ backups/
   ├─ logs/
   ├─ cache/
   └─ config/
```

アプリ更新時にUser Dataを削除・上書きしない。

---

## 4.13 Backup Architecture

```text
SQLite ───────┐
Artifacts ────┼──> Backup Service ──> Backup Package
Settings ─────┘
```

Backup PackageにはManifestを含める。

Manifest例：

- Application Version
- Schema Version
- CreatedAt
- Database File
- Artifact Count
- Hash情報

Restore前に現在状態の退避Backupを作成することを推奨する。

---

## 4.14 NAS拡張

NASはMVP必須ではない。

将来的に以下を設定可能にする。

```text
Artifact Storage:
D:\AIProjectOS\artifacts

または

\\NAS\AIProjectOS\artifacts
```

Database自体をネットワーク共有上へ直接配置する方式は標準構成としない。

SQLite DBはローカルへ置き、NASは主に以下へ利用する。

- Artifact
- Backup
- Export

これによりネットワーク切断時のDB破損リスクと運用複雑性を抑える。

---

## 4.15 MCP Architecture

MCP ToolはApplication ServiceへのAdapterとして実装する。

例：

```text
search_projects
      │
      ▼
MCP Handler
      │
      ▼
ProjectQueryService
      │
      ▼
ProjectRepository
      │
      ▼
SQLite
```

WRITE：

```text
update_task
    │
    ▼
MCP Handler
    │
    ▼
TaskApplicationService
    │
    ├─ Permission Check
    ├─ Update Task
    └─ Activity Record
```

MCP固有処理にBusiness Ruleを実装しない。

---

## 4.16 PROTECTED_WRITE Architecture

```text
AI Agent
   │
   │ Protected Operation
   ▼
Application Service
   │
   ▼
Approval Required?
   │
   ├─ No ──> Execute
   │
   └─ Yes
       │
       ▼
 Pending Approval
       │
       ▼
 Web UI
       │
   ┌───┴────┐
   ▼        ▼
Approve   Reject
   │        │
   ▼        ▼
Execute   Cancel
   │        │
   └───┬────┘
       ▼
    Activity
```

AIへOwner承認Tokenのような恒久的な回避権限を与えない。

---

## 4.17 Activity Architecture

Application Layerで重要操作を記録する。

記録対象：

- Create
- Update
- Delete / Archive
- Decision State Change
- Protected Write Request
- Approval
- Rejection
- Artifact Version
- Backup
- Restore
- AI Write

単純なREADをすべて記録するとログ量が増えるため、MVPでは重要READのみ記録対象とする。

---

## 4.18 EXE化

候補：

### PyInstaller

第一候補。

理由：

- PythonアプリのWindows配布実績が多い
- FastAPI等を同梱可能
- 開発初期の導入が比較的容易

### Nuitka

代替候補。

利点：

- PythonコードをC系へ変換してBuild可能
- 配布形態や起動性能で有利になる可能性がある

MVPではPyInstallerから開始し、問題が発生した場合にNuitkaを評価する。

---

## 4.19 One-fileとOne-folder

EXE配布には大きく2方式ある。

### One-file

```text
AIProjectOS.exe
```

利点：

- 配布物が単純

欠点：

- 起動時展開が必要になる場合がある
- 静的AssetやMCP周辺ファイルの扱いが複雑化しやすい
- Debugしにくい

### One-folder

```text
AIProjectOS/
├─ AIProjectOS.exe
└─ runtime files...
```

利点：

- 起動が安定しやすい
- Asset同梱が容易
- Troubleshootingしやすい

MVP開発中はOne-folderを推奨する。

最終配布時にOne-file化の可否を再評価する。

「EXEだけで使える」という利用体験と「物理的に1ファイルだけ」は別要件として扱う。

---

## 4.20 Application Update

MVPでは自動Updaterを実装しない。

更新方法：

1. 新Versionを取得
2. Application本体を置換
3. User Dataは維持
4. 起動時にSchema Migration
5. 必要に応じてBackup

自動Updateは公開配布の必要性が高まった場合のみ追加する。

---

## 4.21 Logging

ログ分類：

- application.log
- error.log
- ai_activity.log

機密情報をLogへ残さない。

特に以下をMask対象とする。

- API Key
- Token
- Authorization Header
- Secret

Log Rotationを実装する。

---

## 4.22 Error Handling

Errorを以下へ分類する。

- Validation Error
- Domain Error
- Database Error
- Storage Error
- MCP Error
- External AI Error
- Unexpected Error

Unexpected Error発生時：

1. User Dataを不用意に変更しない
2. TransactionをRollback
3. Error Logを保存
4. UIへ簡潔なエラーを表示
5. Debug用Correlation IDを表示可能にする

---

## 4.23 推奨モジュール構成

```text
src/
└─ ai_project_os/
   ├─ main.py
   ├─ bootstrap/
   │  ├─ launcher.py
   │  ├─ config.py
   │  └─ paths.py
   │
   ├─ domain/
   │  ├─ project/
   │  ├─ goal/
   │  ├─ task/
   │  ├─ context/
   │  ├─ decision/
   │  ├─ artifact/
   │  ├─ note/
   │  ├─ activity/
   │  └─ approval/
   │
   ├─ application/
   │  ├─ commands/
   │  ├─ queries/
   │  └─ services/
   │
   ├─ api/
   │  ├─ routes/
   │  ├─ schemas/
   │  └─ errors/
   │
   ├─ mcp/
   │  ├─ server.py
   │  ├─ tools/
   │  └─ schemas/
   │
   ├─ context_engine/
   │  ├─ builder.py
   │  ├─ retrieval.py
   │  ├─ ranking.py
   │  └─ models.py
   │
   ├─ infrastructure/
   │  ├─ database/
   │  ├─ repositories/
   │  ├─ storage/
   │  ├─ backup/
   │  └─ logging/
   │
   └─ web/
      ├─ static/
      └─ templates/
```

詳細は実装開始前にRepository構成として確定する。

---

## 4.24 技術スタック候補

| 領域 | 第一候補 | 備考 |
|---|---|---|
| Language | Python 3.x | Versionは実装開始時に固定 |
| Local API | FastAPI | 型・Validationとの親和性 |
| ASGI Server | Uvicorn | アプリ内部起動 |
| Database | SQLite | 個人ローカル用途 |
| ORM | SQLAlchemy | Repository実装 |
| Migration | Alembic | Schema Version管理 |
| MCP | MCP Python SDK | 詳細は07章 |
| Frontend | HTML/CSS/JS | MVP優先 |
| Packaging | PyInstaller | 初期候補 |
| Test | pytest | Unit / Integration |
| Hash | SHA-256 | Artifact整合性用途 |

ライブラリVersionは実装開始時にlock fileで固定する。

---

## 4.25 MVPで採用しない構成

以下はMVPでは採用しない。

- Microservices
- Kubernetes
- PostgreSQL Server
- Redis
- RabbitMQ
- Elasticsearch
- 外部Vector Database
- Authentication Server
- Multi-Tenant Architecture
- Cloud-only Storage
- Docker必須配布

必要性が確認されるまで導入しない。

---

## 4.26 アーキテクチャ上の主要判断

### ADR候補-001
完全個人利用のためSQLiteを採用する。

### ADR候補-002
UIはLocal HTTP Server経由のWeb UIとする。

### ADR候補-003
MVPはモジュラーモノリスとする。

### ADR候補-004
AI接続はApplication Layerを経由し、Databaseへ直接アクセスさせない。

### ADR候補-005
Artifact本体とMetadataを分離する。

### ADR候補-006
SQLite Databaseは標準ではNAS共有フォルダへ直接配置しない。

### ADR候補-007
開発時のEXE配布はOne-folderから開始する。

これらは必要に応じてArchitecture Decision Recordとして独立文書化する。

---

## 4.27 次章への引き継ぎ

次のDatabase設計では、本章の責務境界を前提として以下を具体化する。

- Entity
- Primary Key
- Foreign Key
- Status
- Index
- Relation
- History
- Approval
- Artifact Version
- Activity
- Migration方針

API、MCP、UIはDatabaseへ直接依存せず、Application Layerを経由する構造を維持する。


---

## 4.28 Phase 0 Technical Spikeで確定した実装Architecture

Phase 0の実装・Windows 11実機検証により、MVPの起動・配布Architectureを以下で固定する。

### Frontend

MVP Frontendは **Static HTML / CSS / JavaScript** とする。FastAPIが同一Originから配信し、Release実行時にNode.js Development Serverを使用しない。

### Windows Launcher

`AIProjectOS.exe` は以下を統合する。

1. `%LOCALAPPDATA%\\AIProjectOS` 配下のUser Data Directoryを準備する。
2. Windows named mutex `Local\\AIProjectOS` を取得する。
3. Primary InstanceのみFastAPI/Uvicornを `127.0.0.1` で起動する。
4. Health Check成功後に選択PortのBrowser URLを開く。
5. Trayから既存UIの再表示と正常終了を提供する。
6. Secondary Instanceは新しいBackendを起動せず、既存InstanceのUI URLを開いて終了する。
7. Process終了時にMutex Handleを閉じる。Windows Kernel ObjectのためProcess異常終了時にもOSがHandleを回収し、永続Lock Fileを残さない。

### MCP

Phase 0ではHTTP Backend内蔵MCPではなく、**別Processのstdio MCP Server** を採用する。

```text
AI Client
   │
   │ MCP / stdio
   ▼
AIProjectOSMCP.exe
   │
   └─ Application/Coreへ接続
```

Claude DesktopではMCPBに自己完結型 `AIProjectOSMCP.exe` を同梱し、`${__dirname}` からBundle内Binaryの絶対Pathを解決する方式を実機確認済みである。Phase 0 Toolは `ping` / `get_app_info`。

### Packaging

Windows MVPはPyInstaller **one-folder** を採用する。Python RuntimeとBackend依存Package、Frontend Static Assetsを配布物へ同梱する。通常利用者へPythonの別途導入を要求しない。

Frontendは実行時Node.js依存を持たない。Node.js/npmはMCPB作成等の開発・Packaging工程で使用する場合があるが、`AIProjectOS.exe` のRuntime要件ではない。

### Phase 0で残す外部Client確認

標準MCP Server自体とClaude Desktop接続は検証済み。Codex Clientでの同一Tool互換性確認のみ、Client利用可能時に追加確認する。これはCore Architectureを変更する未確定事項ではない。
