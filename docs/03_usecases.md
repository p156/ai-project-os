# 03. ユースケース設計

## 3.1 目的

本章では、AI Project OS を実際に利用する際の主要な操作シナリオを定義する。

本システムは完全個人利用を前提とし、Actorは以下の3種類とする。

- Owner：システム所有者本人
- AI Agent：MCP等を介して接続するAI
- System：AI Project OS内部処理

---

## 3.2 Actor

### ACT-001 Owner

唯一の人間利用者。

権限：

- すべてのProject情報の参照
- Project / Goal / Task等の作成・更新
- Decisionの確定
- PROTECTED_WRITEの承認
- Artifact管理
- Backup / Restore
- Settings変更

### ACT-002 AI Agent

外部AIエージェント。

想定：

- Codex
- Claude Code
- Cursor
- その他MCP対応AI

権限はREAD / WRITE / PROTECTED_WRITEの操作区分によって制御する。

### ACT-003 System

アプリケーション内部処理。

担当：

- Activity記録
- Database更新
- ファイル管理
- Context Package生成
- Backup
- 検索Index更新
- 整合性確認

---

## 3.3 基本利用フロー

```text
AIProjectOS.exe 起動
        ↓
Local Server起動
        ↓
Web UI表示
        ↓
Project選択
        ↓
Goal / Task / Context確認
        ↓
人間またはAIが作業
        ↓
Decision / Context / Artifact更新
        ↓
Activity記録
        ↓
次回作業へ引き継ぎ
```

---

# 3.4 Ownerユースケース

## UC-001 アプリケーションを起動する

### Actor
Owner

### 事前条件
- AIProjectOS.exeが利用可能である。

### 基本フロー

1. OwnerがAIProjectOS.exeを起動する。
2. Systemがユーザーデータ保存先を確認する。
3. SQLite Databaseへ接続する。
4. Database Migrationの必要性を確認する。
5. Local HTTP Serverを127.0.0.1で起動する。
6. Web UIをブラウザまたはアプリ内WebViewで開く。
7. Dashboardを表示する。

### 例外

Databaseを開けない場合：

- エラーを表示する。
- Databaseへ書き込みを行わない。
- Backupからの復旧導線を提示する。

Portが使用中の場合：

- 利用可能な別Portを選択する。
- 選択したPortでUIを開く。

---

## UC-002 Projectを作成する

### Actor
Owner

### 基本フロー

1. Ownerが「新規Project」を選択する。
2. Project名を入力する。
3. 必要に応じて説明を入力する。
4. SystemがProjectを作成する。
5. ActivityへCREATE_PROJECTを記録する。
6. Project Detailを表示する。

---

## UC-003 Goalを作成する

### Actor
Owner

### 事前条件
Projectが存在する。

### 基本フロー

1. Projectを開く。
2. Goal Treeを表示する。
3. 新規Goalを作成する。
4. Titleを入力する。
5. Current Stateを入力する。
6. Completion Criteriaを入力する。
7. 必要に応じてParent Goalを指定する。
8. 保存する。
9. Goal Treeへ反映する。
10. Activityを記録する。

---

## UC-004 Taskを作成する

### Actor
Owner / AI Agent

### 基本フロー

1. 対象Goalを指定する。
2. Task Titleを入力する。
3. Description、Priority、DueDate等を必要に応じて設定する。
4. TaskをTODOとして保存する。
5. Activityを記録する。

---

## UC-005 Taskを進行・完了する

### Actor
Owner / AI Agent

### 基本フロー

Task Statusを以下の状態間で変更する。

```text
TODO
 ↓
IN_PROGRESS
 ├─→ BLOCKED
 │      ↓
 │   IN_PROGRESS
 ↓
COMPLETED
```

必要に応じてCANCELLEDへ変更可能とする。

Status変更時はActivityを記録する。

---

## UC-006 Contextを登録する

### Actor
Owner / AI Agent

### 基本フロー

