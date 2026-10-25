# Phase 10 Step 6-1 内部Gate・検証記録

2026-10-24 Asia/Tokyo。Ownerは6-1（旧6A+B+C）の実装と範囲内の解析・複数ファイル修正・試験を承認。
6-2/6-3/Step 7、commit/push/main統合/deployは対象外。
既存計画の「Step 6未承認」は保存時の履歴とし、今回のOwner承認は6-1だけへ適用する。

## 6A内部Gate: PASS（実装開始前）

GitHub main = 777171348c57fc12cf960ba51c03f3a551078745（ls-remote実測）。
D:/Git/ai-project-os はmain / fec53bbf6138266ebe4877a2f40dd2e910bf4f96、tracked/untracked/staged差分なし。
通常sandboxの読み取り失敗後、昇格した読み取りで状態を再確認した。元checkoutは変更していない。
旧SHAは最新mainの祖先で、間は2 commit、34ファイル（+3,625/-61）。
Step 4契約/Step 5成熟化の差分を含むため、旧checkoutへ実装を重ねず新規cloneを使用した。
隔離cloneのHEADは指定mainと一致、初期差分なし。専用branch: phase10-step6-1-top-action。
正: phase10-step4-contract.md、phase10-step5-7-plan.md、参照会話添付のStep 6詳細設計。

## 確定allowlist（7ファイル）

- backend/app/application/top_action.py（新規）
- backend/app/api/top_action.py（新規）
- backend/app/api/dependencies.py
- backend/app/api/router.py
- backend/tests/test_top_action_services.py（新規）
- backend/tests/test_top_action_api.py（新規）
- docs/phase10-step6-1-gate.md（本書）

allowlist外、既存契約変更、Migration、認証/Restore基本仕様変更が必要ならSTOPしOwner承認。
Schema/依存/lockfile/MCP/Task writer/Frontendを変更しない。Owner実データ/Backupを使用しない。

## API/DTO/エラー確定

GET /api/v1/projects/{project_id}/top-action?date=YYYY-MM-DD&timezone=Asia%2FTokyo。
date必須、timezone既定Asia/Tokyo。UUID/正規日付/IANA timezone、未知・重複queryを拒否。
DTO: project_id/plan_date/timezone/snapshot_at/selection_method/target/empty_reason。
selection_method=TODAY_SAVED_ORDER、target={selection,task}またはnull。
selectionは既存selection_dtoのtaskを除く全field、taskは既存task_dtoを同じnowで使用。
empty_reasonは対象ありnull、SELECTEDなしNO_SELECTED、全件終端/ArchiveはALL_SELECTED_INVALID。
新規値はTop Action専用で既存Enumを変更しない。

既存code維持: Project不在404 NOT_FOUND（Project was not found.）、保存Task欠損404 NOT_FOUND（Task not found.）で診断上区別。
別Project/保存不正/上限不整合/入力不正422 VALIDATION_ERROR。
指定日≠単一server nowの現地日409 CONFLICT、既知SQLite競合409、未知DB/直列化障害500 INTERNAL_ERROR。
既存request ID/秘匿/認証/Host/GET Origin/Restore HTTP・DB leaseを継承。

## 読取契約

Project確認から全保存行/Task/DTO確定まで既存TodayUnitOfWorkのquery_only+BEGINによる同一snapshot。
Project確認後clockを1回読みUTC snapshot_atと現地当日判定に共用。
created_at ASC,id ASC（既存保存順）で全保存行を読み、最大20行、全状態、正revision、時刻、Task参照/所属/状態、返却項目型/Enumを検証。
先頭発見後の後続破損も拒否。切捨て/自動修復/再順位化なし。
有効SELECTEDかつ非Archive TODO/IN_PROGRESS/BLOCKEDから先頭1件。候補検索なし。
保存値は検証して返すだけで正規化書込なし。業務DB/Activity不変。既存Today/Overview/Resume境界維持。

## 6B/6Cの専用検証

