# Phase 8 Step 4 Restore Core

`RestoreService(paths).restore(package)` が復元を統括する。
返却値は `RestoreResult(status, code, restart_required, manual_recovery_required, emergency_backup_ids)`。
失敗理由は固定コードだけを返し、例外本文、絶対パス、Secretを含めない。
Step 5でRestore API、Owner Confirmation、Restore UIを追加した。
自動Restartは提供せず、完了後はアプリを終了して再起動する。
MCPの入口とApplication DB Schemaは変更しない。
既存Manifestの `recovery.restore_supported=false` はFormat 1の歴史的Fieldとして維持する。
実行可否はこのFieldではなく最新Validation Resultで判定する。
既存Packageの互換性を保つため、Format変更は行わない。

## 準備と容量確認

Step 3 Validationを通した後、空き容量を確認してCurrent Stateの緊急バックアップを作る。
入力を `temp/restore-<random>/source.zip` に1 MiB単位でコピーし、この専用コピーを再検証する。
元Packageが準備中に変更されても、切替には専用コピーだけを使う。
DBは固定名 `data/project-os.sqlite3`、Artifactは検証済みSnapshot DBの `storage_path` から生成した安全なDestinationへ書き出す。
Archive Entry NameをDestinationとして使わず、`extractall()` も使わない。
コピー時にSizeとSHA-256を照合し、書き出したFileをflush / fsyncする。

MVPではdata、artifacts、backups、temp、runtimeを同じFilesystem上の標準AppPaths配置に限定する。
別Volumeへの移動やRoot DirectoryのSymlink配置は切替前に拒否する。
CurrentのData SizeをC、Working DBとArtifactのSizeをT、入力Package SizeをPとして、初期容量Gateは `4C + T + P + 256 MiB + floor((4C + T + P) / 20)`。
二つの正式Emergency Packageと生成時の一時コピーを含めた保守的な概算であり、Directory renameに追加コピー容量は計上しない。
専用Packageの再検証後にも容量を確認し、Critical Sectionでは更新後のCに対して `2C + 256 MiB + floor(2C / 20)` を確認する。
Gate通過後の外部アプリによる空き容量消費までは保証できないため、後続の書込み失敗も復元中止として扱う。
Current Dataを削除して容量を作る処理はない。

## Working DBのMigrationと再検証

`VALID` のCurrent Revision `0006` ではMigrationしない。
`VALID_REQUIRES_MIGRATION` の `0005` だけを、既存Alembic configとRevision Graphに従ってheadへ更新する。
Migration専用EngineのConnectionを `Config.attributes['connection']` で渡し、env.pyはそのConnectionだけを使う。
Current DBへ接続先を切り替えたり、Current DBにMigrationしたりしない。

DBのSizeとHashは書出し時に確認する。
Migration後と切替直前にはCurrent Revision、ORM Metadataに対応するTableとColumn、SQLite Integrity、Foreign Key、Artifact親参照、current_version、全VersionのFile存在、Size、Hashを再検証する。
MigrationでDBの内容は変わるため、Migration後のDB Hashを旧SnapshotのHashと同一とする判定は行わない。
Step 3のDatabase検査を再利用し、Working Artifactの余分なFile、Symlink、NFC + casefold Collisionも拒否する。

## Operation Lockと通常利用の停止

BackupとRestoreはStep 1の `backups/.backup.lock` を共有する。
Restore同士とBackupとの重複をBackendで拒否し、Emergency Builderは取得済みLockの内側で呼ぶ。
ValidationとWorking準備中は通常利用を許可する。

Critical Sectionへの移行では、runtimeのOS Admission Lock内で復元Markerを書き、新しいData Leaseの取得を拒否する。
HTTP RequestはResponse Streamが閉じるまでLeaseを保持する。
Canonical Current DBのSQLAlchemy ConnectionもLeaseを保持し、別プロセスのMCPを含め、Connectionが物理的に閉じるまで切替を待つ。
既存Artifact UploadはDB Session内でFileを書き出すため、このConnection Leaseで保護される。
稼働中Connectionが10秒以内に閉じなければCurrentを変更せず中止する。
Local HTTP Securityを外側に維持し、未認証、Host、Originの拒否をMaintenanceより先に行う。
Maintenance中の認証済み `/api/v1` は既存Error Contractの409 CONFLICTを返す。

SQLAlchemyはNullPoolを使用して、別プロセスのIdle ConnectionによるWindows File Handle残留を避ける。
新規接続はMarkerとData Generationを確認するため、Cached Session Factoryも迂回できない。
切替直前には登録済みCurrent Engineもdisposeする。
Step 5のRestore APIでは認証、Confirmation、Review照合を通した当該Requestだけが自身のLeaseを解放する。
他RequestとDB ConnectionのLeaseはDrainに含める。

## Emergency Backupの保持

Emergencyも通常と同じFormat 1、ZIP64 / ZIP Store、SQLite Backup API、全Artifact Version、Manifest、SHA-256を使う。
保存先を `backups/emergency/` とし、通常一覧とは区別する。
準備前と、既存Leaseが閉じた切替直前の二回作成する。
後者は準備中に行われた通常書込みを含む最終Recovery Pointになる。
いずれかの作成またはValidationに失敗すれば切替を中止する。
成功直後も削除しない。
RetentionとRotationは未実装。

