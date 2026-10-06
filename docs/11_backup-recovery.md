# 11. Backup / Recovery設計

## 11.1 目的

本章では、AI Project OS のDatabase、Artifactおよび復旧に必要な設定を、安全かつ再現可能な状態でBackupし、障害時に復旧するための仕様を定義する。

Backupの目的は「コピーを作ること」ではなく、以下を保証することである。

- Backupが正常に作成されたことを検証できる
- Backup内容を識別できる
- Restore前に互換性を判定できる
- Restore失敗時に現在データを失わない
- SQLiteとArtifactの整合性を可能な限り維持する
- NAS等の外部保存先を利用できる
- Application Version更新後も復旧経路を追跡できる

---

# 11.2 保護対象

MVPのBackup対象：

1. SQLite Database
2. Artifact
3. Backup Manifest
4. 復旧に必要な非Secret設定

原則としてBackup対象外：

- Cache
- Temporary File
- Runtime Session Token
- Debug Log
- Crash Dump
- Lock File
- PID File
- Browser Session
- Secret / Access Token

Secretを将来Backup対象に含める場合は、暗号化・Credential管理を別途設計する。

---

# 11.3 Backup単位

MVPではApplication全体を単位とするFull Backupを基本とする。

```text
AI Project OS
├─ Database
├─ Artifacts
└─ Recovery Settings
        │
        ▼
   Full Backup
```

Project単位Backup / Exportは別機能として扱い、MVP Backupの主目的にはしない。

---

# 11.4 Full Backup優先

MVPではIncremental Backupを実装しない。

理由：

- 個人利用
- 実装複雑性を抑える
- Restore Chain破損を避ける
- Artifactとの整合性を保ちやすい
- Backup検証を単純化できる

将来、Artifact容量増加が実問題になった場合にIncremental / Deduplicated Backupを検討する。

---

# 11.5 Backup Package

論理構造：

```text
backup-<timestamp>-<id>/
├─ manifest.json
├─ database/
│  └─ project-os.sqlite3
├─ artifacts/
│  └─ ...
└─ settings/
   └─ recovery-settings.json
```

保存時はDirectory形式または単一Archive形式を選択可能な設計とする。

MVP第一候補は、検証済みDirectoryを作成後に単一ArchiveへPackする方式。

Archive形式は実装技術選定時に決定する。

---

# 11.6 Backup ID

各Backupへ一意なIDを付与する。

例：

```text
bkp_01...
```

Timestampだけを一意性の根拠にしない。

---

# 11.7 Manifest

`manifest.json` はRestore判断の基準となる。

例：

```json
{
  "format_version": 1,
  "backup_id": "bkp_xxx",
  "created_at": "2026-09-24T12:00:00Z",
  "application_version": "0.1.0",
  "schema_version": 1,
  "backup_type": "FULL",
  "database": {
    "path": "database/project-os.sqlite3",
    "sha256": "...",
    "size": 1234567
  },
  "artifacts": {
    "count": 42,
    "total_size": 987654321
  },
  "settings": {
    "included": true
  }
}
```

Manifest自身のFormat VersionとDatabase Schema Versionを分離する。

---

# 11.8 Artifact Manifest

Artifact数が少ない場合、Manifestへ各FileのHashを保持可能。

例：

```json
{
  "path": "artifacts/project-id/artifact-id/v001/original.png",
  "sha256": "...",
  "size": 123456,
  "artifact_id": "...",
  "version": 1
}
```

大量File時のManifest肥大化が問題になった場合は、別Index Fileへ分離する。

MVPでは単純性を優先する。

---

# 11.9 SQLite Backup

Database Fileを稼働中に単純コピーしない。

SQLiteのBackup APIまたは整合したSnapshot方式を使用する。

WAL Mode利用時も：

```text
main.dbだけコピー
```

のような方式をBackup仕様にしない。

Backup生成後、Snapshot側に対してIntegrity Checkを実行する。

---

# 11.10 Backup時の整合性

Backup処理中にWeb UIやMCPからWRITEが発生する可能性がある。

Databaseは一貫したSnapshotを取得する。

Artifactについては、Version Fileが確定保存された後にDatabaseへ確定状態を記録する順序をApplication Service側で統一する。

Backup対象一覧はSnapshot時点のDatabase情報を基準に確定する。

---

# 11.11 Artifact Copy

Backup対象ArtifactはDatabase Snapshotから参照されるVersionを基準に収集する。

