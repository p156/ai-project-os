# Phase 10 Step 5A基準固定と検証準備

調査日：2026-10-22（Asia/Tokyo）。判定案：5A静的調査GO、5B以降はOwner実装承認待ち。
実行したのはGit取得/専用branch作成、ソース読取、AST/文書/差分の静的検証だけである。
Migration、アプリ起動、pytest、Frontend unit/E2E、実Owner Data操作、commit/push/merge、Deployは行っていない。

## 基準と作業状態

| 項目 | 確認結果 |
|---|---|
| remote | https://github.com/p156/ai-project-os.git |
| GitHub main | fec53bbf6138266ebe4877a2f40dd2e910bf4f96 |
| clone HEAD / origin/main | 同上 |
| 専用branch | phase10-step4-contract-step5a |
| checkout | このチャットのwork/ai-project-os（隔離clone） |
| 開始時working tree | clean |
| 今回許可差分 | 本書、Step 4契約、Step 5〜7計画、TODO冒頭、実装計画冒頭の5文書 |
| Migration graph | ASTで0001→0002→0003→0004→0005→0006→0007→0008、単一head 0008 |
| 0009 | 基準のversionsに未使用。予約も作成もしていない |

既定sandboxでGitネットワークのgetaddrinfo失敗があった。
同じclone対象をsandbox外で取得し、ls-remoteも同じremoteへ読み取り実行して基準一致を確認した。
別checkoutへの置換やGit設定変更は行っていない。
リポジトリ内AGENTS.mdは一覧検索で検出しなかった。

## 全通常Task writer

基準commitのbackend/app、backend/migrations、backend/scriptsを横断検索し、参照箇所を分類した。
テストfixtureの直接SQL/ORM書込は製品writerと区別する。
表の行番号は基準commitのもの。

| ID | 入口 | Service | Repository/監査 |
|---|---|---|---|
| W-T01 | api/work.py:203 POST /projects/{p}/tasks | TaskService.create（application/work.py:233以降） | tasks.add、TASK_CREATE |
| W-T02 | api/work.py:244 PATCH /tasks/{t} | TaskService.update | tasks.save、TASK_UPDATE |
| W-T03 | api/work.py:265 POST /tasks/{t}/complete | TaskService.complete | 変更時だけsave、TASK_COMPLETE |
| W-T04 | api/work.py:272 POST /tasks/{t}/archive | TaskService.archive | 変更時だけsave、TASK_ARCHIVE |
| W-T05 | mcp/server.py:399 create_task | TaskService.create、AI_AGENT | W-T01と同じadd |
| W-T06 | mcp/server.py:414 update_task | TaskService.update、AI_AGENT | W-T02と同じsave。status変更は完了/再開を含む |
| W-T07 | Service直接呼出し | create/update/complete/archive | 同じ共通境界。AdapterだけでCASを実装しない |
| W-T08 | infrastructure/work.py:156 add / :213 save | 通常保存の最終境界 | 現行saveはrevision条件のないORM field代入 |

api/dependencies.py:55はTaskとGoalへ同じSqlAlchemyWorkUnitOfWorkを渡す。
5CではTask書込専用ロックを分け、Goal側の挙動を変えない。
Taskの通常削除APIは検索で検出しなかった。

| 他のTask参照 | 分類 |
|---|---|
| application/phase3.py、phase5.py | Goal/Task所属参照の検証。Task本体の更新ではない |
| infrastructure/work_sessions.py | Handoff/変更記録の参照所属検証。Task本体の更新ではない |
| infrastructure/today.py、application/today.py | Task読取とToday行保存。Task本体非変更 |
| infrastructure/project_reads.py、MCP get_project_state/list_tasks | Task読取 |
| application/search.py | 検索/index操作。Task本体のwriterではない |
| Migration | Schema/初期値更新。通常Task Activityや通常CASと分離 |
| Backup/Restore | DB snapshot/作業DB Migration/切替。復元Taskのrevisionを保ち通常更新扱いにしない |

## 現行no-opとTransaction

domain/task.pyのupdateは同値でもupdated_atを設定する。
application/work.pyのupdateはsaveとTASK_UPDATEを無条件で実行する。
したがって旧PATCHと既存MCP updateの同値を新no-opへ一律変更しない。
completeは非ArchiveのCOMPLETEDならselfを返し、Serviceはsave/Activityを省略する。
Archive済みcompleteは先に拒否される。COMPLETEDでもArchive済みなら成功no-opではない。
archiveは既にarchived_atがあればselfを返し、Serviceはsave/Activityを省略する。
Frontend editorは変更fieldなしなら送信前にdialogを閉じる。Serverのno-opとは別である。

