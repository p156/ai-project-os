# 14. External Context — Future Architecture

## 14.1 目的

AI Project OSは将来的に、Application内部に保存されたContextだけでなく、外部情報源をProject Contextとして利用可能にする。

External Context SourceはPhase 5の実装対象外とする。

---

## 14.2 基本モデル

```text
Context
├─ Internal Context
│  └─ AI Project OS Database
│
└─ External Context
   ├─ Local
   │  └─ LOCAL_MARKDOWN
   │
   └─ Cloud
      └─ Provider
```

External Contextは原則として外部情報源をSource of Truthとする。

AI Project OS内部への手動コピーを必須としない。

---

## 14.3 Local Markdown

最初のExternal Context Source候補として`LOCAL_MARKDOWN`を想定する。

特定のObsidian専用APIや独自形式には依存せず、Generic Markdown Directoryを扱える構造を目標とする。

これにより以下を同じSource Typeで扱えるようにする。

- Obsidian Vault
- 通常のMarkdown Directory
- その他のMarkdownベースKnowledge

---

## 14.4 Cloud Context

将来的にCloud Memo / Document ServiceをExternal Context Sourceとして追加可能な構造を目標とする。

候補：

- Notion
- Google Drive / Google Docs
- OneDrive
- その他のProvider

Provider固有処理をCore Domainへ直接埋め込まない。

---

## 14.5 Search / Context Package

External Contextは将来的に既存のSearch / Context Packageへ統合する。

目標：

```text
Internal Context
        +
External Context
        ↓
Search / Ranking
        ↓
Context Package
        ↓
AI
```

AI / MCP側が保存先の違いを必要以上に意識しない構造を目標とする。

---

## 14.6 未確定事項

以下は実装Phase決定時に設計する。

- Source登録Schema
- Provider Interface
- Local File Scan
- File Watch
- Update Detection
- Cache
- Search Index同期
- Cloud Authentication
- Cloud Sync
- Conflict Handling
- Offline Behavior
- Security Boundary
- Secret管理

本章ではこれらの方式を確定しない。

---

## 14.7 Phase Boundary

Phase 5ではExternal Context Sourceを実装しない。

Phase 5では、将来External Context Sourceを追加する際に不要な破壊的変更を要求しないことだけを考慮する。