処理：

```text
DB Snapshot
    │
    ▼
Artifact List確定
    │
    ▼
Copy
    │
    ▼
Size / Hash Verify
```

Copy中に元Artifactが変更される設計を避けるため、Artifact Versionは原則Immutableとする。

新Versionは新Directoryへ作成する。

---

# 11.12 Backup生成フロー

```text
Create Backup Request
        │
        ▼
Acquire Backup Job Lock
        │
        ▼
Create Temporary Backup Directory
        │
        ▼
Create SQLite Snapshot
        │
        ▼
Database Integrity Check
        │
        ▼
Resolve Artifact List
        │
        ▼
Copy Artifacts
        │
        ▼
Verify Hash / Size
        │
        ▼
Write Recovery Settings
        │
        ▼
Write Manifest
        │
        ▼
Optional Archive Packaging
        │
        ▼
Verify Final Package
        │
        ▼
Atomic Move to Backup Root
        │
        ▼
Record Backup Metadata
        │
        ▼
Release Lock
```

途中失敗したPackageを正常Backup一覧へ登録しない。

---

# 11.13 Temporary Backup

Backup生成中は最終保存先へ直接完成品として書き込まない。

例：

```text
.backup-working/<random-id>/
```

成功後：

```text
backups/<backup-id>/
```

またはArchiveへAtomic Rename / Moveする。

異常終了後のWorking Directoryは次回起動時にCleanup候補として検出する。

---

# 11.14 Backup Status

内部Status候補：

```text
CREATING
VERIFYING
COMPLETED
FAILED
DELETING
```

UI上は最低限：

- 作成中
- 完了
- 失敗

を識別できること。

---

# 11.15 Backup Metadata

Application Database内またはBackup Indexとして以下を管理する。

- backup_id
- created_at
- status
- location
- size
- format_version
- schema_version
- application_version
- verification_status
- failure_reason

ただしDatabase自体を失った場合でもBackup Package単体からRestore可能でなければならない。

---

# 11.16 Backup保存先

標準：

```text
User Data Directory / Backups
```

任意設定：

- 別Local Drive
- External Drive
- NAS

Application Install Directoryへ保存しない。

---

# 11.17 NAS Backup

NASはBackup保存先として利用可能とする。

推奨構成：

```text
PC Local Data
    │
    ├─ SQLite
    ├─ Artifact
    │
    ▼
Local Temporary Backup
    │
    ▼
Verification
    │
    ▼
NAS Backup Root
```

NASへ直接Database Snapshotを構築するより、一旦Localで完成・検証したPackageを転送する方式を優先する。

---

# 11.18 NAS障害

考慮する障害：

- NAS電源OFF
- Network切断
- Share未Mount
- Credential失効
- Disk Full
- Write Permissionなし
- 転送途中切断

NAS転送失敗時にLocal Dataを変更しない。

可能なら完成済みLocal Temporary Backupを保持し、再試行可能にする。

---

# 11.19 UNC Path

Windows NASではUNC Pathを利用する可能性がある。

例：

```text
\\NAS\AIProjectOS\Backups
```

設定はOwnerがSettingsから明示する。

AI / MCP Toolから任意UNC Pathを設定できない。

Path Validationを行い、Backup Rootとして設定された場所だけを使用する。

---

# 11.20 Backup Schedule

MVPでは最低限、手動Backupを提供する。

将来または実装コストが小さい場合：

- Application終了時
- 1日1回
- N時間ごと
- 重要Migration前

を追加可能。

Schedulerは同時Backupを起動しない。

---

# 11.21 Automatic Backup

推奨初期方針：

```text
Manual Backup       = Yes
Pre-Migration       = Mandatory
Daily Automatic     = Optional
On Exit             = Optional
```

毎回終了時Full BackupはArtifact容量が増えると重くなるため、固定仕様にしない。

---

# 11.22 Retention

Backupを無制限保存しない。

初期候補：

```text
Daily       7
Weekly      4
Monthly     6
```

ただしMVPでは複雑な世代管理を必須とせず、単純な「最新N件保持」から開始可能。

Default値は実装時に容量試験後決定する。

---

# 11.23 Retention Safety

Retention削除時：

1. COMPLETED Backupのみ対象
2. 現在Restore中のBackupを除外
3. 最新の正常Backupを最低1件残す
4. 削除失敗を他Backupへ波及させない

