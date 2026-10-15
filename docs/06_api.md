# 06. REST API設計

## 6.1 目的

本章では、AI Project OS のWeb UIとApplication Layerを接続するLocal REST APIを定義する。

前提：

- APIはローカルアプリケーション内部で利用する
- 標準Bindは127.0.0.1
- FastAPIを第一候補とする
- APIからDatabaseへ直接アクセスしない
- Business RuleはApplication Layerへ集約する
- MCPも同じApplication Serviceを利用する
- MVPでは外部公開APIを目的としない

---

## 6.2 Base URL

例：

```text
http://127.0.0.1:<port>/api/v1
```

Portは起動時設定または利用可能Portから決定する。

API VersionをPathへ含める。

```text
/api/v1
```

---

## 6.3 Content Type

通常Request / Response：

```http
Content-Type: application/json
```

Artifact Upload：

```http
Content-Type: multipart/form-data
```

Artifact Downloadは保存されたMIME Typeを可能な範囲で返す。

---

## 6.4 共通Response方針

成功時はHTTP Status CodeとEntityまたはResultを返す。

例：

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Example Project",
  "status": "ACTIVE"
}
```

不要な共通Envelopeで全Responseを包むことはMVPでは必須としない。

---

## 6.5 Error Format

エラーResponseは形式を統一する。

```json
{
  "error": {
    "code": "PROJECT_NOT_FOUND",
    "message": "Project was not found.",
    "request_id": "req_xxxxx",
    "details": null
  }
}
```

Validation Error例：

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "request_id": "req_xxxxx",
    "details": [
      {
        "field": "title",
        "message": "Title is required."
      }
    ]
  }
}
```

---

## 6.6 HTTP Status Code

| Status | 用途 |
|---:|---|
| 200 | GET / UPDATE成功 |
| 201 | Entity作成成功 |
| 202 | Approval待ちとして受付 |
| 204 | Response Body不要の成功 |
| 400 | 不正Request |
| 404 | Entity不存在 |
| 409 | State Conflict / 重複 / 整合性違反 |
| 413 | Upload Size超過 |
| 422 | Validation Error |
| 500 | Unexpected Error |
| 503 | 一時的に利用不可 |

MVPはlocalhost専用のため、一般的な公開API向けAuthentication Statusの利用は限定的とする。

---

# 6.7 Project API

## GET /projects

Project一覧。

Query：

- status
- q
- limit
- offset

例：

```http
GET /api/v1/projects?status=ACTIVE&limit=50&offset=0
```

Response：

```json
{
  "items": [],
  "total": 0,
  "limit": 50,
  "offset": 0
}
```

---

## POST /projects

Project作成。

Request：

```json
{
  "name": "スマホマダミス",
  "description": "スマートフォン探索型マーダーミステリー"
}
```

初期Status：

```text
ACTIVE
```

Response：

```text
201 Created
```

---

## GET /projects/{project_id}

Project詳細取得。

---

## PATCH /projects/{project_id}

Project更新。

Request例：

```json
{
  "name": "New Name",
  "description": "Updated description",
  "status": "PAUSED"
}
```

部分更新とする。

---

## POST /projects/{project_id}/archive

ProjectをArchiveする。

物理DELETE EndpointはMVP通常UIでは使用しない。

---

# 6.8 Goal API

## GET /projects/{project_id}/goals

Goal一覧取得。

Query：

- status
- parent_goal_id
- include_archived

---

## GET /projects/{project_id}/goals/tree

Goal Tree取得。

Response例：

```json
{
  "items": [
    {
      "id": "goal-1",
      "title": "ストーリー完成",
      "status": "ACTIVE",
      "children": [
        {
          "id": "goal-2",
          "title": "犯行構造確定",
          "status": "ACTIVE",
          "children": []
        }
      ]
    }
  ]
}
```

---

## POST /projects/{project_id}/goals

Goal作成。

Request：

```json
{
  "parent_goal_id": null,
  "title": "ストーリー完成",
  "description": null,
  "current_state": "大筋のみ作成済み",
  "completion_criteria": "主要な矛盾がなく全シーンが確定している",
  "priority": 100
}
```

