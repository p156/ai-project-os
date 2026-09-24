# AI Project OS 設計書

## 1. システム概要

### 1.1 システム名称
仮称：AI Project OS

### 1.2 目的
AI Project OSは、人間とAIエージェントが長期間にわたって同一のプロジェクトを継続できるようにするための、個人向けプロジェクト知識基盤である。

AIとの会話そのものを中心に据えず、以下を独立したデータとして管理する。

- Project
- Goal
- Task
- Context
- Decision
- Artifact
- Note
- Activity

これらをAIエージェントから検索・参照・更新可能にする。

### 1.3 基本コンセプト
「AIが記憶する」のではなく、「AIが必要な記憶を取りに行ける」環境を作る。

AIエージェントそのものに長期記憶を依存せず、プロジェクト情報はAI Project OS側で保持する。AIは必要な情報を検索して作業し、その結果を再びシステムへ記録する。

### 1.4 基本サイクル

```text
Project
  ↓
Goal
  ↓
Task
  ↓
Work
  ↓
Decision / Context / Artifact
  ↓
Knowledge
  ↓
AI Agent
  ↓
Work
  ↓
Knowledge更新
```

### 1.5 Source of Truth
プロジェクト情報の正本はAI Project OSとする。AIエージェントのチャット履歴は正本として扱わない。

優先順位：

1. Structured Database
2. Artifact Storage
3. Knowledge Document
4. External Note
5. AI Chat History

重要な仕様変更や意思決定はDecisionとして記録する。

### 1.6 コアデータモデル

#### Project
すべての情報の所属単位。

#### Goal
達成したい状態。親子関係による階層構造を持つ。

#### Task
Goalを実現するための具体的作業。

#### Context
AIおよび人間がプロジェクトを理解するための前提・制約・背景・調査結果等。

#### Decision
確定した意思決定。決定内容、理由、日時、関連情報、状態、変更履歴を保持する。

#### Artifact
設計書、Markdown、PDF、表計算、JSON、画像、音声、動画、ソースコード等の成果物。

#### Note
構造化する前のメモやアイデアを保持する。

#### Activity
人間およびAIによる操作・作業履歴。

### 1.7 AI Context Engine
AI Context Engineは、AIから要求された内容に応じて関連情報を収集し、AIが処理しやすいContext Packageを生成する。

処理：

1. Project Identification
2. Intent Analysis
3. Goal Retrieval
4. Task Retrieval
5. Decision Retrieval
6. Context Retrieval
7. Artifact Retrieval
8. Activity Retrieval
9. Relevance Scoring
10. Context Assembly

全データを毎回AIへ渡すのではなく、要求に関連する情報のみを選択する。

### 1.8 AI Gateway
AI接続部分を抽象化し、特定のAIサービスに依存しない。

```text
AI Project OS
      │
      ▼
 AI Gateway
      │
      ├── MCP
      ├── REST API
      └── Future Adapter
              │
              ▼
       External AI Agent
```

想定接続先：

- Codex
- Claude Code
- Cursor
- その他MCP対応AI

### 1.9 AI操作権限

#### READ
参照のみ。AIが実行可能。

#### WRITE
記録可能だがActivity Logへ履歴を残す。

#### PROTECTED WRITE
重要な変更。ユーザー確認を必要とする。

対象例：

- Decision確定
- Project削除
- Goal削除
- Artifact削除
- 大規模なTask変更
- 既存Decisionの置換

### 1.10 ローカルファースト
初期版はWindows PC上のDocker環境で動作させる。

```text
Windows PC
└── Docker
    ├── Web UI
    ├── Backend
    ├── MCP Server
    ├── Database
    └── Storage
```

将来的にはNAS上のDockerへ移行し、PC停止中でも利用可能な構成を目標とする。

### 1.11 Obsidianとの役割分担
AI Project OSは構造化データ、Goal、Task、Decision、Artifact、Activity、AI Contextを管理する。

Obsidianは人間向けノート、アイデア、長文メモ、Markdown閲覧、Knowledge Baseとして利用する。

必要に応じて同期機能を追加する。

### 1.12 MVP

#### Core
- Project
- Goal
- Task
- Context
- Decision
- Artifact
- Activity

#### UI
- Dashboard
- Project一覧
- Project詳細
- Goal Tree
- Task一覧
- Context
- Decision Log
- Artifact Browser
- Activity Timeline
- Search

#### AI
- MCP Server
- Project Search
- Goal Search
- Task Search
- Context Search
- Decision Search
- Artifact Search
- Context Package生成

#### AI Write
- Task更新
- Context追加
- Decision候補作成
- Artifact登録
- Activity登録

#### Infrastructure
- Docker
- PostgreSQL
- Local File Storage
- Backup

### 1.13 MVP対象外
- CRM
- 課金
- 企業管理
- 複雑なユーザー権限
- ビデオ会議
- チャットサービス
- 音声通話
- 売上管理
- 会計
- 人事管理

### 1.14 最終目標
「どのAIを使用しても、プロジェクトの続きを開始できる状態」を実現する。

AIはProject、Goal、Task、Decision、Context、Artifact、Activityを必要に応じて取得し、前回の作業地点から作業を継続する。作業結果は再びシステムへ保存し、次回以降のAIが利用できる状態にする。
