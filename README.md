# AI Project OS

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
- 最終的には `AIProjectOS.exe` から起動できる形を目標とする
- Core機能はInternet接続なしでも利用可能にする

## Status

**Phase 10 COMPLETE（2026-10-28、Owner例外承認付き）**

Owner本人が実操作を通じて十分実用できると評価し、正式完了を承認しました。
7Dの30秒評価FAILと有人未検証は保持します。
[Phase 10正式完了記録](docs/phase10-complete.md)を現在状態の正とし、公開とDeployは未承認です。

実装進捗は [Implementation TODO](docs/TODO.md) で管理します。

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
| 13 | [実装計画](docs/13_implementation-plan.md) | Phase 0〜10、依存関係、完了条件 |

## Implementation

- [詳細ToDoリスト](docs/TODO.md) — Phase 0〜10の実装チェックリスト、検証項目、Phase Gate、MVP Acceptance Scenario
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
Phase 9   Packaging
Phase 10  Release Validation
```

最初の目標は、Project管理機能を作り込む前に以下をTechnical Spikeで成立させることです。

```text
AIProjectOS.exe
      │
      ├─ FastAPI
      ├─ SQLite
      ├─ Static Frontend
      ├─ Browser Auto Open
      ├─ Single Instance
      ├─ System Tray
      └─ MCP
```

Phase 0が成立した後、本体機能の実装へ進みます。

## MVP Scope

MVPで優先するもの：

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