EmergencyのSource DBはread-onlyで開く。
SQLite WALモードのReaderはWAL / SHM調整Fileを作る場合があるが、Current DBのレコードとArtifactには書き込まない。
Non-Mutation TestはCurrent DB本体と全ArtifactのByte Hashに加えてDomain内容を確認し、空のWAL / SHM調整FileをData変更とは扱わない。
Controlled Switch時にはdata Directory全体を退避し、既存WAL / SHMもDBと一緒に扱う。

## Controlled SwitchとRollback

DBとArtifact Directoryを単一のAtomic Operationとして切り替えることはできない。
Markerを各移動の前に記録し、次の順序でControlled / Recoverable Switchを行う。

1. Current dataをWorkingのrollback/dataへrenameする。
2. Current artifactsをrollback/artifactsへrenameする。
3. Working dataをCurrent dataへrenameする。
4. Working artifactsをCurrent artifactsへrenameする。
5. 新CurrentのDBと全Artifactを再検証する。

各renameのDestinationは不存在であることを要求する。
Post-Switch検証を通すまでは成功扱いにしない。
例外発生時は完了済みrenameだけを逆順に戻し、退避前の全Data FileのSizeとHashを照合する。
Rollbackに成功しても再起動を要求し、MarkerとWorking Areaを保持する。
Rollbackに失敗した場合は `RECOVERY_FAILED` と `manual_recovery_required=true` を返し、Remaining Current、Rollback、Working、Emergencyを保持する。
保持したDataを自動削除して辻褄を合わせる処理はない。

## RestartとCrash時の起動拒否

成功時はData Generationを更新し、Markerを `COMPLETED_RESTART_REQUIRED` にする。
既存Processは、新LauncherがMarkerを片付けた後も旧GenerationのLease取得を拒否される。
旧TokenはPackageへ保存せず、新Processで既存Phase 7方式のSession Tokenを生成する。
自動Process Restartは実装しない。

LauncherはPrimary Instanceの取得後、MigrationやDirectory作成より前に復元状態を確認する。
COMPLETEDまたはROLLED_BACKのRestart Markerは、新CurrentのFull Verification後に短期Rollback Areaをcleanupし、restore-last.jsonへ記録して解除する。
ROLLED_BACKの場合だけは復元前から存在する未参照Regular Fileを保持して起動を許可する。
復元対象Package、Working Area、新Currentへの切替は引き続きOrphan Artifactを拒否する。
それ以外のMarker、残存Operation Lock、MarkerのないRollback Areaは起動を拒否する。
Crash時のrenameを推測で再実行しない。
Process KillやPower Lossを完全に自動回復する保証はなく、Manual Recoveryが必要な場合は手動判断を求める。
Markerは一時Fileへのflush / fsync後にreplaceするが、Filesystemや電源断の耐久性までAtomic Transactionとして保証するものではない。

切替前の通常失敗ではWorking Areaをcleanupする。
切替後の成功またはRollback成功では、次回Primary起動の再検証までWorking Areaを残す。
復元途中の失敗やCrashで残った状態は自動上書きせず、Emergency Packageを正式Recovery Pointとして保持する。
Manual Recovery時はLauncherとMCP Processを停止し、Current、Working、Rollback、Emergency、Markerの全候補を退避してから復旧元を判断する。
Markerや残存Lockだけを削除して正常起動させる手順は推奨しない。
判定が不明ならデータを保持して起動拒否を継続し、検証済みEmergencyからの手動復旧へ進む。
LogへRESTORE_STARTED、RESTORE_FAILED、RESTORE_COMPLETEDをOperation IDと固定Codeで記録する。
Project Scopeに依存するRESTORE_COMPLETED Activityは追加しない。
架空のProjectへ紐付けず、Application Logによる監査を維持する。

## 検証範囲

専用Temporary DataでCurrent Schemaと `0005 → 0006`、全Domain Table、全Artifact VersionとBinaryを確認する。
Validation、容量、Emergency、Working書込み、Migration、Final Verification、四つのrename、Post-Switch、Rollbackの失敗を注入する。
各rename直後のCrash相当では、次回起動が中途半端なCurrentを正常扱いしないことを確認する。
別ProcessのConnection Lease、準備中の通常書込み、Critical SectionのHTTP拒否、旧Cached Engine拒否も検証する。
Step 6で250 MiB Artifactを実測し、6地点で外部からProcessを強制終了してLauncherの起動拒否を確認した。
実際のPower LossとStorage Cacheの永続性は未検証であり、Process強制終了の証跡と区別する。
最終結果は[Phase 8 Final Gate](phase8-backup-restore.md)を参照。
File処理は1 MiBのStream CopyとStream Hashを用い、Artifact全体のMemory読込みは行わない。
Testはautouse FixtureでApplication Rootを隔離し、HTTP Maintenance ProbeとMCP subprocessがOwnerの実Dataへアクセスしないようにする。
