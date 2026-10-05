# Phase 8 Backup / Restore Final Gate

2026-10-06、Step 6の全Gateを通過し、Local Backup / Owner RestoreをCOMPLETEとする。
今回の変更はAcceptance Testと文書のみであり、Production CodeとBackup Formatは変更していない。
一般Launcher UpgradeのPre-Migration Backup統合は未実装のまま残す。
RestoreのWorking DB限定Migrationとは区別する。

## ArchitectureとWorkflow

BackupはSQLite Backup APIでConsistent Snapshotを取得し、そのDBが参照する全Artifact Versionだけをコピーする。
SizeとSHA-256を検証し、ManifestとともにFormat 1のZIP Store Packageへ保存する。
ZIP64対応を有効にし、Required Entryはmanifest.json、database.sqlite3、全参照Artifactである。
ManifestにはID、作成日時、Application Version、Schema Version、DB Size / Hash、Artifact Count / Total Sizeと各VersionのPath / Size / Hashを保存する。
Runtime、Session Token、Environment Variable、Log、Temporary Fileは列挙対象に含めない。
DBやArtifactへOwnerが入力したSecretを内容から除去する機能はない。

RestoreはOwner Reviewの後、Coreで入力を再検証する。
容量確認、Emergency Backup、専用Packageコピー、Working Materialization、必要なWorking DB Migration、最終検証を経て切替へ進む。
準備中は通常利用を許可し、Critical SectionではMaintenance MarkerとData Leaseで新規利用を止め、既存ConnectionをDrainする。
SQLAlchemy EngineをdisposeしてからCurrentをRollback Areaへ退避し、WorkingをCurrentへrenameする。
新Currentを全検証し、GenerationとRestart Required Markerを記録する。
成功後は手動で終了、再起動し、新Sessionから利用を再開する。

詳細は[Validation](phase8-restore-validation.md)、[Core](phase8-restore-core.md)、[Owner UI](phase8-restore-owner-ui.md)を参照。

## CompatibilityとResource Limits

Format 1、ZIP Storeのみ許可し、未知Formatと他Compression Methodを拒否する。
SchemaはAlembic Revision Graphで判定する。
0006はVALID、祖先0005はVALID_REQUIRES_MIGRATION、0004以前とUnknown / Newer / DivergentはINVALID。
0005から0006へのMigrationはWorking DBだけに実行する。
Fresh DBから0006までの履歴は0001から0006の6件であり、0007は追加していない。

| Resource | Limit |
|---|---:|
| Manifest | 8 MiB |
| Archive Entries | 10,000 |
| Expanded Total | 20 GiB |
| Individual DB / Entry | 2 GiB |
| Individual Artifact | 250 MiB |
| Compression Ratio | 2 |
| Central Directory | 16 MiB |
| SQLite Validation | 10 seconds |

定数はValidationLimitsへ集約し、Final Gateでも値の一致を試験する。
SQLiteの時間制限はProgress Handlerで実装する。

## Security Model

5つのBackup / Validation / Restore Endpointは同じLocal HTTP Securityを通る。
Bearer Session、Loopback、Host、Origin、Request ID、Error Contractを維持する。
Restoreは認証済みOwnerがReviewし、置換への同意を明示した場合だけ実行する。
Reviewは600秒、一回限り、検証済みPackageのHashとBackup IDに結び付く。
Restore時も再Validationと専用コピーのHash照合を行い、Review後のPackage差し替えを拒否する。
FrontendはMetadataをescapeし、TokenをReviewのMemoryだけに保持する。
MCPにはBackup、Restore、Import、任意File、任意SQLのToolを追加しない。
ApprovalとProtected Writeの既存Boundaryを維持する。

ArchiveはUntrusted Inputであり、Traversal、Windows Drive / UNC / ADS、Symlink / Special Entry、重複、NFC + casefold Collision、未知Entry、Orphanを拒否する。
DB、Manifest、Archiveの三者で全Versionを照合する。
Filesystem DestinationをArchive Entryから直接生成せず、Stream CopyとStream Hashを使用する。