専用57ケースPASS（Service 40、HTTP 17）。2件の既存依存警告。
実HTTPはh11/httptoolsの両方でlocalhost実サーバーを使用した。
成功/認証401/Host421/GET Origin方針/日跨ぎ409/Restore停止409を確認した。
HTTPとDBの2 leaseがSELECT中に維持され、成功/保存不正/未知DB障害/直列化障害後に解放されることを確認した。
全業務テーブルとActivityの前後比較、DML捕捉、query_onlyによるWrite禁止を維持した。
独立接続によるTask/Today同時変更が読取snapshotへ混入しないことを確認した。
単一clock、保存順、同時刻ID順、候補上限外、再選択位置、空理由、後続破損、21行、Tokyo/UTC/DSTを確認した。

初回の試験ヘルパーにTodayモデル追加経路の誤りがあり、専用fixture内で直接追加するよう修正した。
接続解放検証は本番のNullPoolを前提にcheckout/checkinイベントで追跡する。
実HTTP試験のHost期待値403を既存契約421へ修正し、Restoreマーカーを既存仕様どおりruntime配下へ配置した。
プロダクトの認証/Restoreコードを変更して試験に合わせる処理は行っていない。
sandbox内ではPythonのasyncio socketpair初期化が停止し、既存HTTP試験でも再現した。
該当試験プロセスを終了し、sandbox外の隔離fixtureで再実行して解消した。

関連Frontend continuity回帰25 PASS（jsdom 29.1.1を既存別checkoutのnode_modulesから読取利用）。
新規cloneにjsdomが存在しなかった初回実行はMODULE_NOT_FOUNDだった。
依存/lockfileの更新やインストールは行っていない。

Backend全回帰の初回では既存Phase 8試験の7失敗を検出した。
250 MiB fixture試験を個別に再現し、子プロセスがappをimportできない（PYTHONPATH未設定）ことを確認した。
初回全回帰は中断し、失敗を含む途中ログを保存した。
PYTHONPATHを今回のcheckoutのbackend絶対パスへ設定し、既存Phase 8全10件がPASSした。
この対処は実行環境だけで、製品コードや既存テストを変更していない。

PYTHONPATH設定後の全回帰は1,255 PASS、1 FAIL、528 warningsだった。
残る既存Restore DOM試験はjsdomの参照不足（MODULE_NOT_FOUND）と個別再現した。
NODE_PATHで既存jsdom 29.1.1を参照した個別再実行は1 PASS。
PYTHONPATHとNODE_PATHの両方を固定した全件再実行を最終結果とし、途中のFAILを保持する。

## 全回帰と終了監査

6-1の実装と承認範囲の検証を完了し、Owner確認待ちで停止。
最終Backend全回帰: 1,256 PASS、FAIL/ERROR/skip 0、435.89秒。
専用57件を含むので、別集計へ重複加算しない。
警告528件: W01 Alembic 526、W02 websockets 1、W03 uvicorn 1。
既存記録の528件と同数で、警告の抑制や修正は行っていない。
関連Frontend continuity 25 PASS。Ruff checkとformat --checkはPASS（152ファイル）。
最終差分はallowlistの7ファイルだけで、既存ファイルはDI/routerの8行追加のみ。
新規ファイルを含むパッチを逆向き適用チェックし、7ファイルのSHA-256を記録した。
元checkoutはmain/fec53bbfのまま差分なし、GitHub mainは777171348c57fc12cf960ba51c03f3a551078745を再確認。

S6全体Acceptanceは6-3までNOT TESTEDを維持する。
6-2 Frontend、6-3全体最終Acceptance、Step 7、実Edge/390px/実200%/ARIAは未実施。
allowlist外の変更、契約変更、追加Owner判断が必要なSTOP事項は発生していない。
Owner実データ/Owner Backupの使用、実データMigration、commit/push/main統合/deployは行っていない。
pytestの既存試験が専用fixture DBへ適用するMigrationは、実データMigrationとは区別する。
S3-16の歴史的FAIL/EXCEPTION_ACCEPTED/元30秒NOT_VERIFIEDと、Phase 10未完了を維持する。

証跡はこのチャットのoutputs/phase10-step6-1内に保存した。
backend-full.log、targeted.log、frontend-related.log、static-checks.json、allowlist-audit.json、source-hashes.json、changes.patchを参照。
Git管理外の証跡を移動する場合は、checkoutと併せて引き継ぐ。
