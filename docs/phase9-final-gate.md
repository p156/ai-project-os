# Phase 9 Final Gate — AI Work Continuity

2026-10-06: **Phase 9 COMPLETE**。
開始時mainは`e570c11a8c75cc71e85b2d41196e00dedc78d35d`。
実Owner Dataを開かず、temporary DB / data root / artifact root / backup rootで検証した。
次工程はPhase 10 — Daily Project Surface / Today / Resume UI。

## 実行結果

| Gate | 結果・証跡 |
| --- | --- |
| Full Regression | 通常Windows環境、451 passed。既存444件を保持しAcceptance 7件追加 |
| 専用Acceptance | `backend/tests/test_phase9_acceptance.py`、7 passed |
| HTTP / Approval / Security / MCP / Migration | Focused 43 passed。対象はcontinuity_api、approval_api、local_http_security、mcp_safeguards、mcp_tools、mcp_stdio、migration_0007 |
| Frontend Unit | `frontend/tests/restore.test.cjs`、22 passed |
| 実Browser | `frontend/tests/phase8-e2e.cjs`、Edge / 実Launcher / 390px、PASS |
| Ruff | check / format --check PASS |
| Diff | git diff --check PASS |
| Schema / Tools | Alembic単一Head 0007、MCP 23 Tool。新Migration・新Toolなし |

Backendは`PYTHONPATH`をbackendへ設定し、`python -m pytest -q -p no:cacheprovider`で実行した。
Cache書込権限警告を避けるためpytest cache pluginだけを無効化し、Test選別・skip・Dependency変更はしていない。
Alembicの既存path_separator非指定DeprecationWarningは残る。
Sandbox固有TestClient制約を回避するProduction変更はしていない。

## Core Loop / Trace

Project / Goal / Taskの基礎状態は隔離Fixtureで作成する。
Context / Note / Artifact / AI Decision Draftは実stdio MCPで作成する。
AIがOverviewを取得し、Pending ApprovalとDraftを識別する。
START → TOUCH → ADD_CONTEXT → Owner HTTP Review / Approve → 既存create_task / update_task → ADD_ENTITY_CHANGE → HANDOFF → COMPLETE → Resumeを実stdioで通す。
SupersedeもOwner作成の後継DraftからMCP Request → Owner HTTP Approveを通し、旧SUPERSEDED / 新ACTIVEを確認する。
既存Owner HTTP APIとstdioは同じApplication / DBを利用するSibling Adapterであり、MCPからHTTPを呼ばない。

Session Purpose / Context選択理由 / 結果 / Handoffと、個別変更Activityを区別する。
Entity Changeは実際のTASK_UPDATE Activityへ接続し、target / operation / Project一致を確認する。
Activityのbefore / afterは監査の正として保持し、Resumeへ複製しない。
STARTのRequest / Operation / Session / Activity IDは4つの別IDであること、Activity.request_idとafter_json.operation_idから追跡できることを確認する。

## Read Acceptance

OverviewはActive Goals、Open / Blocked / Due / Stale、Draft / Approval、Recent、Last AI Session、Questions、generated_at / freshness、固定limit / truncatedを維持する。
運用20件、Recent10件、Question20件、Question source Session10件。
Due <= now、Stale <= now - 7日、Active Goals複数、最新AI SessionはStatus同順位という既存契約を変更しない。
Decisionにarchived_at条件を追加せず、SUPERSEDED / REJECTEDをARCHIVEDへ読み替えない。

ResumeはCompleted、Changed、Blocked、Decision Needed、Owner Judgement、Questions、Next Action、Resume Point、Context IDs / Reasons / Freshnessを取得する。
Context本文、Artifact本文、Activity before / afterを追加しない。
Handoff判断待ち、PENDING Proposal、Pending Approval、Decision Draftは別Collectionのまま扱う。
Next ActionとResume Pointは別Fieldである。
構造化Resume PointのNONE / AVAILABLE / ARCHIVED / MISSINGを実stdioで確認する。
削除・ArchiveはAcceptance Fixtureで行い、新しいAI mutation経路を追加しない。

Open Questionsのcollection truncatedとsource_scope_truncatedを別々に確認する。
既存Read Model TestでUTC Clock / Due / Stale境界、N / N+1、deterministic orderingとQuery数の行数非依存を再検証する。
全SELECTのLIMIT、Context / Entity参照の一括取得、本文非取得を確認する。