## 250 MiB実測

専用subprocessで1 MiBの決定的Patternを250回書き、全体をMemoryへ載せず生成した。
実Sizeは262,144,000 bytes。
Backup前とRestore後のSHA-256は共に次の値である。

```text
cc7f451a21037c81d93b187a39c23d38df91403f55e1c76086ec140ecb527db2
```

Backup Packageは262,424,113 bytes、Manifestは1,098 bytes。
ManifestのSHA-256は次の値である。

```text
3eb5f5913bfdb96580373159be2e4cdbfad716c26c6da675e7025fae82b10300
```

全EntryがZIP Storeで、対象Artifactの展開Sizeと保存Sizeは262,144,000 bytesで一致した。
ValidationはVALID、Artifactは2件、総Sizeは262,144,007 bytesでDB / Manifest / Archiveが一致した。
BackupとValidationはCurrent DB本体、全Artifact、全Domain Rowを変更しなかった。
RestoreはEmergency Backupを2件保持して完了し、Size / Hash一致とRestart Requiredを確認した。

| Measurement | Result |
|---|---:|
| Backup | 1.011 seconds |
| Validation | 0.286 seconds |
| Restore | 5.173 seconds |
| Baseline Peak Working Set | 94,023,680 bytes |
| Final Peak Working Set | 96,980,992 bytes |
| Peak Growth | 2,957,312 bytes |

単一Windows環境の参考値であり、処理時間やMemory上限の一般保証ではない。
MemoryはsubprocessのWindows Peak Working Setを実測し、Production Codeの1 MiB Copy / Hashも確認した。
この実測はBackup / Validation / Restoreが対象で、HTTP Upload / DownloadのMemory Benchmarkではない。
ZIP64対応を有効にした試験であり、250 MiBではZIP64拡張Headerが必須にならない。
4 GiB超Packageの実測を行ったという意味ではない。

## Crash AcceptanceとRecovery Boundary

Test専用subprocessのrename / Marker処理を置き換え、対象地点で待機させて親から強制終了した。
通常ExceptionではなくTerminateProcess / SIGKILL相当であり、Coreのfinally、Rollback、Cleanupは実行されない。
Production Debug Endpointや恒久Hookは追加していない。

| Point | Current DB | Current Artifact | Rollback DB | Rollback Artifact | Marker |
|---|---|---|---|---|---|
| 退避前 | Yes | Yes | No | No | OLD_DATABASE |
| DB退避後 | No | Yes | Yes | No | OLD_DATABASE |
| Artifact退避後 | No | No | Yes | Yes | OLD_ARTIFACTS |
| Restored DB配置後 | Yes | No | Yes | Yes | NEW_DATABASE |
| Restored Artifact配置後 | Yes | Yes | Yes | Yes | NEW_ARTIFACTS |
| 最終検証後、Generation更新前 | Yes | Yes | Yes | Yes | VERIFYING |

6地点すべてでMarker、必要なWorking / Rollback情報、2件のVALIDなEmergency Packageが残った。
実Launcherの起動経路はMigrationとServer開始より前に拒否した。
拒否前後の全FileのSize / Hashが一致し、追加上書きやRecovery情報の削除はなかった。
検証後に専用Test Rootを削除し、状態のJSON証跡だけを残した。

DBとArtifactを単一Atomic Operationとして切り替える保証はない。
Process強制終了は実物理電源断、OS Crash、Disk Cache消失の耐久性を証明しない。
Rollback不能時はRecovery Requiredとして保持情報を残し、通常利用と起動を拒否する。
MarkerやLockだけを削除して起動させず、Processを停止して全候補を保全し、検証済みEmergency等から手動で復旧元を判断する。

## Final Browser Acceptance