---

## GET /goals/{goal_id}

Goal詳細。

---

## PATCH /goals/{goal_id}

Goal更新。

---

## POST /goals/{goal_id}/move

Goalの親または表示順を変更する。

Request：

```json
{
  "parent_goal_id": "goal-parent-id",
  "sort_order": 20
}
```

Application Layerで循環参照を検証する。

---

## POST /goals/{goal_id}/archive

Goal Archive。

子Goal / Taskへの影響を確認し、必要に応じてPROTECTED_WRITEへ昇格可能とする。

---

# 6.9 Task API

## GET /projects/{project_id}/tasks

Query：

- goal_id
- status
- priority
- due_before
- due_after
- limit
- offset

---

## POST /projects/{project_id}/tasks

Request：

```json
{
  "goal_id": "goal-id",
  "title": "犯行時刻を確定する",
  "description": null,
  "priority": 100,
  "due_at": null
}
```

---

## GET /tasks/{task_id}

Task詳細。

---

## PATCH /tasks/{task_id}

Task更新。

例：

```json
{
  "status": "IN_PROGRESS"
}
```

---

## POST /tasks/{task_id}/complete

Task完了用Shortcut。

Application Layerで：

- status = COMPLETED
- completed_at設定
- Activity記録

を一貫して行う。

---

## POST /tasks/{task_id}/archive

Task Archive。

---

# 6.10 Context API

## GET /projects/{project_id}/contexts

Query：

- goal_id
- task_id
- type
- q
- limit
- offset

---

## POST /projects/{project_id}/contexts

Request：

```json
{
  "goal_id": null,
  "task_id": null,
  "type": "CONSTRAINT",
  "title": "視認アリバイ",
  "content": "視認によるアリバイを基本的に使用しない。",
  "source": "Owner"
}
```

---

## GET /contexts/{context_id}

---

## PATCH /contexts/{context_id}

---

## POST /contexts/{context_id}/archive

---

# 6.11 Decision API

## GET /projects/{project_id}/decisions

Query：

- goal_id
- status
- q
- limit
- offset

---

## POST /projects/{project_id}/decisions

OwnerがDecisionを作成する。

Request：

```json
{
  "goal_id": null,
  "title": "探索方式",
  "decision": "各キャラクター本人のスマートフォンを探索する。",
  "reason": "キャラクター固有情報をギミックとして利用するため。",
  "status": "DRAFT"
}
```

MVPでは作成直後のACTIVE指定を受け付けず、ACTIVE化は専用操作を使用する。

---

## GET /decisions/{decision_id}

---

## PATCH /decisions/{decision_id}

DRAFT等の編集。

ACTIVE Decisionの内容を直接書き換えるのではなく、新Decisionによる置換を基本とする。

---

## POST /decisions/{decision_id}/activate

DRAFT DecisionをACTIVEへ変更する専用操作。

呼出元の権限境界によって扱いを分ける。

### Owner Web UI

OwnerがWeb UIから明示的に実行する場合は、Owner操作としてDRAFT → ACTIVEを直接実行可能とする。

Request：

```json
{
  "reason": "Owner confirmed."
}
```

正常終了時はDecisionをACTIVEへ変更し、`decided_at`を設定する。

### AI / MCP

AI / MCPからDecisionを直接ACTIVE化してはならない。

AI / MCPからのACTIVE化はPROTECTED_WRITEとして扱い、直接この操作を実行せず、将来のApproval Workflowを経由する。

```text
AI / MCP
   ↓
Activation Request
   ↓
Approval
   ↓
Owner Review
   ↓
ACTIVE
```

AI / MCP向けActivation RequestおよびApproval Workflowの実装はPhase 5対象外とする。

---

## POST /decisions/{decision_id}/supersede

既存ACTIVE Decisionを新Decisionで置換する。

Request：

```json
{
  "replacement_decision_id": "new-decision-id"
}
```

PROTECTED_WRITE。

---

# 6.12 Note API

## GET /projects/{project_id}/notes

