# Phase 9 Step 5A — Work Session Write Contract

Step 5AはApplicationと既存MCP Error / Correlation境界を補強する。新3 Tool、Write HTTP API、Frontendは公開しない。MCP公開数20、Migration Head 0007を維持する。Step 5とEnd-to-End Acceptanceは未完了。

## Application entry point

MCP向け唯一のWrite entryは`WorkSessionService.record_ai_action(project_id, action, session_id=None, request_id=None, actor_name=None, **inputs)`。Adapterは正式Inputを検証し、この関数を呼ぶだけとする。従来のstart_session / touch_session等はTrusted internal backend pathであり、MCPへ直接接続しない。Handoff所属検証と元提案保持は従来record_handoffにも適用する。

共通必須Inputはproject_id（UUID）とaction（以下の8値）。START以外はsession_id（UUID）必須。STARTではsession_id禁止。request_id / actor_nameはMCP payloadではなくServer側から渡す。actor_type / operation_id / status / arbitrary patch等の入力は全Actionで禁止する。actor_nameは最大100文字、識別情報がなければUNKNOWN。権限判定に名前を使わない。

Step 5のMCP argumentsは既存Write ToolのStrict payload方式に合わせて`{"payload": {"project_id": "UUID", "action": "START", "purpose": "..."}}`形式とする。payloadは共通Fieldと選択Actionの表内Fieldのみを許可し、extraは禁止。このStepではSchemaの登録・Tool公開は行わない。

| Action | Required action fields | Optional action fields | Status / Result |
|---|---|---|---|
| START | purpose（非空200文字以下） | input_query（4000文字以下） | Session不要。Project存在確認→AI_AGENT / ACTIVEを作成 |
| TOUCH | なし | なし | ACTIVEのみ。last_seen_at / updated_atを更新。万能PATCHではない |
| COMPLETE | なし | result_summary（string、4000文字以下） | ACTIVE→COMPLETED、completed_atを設定 |
| FAIL | なし | result_summary（同上） | ACTIVE→FAILED、completed_atを設定 |
| ABANDON | なし | result_summary（同上） | ACTIVE→ABANDONED、completed_atを設定 |
| HANDOFF | handoff（Version 1、64 KiB以内） | なし | ACTIVEのみ。Handoff / Resume Pointを保存、last_seen_at / updated_at更新 |
| ADD_CONTEXT | context_id（UUID）、selection_reason（非空500文字以下）、freshness（timezone付きISO-8601） | なし | ACTIVEのみ。参照選択を追加、selected_atとSession最終確認時刻を更新 |
| ADD_ENTITY_CHANGE | entity_type（50文字以下）、entity_id（UUID）、operation（非空100文字以下）、activity_id（UUID） | なし | ACTIVEのみ。既存監査に対応する変更関連を追加、created_atとSession最終確認時刻を更新 |

未知Action、不要Field、Batch、任意SQL / File / Entity mutationはVALIDATION_ERROR。START以外はSession存在→Project一致→actor_type=AI_AGENT→ACTIVE確認→Action入力・参照検証→Mutationの順。Session不存在はNOT_FOUND、Project / Actor不一致はVALIDATION_ERROR、Terminal変更はINVALID_STATE。MCPでは既存Error Code alias方針（PROJECT_NOT_FOUND / INVALID_STATE_TRANSITION / CROSS_PROJECT_REFERENCE等）を維持する。

## Reference / Proposal Boundary

Handoffのcompleted / changed / blocked / decision_needed / owner_judgement_needed / open_questionsのEntity Referenceとresume_pointのEntity ReferenceをWrite前に一括検証する。対応TypeはPROJECT / GOAL / TASK / DECISION / CONTEXT / NOTE / ARTIFACT（大小文字はType解決時のみ正規化）。PROJECTはid自体を所属Projectとして扱う。不存在、未知Type、別ProjectはVALIDATION_ERROR。Archive済みでも同Projectの存在する参照は保存可能。DecisionにはArchive条件を使わずSUPERSEDED / REJECTEDをARCHIVEDへ変換しない。

Reference itemはentity_type / entity_idと任意text（1000文字以下）。EntityなしResume Pointも許可。Structured Resume Pointの既存Option Cと4096 bytes上限は維持する。複数Reference中1件でも不正なら保存全体を拒否する。

