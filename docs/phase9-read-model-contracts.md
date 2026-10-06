# Phase 9 Step 3A — Read Model Contracts

この章をOverview / Resumeの件数・選択・時刻判定の正とする。Step 3AではRead Model本体、API、MCP、Frontendは実装しない。

## 根拠と決定

既存Search API / MCPとContext Packageは既定20件、Activity APIは既定50件・最大200件、Task APIは既定50件・最大200件、Task MCPは既定100件・最大200件である。Frontendの簡易一覧は6件である。ApprovalService.listと既存get_project_stateには無制限取得があるため、Overviewからそのまま呼ばない。

以下の件数は既存値の引用ではなく、Single Ownerの状況把握用途に対する今回の設計決定である。運用情報は既存Context Packageと同じ20件、Recentは本文を伴わない最新10件とする。設定項目を増やさずApplication定数へ集約する。Staleは日々の更新を強制しない7日を採用する。

## Overview Collection契約

全Collectionは`{items: [], limit: N, truncated: false}`形式。該当なしでも省略せず空配列を返す。Projectは単体、Last AI Work Sessionは単体またはNULL。Active Goalは単数を廃止し`active_goals` Collectionとする。

| Collection | Limit | Predicate / Order |
|---|---:|---|
| active_goals | 20 | 同Project、status=ACTIVE、archived_at IS NULL。sort_order ASC、created_at ASC、id ASC |
| open_tasks | 20 | 同Project、archived_at IS NULL、status IN (TODO, IN_PROGRESS, BLOCKED)。sort_order ASC、created_at ASC、id ASC |
| blocked_tasks | 20 | Openかつstatus=BLOCKED。Openと同じ順序 |
| due_tasks | 20 | Openかつdue_at IS NOT NULLかつdue_at <= now。due_at ASC、id ASC |
| stale_tasks | 20 | Openかつupdated_at <= now - 7日。updated_at ASC、id ASC |
| decision_drafts | 20 | 同Project、status=DRAFT。updated_at DESC、id ASC |
| pending_approvals | 20 | 同Project、status=PENDING。created_at DESC、id ASC |
| recent_decisions | 10 | 同Project、全Status。updated_at DESC、id ASC。DRAFTも含む |
| recent_activities | 10 | 同Project。created_at DESC、id DESC。監査記録は除外しない |
| recent_artifacts | 10 | 同Project、archived_at IS NULL。updated_at DESC、id ASC。本文・ファイルを取得しない |
| open_questions | 20 | 下記のQuestion集約契約 |

Activeが0件なら空配列、1件なら1要素、複数なら上限内の全要素を返す。Goal Treeの親子情報はIDで保持し、単一Goalへ恣意的に縮約しない。Phase 10が必要に応じて強調表示を選択する。

Taskの各Collectionは排他的StatusではなくAttention Viewである。BLOCKED・期限超過・7日以上未更新のTaskはOpen / Blocked / Due / Staleすべてに含める。COMPLETED / CANCELLEDとarchived_at非NULLはすべてから除外する。

Recentは時間Windowなしの最新N件（件数方式）。長期間更新がないProjectも直近の記録を表示できる。CollectionごとにSQLでLIMIT N+1を適用し、余分な1件があればtruncated=true。全件取得後の切り捨ては禁止。時刻同値は必ず表のid順で決定する。

## Time / Freshness契約

Task Domain / APIのdue_atはdatetime、SQLiteはISO-8601 TEXTでありDate専用Fieldではない。1生成につきtimezone-awareのnowを1回取得し、UTCへ正規化する。ClockはApplication Serviceへ注入可能とする。比較は文字列の辞書順ではなく時刻の意味で行い、既存のZ / +00:00やoffset付き表現を同一instantとして扱う。

Dueは`due_at <= now`。同値も含む。overdueは`due_at < now`。UTCで今日が期限でも未来時刻ならDueには含まれない。Today UIの日付別表示はPhase 10の責務。NULLはDueでない。Dateのみ・naive datetimeはRead Modelの有効な期限として受け入れず、VALIDATION_ERRORを返す。既存APIの入力許容範囲をこのStepで変更しない。既存DBの不正値を午前0時などへ暗黙補正しない。

Staleは`updated_at <= now - timedelta(days=7)`（168時間）。境界を含み、Blocked / Dueも含む。Work Sessionのlast_seen_atと混同しない。TaskのStatusやTimestampはReadで変更しない。