SqlAlchemyWorkUnitOfWork.__exit__は同じSessionをcommitし、本文例外時はrollback、finallyでcloseする。
Activityは同Sessionへaddされ、snapshotはdataclass全fieldを直列化する。
commit自体の例外時の明示rollbackも5Cで検証し、未実行を原子性PASSにしない。
現行Repositoryはロック取得前のSELECTやrevision比較を要求していない。
5Cは書込ロック→現在値読取→期待revision→状態/no-op→条件付きUPDATE→Activity→commitを共通化する。
既知SQLite BUSY群だけ既存write_conflicts相当の安全なCONFLICTへ分類し、未知DB障害を秘匿する。
認証とRestore leaseの共通policyは変更しない。

## Backup/Restoreへの静的影響

RestoreValidationService._compatibilityはMigration headと祖先から対応Schemaを判定する。
0009を加えると0008 BackupもVALID_REQUIRES_MIGRATIONになる見込みで、実証は未実施。
Restoreは作業DBだけをheadへMigrationする。Current Dataや生存DBに直接upgradeしない。
新Schema/旧Backup/Task revision/Activity/Today参照を照合する。

次のテストには現head=0008の期待や旧Schema fixtureがある。
0008を無条件で0009へ置換せず、履歴Migration試験と現行head試験を分ける。

| ファイル | 後続の注意 |
|---|---|
| test_migration_0005.py | headへのupgrade後のversion期待 |
| test_project_read_models.py | headとMetadata一致、version期待 |
| test_phase8_acceptance.py、test_phase9_acceptance.py | 復元後head期待 |
| test_restore_api.py、test_restore_core.py | head DBとSchema検証の期待 |
| test_today_backup_restore.py | 0007/0008 Backupの状態と復元先head |
| test_migration_0008.py | 0007/0008のseedがTaskRowを使う。新Metadataを旧DBへそのままINSERTできない可能性 |
| test_today_repository.py | 0008へupgrade後に新TaskRowを読むfixture。現行動作試験は新head、0008固有試験は旧表現で分離 |

test_migration_0007.py等の履歴固有assertは現時点で変更対象にしない。
共通Restore製品コードの変更は予告allowlist外であり、必要ならOwner判断へ戻す。

## Step 5Bの具体計画

1. 実装承認後にmain/branch/差分と0009未使用を再確認する。
2. 0009をdown_revision=0008で追加し、3列と正整数revisionのDB制約を定義する。
3. SQLiteの既存FK/Index/Today参照を保持する追加方法を選び、過去Migrationを変更しない。
4. Task dataclassへ末尾の互換defaultを設け、理由/次行動の共通検証とownership検証を加える。
5. Repositoryの_task/add/saveの往復に新値を保持する最小追従を行う。CAS本体は5C。
6. 空DBと0008/旧Fixtureからのupgrade、全旧列比較、新制約とDomain境界を検証する。
7. 新Schemaにより影響する旧Fixture/head期待を、意味とassertを保って更新する。
8. 差分を監査し、Schema/Domainの結果と未実装Service CASを分けてOwnerへ提出する。

新項目だけのno-opと旧field混合PATCHの区分、同値でも古いrevision拒否は5C以降の機能試験である。
5BのGOは5C〜5Fや実データ利用のGOを意味しない。

## 後続allowlist候補

本表は次のOwner実装承認へ提示する候補であり、今回のコード編集許可ではない。
各工程でリスト外変更が必要なら、原因と追加ファイルをOwnerへ提示する。

| 工程 | 許可候補（リポジトリ相対） |
|---|---|
| 5B製品 | backend/app/domain/task.py、backend/app/infrastructure/models.py、backend/app/infrastructure/work.py、backend/migrations/versions/0009_task_maturity.py（新規候補） |
| 5B新試験 | backend/tests/test_task_maturity_domain.py、backend/tests/test_migration_0009.py |
| 5B既存試験適応 | backend/tests/test_migration_0005.py、test_migration_0008.py、test_today_repository.py、test_project_read_models.py、test_phase8_acceptance.py、test_phase9_acceptance.py、test_restore_api.py、test_restore_core.py、test_today_backup_restore.py（全てbackend/tests配下） |
| 5C製品 | backend/app/application/work.py、backend/app/infrastructure/work.py、backend/app/api/dependencies.py |
| 5C試験 | backend/tests/test_work.py、backend/tests/test_task_maturity_services.py（新規）、backend/tests/test_task_maturity_concurrency.py（新規） |
| 5D製品 | backend/app/api/work.py、backend/app/mcp/server.py、backend/app/application/today.py（DTOのみ） |
| 5D試験 | backend/tests/test_work_api.py、test_mcp_tools.py、test_mcp_stdio.py、test_task_maturity_api.py（新規）、test_task_maturity_mcp.py（新規） |
| 5E | frontend/app.js、frontend/app.css、frontend/tests/task-maturity.test.cjs（新規）、task-maturity-e2e.cjs（新規） |
| 5F | backend/tests/test_task_maturity_backup_restore.py（新規）、前記許可試験の必要な最小追従 |

