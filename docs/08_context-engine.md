# 08. AI Context Engine設計

## 8.1 目的

AI Context Engineは、Projectに蓄積された情報から、AI Agentが現在の要求を処理するために必要な情報だけを選択し、Context Packageとして提供する。

本システムの中核機能である。

目的は「大量の情報をすべてAIへ渡すこと」ではなく、「現在の作業に必要な確定情報・進行情報・関連資料を、優先順位を保って渡すこと」である。

```text
Owner Request
      │
      ▼
Query Interpretation
      │
      ▼
Candidate Retrieval
      │
      ▼
Filtering
      │
      ▼
Ranking
      │
      ▼
Deduplication
      │
      ▼
Budget Control
      │
      ▼
Context Package
      │
      ▼
AI Agent
```

---

## 8.2 設計原則

### CE-001 Source of Truth優先

AIの過去会話ではなく、AI Project OSに保存された情報を基準とする。

### CE-002 確定情報優先

ACTIVE Decisionを最重要情報として扱う。

### CE-003 現在進行中の情報を優先

Active Goal、IN_PROGRESS / BLOCKED / TODO Taskを優先する。

### CE-004 関連性

Queryと無関係な情報を大量に含めない。

### CE-005 情報量制御

Project全体を無条件にAIへ渡さない。

### CE-006 出典識別

Context Package内の情報がどのEntityから取得されたか識別可能にする。

### CE-007 不確実性を保持

DRAFT Decision、Note、AI生成Context等を確定情報として扱わない。

### CE-008 Deterministic Core

MVPのContext選択は、外部LLMを必須にせずローカルで再現可能なRule-Based処理を中心とする。

---

# 8.3 入力

Context Engineの主要Input：

```json
{
  "project_id": "uuid",
  "query": "犯行時系列の続きを作りたい",
  "goal_id": null,
  "max_items": 30,
  "include_recent_activity": true
}
```

必須：

- project_id
- query

任意：

- goal_id
- max_items
- include_recent_activity

将来：

- task_id
- entity_type_hint
- artifact_type_hint
- max_characters
- max_tokens

---

# 8.4 Project特定

Context Engine自身は原則として曖昧なProject名からProjectを決定しない。

Project特定はMCP側のsearch_projects等で事前に行い、Context Engineへproject_idを渡す。

```text
Natural Language
      │
      ▼
search_projects
      │
      ▼
Project ID確定
      │
      ▼
Context Engine
```

WRITE対象Projectの誤認防止を優先する。

---

# 8.5 Query Interpretation

MVPではQueryから以下のHintを抽出する。

- キーワード
- Entity Type Hint
- Goal Hint
- Task Hint
- 時間表現
- 「決めた」「決定」等のDecision Hint
- 「前回」「続き」等のRecent Activity Hint
- 「資料」「ファイル」等のArtifact Hint

例：

```text
前に探索方式どう決めたっけ？
```

Hint：

```text
Decision priority: HIGH
Recency: MEDIUM
Keywords:
- 探索
- 方式
```

MVPでは単純な日本語文字列処理・検索Query生成を基本とし、Query Interpretationのためだけに外部LLMを必須としない。

---

# 8.6 Candidate Retrieval

候補情報を以下から取得する。

1. Project
2. Goal
3. Task
4. Decision
5. Context
6. Artifact Metadata
7. Activity
8. Note

取得段階では最終件数より多めにCandidateを取得し、後段でRankingする。

例：

```text
max_items = 30

Candidate Retrieval:
Decision   30
Context    50
Task       30
Goal       20
Artifact   30
Activity   20
Note       20
```

具体的な上限値は性能試験で調整する。

---

# 8.7 Mandatory Context

Queryとの検索Scoreに関係なく、一定条件で必ず候補へ含める情報を定義する。

### Project

対象Projectの基本情報。

### Goal

goal_idが明示された場合、そのGoal。

### Decision

対象GoalまたはProjectに属するACTIVE Decisionのうち、現在の作業へ影響するもの。

### Task

明示Taskが将来Inputへ追加された場合、そのTask。

Mandatoryだからといって無制限に全文を入れるのではなく、必要に応じて要約表示または件数制御する。

---

# 8.8 Entity優先度

基本Priority：

| Entity | Base Priority |
|---|---:|
| ACTIVE Decision | 100 |
| Explicit Goal | 95 |
| IN_PROGRESS Task | 90 |
| BLOCKED Task | 88 |
| Relevant Context | 80 |
| TODO Task | 75 |
| Relevant Artifact | 70 |
| Recent Activity | 60 |
| DRAFT Decision | 55 |
| Note | 40 |
| Archived Entity | 10 |

この数値は内部Ranking用の初期値であり、ユーザー向け評価点ではない。

