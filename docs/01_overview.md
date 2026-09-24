# AI Project OS 設計書

## 1. システム概要

### 1.1 システム名称
仮称：AI Project OS

### 1.2 利用形態
本システムは完全個人利用専用とする。利用者は1名のみとし、SaaS化、第三者提供、組織利用、共同編集、マルチテナント、課金、ユーザー招待、RBACは設計対象としない。

### 1.3 目的
人間とAIエージェントが長期間にわたり同一プロジェクトを継続できる、個人用のプロジェクト知識基盤を構築する。

管理対象：

- Project
- Goal
- Task
- Context
- Decision
- Artifact
- Note
- Activity

基本思想は「AIが記憶する」のではなく「AIが必要な記憶を取りに行ける」環境を作ることである。

### 1.4 実行方式
Windows上で単体アプリケーションとして利用できることを優先する。

最終的な配布形態はWindows実行ファイル（EXE）を目標とする。EXE起動時にローカルHTTPサーバーを開始し、Web UIをブラウザまたはアプリ内WebViewで表示する。

```text
AIProjectOS.exe
  │
  ├─ Python Application
  │   ├─ Local HTTP API
  │   ├─ Web UI
  │   ├─ MCP Server
  │   ├─ Context Engine
  │   └─ Storage Service
  │
  ├─ SQLite
  └─ data/
      └─ artifacts/
```

MVPではDockerおよびPostgreSQLを必須としない。

### 1.5 Source of Truth
構造化データの正本はローカルDatabaseとする。Artifact本体はローカルストレージへ保存する。AIのチャット履歴は正本として扱わない。

### 1.6 コアデータ
Project、Goal、Task、Context、Decision、Artifact、Note、ActivityをコアEntityとする。

Decisionは上書きで履歴を消さず、状態遷移と置換関係を保持する。

### 1.7 AI Context Engine
ユーザー要求に関連するProject情報を選択し、AI向けContext Packageへ組み立てる。

全Projectデータを毎回渡さず、Goal、Task、Decision、Context、Artifact、Activityから関連情報を選択する。

### 1.8 AI接続
MCPを主要なAI接続方式とする。特定AIサービスにデータ保存を依存しない。

想定接続先：

- Codex
- Claude Code
- Cursor
- その他MCP対応AI

### 1.9 AI操作権限
単一ユーザーであってもAI操作の安全境界は維持する。

- READ：参照
- WRITE：通常の追加・更新。Activityを記録
- PROTECTED_WRITE：破壊的・重要な変更。ユーザー承認必須

### 1.10 データ配置
標準ではアプリケーション用データディレクトリへ保存する。

将来、Artifact保存先およびバックアップ先としてNASパスを指定可能にする。NAS上でアプリ本体を常時稼働させることはMVP要件としない。

### 1.11 Obsidian
Obsidian連携はMVP対象外とする。将来必要になった場合、Markdown Export/Importまたは同期機能として追加する。

### 1.12 MVP
- Project / Goal / Task
- Context / Decision / Artifact / Note
- Activity
- Keyword Search
- Web UI
- Local HTTP API
- MCP Server
- AI Context Package
- SQLite
- Local Artifact Storage
- Backup / Export
- Windows EXE化

### 1.13 明示的な対象外
- 複数ユーザー
- Organization / Team / Workspace
- RBAC
- ユーザー招待
- マルチテナント
- SaaS
- 課金
- CRM
- 会計・人事
- 独自チャット・通話
- Docker必須運用
- PostgreSQL必須運用

### 1.14 最終目標
ユーザーがAIに「このプロジェクトの続きをやって」と依頼したとき、AIがローカルのProject情報を取得して前回の作業地点を把握し、作業結果を再び同じ知識基盤へ保存できる状態を完成形とする。
