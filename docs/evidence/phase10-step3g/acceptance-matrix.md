# Step 3G 正式Acceptance確定表

Ownerクローズ承認：2026-10-21。**35 PASS／S3-16 過去FAIL＋EXCEPTION_ACCEPTED**。S3-16を通常PASSとしない。

| ID | 確定Acceptance結果 | Owner例外処置 | 対応試験・元証拠 |
|---|---|---|---|
| SEC01 | PASS | — | test_phase10_api::test_four_routes_lossless_noop_cas_and_no_side_effects; test_all_ai_states_and_special_action |
| SEC02 | PASS | — | test_phase10_step3g_acceptance::test_sec02_each_authority_field_is_rejected; test_phase10_api::test_today_strict_fields/test_owner_strict_fields |
| SEC03 | PASS | — | test_work_session_write_boundary::test_ai_cannot_forge_owner_decisions_or_hidden_proposal_refs; test_phase10_services::test_full_writers_reject_forged_authority_and_proposal_changes; test_continuity_mcp::test_relations_handoff_resume_and_proposal_spoof |
| SEC04 | PASS | — | step3g-sec04-fix/focused.xml / backend-full.xml; test_mcp_correlation; test_mcp_stdio; test_phase10_step3g_acceptance::test_sec04_unregistered_owner_write_is_unknown; test_continuity_mcp exact tools/actions |
| SEC05 | PASS | — | test_phase10_step3g_acceptance::test_sec05_sec06_four_routes_reject_without_mutation[authorization=None] |
| SEC06 | PASS | — | test_phase10_step3g_acceptance::test_sec05_sec06_four_routes_reject_without_mutation; test_phase10_http_security::test_live_malformed_auth_preserves_existing_policy |
| SEC07 | PASS | — | test_phase10_api::test_auth_host_origin_restore (4 routes) |
| SEC08 | PASS | — | test_phase10_api::test_auth_host_origin_restore (PUT/POST) |
| SEC09 | PASS | — | test_phase10_api::test_auth_host_origin_restore; test_real_http_server_all_four_apis; write-edge |
| SEC10 | PASS | — | test_phase10_api::test_http_busy_and_lease_released/test_http_get_holds_http_and_db_leases_then_releases/test_auth_host_origin_restore; test_phase10_services::test_new_services_obey_existing_db_lease; write-edge/restore-edge |
| SEC11 | PASS | — | test_phase10_http_security::test_restarted_process_old_token_rejected_and_new_token_accepted; restore-edge |
| SEC12 | PASS | — | test_phase10_http_security (httptools/h11, streaming, Request ID, downstream bytes) |
| SEC13 | PASS | — | test_phase10_api::test_project_and_session_isolation; test_today_repository::test_saved_invalid_reference_stops_without_mutation; test_phase10_services::test_project_actor_and_reference_boundaries |
| SEC14 | PASS | — | test_phase10_api::test_project_and_session_isolation/test_http_non_ai_session_rejected |
| SEC15 | PASS | — | test_phase10_api::test_http_identical_action_ids_session_scope; test_phase10_services::test_other_action_and_project_are_independent |
| SEC16 | PASS | — | test_phase10_api::test_today_strict_fields/test_owner_strict_fields/test_today_missing/test_owner_missing; test_phase10_step3g_acceptance::test_sec16_handoff_revision_strict_types; CAS tests |
| SEC17 | PASS | — | test_phase10_services::test_all_ai_session_states_and_no_formal_side_effect; test_phase10_api::test_four_routes_lossless_noop_cas_and_no_side_effects; write-edge |
| SEC18 | PASS | — | test_phase5_api::test_phase5_owner_flow; test_phase9_acceptance; test_mcp_safeguards::test_protected_tools_are_not_exposed; test_work_session_write_boundary; write-edge DRAFT/PENDING invariants; test_phase10_step3g_acceptance::test_sec18_accepted_does_not_bypass_approval[approve/reject/fingerprint] |
| SEC19 | PASS | — | test_project_read_models::test_read_only_no_dml_and_saved_payload_unchanged; test_phase10_services::test_read_bounded_saved_independent_stale_and_readonly; test_phase10_api::test_four_routes_lossless_noop_cas_and_no_side_effects; read-edge; frontend continuity tests |
| SEC20 | PASS | — | test_phase10_services::test_owner_owner_both_orders_preserve_first_decision/test_ai_owner_both_orders_independent_connections/test_raw_cas_predicate_and_miss_rollback/test_real_activity_flush_failure_rolls_back; test_phase10_api independent connection/rollback tests |
| S3-01 | PASS | — | test_today_repository::test_dst_not_fixed_twenty_four_hours/test_candidate_microsecond_boundaries_and_sql_limit; test_phase10_services::test_day_rollover_after_lock_and_single_clock/test_service_uses_validated_plan_timezone_during_dst/test_strict_plan_dates; frontend fixed Clock |
| S3-02 | PASS | — | test_today_repository::test_candidate_full_tiebreak_and_open_filter/test_candidates_utc_rank_sort_limit_and_snapshot; test_phase10_api::test_http_candidate_limit_and_saved_independent |
| S3-03 | PASS | — | test_today_repository::test_removed_slots_and_independent_saved/test_independent_connections_serialize_twentieth_and_reject_twenty_first/test_independent_same_natural_key_is_unique; test_phase10_api::test_http_twentieth_concurrent_and_no_slot_recovery; test_today_backup_restore |
| S3-04 | PASS | — | test_phase10_services::test_today_transition_matrix/test_terminal_and_archive_removal; test_phase10_api::test_http_today_transition_matrix/test_http_terminal_existing_removal; missing/project tests |
| S3-05 | PASS | — | write-edge Task target and completed_at; test_work::test_task_states_completion_cross_project_archive_and_activity; frontend phase10-write-ui tests |
| S3-06 | PASS | — | test_phase10_services::test_owner_transition_matrix/test_history_twenty_boundary/test_actual_saved_utf8_boundary/test_final_modified_value_is_irreversible; test_phase10_api owner transition/history/utf8 boundary tests |
| S3-07 | PASS | — | SEC17/SEC18; write-edge Next Action and unrelated DRAFT/PENDING/Task invariants; read-edge Approval review |
| S3-08 | PASS | — | SEC02/SEC13/SEC14/SEC15; test_phase10_services::test_project_actor_and_reference_boundaries; write-edge 4 states/special ID/unchanged Session |
| S3-09 | PASS | — | SEC20; test_phase10_api CAS/no-op; write-edge real409/GET/reconfirmation and committed-response loss reconciliation; frontend unknown-outcome tests |
| S3-10 | PASS | — | step3g-sec04-fix/focused.xml / backend-full.xml; SEC04-12; test_phase10_api/test_phase10_http_security/test_continuity_mcp/test_mcp_stdio/test_continuity_stdio |
| S3-11 | PASS | — | frontend/tests/phase10-write-ui.test.cjs (route/project/reentry/refresh/restore/read/write/focus/clock); write-edge timezone/restore |
| S3-12 | PASS | — | test_phase10_api::test_http_empty_review_and_saved_json_corruption/test_http_read_database_error_private/test_http_real_failure_rollback_and_secret_sanitization; frontend empty/unknown/corrupt/error tests; write-edge safe HTTP errors |
| S3-13 | PASS | — | write-edge 100%/390px/real200%, 20 long proposals, keyboard confirm/cancel/save/result, ARIA labels; read-edge; PNG artifacts |
| S3-14 | PASS | — | test_project_read_models/test_continuity_api; frontend continuity/restore/phase10-write-ui; read-edge existing navigation/search/preview/approval/settings; restore-edge; unaffected Handoff/Resume tests |
| S3-15 | PASS | — | test_migration_0008::test_upgrade_preserves_existing_data_and_matches_metadata; test_today_backup_restore::test_real_old_and_new_backup_restore[0007/0008]; test_phase8_acceptance; restore-edge; integrity/FK assertions |
| S3-16 | FAIL | EXCEPTION_ACCEPTED | ../../phase10-step3g-owner-evaluation.md; ../../phase10-step3g-close.md |

[回帰時点と結果](verification.json)・[警告内訳](warnings.json)・[クローズ記録](../../phase10-step3g-close.md)。元証拠パスはJSON内で保存するが、raw証拠はクローズ記録のローカル監査アーカイブに保持する。