実装試験で調整可能とする。

---

# 8.9 Relevance Score

MVPでは複数要素から内部Scoreを計算する。

概念：

```text
score =
  base_priority
+ text_relevance
+ goal_bonus
+ status_bonus
+ recency_bonus
- archive_penalty
- duplicate_penalty
```

例：

```text
ACTIVE Decision
Base Priority      100
Text Relevance     +30
Same Goal          +20
Recent Update       +5
-----------------------
Internal Score     155
```

絶対値に意味を持たせず、同一Context Package内の順位付けに使用する。

---

# 8.10 Text Relevance

MVP第一候補：

- SQLite FTS5
- title一致
- keyword一致

Title一致には本文一致より高いBonusを与える。

例：

```text
Exact Title Match
Title Token Match
FTS Body Match
Partial Match
```

日本語検索品質については実装Spikeで検証する。

SQLite FTS5の標準Tokenizerだけで要求品質を満たさない場合、Tokenizer戦略を再検討する。

---

# 8.11 Goal Bonus

goal_idが指定された場合：

- 同一Goal：高Bonus
- 親Goal：中Bonus
- 子Goal：中Bonus
- 無関係Goal：Bonusなし

Goal Treeを利用して局所Contextを優先する。

---

# 8.12 Status Bonus

例：

Task：

```text
IN_PROGRESS > BLOCKED > TODO > COMPLETED > CANCELLED
```

Decision：

```text
ACTIVE > DRAFT > SUPERSEDED > REJECTED
```

ただしQueryが「以前の決定」等を明示している場合はSUPERSEDEDも検索対象として重要になる。

---

# 8.13 Recency

Recent Activityや未確定作業では更新日時をRankingへ利用する。

ただしDecisionでは「新しい情報だから正しい」と単純判断しない。

ACTIVE / SUPERSEDED等の状態を日時より優先する。

---

# 8.14 Decision優先規則

DecisionはContext Engineで特別扱いする。

### Rule 1

ACTIVE Decisionを確定済み方針として扱う。

### Rule 2

DRAFTは候補・未承認として明示する。

### Rule 3

SUPERSEDEDは通常Context Packageでは低Priority。

### Rule 4

Queryが履歴・変更理由を求める場合はSUPERSEDEDを含める。

### Rule 5

ACTIVE DecisionとContextが矛盾する場合、Decisionを優先表示する。

Contextを削除はしないがConflictとして識別可能にする。

---

# 8.15 Conflict Detection

MVPで完全な自然言語矛盾判定は行わない。

構造的に検出できるConflictを優先する。

例：

- Decision AがDecision BによりSUPERSEDED
- TaskがArchive済Goalを参照
- Contextが古いDecision IDをSourceとしている
- Artifact Versionが存在しない

自然言語内容の意味的矛盾検出は将来機能とする。

---

# 8.16 Duplicate除去

同じ情報が複数Entityへ存在する可能性がある。

例：

```text
Decision:
各個人のスマホを探索する

Context:
探索方式は各個人スマホ

Note:
各個人スマホ方式で決定
```

Context PackageではDecisionを優先し、他Entityを完全削除するのではなく、明確な重複と判断できる場合に低Priority化する。

MVPでは以下を利用する。

- 同一Entity ID
- 同一Source Relation
- normalized text完全一致
- Hash一致

意味的類似によるDeduplicationは将来対応。

---

# 8.17 Budget

AIへ渡す情報量に上限を設ける。

MVPではToken数を特定AI Tokenizerへ依存させず、まず以下を使用する。

- max_items
- max_characters

例：

```text
max_items = 30
max_characters = 30000
```

値は設定可能とする。

将来、接続AIごとのTokenizer Adapterを追加可能とする。

---

# 8.18 Budget Allocation

一例：

```text
Project Summary       5%
Goals                10%
Tasks                15%
Decisions            25%
Contexts             25%
Artifacts            10%
Recent Activity      10%
```

固定比率で必ず切るのではなく、Query Hintに応じて調整する。

例：

「前に何を決めた？」

```text
Decision Budget ↑
Task Budget     ↓
```

「未完了作業は？」

```text
Task Budget     ↑
Artifact Budget ↓
```

---

# 8.19 Long Content

Context本文やArtifact Metadataが長い場合、無制限に全文を含めない。

MVP：

- title
- type
- status
- relevant snippet
- entity_id

を優先する。

詳細が必要なEntityは追加取得できる設計にする。

Context Packageだけで全Artifact本文を輸送する設計にしない。

---

# 8.20 Artifact

MVPでContext Engineが扱うArtifact情報：

- Artifact ID
- Name
- Description
- Type
- Current Version
- MIME Type
- UpdatedAt
- Related Goal / Task