破損Backupを「最新Backup」として安全世代数へ数えるかはVerification Statusを基準に判断する。

---

# 11.24 Disk Space

Backup前に必要容量を概算する。

最低限：

- Database Size
- Artifact対象総Size
- Packaging用Overhead

空き容量不足が明白な場合は開始前に拒否する。

途中でDisk Fullになった場合はFAILEDとし、Current Dataへ影響させない。

---

# 11.25 Backup Verification

最低限：

### Database

- File存在
- Size
- SHA-256
- SQLite Integrity Check
- Schema Version取得

### Artifact

- File存在
- Size
- SHA-256

### Package

- Manifest Parse
- Backup ID一致
- Path安全性
- Expected File Count

Verification結果を保存する。

---

# 11.26 Verification Level

将来、Backup数・容量が増えた場合：

```text
QUICK
FULL
```

を分けることができる。

MVPでは原則FULL Verificationを行う。

個人利用でBackup速度より復旧可能性を優先する。

---

# 11.27 Restore前検証

Restore開始前：

1. Manifest存在
2. Format Version対応
3. Application Version互換性
4. Schema Version互換性
5. Database Hash
6. Database Integrity
7. Artifact File Count
8. Artifact Hash
9. Path Traversal不存在
10. 必要Disk Space

を確認する。

---

# 11.28 Version Compatibility

Restore可能性を以下のように判定する。

```text
Backup Format Version
        │
        ├─ Supported → Continue
        └─ Unsupported → Reject

Schema Version
        │
        ├─ Same → Restore
        ├─ Older + Migration Supported → Restore + Migrate
        └─ Newer / Unsupported → Reject
```

Application Version文字列だけで単純判定しない。

---

# 11.29 Pre-Restore Emergency Backup

Restore直前に現在状態のEmergency Backupを作成する。

```text
Current State
     │
     ▼
Emergency Backup
     │
     ▼
Verify
     │
     ▼
Restore開始
```

Emergency Backup作成に失敗した場合、標準UIからのRestoreは原則中止する。

Owner向け高度Recovery Modeを将来設ける場合は別仕様とする。

---

# 11.30 Restore処理

推奨：

```text
Backup Package
      │
      ▼
Validate
      │
      ▼
Extract / Copy to Restore Working Area
      │
      ▼
Database Integrity Check
      │
      ▼
Artifact Verification
      │
      ▼
Compatibility Migration if required
      │
      ▼
Final Integrity Check
      │
      ▼
Close Current Database
      │
      ▼
Controlled Switch
      │
      ▼
Open Restored Database
      │
      ▼
Post-Restore Check
```

現在のData Directoryへ最初から直接展開しない。

---

# 11.31 Restore Atomicity

完全なFilesystem Transactionは一般に利用できないため、「可能な限り切替点を小さくする」設計とする。

例：

```text
data/
data.restore-working/
data.pre-restore/
```

検証完了後にDirectory Rename等を利用して切り替える。

Windows上のFile Lock等を考慮し、必要ならApplication RestartをRestore手順へ含める。

---

# 11.32 Restore失敗

Restore失敗時：

- 現在Dataを保持
- Working Dataを正常Dataとして扱わない
- Errorを記録
- Emergency Backupを削除しない
- Ownerへ復旧手段を表示

切替後の起動検証に失敗した場合は、pre-restore状態へRollbackできる構造を目標とする。

---

# 11.33 Post-Restore Check

Restore後：

- Database Open
- Integrity Check
- Schema Version
- Artifact Root
- Artifact存在
- Project Count取得
- Critical Settings読込

を確認する。

成功後にRestore Completedとする。

---

# 11.34 Migrationとの連携

Database Migration前はBackupを必須とする。

```text
App Update
   │
   ▼
Schema Migration Required?
   │
   ├─ No → Start
   │
   └─ Yes
        │
        ▼
   Pre-Migration Backup
        │
        ▼
      Verify
        │
        ▼
     Migration
```

Backup失敗時に自動Migrationを強行しない。

---

# 11.35 Migration失敗

Migration失敗時：

- 旧Databaseを保持
- Pre-Migration Backupを保持
- Schema Versionを成功扱いしない
- Error Logを保存
- UIまたはRecovery Screenへ誘導

Migration途中のDBを通常運用へ戻さない。

---

# 11.36 Artifact VersionとBackup

Artifact VersionはImmutableを基本とする。

そのためBackup時：

```text
v001
v002
v003
```