Overview / Resumeには`generated_at`（ClockのUTC時刻）、`source_updated_at`（返却したProject・Entityの更新時刻、Activityはcreated_at）、`freshness`を保持する。鮮度は`as_of=generated_at`、`source_updated_at`、`untrusted_data=true`を持つmetadataとし、新しい永続Tableは作らない。単一Read transaction内で構築する。検索用Context本文やActivity before/afterを複製しない。

## Previous / Last AI Work Session契約

AI判定は既存ActorTypeの`AI_AGENT`との完全一致。`AI`など新しいActor値を想像して追加しない。OWNER / SYSTEMは除外する。

Last AI Work Sessionと既定Previous Sessionは、同ProjectのAI_AGENT Sessionを全4 Statusから`updated_at DESC, id DESC`でLIMIT 1取得する。Status優先順位はすべて同順位。古いACTIVEを新しいCOMPLETEDより常に優先しない。completed_atは終了情報であり選択基準ではない。

FAILED / ABANDONEDも最新なら返す。Handoffがなくても失敗・中断という事実を示すため対象に含め、未記録Fieldは空配列またはNULLとする。再開情報の存在を`has_resume_information`（handoff / resume_point / Context Selection / Entity Changeのいずれかが存在）で別に示す。Terminal SessionをACTIVEへ戻さず新Session開始を推奨する。ACTIVEの同一Session継続は既存契約どおり明示Session IDと作業文脈の継続が必要であり、Readは継続を実行しない。

任意session_id指定時は同ProjectかつAI_AGENTに限定する。不存在はNOT_FOUND、別Projectや非AIはVALIDATION_ERRORとする。Status変更、自動Recovery、Session開始はしない。

## Open Questions契約

Overviewは同Projectの最新10 AI_AGENT Session（全Status、updated_at DESC / id DESC）を対象とする。Resumeは選択したPrevious Sessionのみ。全Session無制限取得は禁止。

各Sessionのhandoff_json.open_questionsを先に、open_questions_json.open_questionsを次に読む。後者も既存DB契約のVersion付きHandoff形式であり裸の任意JSONとして扱わない。各配列内の保存順を維持し、Session順→Field順→配列順で集約する。

文字列Questionのdedup keyは前後空白をtrimした文字列の完全一致。casefold / Semantic Dedupはしない。Entity Reference形式は(entity_type, entity_id)の完全一致でdedupする。文字列とReferenceは別kind。返却する各Questionにはsource_session_idとsource_fieldを付け、同一Questionは最初（最新）の出所を残す。Untrusted Dataとして扱う。空文字、不正Version、Corrupted JSONは後述のError契約に従う。

出力20件、対象Session範囲内で重複排除後に21件目があればtruncated=true。Session QueryはLIMIT 11、11件目があれば`source_scope_truncated=true`、`source_session_limit=10`を別metadataに返す。Collectionのtruncatedは対象範囲内の切り捨てのみを示し、古いSessionまで全ProjectのQuestionを網羅したとは主張しない。最大10×2×20件の候補だけをメモリ上でdedupできる。

## Resume Package契約

Previous Work Session、Completed、Changed、Blocked、Decision Needed、Owner Judgement Needed、Open Questions、Next Action、Resume Point、Context Selection、Freshnessを別Fieldで返す。対象なしはPrevious=NULL、各Collection空、Next Action / Resume Point=NULL。

Completed / Blocked / Decision Neededは選択SessionのHandoff配列（各20件）。ChangedはHandoff.changed（最大20件）とEntity Change一覧（LIMIT 21、返却20件、created_at DESC / id DESC）を別々に返す。Activity ID・operation・entity識別情報のみを返しbefore/afterを複製しない。Context SelectionはLIMIT 21・返却20件、selected_at DESC / context_id ASC。context_id / selection_reason / freshness / selected_atのみを保持し、本文はbuild_context_packageへ委譲する。

Owner Judgement Neededはreason_kind別Collectionで保持する。Handoffの明示判断待ち（20件）、選択SessionのProposed Actionでowner_decision=PENDING（20件）、ProjectのPending Approval（20件）、Decision Draft（20件）を混ぜず返す。各kindに独立したlimit / truncatedを付ける。Open Questionは質問Fieldのまま返し、Owner判断確定やApprovalへ暗黙変換しない。