Proposed Actionはentity_type / entity_idを持たない。許可Fieldはaction_id / proposal / owner_decision / owner_modified_value / decision_historyのみ。未知Fieldは拒否し、historyに隠れたEntity Referenceも保存させない。historyは最大20件、各要素はstatus（既存OwnerDecision値）と任意decided_at（timezone付きISO-8601）のみ。Action IDはSession内で一意、MODIFIEDにはowner_modified_value必須。

AI pathは新規PENDING・owner_modified_value=NULL・history=[]のみを追加できる。同じaction_idの元proposalを上書きしない。既存Owner Decision / Modified Value / Historyは同値で保持し、既存Proposalを削除しない。Owner確定をAIが入力で偽装できない。Trusted Owner pathでも元proposalを上書きせず、Modified Valueへ保存する。Owner判断の正式UI / APIは後続Scopeであり、このStepで追加しない。

ADD_CONTEXTはContext存在とProject一致を既存Repositoryで検証。ADD_ENTITY_CHANGEはEntity / Activity存在とProject一致に加え、Activity target_type / target_id / operationとの一致をAI entryで検証する。before/afterの正は元Activity、Relationへ複製しない。別EntityのActivityを借用して監査の意味を変えない。

## Atomicity / Activity / Retry

1 Call = 1 Action = 1 Application UoW = 1 Transaction。SQLite BEGIN IMMEDIATEでWriteを直列化し、検証と変更を同一Transactionで行う。成功はcommit、参照・Mutation・Activityのどの段階の失敗もrollback。新Framework / Worker / Schemaは不要。

全AI Actionは同Transactionで既存ActivityへWORK_SESSION_<ACTION>を記録する。actor_type=AI_AGENT、target_type=WORK_SESSION、target_id=Session ID。request_idはActivity.request_idへ、operation_id / action / work_session_idとRelation IDはafter_jsonの小さなmetadataへ記録する。Handoff本文は監査へ二重保存しない。Entity Changeのactivity_idは変更監査の正を指し、Action自身のActivity IDとは区別する。

Operation IDはApplicationがActionごとに新規UUIDを生成する。MCP callerから任意の既存IDを受け入れない。work_sessions.operation_idはSTART Operationのまま保持し、後続ActionのIDはActivity metadataとAction結果へ返す。Operation IDは認可・重複排除tokenではない。

Resultはaction / work_session_id / operation_id / request_id / activity_id / status、関連追加Actionではrelationを返す。AI Actorを変更するActionはない。

HANDOFF→COMPLETEは別Call・別Transaction。COMPLETEへHandoffを同梱しない。COMPLETE失敗時に先に確定したHANDOFFが残ることは、保存済み中断情報として意図した状態でありPartial Failureではない。各Callのpartial_failureはfalse。

再送は自動的なexactly-onceを保証しない。STARTは新Session、TOUCH / 同内容HANDOFFは新しい確認時刻と監査になる。Terminal遷移再送は拒否。ADD_CONTEXTの同Session / Context重複、ADD_ENTITY_CHANGEの同Session / Activity / Entity / operation重複はCONFLICT。Operation IDをIdempotency Keyにしない。Responseを失った場合はReadで確認してから再送する。

## MCP Request ID / Compatibility

全tools/call要求にServerがUUID Request IDを1回生成する。JSON-RPC ID・Operation ID・Session IDとは別であり、payload / caller metadataのrequest_idは採用しない。ContextVarを使い、同時要求・連続要求・例外後も混同しない。

Success / Errorの両方でCallToolResultの`_meta.request_id`を返す。既存Successのdict / list、content、structuredContentはSDK既存変換を保持し、Bodyを新Envelopeへ包み直さない。Errorは既存ok / error.code / error.message / error.recoverableを維持してBodyへrequest_idを追加し、_metaと同じIDにする。MCP Python SDKの[Structured Output](https://github.com/modelcontextprotocol/python-sdk/blob/v1.12.4/README.md)と利用中SDKのCallToolResult metadataを確認して実装する。

safe_tool内のAppErrorとSDKの引数Validation Errorを共通Errorへ変換する。既存Code alias / recoverable方針を維持し、INTERNAL_ERRORだけrecoverable=false、内部例外は固定文言へ置換。Path / Traceback / Token / 生入力を返さない。details / partial_failureは必要時の追加metadataとし、単一Action失敗に部分成功を主張しない。

Phase 7のDecision Activation / Supersede / Approvalは既存Owner経路のみ。Work Session Writeは任意Entity更新やApproval実行を行わない。Step 5Aでは既存20 Toolの登録集合を維持し、Request ID metadataの互換追加だけを行う。