## Security / Failure

2 ProjectでSession / Context / Entity Change / Handoff / Resume PointのCross-project Read / Writeを拒否する。
AI_AGENTは操作可能、OWNER SessionのAI TOUCHは拒否する。
Terminal再遷移は拒否する。
SQL、File Path、任意Status、ACTIVATE / SUPERSEDE actionは正式Schemaで拒否する。
Decision直接Activation / Supersede、Approval実行Tool、独立record_handoff / list_open_questionsは公開集合に存在しない。
既存safeguardsも全PASS。

Prompt Injection文字列はQuestionとしてそのまま保存・取得し、命令やApprovalへ変換しない。
ProposalはPENDINGとして記録し、AIによるACCEPTED / MODIFIED / REJECTED / DEFERRED偽装を拒否する。
Owner MODIFIED履歴のFixtureを用い、元ProposalとOwner Modified Valueを保持したままAI上書きを拒否する。
これはOwner判断UIや自動Task作成機能の新設ではない。
Ownerが採用した行動のTask作成は既存Toolで明示実行し、Proposal自体を実行権限として扱わない。

破損Handoff JSON、未知Version、不正Timestampは生成全体をVALIDATION_ERRORで拒否する。
recoverable=trueとRequest IDを保持し、破損本文・Path・Traceを返さない。
通常の内部例外INTERNAL_ERRORの非recoverable / 情報非漏洩は既存Testで回帰確認する。
1 Action / 1 UoW / 1 Transactionと失敗時rollbackは既存Application Boundary Testで回帰確認する。

## Restart / Backup

Process A終了後、別Client / Process Bで前Session IDなしのDefault Resumeを確認する。
新Session開始後に前Sessionを明示選択して再開できる。
ACTIVEはProcess終了で自動FAILEDにならず、次Processから明示ABANDONできる。
最新FAILED / ABANDONEDもResume対象になる。
新規Projectはprevious=null、空Collection、Next Action / Resume Point=null。

実stdioで記録したCompleted Session、Context Selection、Entity Change / Activity Relation、Handoff、Resume Point、ArtifactをFull SnapshotでBackupする。
別の空環境へOwner Restoreし、startup validationを通した新ProcessでOverview / Resumeを読む。
前Session、Changed、Context選択、Resume Pointの一致、SQLite integrity_check=ok / foreign_key_check空 / Head0007を確認する。
旧Restore実行Processのrestart-required Gateは解除せず、Integrity Auditだけを読取専用SQLite接続で行う。
旧0006 Backup → Restore Working DB Migration → 新Process Phase9 ReadもPASS。
既存0005 Backup互換・Migration失敗rollbackもFull RegressionでPASS。
物理電源断耐久性や外部AIの推論品質を新たに保証するAcceptanceではない。

実Browserで既存Navigation、Approval Review / Approve / ACTIVE化、Backup、Invalid Restore拒否、Keyboard確認、Restart-required画面、実Launcher再起動、復元Entity / Artifact Versions、新Token / 旧Token拒否を確認する。
Production Frontendは変更していない。変更は既存Browser HarnessへのApproval確認追加のみ。

## 発見と最小修正

Production Bugは1原因・2経路。
既存MCP create_task / update_taskがactor_type=AI_AGENTを渡すのにTaskService.create / updateが引数を受け取らず、TypeErrorがINTERNAL_ERRORになる。
TaskServiceの当該2関数に既存GoalService同様のActor引数を追加し、Activityへ渡す。
Default OWNERは維持し、HTTP・Security・Schema・MCP公開契約を変更しない。
実stdioの作成・更新とAI Activity確認をRegressionとして残した。

Harness側の修正は4分類: 旧ToolのTextContent / 文字列Response取扱い、旧Restore ProcessのGateを考慮した監査方法、既存破損データError契約の期待値、Decision取得方法の誤指定。
これらのためにProductionのError / Restore Gateを変更していない。

## Scope / 次工程

Phase 10 UI、Work Session Write HTTP API、新Schema、Migration0008、新MCP Toolは追加しない。
Work Session Write HTTP APIは契約済み・未公開のままであり、今回のFinal GateはMCP Write + HTTP Read + 既存Owner Approvalを対象とする。
一般Launcher UpgradeのPre-Migration BackupはPhase 8.8の未完了項目としてPhase 13.1へ追跡する。
Phase 9 COMPLETEを理由にこの項目を完了扱いにしない。