Query：

- status
- q
- limit
- offset

---

## POST /projects/{project_id}/notes

Request：

```json
{
  "title": "思いつき",
  "content": "後で証拠画像の位置情報を利用できるか検討する。"
}
```

---

## GET /notes/{note_id}

---

## PATCH /notes/{note_id}

---

## POST /notes/{note_id}/archive

---

# 6.13 Artifact API

## GET /projects/{project_id}/artifacts

Query：

- goal_id
- task_id
- artifact_type
- q
- limit
- offset

---

## POST /projects/{project_id}/artifacts

Multipart Upload。

Fields：

- file
- name
- description
- goal_id
- task_id
- artifact_type
- search_enabled

処理：

1. UploadをTemporary Fileへ保存
2. File Size確認
3. SHA-256計算
4. MIME Type判定
5. Artifact Metadata作成
6. Artifact Version作成
7. Final Storageへ移動
8. Activity記録

---

## GET /artifacts/{artifact_id}

Artifact Metadata。

---

## GET /artifacts/{artifact_id}/download

Current VersionをDownload。

---

## GET /artifacts/{artifact_id}/versions

Version一覧。

---

## POST /artifacts/{artifact_id}/versions

新Version Upload。

current_versionを更新する。

---

## GET /artifacts/{artifact_id}/versions/{version}/download

指定Version Download。

---

## POST /artifacts/{artifact_id}/archive

論理Archive。

---

# 6.14 Activity API

## GET /projects/{project_id}/activities

Query：

- actor_type
- operation
- target_type
- target_id
- from
- to
- limit
- offset

標準では新しい順。

---

## GET /activities/{activity_id}

Activity詳細。

before_json / after_jsonは詳細画面でのみ取得する方式も検討する。

---

# 6.15 Approval API

## GET /approvals

Approval Request一覧を取得する。`status`を指定した場合は該当Statusに絞り込む。

FrontendのPending BadgeとApproval Review一覧はこのEndpointを使用する。

Query：

- status
- project_id
- limit
- offset

主用途：

```text
status=PENDING
```

---

## GET /approvals/{approval_id}

Approval詳細。

UIでは以下を表示する。

- 操作
- 対象
- 変更前
- 変更後
- 理由
- Request元AI

---

## POST /approvals/{approval_id}/approve

Owner承認。

処理：

1. ApprovalがPENDINGであることを確認
2. payloadを再Validation
3. 対象Entityの現在状態を確認
4. Conflictがないことを確認
5. status = APPROVED
6. Protected Operation実行
7. executed_at記録
8. Activity記録

承認後に対象が変更されている場合：

```text
409 Conflict
```

として再確認を要求する。

---

## POST /approvals/{approval_id}/reject

Request：

```json
{
  "reason": "今回は変更しない。"
}
```

---

# 6.16 Search API

## GET /search

Query：

- q
- project_id
- types
- limit
- offset

例：

```http
GET /api/v1/search?q=スマートフォン&project_id=xxx&types=decision,context
```

Response：

```json
{
  "items": [
    {
      "entity_type": "DECISION",
      "entity_id": "xxx",
      "project_id": "xxx",
      "title": "探索方式",
      "snippet": "各キャラクター本人のスマートフォン...",
      "score": 0.91
    }
  ],
  "total": 1
}
```

MVPのscoreはFTS5等の検索順位を正規化した参考値とし、AI Semantic Scoreとは区別する。

---

# 6.17 AI Context Package API

## POST /projects/{project_id}/context-package

Web UIのDebug / Previewおよび内部利用向け。

Request：

```json
{
  "query": "犯行時系列の続きを作成する",
  "goal_id": null,
  "max_context_items": 30,
  "include_recent_activity": true
}
```

Response例：

```json
{
  "project": {
    "id": "xxx",
    "name": "スマホマダミス"
  },
  "current_goals": [],
  "active_tasks": [],
  "active_decisions": [],
  "contexts": [],
  "artifacts": [],
  "recent_activity": [],
  "open_questions": [],
  "metadata": {
    "generated_at": "2026-09-24T12:00:00Z",
    "query": "犯行時系列の続きを作成する"
  }
}
```