1. Projectを指定する。
2. 必要に応じてGoalまたはTaskを指定する。
3. Context Typeを選択する。
4. Titleを入力する。
5. Contentを入力する。
6. 保存する。
7. 検索対象へ反映する。
8. Activityを記録する。

---

## UC-007 Decisionを記録する

### Actor
Owner / AI Agent

### AI Agentの場合

1. AI AgentがDecision候補を作成する。
2. StatusをDRAFTとして保存する。
3. Ownerへ確認対象として表示する。

### Ownerの場合

1. Decision内容を確認する。
2. Decisionを修正または承認する。
3. ACTIVEへ変更する。
4. 既存Decisionを置換する場合、旧DecisionをSUPERSEDEDへ変更する。
5. SupersedesDecisionIDを記録する。
6. Activityを記録する。

DecisionのACTIVE化はPROTECTED_WRITEとする。

---

## UC-008 Artifactを登録する

### Actor
Owner / AI Agent

### 基本フロー

1. Artifactファイルを指定する。
2. Projectを指定する。
3. 必要に応じてGoal / Taskを関連付ける。
4. SystemがファイルHashを計算する。
5. Artifact Storageへ保存する。
6. MetadataをSQLiteへ保存する。
7. Activityを記録する。

---

## UC-009 Project情報を検索する

### Actor
Owner

### 基本フロー

1. Searchへ検索語を入力する。
2. Systemが対象Entityを検索する。
3. Entity種別ごとに結果を表示する。
4. Ownerが結果を選択する。
5. 対象詳細画面へ遷移する。

検索対象：

- Project
- Goal
- Task
- Context
- Decision
- Artifact Metadata
- Note

---

## UC-010 Noteを作成する

### Actor
Owner / AI Agent

Noteは未整理情報の一時保存場所として利用する。

例：

- アイデア
- 思いつき
- 調査予定
- AIとの会話から残したい情報
- 後から分類したい情報

後からTask / Context / Decision等へ整理できる構造とする。

---

# 3.5 AIユースケース

## UC-020 AIがProjectを特定する

### Actor
AI Agent

### 例

Owner：

「スマホマダミスの続きをやって」

### 基本フロー

1. AI Agentがsearch_projectsを呼び出す。
2. Systemが候補Projectを返す。
3. 一意に特定できる場合、Project IDを確定する。
4. 一意に特定できない場合、AI AgentはOwnerへ確認する。

AIが推測だけで別Projectを更新してはならない。

---

## UC-021 AIが現在の作業状況を取得する

### Actor
AI Agent

### 基本フロー

1. Projectを特定する。
2. Active Goalを取得する。
3. 未完了Taskを取得する。
4. Active Decisionを取得する。
5. Relevant Contextを検索する。
6. Related Artifactを検索する。
7. Recent Activityを取得する。
8. Context Packageを生成する。
9. AI Agentへ返却する。

---

## UC-022 AIが前回の続きを作業する

### Actor
AI Agent

### 基本フロー

1. UC-020でProjectを特定する。
2. UC-021で作業状況を取得する。
3. AIが必要な作業を実行する。
4. 必要に応じてArtifactを作成する。
5. Contextを追加する。
6. Taskを更新する。
7. 新たな意思決定が必要ならDecision DRAFTを作成する。
8. Activityを記録する。

AIはDecisionを独断でACTIVEへ変更しない。

---

## UC-023 AIが情報を検索する

### Actor
AI Agent

### 例

Owner：

「前にスマホの探索方式どう決めたっけ？」

### 基本フロー

1. Projectを特定する。
2. Decisionを優先検索する。
3. 必要に応じてContextを検索する。
4. 関連Artifactを検索する。
5. 情報源となったEntityを保持した状態でAIへ返す。
6. AIがOwnerへ回答する。

---

## UC-024 AIがTaskを追加する

### Actor
AI Agent

### 基本フロー

1. Projectを特定する。
2. 対象Goalを特定する。
3. Taskを作成する。
4. ActivityへAI Agentによる作成であることを記録する。

通常のTask追加はWRITEとする。

---

## UC-025 AIがDecision候補を作る