をそのまま保存できる。

同一Version Fileを上書きしないため、Backup中の競合を減らせる。

---

# 11.37 Missing Artifact

Databaseが参照するArtifact Fileが存在しない場合：

```text
Backup Verification = FAILED
```

または不完全Backupとして明示する。

標準の正常Backupとして扱わない。

原因をDiagnosticsへ表示する。

---

# 11.38 Orphan Artifact

File System上に存在するがDatabaseから参照されないArtifactを検出した場合：

- Backupへ無条件に含めない
- Diagnosticsへ報告
- 自動削除しない

Repair Toolは将来機能とする。

---

# 11.39 Backup Naming

人間が識別しやすいFile名を使用する。

例：

```text
ai-project-os_backup_2026-09-24_210530_bkp-xxxx.zip
```

ただしRestore時はFile名ではなくManifestを正とする。

---

# 11.40 Manual Backup UI

Settings > Backup：

```text
Backup

Last successful backup
2026-09-24 20:30

Backup location
D:\AIProjectOS\Backups

[Create Backup Now]

────────────────────────────

Recent Backups

2026-09-24 20:30   VERIFIED   1.2 GB
2026-09-23 21:02   VERIFIED   1.1 GB
2026-09-22 20:51   FAILED     -
```

---

# 11.41 Restore UI

```text
Restore Backup

Backup:
2026-09-23 21:02

Application Version:
0.1.0

Schema Version:
1

Verification:
PASSED

Projects:
12

Artifacts:
184

────────────────────────────

Restoring replaces the current application data.

A recovery backup of the current state will be
created before restore.

[Cancel]                         [Continue]
```

最終確認を経て実行する。

---

# 11.42 Progress UI

Backup / Restoreは進捗を表示する。

例：

```text
Creating backup...

Database snapshot        ✓
Database verification    ✓
Artifacts                143 / 184
Manifest                  Waiting
Final verification        Waiting
```

Progress値を正確に取得できない処理で偽の百分率を表示しない。

---

# 11.43 Cancellation

Backup：

- 安全な段階でCancel可能
- Temporary BackupをCleanup
- 完成済みBackupへ影響しない

Restore：

切替開始後の任意Cancelは危険なため制限する。

Restore UIでは「いつでもキャンセル可能」と表示しない。

---

# 11.44 Background Job

BackupはBackground Jobとして実行可能にする。

ただしApplication終了時：

- Backup処理中であることを通知
- 安全に中断可能なら中断
- 不可能なら完了待ちまたは明示選択

を検討する。

Restoreは通常操作から分離し、排他的に実行する。

---

# 11.45 Concurrent Operation

Backup中：

- 通常READ：許可
- 通常WRITE：SQLite Snapshot方式により原則許可可能
- Artifact確定処理：整合性ルールに従う

Restore中：

- WRITE禁止
- MCP WRITE禁止
- Approval実行禁止
- Backup開始禁止

Maintenance / Recovery Stateとして扱う。

---

# 11.46 MCPとBackup

MCPから直接Restoreさせない。

MVP：

```text
AI
 ├─ Backup状態READ      将来検討
 ├─ Backup作成Request   将来検討
 └─ Restore             禁止
```

RestoreはOwner UIからの明示操作とする。

---

# 11.47 BackupとActivity

Backup / Restore EventをActivityまたはSystem Logへ記録する。

例：

```text
BACKUP_CREATED
BACKUP_FAILED
BACKUP_VERIFIED
RESTORE_STARTED
RESTORE_COMPLETED
RESTORE_FAILED
MIGRATION_BACKUP_CREATED
```

ただしBackup Package内部の全File Path等をActivityへ大量保存しない。

---

# 11.48 Recovery Mode

通常起動できない場合に備え、将来的に簡易Recovery Modeを検討する。

候補機能：

- Backup一覧
- Backup検証
- Restore
- Data Directory表示
- Log表示
- Integrity Check

Project編集やMCPは無効化する。

MVP初期ではCLI Recovery Commandでもよい。

---

# 11.49 Disaster Recovery

想定ケース：

### Case A: SQLite破損

```text
起動失敗
→ Integrity Check
→ Backup選択
→ Restore
```

### Case B: Artifact一部消失

```text
Diagnostics
→ Missing Artifact検出
→ Backup検証
→ Restore
```

### Case C: Update後Migration失敗

```text
Migration停止
→ Pre-Migration Backup保持
→ 旧Version / Recovery
```