MCPのbuild_context_packageも同じApplication Serviceを利用する。

---

# 6.18 Backup API

## POST /api/v1/backups

Backup作成。

Response：

```json
{
  "backup_id": "backup-id",
  "created_at": "...",
  "status": "COMPLETED",
  "verification_result": "PASSED",
  "backup_size": 12345
}
```

処理時間が長くなる場合はBackground Job化を検討する。

---

## GET /api/v1/backups

Backup一覧。

---

## GET /api/v1/backups/{backup_id}

Backup Metadata。

---

Step 5で以下を追加し、Backup DetailのRestore Review UIから利用する。

## POST /api/v1/backups/{backup_id}/validate

通常Backup Root内の固定IDだけを受け付け、専用コピーをStep 3 Serviceで検証する。
ResponseはValidationResultにcreated_at、backup_size、backup_status、application_version、request_idを加える。
VALIDまたはVALID_REQUIRES_MIGRATIONの場合だけ、review_tokenとreview_expires_in（600秒）を返す。
INVALIDではreview_tokenはnullとなり、固定Codeのerrorsを返す。Unknown Backupは既存404 NOT_FOUND。
Reviewは検証したコピーのSHA-256に結び付き、Process内の最大128件の一時状態として保持する。
DB TableやBackup PackageへReview TokenやSession Tokenを保存しない。

## POST /api/v1/backups/{backup_id}/restore

Requestは次の二つのFieldだけを許可する。

```json
{"confirmed": true, "review_token": "64-character-lowercase-hex-token"}
```

confirmedは厳密なBooleanで、trueの場合だけ実行する。文字列や数値をtrueへ変換しない。
Review TokenはBackup IDに結び付き、期限切れ、別Backupへの転用、再利用を拒否する。
一回の実行試行で消費し、Busyや失敗後も新たなValidationを必要とする。
任意Archive Path、Import、Approval Requestによる二重承認は提供しない。

認証とConfirmationを通したRequestだけが自身のHTTP Data Leaseを解放し、Step 4 Coreを呼ぶ。
他RequestやSQLAlchemy ConnectionのLease、Maintenance Marker、Generation、Operation Lockは維持する。
Coreの再Validationを省略せず、Workingの専用コピーでReview時のHashを再照合する。
成功Responseはbackup_id、status、restart_required、manual_recovery_required、emergency_backup_ids、request_id。
失敗は既存error.code / message / request_id形式にBlocking FlagsとEmergency IDsを加え、内部例外やパスは返さない。
主な固定CodeはCONFIRMATION_REQUIRED、REVIEW_EXPIRED、INVALID_BACKUP、BACKUP_CHANGED、RESTORE_BUSY、
INSUFFICIENT_SPACE、EMERGENCY_BACKUP_FAILED、MIGRATION_FAILED、FINAL_VERIFICATION_FAILED、
SWITCH_FAILED、RECOVERY_REQUIRED、RESTORE_FAILED。
Bearer Token、Host、Origin、Request IDの既存/api/v1 Security Boundaryを通る。
Step 6の最終AcceptanceでこれらのEndpointを実Launcher / Browserから利用し、再起動後の復元データを確認した。
Endpoint追加、MCP Tool追加、任意Archive Importは行わない。
検証結果は[Phase 8 Final Gate](phase8-backup-restore.md)を参照。

---

# 6.19 Settings API

## GET /settings

返却対象：

- Artifact Root
- Backup Root
- Browser Auto Open
- Log Level
- Support URL設定等

Secretは返却しない。

---

## PATCH /settings

Machine設定変更。

Path変更時は既存Artifact移動の有無を明確に分離する。

単にRoot設定だけ変更して既存ファイルを見失う設計にしない。

---

# 6.20 Health API

## GET /health

Response：

