# Phase 8 Step 3 — Restore Validation

`RestoreValidationService(validation_root).validate(package)` はCurrent Dataのパスを受け取らない。
Archive全体を展開せず、専用Temporary Directoryへ固定名のSnapshot DBだけを書き出す。
SQLiteはread-only / immutable / query-onlyで開き、trusted_schemaを無効化する。
DBは検証後に削除し、ArtifactはZIPから1 MiB単位で読み、SHA-256とSizeを検証する。
成功・失敗ともCurrent DB / Artifactへの接続・書き込み・Migration・切り替えは行わない。

## Format / Manifest

Format Version 1、ZIP Storeのみ許可する（ZIP64も対応）。
Required Entryは`manifest.json`、`database.sqlite3`、Manifest内の全Artifact。
Directory Entry、Unknown Entry、Orphan Artifactは拒否する。
ManifestはJSON重複Key、必須Field欠落、不正Type、Unknown Fieldを拒否する。
Backup ID、Timezone付きCreated At、DB Hash、Artifact ID / Version / Path / Size / Hashを検証する。

Step 1には全VersionがDBに存在するのに現行VersionしかZIPに入らない不整合があった。
Step 3でBackup側を全Artifact Versionコピーへ修正した。
Archive Pathの構造は従来どおり`artifacts/<artifact_id>/<version>/<file_name>`。
Manifestへ`application_version`、`database_size`、`artifact_total_size`を追加した。
Format Version / 既存Field / ZIP Storeは変更していない。
旧Packageで追加Fieldがない場合はApplication Versionを不明とし、Schema Graphで互換性を判定する。
DB SizeとArtifact Total SizeはArchive実データから算出する。
旧PackageにDBが参照する過去Versionが欠ける場合はINVALIDとする。
SHA-256はIntegrity Checkであり、作成者の認証や安全な内容の証明にはならない。

## Archive Security / Limits

PathはWindows semanticsで検査する。Traversal、POSIX / Windows Root、Drive、UNC、Backslash、
ADS、Reserved Device Name、末尾Dot / Space、Control Character、Percent Encodingを拒否する。
NameはNFC + casefoldで衝突検査し、重複Entryを拒否する。
Regular Fileのみ許可し、Symlink / Device / DOS Reparse Entryを拒否する。
ZIPには標準Hardlink形式がないため、Unix linkage等の非標準Extra Fieldを拒否する。
許可するExtra FieldはZIP64、Timestamp、NTFS Metadataのみ。
任意Entry NameによるFilesystemへの展開は行わない。

| Resource | Limit |
|---|---:|
| Manifest | 8 MiB |
| Entry Count | 10,000 |
| Total Expanded Size | 20 GiB |
| Individual Entry / DB | 2 GiB |
| Individual Artifact | 250 MiB |
| Expanded / Compressed Ratio | 2 |
| ZIP Central Directory | 16 MiB |
| SQLite validation work | 10 seconds (progress handler) |

値は`ValidationLimits`へ集約する。ZIP Central Directory読込前にEOCD / ZIP64件数・Sizeを検査する。
Stream中もSizeを検証し、CRCはZIP reader、SHA-256はApplicationで検証する。

## Compatibility / Database / Artifacts

SchemaはLauncherと同じAlembic config / migration directoryからRevision Graphを取得する。
Current head `0006`はVALID、Canonical Artifact形式の成立する祖先`0005`は
VALID_REQUIRES_MIGRATION。`0004`以前、Unknown、Newer / Divergent Revisionは拒否する。
Revisionの文字列大小比較、部分ID、symbolic headは使わない。
Application Versionが記録されている場合は数値成分で比較し、新しいApplication由来を拒否する。

DBはSize / SHA-256、SQLite open、integrity_check、foreign_key_check、実Alembic Revisionを照合する。
Manifest / Snapshot DB artifact_versions / Archiveの全VersionのID・Path・Version・Size・Hashを照合する。
Artifact Count / Total Sizeを再算出し、current_versionの存在とArtifact親参照も確認する。

## Result / Integration

Resultは`ValidationResult`：status、backup_id、format_version、schema_version、
requires_migration、database_valid、artifacts_valid、artifact_count、artifact_total_size、
total_size、validation_space_required、restore_space_required、errors。
StatusはVALID / VALID_REQUIRES_MIGRATION / INVALID。errorsには固定Codeのみを返す。
File Pathや例外文字列は返さない。不正Packageは保守的にINVALIDとする。
必要容量はDBの検証コピーと将来Working AreaのDB + Artifact分。Emergency Backup容量は未算入。
空き容量判定はStep 4 Coreの初期準備とCritical SectionでGate化している。

Step 3単体ではAPI / UIの入口を追加せず、Step 5のOwner API / UIが本Serviceを再利用する。
MCPにはBackup / Restoreの入口を追加しない。
Step 2のPASSED表示はBackup作成時のVerificationであり、本ServiceのRestore可否を意味しない。
Step 4はEmergency Backup → Working Area → 検証 → 必要なMigration → Controlled Switch → restart。
検証結果だけで後続の実行時検証を省略せず、切り替え直前にPackageを再検証する。