専用Data Root、SQLite、Artifact、Backup、Temp、Process、Port、Sessionを使用した。
LauncherのSingle Instance名だけをTest専用にし、実LauncherとLocalServerを起動した。
Bootstrap URLはIPCとMemoryのみで扱い、Session Tokenや一時認証情報をFileへ保存していない。
BrowserはWindows Edge、Viewportは390 × 844。

UIでBackup作成、一覧、詳細、Validation、Review、CheckboxのKeyboard同意、Restore、Restart Required Blockingを確認した。
Backup後にTaskをbefore backupからafter backupへ更新し、Restore後の再起動でbefore backupへ戻ることを確認した。
Project、Goal、Task、Decision、Context、Note、Approval、Activity、Artifact、全VersionのAPI内容がBackup時と一致した。
現在Versionと過去VersionのBinaryを実際に取得し、両方の内容が一致した。
Emergency 2件はVALIDで、Restore直前のafter backupを保存していた。
再起動でWorkingとMarkerを解除し、新Token、sessionStorage、Fragment除去、旧Tokenの401拒否を確認した。
Tokenが画面、最終URL、Consoleへ露出しないことも確認した。
INVALIDはUIにRestore Buttonがなく、Current Dataも変更しなかった。
Review後改変の拒否は既存実Core / API Regressionで確認し、Recovery BlockingはCore失敗注入とFrontend DOM Testで確認した。
これら二つを実Browserで同じ破壊試験をしたという意味ではない。

## Regressionと再現

Backend 207 passed、Frontend 22 passed、MCP safeguards単独4 passed。
既存197件を削除せず、Acceptanceを10件追加した。
Ruff check、Ruff format、git diff --check、FrontendとE2EのJavaScript SyntaxはPASS。
既知のAlembic path_separator DeprecationWarningは415件であり、Phase 8の機能不良とは区別する。
一般Upgradeの整備時に対応を検討し、今回Configは変更していない。

```text
python -m pytest -q
python -m pytest backend/tests/test_mcp_safeguards.py -q
python -m ruff check .
python -m ruff format --check .
git diff --check
node --check frontend/app.js
npm --prefix frontend test
```

Python実行時はPYTHONPATHをbackendへ設定する。
Frontend Testはfrontendでnpm ci済みの開発環境を使う。
Acceptance JSON保存先はAI_PROJECT_OS_ACCEPTANCE_REPORT_DIRで任意指定する。
Browser Harnessはfrontend/tests/phase8-e2e.cjsで、PlaywrightとEdgeを開発環境で用意する。
AI_PROJECT_OS_PLAYWRIGHT_PATH、AI_PROJECT_OS_TEST_PYTHON、必要ならAI_PROJECT_OS_EDGE_PATHを設定し、Nodeで実行する。
PlaywrightはApplication実行時依存ではなく、通常npm testにも含めない。
Report保存先を指定するとReview、Restart待ち、復元TaskのScreenshotと安全なJSONを保存する。
Harnessが起動したProcessとBrowserを終了し、検証済みの専用Temporary Rootを削除する。

## Known LimitationsとFuture Improvements

NAS、Scheduled、Incremental、Differential、Cloud、Automatic Retention、Arbitrary Backup Import、MCP Backup / Restoreは対象外。
自動Restartと完全自動Crash Recoveryは提供しない。
一般Launcher UpgradeのPre-Migration Backup、永続FAILED履歴、追加のProject Activity監査は未実装である。
Backup作成失敗は安全なHTTP Errorで返し、不完全Packageは正常一覧へ出さない。
Restore監査はApplication Logで行い、架空ProjectへActivityを追加しない。
SHA-256は内容の整合性であり、作成者認証や悪意あるDB内容の安全証明ではない。
実Owner Dataへ破壊試験を行っておらず、Session Token、Secret、Owner Data、不要な絶対Pathを証跡に保存していない。