### Case D: PC故障

```text
新PC
→ AI Project OS導入
→ NAS / External Backup取得
→ Restore
```

このCase Dが成立するよう、Backup Package単体で復旧に必要な情報を保持する。

---

# 11.50 3-2-1 Backupとの関係

AI Project OS自身は完全な3-2-1 Backup Systemを自動構築しない。

ただし重要データでは一般に：

```text
3 copies
2 different media
1 off-site copy
```

という考え方がある。

本アプリでは少なくとも：

```text
Current Local Data
+
Local / External Backup
+
NAS等の別保存先
```

へ拡張可能な設計にする。

Cloud BackupはMVP対象外。

---

# 11.51 MVP実装範囲

必須：

- Manual Full Backup
- SQLite Snapshot
- Artifact Backup
- Manifest
- SHA-256
- Full Verification
- Temporary Working Directory
- Atomic / Controlled Finalization
- Backup一覧
- Pre-Migration Backup
- Restore前検証
- Emergency Backup
- Controlled Restore
- Restore後Integrity Check
- Failure Logging

実装候補：

- NAS Backup Root
- Daily Automatic Backup
- Retention
- Progress UI

後回し：

- Incremental Backup
- Deduplication
- Cloud Backup
- Encryption
- Project単位Export / Import
- Remote Backup API
- MCP Restore
- GUI Recovery Environment

---

# 11.52 Test

最低限以下を検証する。

1. 稼働中Databaseから整合したBackupを作成できる。
2. WAL利用中でも正常Snapshotを作成できる。
3. Backup DatabaseのIntegrity Checkが通る。
4. Artifact Countが一致する。
5. Artifact Hash不一致を検出できる。
6. Missing Artifactを検出できる。
7. Disk Full時にCurrent Dataが破損しない。
8. NAS切断時にCurrent Dataが破損しない。
9. Backup途中Cancelで不完全Packageが正常扱いされない。
10. Unsupported Format Versionを拒否する。
11. Newer Unsupported Schemaを拒否する。
12. Restore前Emergency Backupを作成する。
13. Emergency Backup失敗時に標準Restoreを開始しない。
14. Restore Working Area検証失敗時にCurrent Dataを維持する。
15. Restore後Database Integrity Checkが通る。
16. Restore後Artifact Hashが一致する。
17. Migration前Backup失敗時にMigrationを開始しない。
18. Migration失敗時に旧状態へ戻せる。
19. Restore中にMCP WRITEを拒否する。
20. Backup Package単体から新環境へ復旧できる。

---

# 11.53 数値・制限値

以下は現時点では固定しない。

- Backup最大容量
- Artifact最大総容量
- Retention件数
- Daily Backup時刻
- NAS Retry回数
- Backup Timeout

実装Benchmarkおよび実データ量を確認して決定する。

根拠なく固定値を仕様化しない。

---

# 11.54 次章への引き継ぎ

# 11.55 Phase 9 Work Session Backup Contract

`work_sessions`、`work_session_context_items`、`work_session_entity_changes`はSQLite全体Snapshotに自然に含める。Manifestの`schema_version`はAlembic Headを表し、既存BackupはWorking DBへRestore後にMigrationしてからPhase 9 Schema Integrityを検証する。

検証項目は、Work Session Status / completed_at整合性、Handoff JSON Schema Versionと64 KiB上限、Resume PointのEntity存在・Archive・Project Boundary、Context Relation、Entity ChangeとActivity Relation、Foreign Key Integrityとする。別Project参照はRestore後もApplication Boundaryで拒否する。

Phase 8.8で未完了のGeneral Launcher Upgrade Pre-Migration Backupは、Phase 13.1でMigration前Backup、Backup Verification、Migration Failure Recoveryを実装・検証する。Phase 9のSession追加はこの未完了項目を前倒しで実装しない。

12 Packaging / Distribution設計では、ローカルWeb ApplicationをWindows上で扱いやすくするため、以下を具体化する。

- Python Runtime
- FastAPI Server
- Frontend Build
- EXE化
- PyInstaller等の候補
- Data Directory
- Portable / Installed方式
- Single Instance
- Browser Auto Open
- Startup / Shutdown
- Versioning
- Database Migration
- Update方式
- Release Package
- GitHub Releases

目標は、Ownerが開発環境を起動せず、

```text
AIProjectOS.exe
```

から利用できる状態とする。