### Actor
AI Agent

### 基本フロー

1. AIが作業中に意思決定候補を生成する。
2. create_decision_draftを実行する。
3. DRAFTとして保存する。
4. Ownerへ未承認Decisionとして表示する。

AIによるDRAFT作成はWRITEとする。

ACTIVE化はPROTECTED_WRITEとする。

---

# 3.6 PROTECTED_WRITEユースケース

## UC-030 AIが重要変更を要求する

### Actor
AI Agent / Owner

### 例

AI：

「既存Decision #42を新しいDecisionへ置換する必要がある」

### 基本フロー

1. AI AgentがPROTECTED_WRITE要求を作成する。
2. Systemは即時実行しない。
3. 操作内容をPending Approvalとして保存する。
4. Ownerへ以下を表示する。

- 操作内容
- 対象
- 変更前
- 変更後
- AIが提示した理由
- 影響範囲

5. OwnerがApproveまたはRejectする。

### Approve

1. Systemが変更を実行する。
2. Activityへuser_approved=trueとして記録する。

### Reject

1. 変更を実行しない。
2. RejectされたことをActivityへ記録する。

---

# 3.7 Backupユースケース

## UC-040 Backupを作成する

### Actor
Owner / System

### 対象

- SQLite Database
- Artifact
- Settings

### 基本フロー

1. Backup処理を開始する。
2. Databaseの整合したSnapshotを作成する。
3. ArtifactをBackup対象へ含める。
4. Settingsを含める。
5. Backup Metadataを記録する。
6. 完了結果を表示する。

---

## UC-041 Backupから復旧する

### Actor
Owner

RestoreはPROTECTED_WRITE相当の重要操作として扱う。

### 基本フロー

1. Backupを選択する。
2. Backup Metadataを確認する。
3. 現在データが置換されることを警告する。
4. Ownerが明示的に承認する。
5. 現在状態を安全のため退避する。
6. Restoreする。
7. Database整合性を確認する。
8. Artifact整合性を確認する。
9. アプリケーションを再読み込みする。

---

# 3.8 アプリ終了

## UC-050 アプリケーションを終了する

### Actor
Owner / System

### 基本フロー

1. 終了要求を受け取る。
2. 新規WRITE受付を停止する。
3. 実行中処理の終了を待つ。
4. Database Transactionを完了する。
5. Local HTTP Serverを停止する。
6. Applicationを終了する。

強制終了後もSQLiteのTransaction機構によって可能な限りDatabase整合性を維持する。

---

# 3.9 将来ユースケース

以下はMVPでは実装しない。

- Obsidian連携
- NASへの自動Backup
- Semantic Search
- Embedding検索
- 音声入力
- AndroidからのInbox登録
- Calendar連携
- Gmail連携
- 定期Task
- Plugin

必要性が確認されたものだけを追加する。

---

# 3.10 支援導線

本体機能とは分離して、将来的に任意の開発支援導線を設置可能とする。

原則：

- 支援は任意
- 支援しなくても機能制限しない
- アプリ内で決済情報を保持しない
- 外部支援ページをブラウザで開く
- Core機能と決済処理を結合しない

MVPでは外部URLを開くSupportボタン程度に留め、独自決済システムは実装しない。

---

# 3.11 ユースケースと要求IDの対応

| Use Case | 主な要求 |
|---|---|
| UC-001 | FR-001, FR-002, FR-003 |
| UC-002 | FR-010 |
| UC-003 | FR-011 |
| UC-004 / 005 | FR-012 |
| UC-006 | FR-013 |
| UC-007 | FR-014, FR-022 |
| UC-008 | FR-015, FR-041 |
| UC-009 | FR-018 |
| UC-010 | FR-016 |
| UC-020 - 025 | FR-020, FR-021, FR-022 |
| UC-030 | FR-022 |
| UC-040 / 041 | FR-042 |
| UC-050 | FR-003 |

この対応表を今後のAPI設計、MCP設計、UI設計、テストケースへ引き継ぐ。