文書更新候補はdocs/phase10-step5a-baseline.mdと工程検証記録で、各回の文書許可を確認する。
Top Action用API/Router、検索/Context Package、依存/lockfile、共通認証/Restore CoreはStep 5の本allowlist外。
5Bで検証ファイルの追加拡大が必要でも、既存試験を削除/skipして合わせない。

## 検証コマンドと隔離構成

以下は将来承認後の実行計画であり、今回は実行していない。
Python 3.12.0、Node v24.22.1の実行ファイル存在は確認したが、依存解決/全実行可否は未確認。
backend/pyproject.tomlはPython >=3.12,<3.13、frontend/package.jsonはnode --test tests/*.test.cjsを定義する。
隔離venvのPythonを絶対指定し、依存は既存宣言に従い復元する。無断の依存更新はしない。

```powershell
# cwdは承認済みclone。将来5B以降だけで実行する。
$taskRepo = (Get-Location).Path
$taskRun = Join-Path (Split-Path $taskRepo -Parent) 'step5-isolated-run'
$taskPython = Join-Path $taskRepo '.venv\Scripts\python.exe'
New-Item -ItemType Directory -Force -Path $taskRun | Out-Null
$env:AI_PROJECT_OS_DATA_DIR = Join-Path $taskRun 'application-root'
$env:PYTHONPATH = Join-Path $taskRepo 'backend'
$env:PYTHONDONTWRITEBYTECODE = '1'
function Assert-TaskExit {
  if ($LASTEXITCODE -ne 0) { throw "検証失敗: exit $LASTEXITCODE" }
}
Push-Location (Join-Path $taskRepo 'backend')
try {
  & $taskPython -m pytest -q -p no:cacheprovider --basetemp (Join-Path $taskRun 'pytest-5b') tests/test_task_maturity_domain.py tests/test_migration_0009.py
  Assert-TaskExit
  & $taskPython -m ruff check .
  Assert-TaskExit
  & $taskPython -m ruff format --check .
  Assert-TaskExit
  # 5Fで承認後に全体回帰。毎回新しいbasetempを使う。
  & $taskPython -m pytest -q -p no:cacheprovider --basetemp (Join-Path $taskRun 'pytest-full')
  Assert-TaskExit
} finally { Pop-Location }
Push-Location (Join-Path $taskRepo 'frontend')
try { npm test; Assert-TaskExit } finally { Pop-Location }
git diff --check
Assert-TaskExit
```

上記を一括無条件実行せず、失敗時は停止して原因を分析する。
test_migration_0009でconfig.attributes.connectionを隔離engineへ渡し、空/0008 DB別にMigrationする。
通常CLIの設定URLだけに依存してupgradeを実行しない。env.pyは未指定時Settings.loadからDBを選ぶためである。
tests/conftest.pyは各tmp_path/application-rootを環境変数へ設定する。
子processには同cloneのPYTHONPATHと隔離rootを明示継承する。
fixture/Backup/working/復元先は別ディレクトリにし、全てtaskRunまたはpytest tmp_path内に収める。
同一basetempを再利用しない（pytestによる既存内容除去を避ける）。
実HTTP/stdio/Edgeは5D〜5Fで承認後、既存ハーネスと同じ隔離root/テストmutex/動的portを使用する。
新task-maturity-e2eは既存AI_PROJECT_OS_TEST_PYTHON等を受け、Tokenはメモリ内で扱いログ保存しない。
実200%はDPR/viewport/overflow計測を伴うnative Edgeで確認し、CSS zoomで代替しない。

## STOPと未解決事項

現時点で調査を妨げる未解決事項はない。
1,000 Unicode code pointならUTF-8最大4,000 bytesなので、S5-03は文字数境界と4,096 bytes防御拒否を分け、独立に到達不能な成功境界を作らない。
MCP _outは__dict__を分岐する一方Taskはslots dataclassである。新項目の実際の公開応答は5D実stdioで確認し、静的読取だけで直列化PASSにしない。
実装時のDDL方法、Task専用UoWの形、optional expected_revisionのHTTP body DTO、エラー時の接続解放、JS安全整数とrevision上限は未実装であり、工程内検証が必要。
上限等が公開契約を変える場合は選択肢をOwnerへ提示し、独断で追加しない。
旧Client閲覧後の同一field上書きは承認済み残存制約として保持する。
5B開始時に基準mainが変われば差分を確認して承認対象との整合を取る。
writer漏れ、CAS迂回、no-op変更、理由確認による自動保存、履歴/データ破壊、原子性/Restore/Security回帰で次Gateへ進めない。
承認範囲内の通常不具合は最小修正/再検証、契約拡大やallowlist外変更はOwner判断へ戻す。
Step 5B以降、commit/push/merge、Deploy、実データ操作は今回実施しない。