```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

---

## GET /health/detail

Debug用途。

候補：

- Database
- Storage
- Schema Version
- Free Disk Space

外部公開を想定しないが、Secretや不要なSystem情報を返さない。

---

# 6.21 Pagination

一覧APIでは共通して以下を使用する。

```text
limit
offset
```

Default：

```text
limit = 50
offset = 0
```

Maximum：

```text
limit = 200
```

MVPではCursor Paginationを必須としない。

---

# 6.22 Sort

必要な一覧APIでは以下の形式を検討する。

```text
sort=updated_at
order=desc
```

許可されたColumnのみ指定可能とする。

任意文字列をSQL ORDER BYへ直接渡さない。

---

# 6.23 Request ID

各HTTP Requestに内部Request IDを付与する。

例：

```text
req_01...
```

用途：

- Error Response
- Activity
- Log
- Debug

ClientからRequest IDを受け付ける場合でも、信頼境界を明確にする。

---

# 6.24 Idempotency

通常のGETは副作用を持たない。

AI等から重複Requestが発生する可能性があるWRITEについて、将来的にIdempotency Key対応を検討する。

特に候補：

- Artifact Upload
- Decision Draft作成
- AI Task作成

MVP実装時に必要性を評価する。

---

# 6.25 Concurrency

単一ユーザーでも以下が同時に発生する可能性がある。

- Web UI操作
- MCP AI操作
- Background Backup

更新時はTransactionを利用する。

重要なPROTECTED_WRITEではApproval作成時の状態と実行時の状態を比較し、古いApprovalによる上書きを防止する。

将来的にEntity Version / optimistic locking導入を検討する。

---

# 6.26 CORS

標準では同一OriginでWeb UIとAPIを配信する。

そのため広範なCORS許可を行わない。

以下のような設定は標準では使用しない。

```text
Access-Control-Allow-Origin: *
```

---

# 6.27 Local API Security

localhostのみでも無条件に安全とはみなさない。

検討事項：

- 127.0.0.1 Bind
- Origin確認
- CSRF対策
- Session起動Token
- MCPとWeb APIの操作境界
- Artifact Path Validation

MVPでは外部ネットワーク公開を禁止する設計を優先する。

---

# 6.28 APIとMCPの関係

MCPからREST APIをHTTP経由で呼び直す構成を必須としない。

推奨：

```text
Web API ──────┐
              ▼
       Application Service
              ▲
MCP Adapter ──┘
```

同一プロセスの場合、Application Serviceを直接共有する。

これにより：

- Business Rule共有
- Validation共有
- Activity共有
- Transaction共有
- 不要なlocalhost HTTP通信削減

を実現する。

---

# 6.29 API Endpoint一覧

```text
/projects
/projects/{id}

/projects/{id}/goals
/projects/{id}/goals/tree
/goals/{id}

/projects/{id}/tasks
/tasks/{id}

/projects/{id}/contexts
/contexts/{id}

/projects/{id}/decisions
/decisions/{id}

/projects/{id}/notes
/notes/{id}

/projects/{id}/artifacts
/artifacts/{id}
/artifacts/{id}/versions

/projects/{id}/activities
/activities/{id}

/approvals
/approvals/{id}

/search

/projects/{id}/context-package

/backups
/backups/{id}

/settings