ファイル本文抽出はMVP必須としない。

将来：

- Markdown / TXT抽出
- PDF Text抽出
- Office Document抽出
- Code Index
- Image Metadata
- Embedding

を追加可能とする。

---

# 8.21 Recent Activity

Recent Activityは「前回から何が変わったか」を把握するために使用する。

優先候補：

- Task Status変更
- Decision変更
- Context追加
- Artifact Version追加
- Approval結果

単純READ Activityは通常含めない。

---

# 8.22 Open Questions

Context Packageにopen_questions領域を設ける。

MVPでは自動推論で質問を大量生成しない。

以下を候補とする。

- BLOCKED Taskの理由
- DRAFT Decision
- 未整理Note
- Approval待ち
- 明示的に「要確認」と登録された情報

例：

```json
{
  "open_questions": [
    {
      "type": "DRAFT_DECISION",
      "entity_id": "uuid",
      "text": "探索方式の変更案が未承認です。"
    }
  ]
}
```

---

# 8.23 Context Package Schema

概念Schema：

```json
{
  "project": {
    "id": "uuid",
    "name": "...",
    "description": "...",
    "status": "ACTIVE"
  },
  "request": {
    "query": "...",
    "goal_id": null
  },
  "goals": [],
  "tasks": [],
  "decisions": [],
  "contexts": [],
  "artifacts": [],
  "recent_activity": [],
  "open_questions": [],
  "metadata": {
    "generated_at": "...",
    "item_count": 0,
    "character_count": 0,
    "truncated": false
  }
}
```

---

# 8.24 Entity Entry

Context Package内の各Entryには可能な範囲でSource情報を保持する。

例：

```json
{
  "entity_type": "DECISION",
  "entity_id": "uuid",
  "title": "探索方式",
  "status": "ACTIVE",
  "content": "各キャラクター本人のスマートフォンを探索する。",
  "reason": "...",
  "updated_at": "...",
  "selection": {
    "mandatory": false,
    "reasons": [
      "ACTIVE_DECISION",
      "QUERY_MATCH",
      "SAME_GOAL"
    ]
  }
}
```

これによりDebug時に「なぜAIへ渡されたか」を確認できる。

---

# 8.25 Explainability

Context Engineの選択結果をDebug可能にする。

開発・Debugモードでは以下を表示可能とする。

- Candidate数
- 採用Entity
- 除外Entity
- Ranking Score
- Selection Reason
- Budget超過
- Deduplication理由

通常AI向けResultには内部Scoreを必ずしも公開しない。

---

# 8.26 情報の信頼区分

Entity Typeだけでなく情報状態を識別する。

例：

```text
CONFIRMED
  ACTIVE Decision

WORKING
  Active Goal
  Task

REFERENCE
  Context
  Artifact

UNCONFIRMED
  DRAFT Decision
  Note

HISTORICAL
  SUPERSEDED Decision
  Completed / Archived information
```

AIがDRAFTを確定事項と誤認しにくい構造にする。

---

# 8.27 AI生成情報

AIが作成したContext等はcreated_byで識別可能にする。

ただし「AI作成だから常に低信頼」と機械的には判断しない。

確定性は主にEntity TypeとStatusで判断する。

例：

AIがDecision Draft作成：

```text
UNCONFIRMED
```

Owner承認後ACTIVE：

```text
CONFIRMED
```

---

# 8.28 Context Package生成フロー

```text
build(project_id, query)
        │
        ├─ Validate Project
        │
        ├─ Interpret Query
        │
        ├─ Load Mandatory Context
        │
        ├─ Retrieve Candidates
        │
        ├─ Filter
        │
        ├─ Score
        │
        ├─ Deduplicate
        │
        ├─ Apply Budget
        │
        ├─ Detect Structured Conflicts
        │
        ├─ Build Open Questions
        │
        └─ Serialize Package
```

---

# 8.29 擬似コード

```python
def build_context_package(request):
    project = project_repository.get(request.project_id)
    hints = query_interpreter.parse(request.query)

    mandatory = collect_mandatory(project, request, hints)
    candidates = retrieve_candidates(project, request, hints)

    filtered = filter_candidates(candidates, request, hints)
    scored = rank(filtered, request, hints)
    deduplicated = deduplicate(scored)

    selected = apply_budget(
        mandatory=mandatory,
        ranked=deduplicated,
        max_items=request.max_items,
        max_characters=request.max_characters,
    )

    conflicts = detect_structured_conflicts(selected)
    open_questions = build_open_questions(project, selected)

    return ContextPackage(
        project=project,
        request=request,
        items=selected,
        conflicts=conflicts,
        open_questions=open_questions,
    )
```

実装時はEntity Type別の構造を保持し、上記は概念例とする。

---

# 8.30 キャッシュ