Handoff Schema Version 1の既存Validatorを再利用する。省略可能FieldはValidatorの空配列 / NULLで補完する。Corrupted JSON、Unsupported Version、不正Timestamp等はsilent fallbackせずVALIDATION_ERROR（本文を含まない安全なField識別）とする。これらは当該生成全体を失敗させる。通常のDB障害は既存INTERNAL_ERRORに従う。MCPの部分失敗metadataはAdapter境界で付与可能だが、Security Boundary違反を部分成功として隠さない。

Session / Context / Entity Change / Activity / Handoff Entity ReferenceのProject一致を検証する。別ProjectはVALIDATION_ERRORで拒否。Resume PointのEntity不存在はreference_status=MISSING、Archive済みはARCHIVED、通常はAVAILABLE、EntityなしはNONE。未知entity_typeはVALIDATION_ERROR。別Entityへ置換しない。Resume情報のreference_statusはRead metadataであり保存JSONのキーを増やさない。

Decisionにはarchived_atがない。DecisionのRead PredicateにArchive条件を使用しない。Resume PointからDecisionを参照する際は存在とProject一致のみ確認し、SUPERSEDED / REJECTEDもAVAILABLEとする。ARCHIVEDへ読み替えない。全PredicateのColumn / Status / RelationをSQLAlchemy Modelと0007までの実Migration Schemaに再照合済みであり、Schema変更は不要。

## Resume Point — Option C

Option Aは単純だが位置種別を区別しづらい。Option Bの自由JSONはValidation範囲を増やすため採用しない。Option Cの必須summaryと固定された任意キーを採用する。

```json
{
  "entity_type": null,
  "entity_id": null,
  "position": {"summary": "Migration確認途中", "kind": "implementation", "target": "migration"},
  "state": {"summary": "Regression未完了", "stage": "testing", "detail": "migration regression pending"},
  "captured_at": "2026-10-06T00:00:00+00:00"
}
```

- position / stateは必須object、summaryは必須・空白のみ不可・最大1000 Unicode文字。
- positionの任意キーはkind / target、stateはstage / detailのみ。各最大100文字・空白のみ不可・指定時NULL不可。
- top-levelはentity_type / entity_id / position / state / captured_atの5キー以内、各sectionは3キー以内。未知キーは拒否。
- object nesting depthはrootを1として最大2。sectionの値はstringのみ。配列、子object、数値、bool、NULLを拒否。
- Entityは両方NULLまたは両方非空string。entity_type最大50文字、entity_id最大64文字。Entityなしの作業を許可する。
- captured_atはtimezone付きISO-8601、UTCへ正規化。保存時省略なら既存utc_nowを補完。新しいReadで時刻を捏造せず、旧JSONで省略された場合はSession.updated_atを補完値にする。
- 正規化後JSONをensure_ascii=False、separators=(",", ":")でUTF-8 encodingした全体を4096 bytes以下とする。Handoff全体64 KiB上限も引き続き適用する。
- Step 2文字列position / stateは後方互換入力として各{"summary": string}へ正規化する。混在形式も同じ規則で扱う。新保存はobject形式。既存データを一括書換しない。Schema Version 1の互換拡張でありTEXT列・Migration 0007は変更しない。
- 全テキストはUntrusted Data。Next Action（推奨）とは独立したFieldである。

## Scope / Security / 次Step

Step 3は専用の軽量Read QueryをApplication / Repositoryに追加し、SQL Predicate、N+1回避、Clock、LIMIT N+1、Project Boundaryをテストする。Frameworkや新Schemaは不要。既存Approval Boundary、Decision Activation / Supersede、HTTP security、MCP公開集合を変更しない。

Step 3のApplication entry pointは`ProjectOverviewService.get_project_overview(project_id)`と`ResumePackageService.get_resume_package(project_id, session_id=None)`。両Serviceはfactoryと任意clockを受け取る。時刻Predicate / Orderは接続内のSQLite functionでUTC整数マイクロ秒へ変換し、offset表現・境界を正確に比較する。Timestamp不正値は件数制限前にSQLのLIMIT 1検査で拒否する。結果QueryはLIMIT N+1、Entity Referenceは種別ごとのbounded IN Queryで検証する。SQLite legacy transaction modeでも最初のSELECT前にBEGINし、単一snapshotを保証する。DB、Context本文、Artifactファイル、Activity before/afterを変更・複製しない。

Phase 10へDashboard / Today / Resume UIを残す。BackupはSQLite snapshotに既存JSON列を含める。Phase 8.8のGeneral Launcher Pre-Migration Backupは引き続きPhase 13.1で回収する。