/health
/health/detail
```

---

# 6.30 OpenAPI

FastAPIのOpenAPI生成を利用可能とする。

開発時：

```text
/docs
/redoc
```

を利用できる。

配布版でSwagger UIを常時有効にするかは設定で切り替え可能とする。

---

# 6.31 API命名規則

- URLは複数形Resource名
- JSON Fieldはsnake_case
- UUIDは文字列
- 日時はISO 8601 UTC
- EnumはUPPER_SNAKE_CASE
- Booleanはtrue / false
- Null可能Fieldは明示する

例：

```json
{
  "project_id": "...",
  "created_at": "2026-09-24T12:00:00Z",
  "search_enabled": true,
  "status": "IN_PROGRESS"
}
```

---

# 6.32 MVPで実装しないAPI

- User API
- Login API
- Organization API
- Team API
- Billing API
- Subscription API
- CRM API
- Public Developer API
- OAuth Provider API

完全個人利用のため不要。

---

# 6.33 テスト観点

# 6.34 Phase 9 Overview / Resume / Work Session API

Overview / Resumeの正確なPredicate、Collection Limit、順序、時刻、Error契約は[Phase 9 Read Model Contracts](phase9-read-model-contracts.md)を正とする。Active Goalは複数を許す`active_goals`として返す。

Phase 9 APIは既存の`/api/v1`、共通Error Format、Local API Authentication、Request ID、Application Service共有方針に従う。

## GET /projects/{project_id}/overview

Project、Active Goal、未完了 / Blocked / Due / Stale Task、Decision Draft、Pending Approval、Recent Decision / Activity / Artifact、Last AI Work Session、Open Questionsを返す。全Collectionには固定上限を設け、`truncated`を返す。Project不存在は`NOT_FOUND`、別Project Entityが混入した場合は`CONFLICT`または`VALIDATION_ERROR`とする。

## GET /projects/{project_id}/resume

直近の再開対象Work Sessionと、Completed、Changed、Blocked、Owner Judgement Needed、Open Questions、Next Action、Resume Point、Context Item ID / Selection Reason / Freshnessを返す。Context本文は複製せず、既存Context Package APIを必要に応じて参照する。

Step 4では`GET /api/v1/projects/{project_id}/overview`と`GET /api/v1/projects/{project_id}/resume`のみを公開する。project_idはUUID。Resumeの任意QueryはRead Model契約の`session_id`（UUID）を使用し、省略時は既定Previous Sessionを選ぶ。不存在Sessionは404 NOT_FOUND、別Project / 非AI Sessionは422 VALIDATION_ERROR、UUID入力不正は既存Request Validationの422、DB障害は500 INTERNAL_ERROR。すべて既存共通Error形式とX-Request-IDを使用する。

ResponseはStep 3 Application DTOの全Fieldを保持する。ResumeのContext Selection Field名は`context_selections`（複数形）。両Responseはsource_updated_atを含むFreshnessと固定Collection Envelopeを保持し、API側で時刻変換・slice・分類・参照判定を追加しない。既存/api/v1 middlewareのBearer / Host / Origin policyとRestore Maintenance制御を継承する。Work Session Write APIは後続Stepへ残す。

## Work Session endpoints

`POST /projects/{project_id}/work-sessions`でSessionを開始し、`GET`で取得し、`PATCH`で許可されたStatus遷移と結果を記録する。`POST /projects/{project_id}/work-sessions/{session_id}/handoff`はHandoffをSessionへ保存するが、別のDomain Entityは作成しない。すべてのWriteはAI Actor、Work Session ID、Operation ID、Request IDを記録し、Project Boundaryを検証する。

各Endpointで最低限以下を確認する。

1. 正常系
2. Entity不存在
3. Validation Error
4. Project跨ぎ不正Relation
5. Status遷移不正
6. Goal循環
7. Protected Write未承認
8. Approval Conflict
9. Artifact不正Path
10. Upload Size超過
11. Database Error
12. Activity記録

API Testはpytest + FastAPI TestClient等を候補とする。

---

# 6.34 次章への引き継ぎ

07 MCP設計では、REST API EndpointをそのままMCP Toolへ1対1変換しない。

AIが扱いやすい粒度へToolを設計する。

例：

REST：

```text
GET /projects/{id}
GET /projects/{id}/goals
GET /projects/{id}/tasks
GET /projects/{id}/decisions
```

MCP：

```text
build_context_package
```

のように、AI用途では複数情報をApplication Service側でまとめて返す。

MCP Tool数を無制限に増やさず、AIが正しく選択しやすい明確な責務単位で設計する。

## Phase 10 Step 3E HTTP API

4 APIは既存TodayServiceとOwnerReviewServiceを呼び出す。
成功とno-opのStatusは200とする。
Serviceの応答DTOを維持し、HTTP層で業務ロジックを重複実装しない。

| Method | /api/v1以下のPath | 入力 |
|---|---|---|
| GET | /projects/{project_id}/today | date必須、timezone任意（省略時Asia/Tokyo） |
| PUT | /projects/{project_id}/today/{date}/tasks/{task_id} | Today Body |
| GET | /projects/{project_id}/work-sessions/{session_id}/owner-review | queryなし |
| POST | /projects/{project_id}/work-sessions/{session_id}/owner-decisions | Owner Body、action_idは本文 |

新4 APIは未知queryと重複queryを422で拒否する。
UUID Path、厳密なBody型、未知field拒否を適用する。
Bodyの省略fieldはServiceへ補完せず、明示nullと区別する。
GETのdateは実在するYYYY-MM-DDを必須とし、暗黙の当日補完をしない。

Today Bodyはstate、expected_revision（厳密な非負整数）、任意timezone、必要時expected_task_updated_at（timezone付き文字列）を受け取る。
Open TaskではTask更新時刻が必須となる。
当日判定、状態、所属、Task時刻、revision、20行上限、no-opとActivityはServiceのTransaction内で検証する。

Owner Bodyはaction_id、decision、expected_handoff_revision、条件付きmodified_valueを受け取る。
modified_valueはMODIFIEDのみ必須で、他判断ではfieldの存在を拒否する。
action_idは最大64文字の既存IDを保持し、trimやURLへの埋込みをしない。
Handoff revisionはv1:sha256:と64桁小文字hexからなる不透明な競合検出値として扱う。
全4 AI_AGENT Session状態を対象とし、Owner判断でTask、Approval、DecisionやAI実行を変更しない。

エラーは既存のerror.code、message、request_idを返す。
不正入力422、不存在404、CAS等の競合409、不許可状態409、内部障害500とする。
新APIの入力検証応答は本文値や未知field名を返さず、未知例外も安全なINTERNAL_ERRORへ変換する。
既存Bearer、Host、Origin policyとHTTP/DB Restore leaseを継承する。
MCPの公開23 ToolとAI 8 Actionに追加はない。

### 承認された共通Middleware修正

非multipart要求は、申告Lengthと実受信bytesの両方で1 MiBを上限とし、下流処理開始前に検査する。
ASGIへ届いたContent-Lengthの重複、負数、符号、小数、ASCII十進数字以外、Transfer-Encodingとの併記は400とする。
実受信長との不整合は400、上限超過は413、JSONのLength欠落は既存どおり411とする。
巨大な数字文字列も整数変換せず比較する。
multipart/form-dataという正規のmedia typeのみ、既存のUpload例外を維持する。
parameterに同文字列を埋めたapplication/jsonは例外にしない。

Request IDは単一headerで、非空白、100文字以下、可視ASCII（空白を含む0x20〜0x7e）の値を保持する。
欠落、空、重複、不正値は生成UUIDに置換し、同じ安全な値をstate、応答headerとEnvelopeへ渡す。
Bearer、Host、Originの認証policyは変更しない。

実HTTPではHTTPパーサーが申告長で要求を区切るため、ASGIが受け取っていない余剰bytesとの長さ比較はできない。
明示指定したUvicorn/httptoolsではContent-Length:1と余剰bytesの試験から下流へ渡る本文は1 byteだった。
同じ試験のUvicorn/h11は前段で400を返した。
この違いは今回の実測であり、すべてのパーサーや受信タイミングで同じStatusになる保証ではない。
前段で拒否された入力にはアプリのError EnvelopeやRequest IDを付与できない。
同値の重複Lengthも前段で正規化される場合があり、ASGIへ届く複数値の拒否とは区別する。
実受信上限はASGIへ渡る要求本文に対する保証であり、ソケット上の余剰bytes全体を同じ要求として413にする保証ではない。

認証入力自体が構文不正でも、既存の拒否policyを維持する。
非ASCIIのBearer値で比較関数がTypeErrorになる場合は401 UNAUTHORIZEDとする。
許可対象を増やさず、URL構文不正のOriginでparserがValueErrorになる場合もWriteは403 INVALID_ORIGINとする。
GETでOriginを検査しない既存policyは維持する。
この修正は同じMiddleware内の例外処理に限定し、session.pyの許可条件を変更しない。