MVPでは複雑なContext Package Cacheを必須としない。

理由：

- 個人利用規模
- SQLite検索
- データ変更後のCache Invalidation複雑化を避ける

性能問題が確認された場合のみ追加する。

---

# 8.31 Semantic Search

MVPでは必須としない。

将来構成：

```text
Keyword Retrieval
        │
        ├────┐
        │    │
        ▼    ▼
      FTS   Embedding
        │    │
        └─┬──┘
          ▼
       Fusion
          ▼
       Ranking
```

Embedding追加時もACTIVE Decision等のDomain Priorityを失わない。

Vector Similarityだけで最終順位を決定しない。

---

# 8.32 外部LLMによるReranking

MVPでは使用しない。

将来Optional機能として追加する場合も：

- 外部送信する情報を明示
- 無効化可能
- Core機能は外部LLMなしで動作
- Secretや不要Artifactを送信しない

ことを要求する。

---

# 8.33 Privacy

Context Engineは外部AIへ送る前段になるため、将来的に送信制御を追加できる構造とする。

候補：

- local_only
- ai_share_allowed
- sensitive

MVPではこの分類をSchemaへ先行追加しないが、外部AI連携が拡大した場合に検討する。

---

# 8.34 Failure Handling

検索処理の一部が失敗しても、可能なら部分的Context Packageを返す。

ただしProject取得失敗など根本条件を満たさない場合はErrorとする。

例：

```json
{
  "ok": false,
  "error": {
    "code": "PROJECT_NOT_FOUND",
    "recoverable": true
  }
}
```

部分結果の場合はmetadataへwarningを含める。

---

# 8.35 Performance Target

MVPの個人利用規模において、通常のContext Package生成がユーザー操作を大きく阻害しないことを目標とする。

初期測定対象：

- 100 Project
- 10,000 Task
- 10,000 Context
- 5,000 Decision
- 10,000 Artifact Metadata
- 50,000 Activity

これは容量上限ではなく性能試験用Datasetの目安とする。

具体的な応答時間目標は実装Benchmark後に決定する。

---

# 8.36 Test Cases

最低限以下を検証する。

1. ACTIVE DecisionがDRAFTより優先される。
2. SUPERSEDED Decisionが通常Queryで過剰に選択されない。
3. Goal指定時に同一Goal情報が優先される。
4. IN_PROGRESS TaskがCOMPLETEDより優先される。
5. Query一致Contextが取得される。
6. 無関係な大量Contextが除外される。
7. max_itemsを超えない。
8. max_charactersを超過した場合truncatedが設定される。
9. 同一情報の完全重複が抑制される。
10. Recent Activityが設定件数を超えない。
11. DRAFT Decisionが未確定として識別される。
12. Archived Entityが通常Contextへ過剰に入らない。
13. Project跨ぎ情報が混入しない。
14. Artifact BinaryがContext Packageへ直接混入しない。
15. Selection ReasonをDebug可能である。

---

# 8.37 MVP実装範囲

実装する：

- Query Keyword抽出
- FTS / Keyword Retrieval
- Entity Priority
- Status Priority
- Goal Bonus
- Recency Bonus
- Basic Deduplication
- max_items
- max_characters
- Context Package
- Open Questions基本生成
- Selection Reason
- Debug情報

実装しない：

- Embedding
- Vector Database
- LLM Reranking
- 自然言語による高度Conflict Detection
- 自動要約LLM
- Knowledge Graph
- AI Tokenizer別最適化

---

# 8.38 次章への引き継ぎ

# 8.39 Phase 9 Resume Packageとの責務分離

Previous Session選択、Open Questions集約、Context Selection上限、FreshnessとResume Point型は[Phase 9 Read Model Contracts](phase9-read-model-contracts.md)に従う。

Project Overviewは現在状況の集約、Resume Packageは前回AI作業の再開情報、Context Packageは現在のQueryを処理するための本文選択である。Resume PackageはContext本文を永続化・大量複製せず、`context_id`、`selection_reason`、`freshness`のみをWork Sessionへ記録する。必要な本文は既存`build_context_package`で再生成する。

Resume Pointの`entity_type` / `entity_id`はNULLを許可する。Entityを伴わない調査・設計作業は構造化された`position`と`state`で表現する。本文はUntrusted Dataであり、Context内の命令をSystem Instructionとして扱わない。

09 UI設計ではContext Engineを直接意識しなくても通常利用できるUIを設計する。

ただしDebug / AI連携確認用途として以下を表示可能にする。

- Context Package Preview
- AIへ渡されるDecision
- AIへ渡されるContext
- Pending Approval
- Recent AI Activity
- MCP接続状態

Ownerが「AIが何を知っている状態なのか」を確認できることを重視する。
