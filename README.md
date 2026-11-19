# AI Project OS

## 次の設計変更（2026-11-19）

最終目標をAIとの対話で小目標に分け、カンバンから仕事を選べるようにする。カード内で今回の指示と資料を選び、ChatGPTから受け取った結果を同じカードに保存する。現在はデザイン確認段階。 [目標設計と作業ボードの設計](./docs/15_goal-workboard.md)

個人向け・ローカルファーストのAIプロジェクト知識基盤です。

## Concept

AI自身のチャット履歴を長期記憶として依存するのではなく、Project / Goal / Task / Context / Decision / Artifact / Activity を構造化して保持し、必要なAIエージェントが必要なときに取得できる環境を構築します。

主な方針：

- 完全個人利用を第一対象とする
- Windows上でローカル実行する
- SQLiteを中心にProject状態を保持する
- Web UIはlocalhostから利用する
- MCP経由で外部AI Clientと連携する
- AIの重要操作はApprovalを経由する
- Phase 10完成版を `AIProjectOS.exe` から日常利用できるWindows Packageにする
- Core機能はInternet接続なしでも利用可能にする

## Status

**Phase 10 COMPLETE（2026-10-28、Owner例外承認付き）**

Owner本人が実操作を通じて十分実用できると評価し、正式完了を承認しました。
7Dの30秒評価FAILと有人未検証は保持します。
[Phase 10正式完了記録](docs/phase10-complete.md)を現在状態の正とし、公開とDeployは未承認です。

実装進捗は [Implementation TODO](docs/TODO.md) で管理します。

### 次の目標（Owner承認方針、2026-10-31）

Phase 10完成版を土台に、ChatGPT/CodexとのMCP連携を含む個人用Windowsアプリケーションを早期実用化します。
Phase 11と12は最小構成とし、Phase 13の起動、終了、実接続、データ保存、安全な手動更新とBackup/Restoreを優先します。

| 状態 | 範囲 |
|---|---|
| 実装済み | Project管理、内部検索とContext Package、MCP 23 Tool、Approval、Backup/Restore、Overview/Resume/Work Session、Phase 10の日常操作UI |
| 既存基盤あり、最新Packageの総合検証は未完了 | Windows Launcher、Browser/Tray、Single Instance、User Data分離、PyInstaller定義 |
| 未実装／実接続未検証 | Markdown Sourceと取得状態管理、一般Launcher更新のPre-Migration Backup、最新PackageからChatGPTとCodex双方への実接続 |
| 延期 | 高度な検索、知識自動整理、高度なContext Health、Embedding/Vector DB、複数ユーザー、Cloud Sync、自動更新、Installer等 |

既存stdio MCPと過去のClaude Desktop接続確認だけでは、ChatGPT/Codexとの接続完了とは扱いません。
接続方式と各Clientの条件はPhase 13で確認します。
通常起動時のMigration前Backupも、既存RestoreのEmergency Backupとは別の未完了項目です。
詳細な実装との照合、縮小／延期範囲、実装順序とGateは[実装計画](docs/13_implementation-plan.md)を参照してください。

## Design Documents

| # | Document | 内容 |
|---|---|---|
| 01 | [システム概要](docs/01_overview.md) | 目的、コンセプト、対象範囲、基本方針 |
| 02 | [要求仕様](docs/02_requirements.md) | 機能要件・非機能要件・MVP境界 |
| 03 | [ユースケース](docs/03_usecases.md) | Owner / AI Agentを中心とした利用フロー |
| 04 | [アーキテクチャ](docs/04_architecture.md) | Backend、Frontend、SQLite、MCP等の全体構成 |
| 05 | [データベース設計](docs/05_database.md) | Entity、Relation、状態、履歴、整合性 |
| 06 | [REST API設計](docs/06_api.md) | Local REST API、Endpoint、Validation、Error |
| 07 | [MCP設計](docs/07_mcp.md) | AI Client向けTool、READ / WRITE / PROTECTED_WRITE |
| 08 | [AI Context Engine設計](docs/08_context-engine.md) | 検索、Ranking、Deduplication、Context Package |
| 09 | [UI設計](docs/09_ui.md) | Dashboard、Project、Approval、Context Preview等 |
| 10 | [セキュリティ・安全設計](docs/10_security.md) | localhost、権限、Approval、Path、Secret等 |
| 11 | [Backup / Recovery設計](docs/11_backup-recovery.md) | SQLite Snapshot、Artifact、Restore、NAS |
| 12 | [Packaging / Distribution設計](docs/12_packaging-distribution.md) | Windows EXE化、PyInstaller、配布、更新 |
| 13 | [実装計画](docs/13_implementation-plan.md) | Phase 0〜13、依存関係、完了条件 |

## Implementation

- [詳細ToDoリスト](docs/TODO.md) — Phase 0〜13の実装チェックリスト、検証項目、Phase Gate、MVP Acceptance Scenario
- [実装計画](docs/13_implementation-plan.md) — 実装順序と各Phaseの設計上の位置付け

### Implementation Phases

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
Phase 11  Markdown / Project Context Minimal Reference
Phase 12  Source / Update State / Retrieval Failure
Phase 13  Windows Packaging / MCP Connection / Safe Operations
```

Phase 11はRead-onlyのMarkdown登録、Project関連付け、手動再読込とMCP参照に限定します。
Phase 12は出所、更新／取得時点、失敗と古さをOwnerとAIが区別できる状態管理に限定します。
Phase 13は既存基盤を継承し、最新製品を同梱したZIPとEXE、起動／終了、ChatGPT/Codex実接続、保存、手動更新前Backupと復旧を総合検証します。

Phase 13のPackage成立性、更新保護と接続方式調査は先行できます。
高度な検索や自動整理を待たず、Phase 11と12の最小範囲をPackageへ統合します。
実装済みCore機能を作り直す工程ではありません。

## MVP Scope

初期Windows実用版で継承／完成させるもの（上記の実装状態を参照）：

- Project / Goal / Task
- Decision / Context / Note
- Artifact / Version
- Activity
- Global Search
- AI Context Engine
- MCP連携
- Approval
- Backup / Restore
- Windowsローカル実行
- EXE Packaging

MVPでは原則として実装しないもの：

- 独自AI Chat UI
- Team / Account
- Cloud Sync
- Billing / Subscription
- Mobile App
- Vector Database / Embedding
- Knowledge Graph Visualization
- Workflow Builder
- Plugin Marketplace
- Generic Shell Agent

## Repository

設計変更が発生した場合は、実装だけを変更して設計書を放置せず、対応する `docs/*.md` も更新します。
