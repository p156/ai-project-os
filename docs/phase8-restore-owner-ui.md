# Phase 8 Step 5のOwner Restore

Backup Detailの「Validate for Restore」からReviewへ進む。
Validation APIはStep 3を再利用し、検証した専用コピーの情報とHashに結び付いたReview Tokenを返す。
TokenはProcess内の最大128件、600秒の一時状態であり、URLやStorageへ保存しない。

## Reviewと明示同意

ReviewはBackup ID、作成日時、Status、Size、Format、Application Version、Schema、Validation、Migration要否、DBとArtifact検証、件数、総容量、Working容量概算を表示する。
実行時の容量GateにはEmergency Backupと安全余裕も含める。
現在データの置換、Emergency Backupの作成、処理中の通常操作停止、再起動の必要性を警告する。
VALIDまたはVALID_REQUIRES_MIGRATIONで、Ownerが置換への同意をチェックした場合だけ実行Buttonを有効にする。
INVALIDに実行Buttonはない。
0005の場合はWorking DB限定Migrationを明示する。

Restore Requestは厳密なBooleanのconfirmed=trueとBackend発行のreview_tokenだけを送る。
Tokenは成功、Busy、失敗を含めて一回の試行で消費する。
期限切れ、使用済み、他Backupへの転用はREVIEW_EXPIREDとして拒否する。
APIは独立した「使用済み」Codeを返さないため、UIも期限切れまたは使用済みとして案内する。
Coreの初回Validationと専用コピー再Validationを維持し、そのコピーのSHA-256をReview時と比較する。
改変はBACKUP_CHANGEDまたはINVALID_BACKUPで拒否する。

Cancel、画面移動、期限切れ、実行開始でFrontendの確認状態を破棄する。
Cancel用のBackend失効APIは追加せず、未消費Tokenは期限までにBackend側で破棄される。
Browser Backで古い確認状態は復元しない。

## 処理中と結果

実行中はRestoringと表示し、割合を捏造しない。
SidebarとTopbarをinertにし、Action、Routing、編集Dialog、Project変更、検索の入口を停止する。
Frontendの停止は誤操作防止であり、BackendのOperation Lock、Maintenance、Drain、GenerationがIntegrity Boundaryである。

成功は専用Blocking画面にCOMPLETED、Emergency Backup IDs、Request IDと再起動手順を表示する。
Emergency Packageは通常一覧に混ぜず、既存backups/emergencyに保持する。
安全な自動Restart APIがないため、再起動Buttonは追加しない。
終了して再起動し、Launcherが開いた新しい画面のSessionで利用を再開する。

通常失敗では固定Codeに対応した案内とRequest IDを表示し、新しいValidationへ戻せる。
restart_requiredなら成功か失敗かにかかわらず通常画面を解放しない。
manual_recovery_requiredならRecovery完了前に使用しないよう案内する。
通信途絶や読み取れない結果は成否不明としてBlockingし、安易な再実行を許可しない。
再読み込みでMaintenanceのCONFLICTが返る場合、応答だけではMarker種別を識別できないためRecovery案内へ保守的に停止する。
起動時の安全判定はStep 4 Launcherのまま維持する。

## 表示と検証

Metadataはescapeして表示し、Restoreの例外本文は表示せず固定Codeに変換する。
未知CodeはRESTORE_FAILED、不正なValidation CodeはINVALID_PACKAGEとして表示する。
ReviewとBlocking画面をFocus可能にし、CheckboxとButtonはNative Keyboard操作を維持する。
既存の書体、配色、Focus outline、Responsiveを再利用し、長いIDは折り返す。

Frontend TestはNode.jsとjsdomの開発専用依存を使用する。
Browserで利用するStatic HTML / CSS / Vanilla JavaScriptに新しいFrameworkや実行時依存は追加しない。
初回はfrontendでnpm ciを実行し、npm testでDOM / Event Testを実行する。
pytestにも同じTestの実行を含める。

MCP、Approval Domain、Migration 0007、NAS、Import、Retentionは変更しない。
Application Log監査を維持し、Project Scopeを偽装したActivityは追加しない。
Step 6で250 MiB実測、6地点のProcess強制終了、実Launcher再起動を含む最終Browser Acceptanceを実施した。
実電源断の耐久性までは保証しない。
最終結果と再現手順は[Phase 8 Final Gate](phase8-backup-restore.md)を参照。
