# AI Project OS — Implementation TODO

## 作業ボードのデザインと検証版

- [x] Owner確認済みのデザインを確定。ホームに最終目標、進捗、次の一手、承認待ちの「確認が必要」を表示する。
- [x] 作業コピーで4列のカンバン、小目標の手入力と確認後の一括登録、カード別の資料選択、回答と成果物の保存を実装した。
- [x] カンバンの作業カードを別の列へドラッグして状態を更新できる。「待ち・詰まり」は理由を確認してから保存する。
- [x] カンバンとタスク一覧・編集の状態名を揃えた。取消済みはカンバンの下から確認でき、進捗の件数から除く。
- [x] Chromeでカードのドラッグから保存までを隔離データで確認した。ドラッグ操作と保存処理を分け、起動時と画面ファイルのURLに内容に応じた版を付けた。画面テスト150件と関連テスト88件がPASS。
- [x] 「待ち・詰まり」の説明と理由欄の表示を揃えた。初回の移動と前回の理由がある場合を分け、入力した理由が保存後にカンバンのカードへ出ることを検証した。
- [x] カンバンから開くカード詳細を整理した。対象カードと関連資料だけを読み込み、サイドバーに重複していた作成ボタンと使われていないタスク編集処理を削除した。
- [x] Owner確認用のWindows検証版は `AIProjectOS.exe` を直接起動し、これまでの試用データを使う。画面テスト150件と関連テスト93件がPASS。
- [x] カードからプロジェクトに登録済みの資料フォルダを開く処理を追加した。隔離データでフォルダの選択を検証し、Windows検証版をビルドした。
- [x] フロントエンド150件、バックエンド1,280件の全体テストがPASS。隔離データで小目標の一括登録と失敗時の取り消し、カードへの回答と添付ファイルの保存を確認した。
- [x] Owner確認用EXEを直接起動し、隔離データで待ち理由、回答、添付ファイルの保存とカード単位の取得を確認した。専用Chromeでドラッグ後にカード詳細が開くことを確認した。
- [x] プロジェクトに「削除」を追加した。対象件数と名前を確認してから、関連レコードとアプリ管理下の資料・成果物を削除する。登録した原本と既存バックアップは保持する。画面テスト150件と削除・復旧の関連テスト52件がPASS。
- [ ] Ownerが確認用EXEを開き、普段の作業に沿ってホーム、カンバン、カードの導線を確認する。
- [ ] 既存カードを親にして小目標を細分化する導線を作業ボードに追加する。

## 統合開発の進捗と残件（2026-11-17、作業コピー）

この節は基準main `0a79cc90f625ed3b11ad7c988cf1b6390ce0f84c` に対するローカル変更と検証の記録である。
GitHub mainへの統合とOwnerの正式完了承認は保留中。

| 工程 | 作業コピーで確認済み | 次に残る作業 |
|---|---|---|
| Phase 13前半 | Phase 10を基準にEXEのMigration同梱、初回起動、二重起動時の認証付き再表示、Tray Open、終了とデータ保持を検証。Codexのローカルstdioから合成ProjectのContextを取得 | 実タスクトレイのExit操作と実ブラウザー描画。Phase 11・12を含む配布物で再検証 |
| Phase 11 | 登録、再読込、解除、MCPの資料選択、別Projectの分離と原本不変を隔離データで確認。Schema 0010時点でバックエンド全体1,268件PASS | Ownerの正式判断と最新EXEへの統合 |
| Phase 12 | 最終試行と成功の区別、出所、変更、参照不能、取得失敗、古さの扱いを実装。Schema 0011の関連バックエンド80件、フロントエンド全体149件PASS | Schema 0011での全体回帰、最新EXEでの確認とOwnerの正式判断 |

現在の実装順序は Phase 13前半 → Phase 11 → Phase 12 → Phase 13後半 → Owner総合評価。
詳細チェックリストの確認単位には配布物とOwner実機での試験も含まれる。
Phase 10の正式完了と例外は[正式完了記録](phase10-complete.md)を参照する。

### 更新前Backupと安全停止（2026-11-17、作業コピー）

Launcherに更新前Backup、Backup検証、更新中の書込み停止、Migration後の整合性検査と異常時の起動停止を追加した。
隔離データで 0009／0010 → 0011、準備失敗時の旧Schema保持、Migration／整合性検査失敗後の再起動拒否、新規DB作成、未知Schemaの拒否を確認した。
更新専用9件PASS。Restore CoreとMarkdown統合も含む関連回帰は46件PASS（0009の追加ケース前に実施）。
当時の作業コピーからビルドして展開したWindows x64検証用ZIPで、0009 → 0011の更新、0010の書込み禁止によるMigration失敗と再起動拒否、記録済みBackupを使った別隔離環境へのRestoreと再起動を確認した。
検証用ZIPの同梱MCPから復元済みProjectのMarkdownと取得状態を確認した。
実Owner Dataへの切替、開発環境のないWindowsでの試験、ChatGPTとCodex双方の最新Package総合試験、Owner評価は後半Gateに残す。

### Phase 13後半の残件

- [ ] 更新前に既存Schemaを判定し、検証済みBackupを確保してからMigrationする。失敗時の停止、書込み制御、整合性検査、旧PackageとBackupからの復旧を検証する。
- [ ] Phase 11・12を含むWindows ZIPとSHA-256、起動・終了・手動更新・復旧手順を用意する。開発環境のないWindowsで動作を確認する。
- [ ] 最新PackageでCodexとChatGPTそれぞれの読み取り、許可された書込み、Approval、再接続と作業再開を検証する。ChatGPTはSecure MCP Tunnel候補の利用権限と接続条件を確認する。
- [ ] 最新Packageで保存、旧Schemaからの更新、Backup／Restoreと失敗時の挙動を総合検証する。Markdown原本の再接続手順を用意する。
- [ ] Owner総合評価を行い、残る不具合と軽微なUI改善を整理して正式承認を記録する。

## 目標設計と作業ボードの改修（2026-11-19）

- [ ] 目標の対話設計、カンバン、カード内の依頼と結果保存を画面案で確認する。
- [ ] Ownerの画面確認後、目標案の一括登録、資料選択、送信前プレビュー、結果保存を実装する。
- [ ] ゲーム制作の例で一連の操作を検証する。

詳細は[目標設計と作業ボードの設計](15_goal-workboard.md)。以下に従来の検証結果を記録する。

## 統合開発の進捗と残件（2026-11-17）

この節は基準main `0a79cc90f625ed3b11ad7c988cf1b6390ce0f84c` に対するローカル変更と検証の記録である。
実装コードのGitHub mainへの統合とOwnerの正式完了承認は保留中。

| 工程 | 作業コピーで確認済み | 次に残る作業 |
|---|---|---|
| Phase 13前半 | Phase 10を基準にEXEのMigration同梱、初回起動、二重起動時の認証付き再表示、Tray Open、終了とデータ保持を検証。Codexのローカルstdioから合成ProjectのContextを取得 | 実タスクトレイのExit操作と実ブラウザー描画。Phase 11・12を含む配布物で再検証 |
| Phase 11 | 登録、再読込、解除、MCPの資料選択、別Projectの分離と原本不変を隔離データで確認。Schema 0010時点でバックエンド全体1,268件PASS | Ownerの正式判断と最新EXEへの統合 |
| Phase 12 | 最終試行と成功の区別、出所、変更、参照不能、取得失敗、古さの扱いを実装。Schema 0011の関連バックエンド80件、フロントエンド全体149件PASS | Schema 0011での全体回帰、最新EXEでの確認とOwnerの正式判断 |

現在の実装順序は Phase 13前半 → Phase 11 → Phase 12 → Phase 13後半 → Owner総合評価。
詳細チェックリストの確認単位には配布物とOwner実機での試験も含まれる。
Phase 10の正式完了と例外は[正式完了記録](phase10-complete.md)を参照する。

### 更新前Backupと安全停止（2026-11-17、作業コピー）

Launcherに更新前Backup、Backup検証、更新中の書込み停止、Migration後の整合性検査と異常時の起動停止を追加した。
隔離データで 0009／0010 → 0011、準備失敗時の旧Schema保持、Migration／整合性検査失敗後の再起動拒否、新規DB作成、未知Schemaの拒否を確認した。
更新専用9件PASS。Restore CoreとMarkdown統合も含む関連回帰は46件PASS（0009の追加ケース前に実施）。
実装コードは作業コピーのみ。展開したWindows x64検証用ZIPで、0009 → 0011の更新、0010の書込み禁止によるMigration失敗と再起動拒否、記録済みBackupを使った別隔離環境へのRestoreと再起動を確認した。
検証用ZIPの同梱MCPから復元済みProjectのMarkdownと取得状態を確認した。
同じ検証用ZIPと合成データでCodex実ClientからMarkdown／Overviewを取得し、Task作成、Decisionの承認申請、認証済みアプリでの承認、接続し直した後のResumeと確定済みDecisionの取得を確認した。
Schema 0011と更新保護を含むバックエンド全体1,279件、フロントエンド全体149件PASS。
ChatGPTのカスタムMCP接続フォームとトンネルID欄を確認した。トンネル設定、対象ワークスペースの権限、読み書きの実呼び出しは未確認。
実Owner Dataへの切替、開発環境のないWindowsでの試験、実タスクトレイからのExit、ChatGPT実接続、Owner評価は後半Gateに残す。

### 今回の完了条件から外す項目（Owner判断、2026-11-17）

- ChatGPTのMCP実接続とChatGPT側の読み書き・再接続の試験。
- 開発環境のないWindowsでの配布物試験。この環境で予定していた実タスクトレイのExit操作も未検証として残す。

上記は今回の完了判定の対象外とする。以下の旧チェックリストと実装計画にある該当条件には、この判断を適用する。
確認済みのCodex実接続、Windows検証用ZIPでの起動・再起動、更新前Backup、安全停止、別の隔離環境への復元を今回の検証結果とする。
実装コードのmainへの統合とOwner総合評価は別工程として残す。

### Phase 13後半の残件

- [ ] 更新前に既存Schemaを判定し、検証済みBackupを確保してからMigrationする。失敗時の停止、書込み制御、整合性検査、旧PackageとBackupからの復旧を検証する。
- [ ] Phase 11・12を含むWindows ZIPとSHA-256、起動・終了・手動更新・復旧手順を用意する。開発環境のないWindowsで動作を確認する。
- [ ] 最新PackageでCodexとChatGPTそれぞれの読み取り、許可された書込み、Approval、再接続と作業再開を検証する。ChatGPTはSecure MCP Tunnel候補の利用権限と接続条件を確認する。
- [ ] 最新Packageで保存、旧Schemaからの更新、Backup／Restoreと失敗時の挙動を総合検証する。Markdown原本の再接続手順を用意する。
- [ ] Owner総合評価を行い、残る不具合と軽微なUI改善を整理して正式承認を記録する。

## 現行方針と実装状態（2026-10-31）

Owner承認済みの目的は、Phase 10完成版を土台に、ChatGPT/CodexとのMCP連携を含む個人用Windowsアプリケーションを早期実用化することである。
Phase 11と12は最小構成に縮小し、Phase 13の起動、終了、接続、保存、更新と復旧を優先する。
本改訂は計画の更新であり、新機能の実装完了や公開、Deploy、実Owner Data／Backup変更を意味しない。

Phase 10は **COMPLETE（2026-10-28、Owner例外承認付き）**。
[正式完了記録](phase10-complete.md)を正とし、7DのFAIL／EXCEPTION_ACCEPTED、有人NOT VERIFIED、S3-16と既知の留保を保持する。
本書の過去日付の未完了表示、Git未承認表示と試験チェックは当時の履歴であり、現在のPhase全体の状態とは区別する。

### mainとの照合

確認基準はmain `4ca99fcd36670cd276d2ac255077db7a5e88b86f`（製品検証SHAは正式完了記録参照）。
以下はコードと既存記録の静的照合であり、今回の実機再試験結果ではない。

| 対象 | 実装済みの基盤 | 未実装または今回未検証の範囲 |
|---|---|---|
| Project Context | 内部FTS5検索、Context Packageの件数／文字数上限、選択理由、hash（`backend/app/application/search.py`） | Local Markdown Sourceの登録、再読込、外部取得状態管理 |
| MCP | stdioの23 Tool、Overview／Resume／Work Session、Approval境界（`backend/app/mcp/server.py`） | 最新Windows PackageからChatGPTとCodexそれぞれへの実接続。過去のClaude Desktop接続やstdio試験で代替しない |
| Windows起動と保存 | Launcher、Single Instance、Browser、Tray、Shutdown、User Data分離、PyInstaller定義（`backend/app/launcher.py`、`backend/app/paths.py`、`packaging/pyinstaller/`） | Phase 10完成版を同梱した配布物とClean Windowsでの総合検証。Phase 0 Spikeの成立だけでは完了しない |
| Backup／Restore | 検証、Emergency Backup、Working DB Migration、切替と復旧ゲート（`backend/app/application/restore.py`） | 一般Launcher更新時の検証済みPre-Migration Backup。`upgrade_database()`は現在直接Migrationする |
| 情報品質 | 内部検索の更新日時、rankingと選択理由 | 外部情報源の最終取得成功、失敗、古さの基本表示。CH-01の高度な品質判定は延期 |

`docs/14_external-context.md`は将来構想として参照する。
同書の検索統合やCloud Providerは今回の必須範囲を拡大しない。
`packaging/README.md`のPhase 0時点の未確認表示も最新Packageの保証には用いない。
今回の変更はREADME、TODO、本実装計画の3文書に限定し、詳細設計の実装時更新は各Phaseに含める。

## 最新Owner承認：Phase 10正式COMPLETE（2026-10-28）

[Phase 10正式完了記録](phase10-complete.md)を現在状態の正とする。
Owner本人の実用性評価に基づく正式承認と、完了記録のcommitおよびGitHub origin/mainへの通常pushを承認済み。
7Dの30秒評価FAIL／EXCEPTION_ACCEPTED、有人未検証、既知の留保は原記録のまま保持する。
以下の未完了、判断待ち、Git未承認表示は保存当時の履歴であり、全P10項目を通常PASSへ変更しない。
公開、Deploy、実Owner Data／Backup変更、環境削除は未承認。

## 最新Owner承認：Phase 10 Step 6 COMPLETE（2026-10-25）

Ownerの直接承認によりStep 6全体をCOMPLETEとする。S6-01〜S6-10は全件PASS。
[Step 6完了承認記録](phase10-step6-complete.md)を現在状態の正とする。
以降のStep 5承認時点の「Step 6未着手・実装未承認」「S6 NOT TESTED」やGit未承認表示は当時の履歴として保持する。
Step 6-1 GateおよびE2E JSONの固定scope/step6_3 NOT TESTEDも保存時点の証拠であり、書き換えない。
今回の承認は完了記録更新とStep 6差分のcommit・GitHub mainへの安全な統合/pushを含む。統合結果は別途実行証跡で確認する。
Phase 10全体は未完了。Step 7/P10-01〜P10-10と新30秒評価は未着手・NOT TESTED、Deployは禁止。
S3-16の過去FAIL＋EXCEPTION_ACCEPTED、元の案内なし30秒条件NOT_VERIFIEDを維持し、Step 7へ転用しない。

## 最新Owner承認：Phase 10 Step 5 COMPLETE（2026-10-24）

OwnerがStep 5全体のCOMPLETEを承認した。Step 5B・5C・5D・5E・5FはCOMPLETE、S5-01〜S5-16は個別にPASS。
本節を現在状態とし、以降の2026-10-22以前の「未着手」「NOT TESTED」「STOP/NO-GO」および許可範囲は当時の履歴として保持する。
設計契約C4-01〜C4-13の変更ではない。

| 最終確認 | 結果 |
|---|---|
| Backend全回帰 | 1,199 PASS、FAIL/ERROR/skip 0（専用7件を含む） |
| Frontend全回帰 | 109 PASS、FAIL/skip 0 |
| Ruff check / format、構文、差分 | PASS（format対象148ファイル） |
| Backup/Restore | Schema 0007・0008・0009 → 0009 PASS。新3項目/revision・既存ID/関連/時刻保持、復元後HTTP/MCP更新、CONFLICT/no-op/Activity原子性を確認 |
| Owner実機 | Edge実200%、409競合・入力保持/比較/上書き防止、Keyboard/Focus PASS。390px/ARIA等は変更のないStep 5Eブラウザー証跡を再利用 |
| 公開境界 | MCP 23 Tool、Session 8 AI Actionを維持 |

警告は504→528件。W01 Alembic 502→526件は専用試験のMigration実行による既存警告24件の増加。W02 websockets 1件、W03 uvicorn 1件は不変。
既存ファイル別件数と警告種別に変化なし。警告を抑制せず、W01〜W03は未修正の独立保守作業として保持する。
旧Clientの閲覧時点からの厳密CASを保証しない残存制約を維持する。
過去の確認ダイアログ早期閉鎖原因は未特定だが、失効処理・回帰試験・Owner実機承認によりStep 5完了の阻害事項とは判定しない。
S3-16の過去FAIL＋EXCEPTION_ACCEPTED、元の30秒達成NOT_VERIFIEDを変更しない。

検証コード基準HEADは4bbc00a36604716a6e99830565978eba8daf5277。既存28ファイル＋Step 5F専用試験1ファイルは最終ハッシュ照合済み。
本記録の承認はGit統合・Deploy・実データMigrationの承認を含まない。隔離DBと合成データのみで検証し、実Owner Dataは操作していない。
Step 6は未着手・実装未承認、S6-01〜S6-10およびStep 7/P10-01〜P10-10はNOT TESTED。Phase 10全体は未完了。

証跡は作業環境内のGit管理外ファイル。cloneを移動する際は別途引継ぎが必要で、今回のcommit候補には含めない。

- [最終監査・S5個別判定](../../../outputs/phase10-step5f/final-audit.json)
- [Backend全回帰](../../../outputs/phase10-step5f/backend-full.log)・[Frontend全回帰](../../../outputs/phase10-step5f/frontend-full.log)
- [最終29ファイルのハッシュ](../../../outputs/phase10-step5f/final-source-hashes.json)・[終了確認](../../../outputs/phase10-step5f/cleanup.json)
- [Step 5Eブラウザー証跡とOwner評価の区別](../../../outputs/phase10-step5f/evidence-provenance.json)。自動記録の200% NOT VERIFIEDは履歴のまま保持し、Owner実機PASS・完了承認を本節で追記した。

- [x] Step 5B〜5F Task最小成熟化とS5-01〜16のOwner完了承認
- [ ] Step 5差分のcommit/push/merge（未承認）
- [ ] Step 6 Top Action（未着手・実装未承認）
- [ ] Step 7全体Gate・新30秒評価（未着手）

## 現行状態：Step 4確定契約とStep 5A（2026-10-22）

Owner GOにより[Step 4契約](phase10-step4-contract.md)と[Step 5〜7計画](phase10-step5-7-plan.md)を文書化した。
[5A基準調査](phase10-step5a-baseline.md)は静的確認であり、5B以降は未着手、S5/S6/P10 Acceptanceは全件NOT TESTED。
GitHub mainの基準はfec53bbf6138266ebe4877a2f40dd2e910bf4f96で、Step 3Gはクローズ/統合済み。
以下の統合待ち、未実装チェック、STOP/NO-GOは各時点の履歴として残す。
Today/Proposed Action Owner Reviewの旧未選択項目は正式Step 3G Matrixで完了を照合済み。
Next Action直接判断まで完了扱いにはしない。

- [x] Step 4契約C4-01〜13とStep 5計画5A〜5F/S5-01〜16のOwner承認
- [x] 今回許可された5文書への反映とStep 5A静的調査
- [ ] Step 5B以降の実装承認、Task最小成熟化
- [ ] Step 6 Top Action専用GETとDashboard表示
- [ ] Step 7全体Gateと新30秒評価P10-01
- [ ] TX-01 Subtask、TX-02 Task間Blocking、NA-01 Next Action直接判断：独立後続バックログ
- [ ] CH-01 Context Health品質判定：Phase 12高度機能から初期実用版後へ延期（現行方針参照）
- [ ] W01〜W03：独立保守作業（未修正）

S3-16は過去FAIL＋EXCEPTION_ACCEPTED、元30秒達成NOT_VERIFIEDを保持する。
旧Clientの閲覧時点からの厳密CASは保証しない残存制約を保持する。
今回の差分は専用branchに未commitで保持し、commit/push/merge、Deploy、Migration実行、実Owner Data操作を行わない。
Phase 10全体は未完了。以下の旧履歴を削除せず、本節を現在の工程管理入口とする。

## Step 3G Owner正式クローズ（2026-10-21・現行）

**CLOSED／OWNER_APPROVED**。Ownerが最終監査GO提案を受けて正式クローズを承認。Acceptanceは **35 PASS／S3-16 過去FAIL＋EXCEPTION_ACCEPTED**、通常PASSへ変更しない。全面日本語化・日時表示修正・Owner UI承認・最終回帰を確定記録した。

[クローズ記録](phase10-step3g-close.md)・[正式Matrix](evidence/phase10-step3g/acceptance-matrix.md)・[警告491件の追跡](phase10-step3g-warnings.md)。Frontend82 PASS、Backend968 PASS、Ruffと実Edge回帰PASS。残存リスクと試験時点はクローズ記録参照。

GitHub main統合のcommit/push/mergeは別途Owner承認待ち。Deploy・実データMigrationは禁止。**Phase 10全体のCOMPLETEは宣言しない。** 過去節のNO-GO・Owner待ちは当時の履歴であり、現行状態は本記録。


## 最終Gate監査時点の記録（クローズ承認前の履歴）

監査提案は **GO（S3-16のOwner例外承認付きでクローズ可能）**。クローズ確定はOwner承認待ち。36項目は35 PASS／S3-16は過去FAIL＋EXCEPTION_ACCEPTED、通常PASSにしない。JP-G01〜05はPASS、JP-G06は日時修正後のOwner UI承認APPROVED。

監査再実行：Frontend82 PASS、Backend全体968 PASS／491 warnings、Ruff check・format PASS。実Edge native32画面／41計測、read・承認/復元E2E PASS。日時後書込とJP-F01取得/Token回帰は既存の最新PASS証拠を照合し、今回再実行と区別した。API/DB/MCP集合/権限境界は承認済み変更範囲を維持。

[監査報告](../../../outputs/step3g-final-audit-20261021/report.md)・[36項目](../../../outputs/step3g-final-audit-20261021/acceptance-matrix.md)・[日本語UI25分類](../../../outputs/step3g-final-audit-20261021/inventory.csv)・[残存英語と理由](../../../outputs/step3g-final-audit-20261021/residual-english.csv)。commit/push/merge・Deploy・実データMigrationを行わず、Phase 10 COMPLETEを宣言しない。


> このファイルは実装作業の進捗管理用チェックリストである。
> 設計上の根拠は `docs/01_overview.md` 〜 `docs/13_implementation-plan.md` を参照する。
>
> 原則：上位Phaseの完了条件を満たしてから次Phaseへ進む。ただし、独立して検証できるテスト・ドキュメント整備は並行してよい。

## 進捗ルール

- [ ] 未着手
- [x] 完了
- 作業途中の項目は、必要に応じて子チェックボックスで進捗を分解する。
- 「実装した」だけでは完了にしない。該当するValidation、Error Handling、Test、Security確認、Documentation更新まで含めて完了とする。
- 設計変更が必要になった場合は、コードだけを変更せず対応する `docs/*.md` も更新する。
- MVP外の機能は、MVP完了まで原則として着手しない。

---

# Phase 0 — Technical Spike

## 目的

本体機能を大量に実装する前に、Windowsローカルアプリとして成立するかを検証する。

## 0.1 Backend最小構成

- [x] `backend/` を作成する
- [x] Python Project設定を作成する
- [x] FastAPIを導入する
- [x] Uvicornを導入する
- [x] 最小Application Entry Pointを作成する
- [x] `GET /health` を実装する
- [x] `{"status":"ok"}` 相当を返せることを確認する — CHK-001で実機確認済み
- [x] 起動・終了時に致命的Errorが発生しないことを確認する — CHK-002で実機確認済み

**完了条件:** ローカルでBackendを起動し、BrowserまたはHTTP ClientからHealth Checkに成功する。

## 0.2 SQLite Spike

- [x] SQLite Databaseを作成する
- [x] Foreign Keysを有効化する
- [x] WAL Modeを検証する — `test_sqlite_foreign_keys_wal_and_persistence` で `PRAGMA journal_mode = wal` を自動検証
- [x] Test Tableを作成する
- [x] Insert / Select / Updateを確認する
- [x] Transaction Commitを確認する
- [x] Transaction Rollbackを確認する
- [x] Application再起動後もDataが保持されることを確認する — DB Connectionを閉じて再接続後の値保持を自動検証

**完了条件:** SQLiteをApplication Dataとして安全に利用できる基本条件が成立する。

## 0.3 Frontend最小構成

- [x] `frontend/` を作成する
- [x] Frontend方式を確定する — MVP/Technical SpikeはStatic HTML/CSS/JavaScriptを採用
- [x] 最小画面を作成する
- [x] Production Build不要のStatic Assets方式を採用する
- [x] Static AssetsをFastAPIから配信する
- [x] `GET /` で画面が表示されることを確認する — HTTP 200確認済み (2026-09-25)
- [x] Release利用時にNode.js Development Serverが不要であることを確認する — Static Assets方式のためDev Server不要

**完了条件:** FastAPI単体からBuild済みWeb UIを表示できる。

## 0.4 Windows User Data Directory

- [x] Windows User Data Directory取得処理を実装する
- [x] `%LOCALAPPDATA%\AIProjectOS` 相当へData Rootを作成する — `ensure_app_paths()` 実装 + CHK-010実機確認済み
- [x] `data/` を作成する
- [x] `artifacts/` を作成する
- [x] `backups/` を作成する
- [x] `logs/` を作成する
- [x] `temp/` を作成する
- [x] `runtime/` を作成する
- [x] Application DirectoryとUser Data Directoryが分離されていることを確認する — User Data Rootを`LOCALAPPDATA`基準で独立管理

## 0.5 Browser Auto Open

- [x] Local Server起動完了を判定する
- [x] Health Check成功後に既定Browserを開く
- [x] 起動前にBrowserが開かないことを確認する（Unit Test実装済み）
- [x] Browser Auto Openを無効化できる余地を残す
- [x] Port変更時も正しいURLを開ける実装を追加する

## 0.6 PyInstaller Spike

- [x] PyInstaller設定を追加する
- [x] One-folder形式のBuild定義を作成する
- [x] FastAPIをPackaging対象に含める
- [x] Frontend Static AssetsをPyInstaller datasへ追加する
- [x] SQLite利用を確認する — WAL / FK / persistence / transaction test実装済み
- [x] User Data Directoryへの書込みを確認する — CHK-010で`%LOCALAPPDATA%\\AIProjectOS`書込み実機確認済み
- [x] Build後のEXEからBrowser UIを表示する — CHK-009/023でEXE起動・Open動作確認済み
- [x] PythonをPATHから除外した隔離環境で配布EXEの起動を確認する — FastAPI起動、Browser UI、`/health` HTTP 200 (2026-09-25)
- [x] Node.jsをPATHから除外した隔離環境で配布EXEの起動を確認する — FastAPI起動、Browser UI、`/health` HTTP 200 (2026-09-25)

## 0.7 Single Instance

- [x] Windows Mutex方式を実装候補として採用する
- [x] 1つ目のInstanceを正常起動する — Launcher/EXE実機起動確認済み
- [x] 2つ目のInstanceを検出する処理を実装する
- [x] 2つ目から既存UIを開けるようにする — Secondary Instanceは既存PortのBrowser URLを開いて終了する
- [x] 2つ目のProcessを起動拒否する処理を実装する
- [x] 異常終了後のStale状態で起動不能にならない構造を確認する — Named MutexはProcess Handle Lifetimeで管理し、release/reacquire Testを追加

## 0.8 System Tray

- [x] Tray Libraryを選定する — pystray + Pillowを採用
- [x] Tray Icon表示処理を実装する
- [x] Open操作を実装する
- [x] Exit操作を実装する
- [x] Browserを閉じてもBackendが継続することを確認する — CHK-021実機確認済み
- [x] PyInstaller版でもTrayが動作することを確認する — CHK-023実機確認済み

## 0.9 MCP Spike

- [x] MCP Python SDKを導入する
- [x] Phase 0実装方式としてstdio Transportを採用する
- [x] 最小MCP Serverを作成する
- [x] `ping` / `get_app_info` Toolを作成する
- [x] AI ClientからToolを呼び出す — Claude Desktop MCPBから`ping` / `get_app_info`成功
- [x] Tool Resultを正常取得する — Claude Desktopで両Tool Result確認済み
- [x] Packaging後のMCP接続方式を検証する — MCPB + bundled `AIProjectOSMCP.exe` + stdioで成功
- [x] Phase 0ではBackendとは別Processのstdio MCP Serverとする

## Phase 0 — 実機確認待ち / 判断待ち

Chat上でコード作成だけでは完了判定できない項目をここへ集約する。

### 実機確認待ち

- [x] **CHK-001** Windows 11でBackendを起動し、`GET /health` がHTTP 200 + `{"status":"ok"}` を返すことを確認する — 2026-09-25確認
- [x] **CHK-002** Backend起動・終了時に致命的Errorが発生しないことを確認する — 2026-09-25確認
- [x] **CHK-003** SQLiteがWAL Modeになることを自動Testで確認する — `PRAGMA journal_mode` が `wal` (2026-09-25)
- [x] **CHK-004** DB Connection再接続後もSQLite Dataが保持されることを自動Testで確認する (2026-09-25)
- [x] **CHK-005** `%LOCALAPPDATA%\\AIProjectOS` 配下へのUser Data Directory作成・分離を実装/Testし、CHK-010で実機書込み確認済み (2026-09-25)
- [x] **CHK-006** Server Ready後にBrowserが自動起動することを確認する — `/health` 200後に`GET /` 200を確認 (2026-09-25)
- [x] **CHK-007** Port変更時のHealth URL / Browser URLを自動Testで確認する — custom port 43127を検証 (2026-09-25)
- [x] **CHK-008** PyInstaller One-folder BuildがWindows 11 x64で成功することを確認する — Build成功・EXE起動確認 (2026-09-25)
- [x] **CHK-009** Build後EXEからFastAPIが起動することを確認する — Uvicorn起動、`/health` HTTP 200確認 (2026-09-25)
- [x] **CHK-010** Build後EXEからUser Data Directoryへ書き込めることを確認する — `%LOCALAPPDATA%\\AIProjectOS` 存在確認 (2026-09-25)
- [x] **CHK-011** PythonをPATHから除外した隔離環境でEXE起動を確認 — FastAPI起動、`/health` 200、Frontend配信成功 (2026-09-25)。完全未導入PCでの最終確認はPhase 13 Clean Environmentで実施する
- [x] **CHK-012** Node.jsをPATHから除外した隔離環境でEXE起動を確認 — FastAPI起動、`/health` 200、Frontend配信成功 (2026-09-25)。完全未導入PCでの最終確認はPhase 13 Clean Environmentで実施する
- [x] **CHK-013** Windows MutexのPrimary/Secondary判定をWindows Testで検証し、Secondaryは既存UIを開いてBackend起動を拒否する実装を追加 (2026-09-25)
- [x] **CHK-014** Named MutexのHandle解放後に同名Mutexを再取得できるWindows Testを追加。MutexはKernel ObjectでProcess終了時にHandleが回収されるため永続Stale Fileを使用しない (2026-09-25)
- [x] **CHK-015** 最新mainで `pytest` を再実行し、Phase 0追加Testを含む全Testが成功することを確認する — **25 passed / 1 warning / 0 failed / 1.89s** (2026-09-25)
- [x] **CHK-016** `GET /` がHTTP 200となり、AI Project OSの最小画面がBrowser表示されることを確認する — HTTP 200確認済み (2026-09-25)
- [x] **CHK-017** `/static/app.js` と `/static/app.css` がHTTP 200で配信されることを確認する — 両方HTTP 200確認済み (2026-09-25)
- [x] **CHK-018** 依存関係更新後に `pytest` を実行し、Tray/MCP Testを含む全Testが成功することを確認する — 19 passed / 0 failed / 0.92s (2026-09-25)
- [x] **CHK-019** `python -m app.launcher` でTray Icon表示・Tooltip・OpenによるBrowser起動を実機確認 (2026-09-25)
- [x] **CHK-020** TrayのExitでUvicornが正常Shutdownすることを実機確認 (2026-09-25)
- [x] **CHK-021** Browser Windowだけ閉じてもBackend/Trayが継続し、Tray Openから再表示できることを実機確認 (2026-09-25)
- [x] **CHK-022** MCP接続を段階確認する: (a) ローカルMCP Clientでstdio round-trip (`ping` / `get_app_info`) ✅ 2026-09-25確認（20 passed / 1 warning、ping/get_app_info正常） → (b) Codex ✅ 接続・Tool動作確認済み → (c) Claude Desktop ✅ 2026-09-25確認（MCPB実行、ping/get_app_info正常）。同一Toolの互換性を確認済み
- [x] **CHK-023** PyInstaller版でTray Icon / Open / Exitが動作することを実機確認 (2026-09-25)
- [x] **CHK-024** Claude Desktop用MCPBをBuild/Installし、同梱した自己完結型MCP Server EXEから `ping` / `get_app_info` をstdio実行できることを確認する — Claude Desktopで実行中、両Tool正常 (2026-09-25)
- [x] **CHK-025** `app.server` 修正後、`python -m app.launcher` 起動・Tray/Open/Exitまで実機確認済み (2026-09-25)

### 仕様判断待ち

- [x] **DEC-001 Frontend方式** — Static HTML/CSS/JavaScriptを採用。個人用MVPではNode.js依存とBuild工程を増やさず、必要になった段階でSPA移行を再評価する
- [x] **DEC-002 System Tray Library** — pystray + Pillowを採用。Windows TrayのOpen / Exitを実装し、Packaging互換性は実機確認へ分離する
- [x] **DEC-003 MCP Transport / Process構成** — stdio + Backendとは別ProcessをPhase 0方式として採用。Local AI Clientとの相性と権限境界を優先する

## Phase 0 Gate

> **判定 (2026-09-25): Phase 0 COMPLETE.** Local Application成立性、Packaging、Local MCP Client、Claude Desktop、CodexのMCP互換性確認まで完了。完全なPython/Node.js未導入PCでのRelease検証はPhase 13 Clean Environmentへ移管する。


- [x] EXEからFastAPIが起動する
- [x] BrowserでFrontendが表示される
- [x] SQLiteへ保存できる
- [x] 再起動後もDataが残る
- [x] 二重起動を防止できる
- [x] Trayから終了できる
- [x] MCP Clientから最小Toolを呼べる
- [x] PythonをPATHから除外した隔離環境で配布EXEが動作する — 完全未導入Clean Environment確認はPhase 13へ移管
- [x] Node.jsをPATHから除外した隔離環境で配布EXEが動作する — 完全未導入Clean Environment確認はPhase 13へ移管
- [x] Phase 0で判明したArchitecture変更を設計書へ反映する — `docs/04_architecture.md §4.28` に確定構成を追記

---

# Phase 1 — Foundation / Core / Database

## Phase 1 — 実装済み・実行確認待ち

- [x] **CHK-101** `pytest` を実行し、Phase 0/1の全Unit Testが成功することを確認する — **25 passed / 0 failed** (2026-09-27)
- [x] **CHK-102** `/api/v1/health` と `/api/v1/health/detail` が実機BackendでHTTP 200を返すことを確認する — 両EndpointともHTTP 200確認済み (2026-09-27)
- [x] **CHK-103** Response Headerに `X-Request-ID` が付与されることを確認する — 実機Response Headerで確認済み (2026-09-27)
- [x] **CHK-104** Sensitive Log Masking Testを実機Python環境で確認する — `test_sensitive_message_is_redacted` PASS (2026-09-27)
- [x] **CHK-105** Alembic `upgrade head` を空Databaseへ実行し、`projects` / `activities` / `alembic_version` が生成されることを確認する — Exit Code 0、3 Table生成確認済み (2026-09-27)
- [x] **CHK-106** SQLAlchemy SessionのCommit / Rollback Testを実機Python環境で確認する — `test_database.py` / `test_db_engine.py` 成功 (2026-09-25)
- [x] **CHK-107** Ruff lint / format checkを実行し、Phase 1コードの問題を確認・修正する — `ruff check .` = All checks passed、`ruff format --check .` = 63 files already formatted (2026-09-27)
- [x] **CHK-108** FastAPI/Starlette TestClient由来の `StarletteDeprecationWarning` を依存関係更新時に再確認する — `httpx2>=2.13,<3.0` へ変更後、`pytest -q` = **25 passed / warningなし** (2026-09-27)



## 1.1 Project基盤

- [x] Backend正式Project構成を確定する
- [x] `domain/` を作成する
- [x] `application/` を作成する
- [x] `infrastructure/` を作成する
- [x] `api/` を作成する
- [x] `mcp/` を作成する
- [x] `security/` を作成する
- [x] Test Frameworkを設定する
- [x] Formatterを設定する
- [x] Linterを設定する
- [x] Dependency Versionを固定する

## 1.2 Configuration

- [x] Runtime Configuration Modelを定義する
- [x] Data Directory設定を実装する
- [x] Artifact Root設定を実装する
- [x] Backup Root設定を実装する
- [x] Log Level設定を実装する
- [x] Browser Auto Open設定を実装する
- [x] Secretを通常Configurationへ平文保存しない構造にする

## 1.3 Logging / Request ID

- [x] Logging初期化を実装する
- [x] Log Rotationを実装する
- [x] Request IDを生成する
- [x] API ErrorとRequest IDを関連付ける
- [x] Secret Maskingの基盤を実装する
- [x] Authorization / token / password等がLogへ出ないことをTestする

## 1.4 Database Engine

- [x] SQLite Connection管理を実装する
- [x] Foreign Keys ONを強制する
- [x] WAL設定を実装する
- [x] Transaction境界を定義する
- [x] Migration Toolを導入する
- [x] Schema Version管理を実装する
- [x] 初期Migrationを作成する
- [x] Empty DatabaseからSchemaを再現できることをTestする — `alembic upgrade head` を空Databaseへ実行し、`projects` / `activities` / `alembic_version` の生成を実機確認 (2026-09-27)

## 1.5 共通Domain

- [x] ID生成を共通化する
- [x] UTC Timestamp方針を実装する
- [x] Status Enum方針を統一する
- [x] Domain Validation Errorを定義する
- [x] NOT_FOUNDを定義する
- [x] VALIDATION_ERRORを定義する
- [x] CONFLICTを定義する
- [x] INVALID_STATEを定義する
- [x] STORAGE_ERRORを定義する
- [x] INTERNAL_ERRORを定義する

## 1.6 Activity基盤

- [x] Activity Entity / Tableを実装する
- [x] actorを記録する
- [x] operationを記録する
- [x] targetを記録する
- [x] beforeを記録する
- [x] afterを記録する
- [x] request_idを記録する
- [x] Secret / Binary /巨大本文をActivityから除外する
- [x] WRITE失敗時に成功Activityを残さないことを確認する

## 1.7 API Foundation

- [x] `/api/v1` Prefixを作成する
- [x] 共通Validation Error Responseを実装する — FastAPI `RequestValidationError` を共通Error Formatへ統一し、Test確認済み（26 passed / 2026-09-27）
- [x] 共通Application Error Handlerを実装する
- [x] `GET /health` を正式化する
- [x] `GET /health/detail` を実装する
- [x] OpenAPIが必要以上の内部情報を公開しないことを確認する — Internal/Test Route・Traceback・SQLite Path/URI・Secret非公開をTest確認済み（27 passed / 2026-09-27）

## Phase 1 Gate

> **判定 (2026-09-27): Phase 1 COMPLETE.** Migration、Transaction、Activity、共通API Error Format、Health Check、OpenAPI公開範囲、Unit Test/Lint基盤を確認済み。最終確認は `ruff check .` / `ruff format --check .` 成功、`pytest -q` **27 passed / 0 failed**。

- [x] MigrationでDatabaseを構築できる
- [x] Transaction Testが通る
- [x] Activityを記録できる
- [x] API Error Formatが統一されている
- [x] Health Checkが成功する
- [x] Unit Test基盤が安定している

---

# Phase 2 — Project / Goal / Task

## 2.1 Project

- [x] Project Entityを実装する
- [x] Project Statusを実装する
- [x] Project Create Serviceを実装する
- [x] Project Get Serviceを実装する
- [x] Project List Serviceを実装する
- [x] Project Update Serviceを実装する
- [x] Project Archive Serviceを実装する
- [x] Project APIを実装する
- [x] Project Validation Testを作成する
- [x] 全Project WRITEがActivityへ残ることを確認する

## 2.2 Goal

- [x] Goal Entityを実装する
- [x] Parent Goalを実装する
- [x] Child Goal取得を実装する
- [x] Current Stateを実装する
- [x] Completion Criteriaを実装する
- [x] Priorityを実装する
- [x] Goal Create / Update / Move / Archiveを実装する
- [x] Goal Tree取得を実装する
- [x] 自分自身をParentにできないようにする
- [x] 循環参照 `A → B → C → A` を拒否する
- [x] 別ProjectのGoalをParentにできないようにする

## 2.3 Task

- [x] Task Entityを実装する
- [x] TODOを実装する
- [x] IN_PROGRESSを実装する
- [x] BLOCKEDを実装する
- [x] COMPLETEDを実装する
- [x] CANCELLEDを実装する
- [x] Priorityを実装する
- [x] Due Dateを実装する
- [x] Goal Relationを実装する
- [x] State Transition Ruleを確定する
- [x] Task Create / Update / Complete / Archiveを実装する
- [x] 不正State Transitionを拒否する
- [x] 別ProjectのGoalへTaskを関連付けられないことを確認する

## Phase 2 Gate

> **判定 (2026-09-27): Phase 2 COMPLETE.** Project / Goal / Task のDomain・Application・Infrastructure・APIを実装し、Goal Tree、Move、Cycle拒否、Cross Project拒否、Task状態遷移、Complete / Archive、Activity記録を確認済み。Alembic CLIもApplicationと同じ `%LOCALAPPDATA%\\AIProjectOS\\data\\project-os.sqlite3` を使用するよう修正し、実機で `0002 (head)` を確認。最終Gateは `ruff check .` 成功、`ruff format --check .` **60 files already formatted**、`pytest -q` **35 passed / 0 failed / 2.29s**。


- [x] Projectを作成・更新・Archiveできる
- [x] Goal Treeを構築できる
- [x] Goal Cycleを拒否できる
- [x] Taskを作成・更新・完了できる
- [x] Cross Project Relationを拒否できる
- [x] WRITEがActivityへ記録される

---

# Phase 3 — Decision / Context / Note / Artifact

## 3.1 Decision

- [x] Decision Entityを実装する
- [x] DRAFTを実装する
- [ ] ACTIVEを実装する
- [ ] SUPERSEDEDを実装する
- [ ] REJECTEDを実装する
- [x] Decision Create Draftを実装する
- [x] Decision Historyを保持する
- [x] Supersede Relationを保持する
- [ ] ACTIVE Decisionを単純上書きしない
- [ ] Phase 7までProtected State変更を限定する

## 3.2 Context

- [x] Context Entityを実装する
- [x] Context Typeを実装する
- [x] Titleを実装する
- [x] Contentを実装する
- [x] Sourceを実装する
- [x] Goal Relationを実装する
- [x] Task Relationを実装する
- [x] Created Byを実装する
- [x] Cross Project Relationを拒否する

## 3.3 Note / Inbox

- [x] Note Entityを実装する
- [x] 未整理状態を表現する
- [ ] ORGANIZED等の整理済み状態を設計書と整合させる
- [x] Note Createを実装する
- [ ] Inbox一覧取得を実装する

## 3.4 Artifact Metadata

- [x] Artifact Entityを実装する
- [x] Artifact Version Entityを実装する
- [x] Nameを保持する
- [x] Descriptionを保持する
- [x] Typeを保持する
- [x] MIME Typeを保持する
- [x] File Sizeを保持する
- [x] SHA-256を保持する
- [x] Current Versionを保持する
- [ ] Goal / Task Relationを保持する

## 3.5 Artifact Storage

- [x] Application管理Pathを生成する
- [x] Project ID単位Directoryを作る
- [x] Artifact ID単位Directoryを作る
- [x] Version単位Directoryを作る
- [x] VersionをImmutableにする
- [x] 同一Versionの上書きを禁止する
- [x] UploadをTemporary File経由にする
- [x] 保存完了前にDBを確定状態にしない
- [x] 失敗時Temporary FileをCleanupする

## 3.6 Artifact Security

- [x] `../` を拒否する
- [x] Windows絶対Pathを拒否する
- [x] UNC Pathによる脱出を拒否する
- [x] Filenameを物理Pathとして信用しない
- [ ] Reserved Nameを安全に扱う
- [ ] Upload Size Limitを実装する
- [ ] Client申告MIMEだけを信用しない
- [ ] Artifactを自動実行しない
- [ ] Scriptを自動実行しない
- [ ] Archiveを自動展開しない

## Phase 3 Gate

- [ ] Decision Draftを作成できる
- [ ] Contextを登録できる
- [ ] NoteをInboxへ登録できる
- [ ] ArtifactをUploadできる
- [ ] Artifact Versionを追加できる
- [ ] SHA-256を検証できる
- [ ] Path Traversal Testが通る
- [ ] Activityへ変更が残る

---

# Phase 4 — Search / Context Engine

## 4.1 SQLite FTS5検証

- [x] FTS5利用可否を確認する
- [x] ProjectをIndexする
- [x] GoalをIndexする
- [x] TaskをIndexする
- [x] DecisionをIndexする
- [x] ContextをIndexする
- [x] NoteをIndexする
- [x] Artifact MetadataをIndexする
- [ ] 日本語検索品質を実データで確認する
- [ ] 日本語検索が不十分な場合のFallback方針を決める

## 4.2 Global Search

- [x] Search Query Modelを定義する
- [x] Search Result Modelを定義する
- [x] Result Limitを実装する
- [x] Project Filterを実装する
- [x] Entity Type Filterを実装する
- [x] `GET /search` を実装する

## 4.3 Query Interpreter

- [x] Keyword抽出を実装する
- [x] Decision Hintを実装する
- [x] Task Hintを実装する
- [x] Artifact Hintを実装する
- [x] Recent Hintを実装する
- [x] MVPでLLM Query Rewriteへ依存しない

## 4.4 Candidate Retrieval / Ranking

- [x] Entity Type別Candidate取得を実装する
- [x] Base Priorityを実装する
- [x] Text Relevanceを実装する
- [x] Goal Bonusを実装する
- [x] Status Bonusを実装する
- [x] Recency Bonusを実装する
- [x] ACTIVE Decisionを優先する
- [x] IN_PROGRESS Taskを優先する
- [x] Query内容に応じたEntity Weightを反映する

## 4.5 Deduplication / Budget

- [ ] Entity ID重複を除去する
- [ ] Source Relation重複を処理する
- [ ] Normalized Exact Text重複を処理する
- [ ] Hash重複を処理する
- [x] `max_items` を実装する
- [x] `max_characters` を実装する
- [x] 上限超過時のTruncation Ruleを定義する

## 4.6 Context Package

- [x] `build_context_package` Serviceを実装する
- [x] Project情報を含める
- [x] Goalを含める
- [x] ACTIVE Decisionを含める
- [x] Relevant Taskを含める
- [x] Relevant Contextを含める
- [x] Relevant Artifact Metadataを含める
- [x] Selection Reasonを保持する
- [x] Debug Scoreを保持する
- [x] Candidate Countを保持する

## Phase 4 Gate

- [x] Project情報を横断検索できる
- [x] ACTIVE DecisionがDRAFTより優先される
- [x] Active Taskが完了Taskより優先される
- [x] Goal指定がRankingへ反映される
- [x] max_itemsを超えない
- [x] max_charactersを超えない
- [x] Context Packageを生成できる
- [x] Selection Reasonを確認できる

---

# Phase 5 — Web UI

> **判定 (2026-09-27): Phase 5 COMPLETE.** Migration 0005、正式Schema追従、Backend機能、Web UIを実装。主要Project Dataの管理、DecisionのACTIVE / DRAFT / HISTORY分離、Request ID表示、390px幅での主要操作、Keyboard Focusを実ブラウザで確認。最終Gateは `ruff check .` 成功、`ruff format --check .` 成功、`pytest -q` **43 passed / 0 failed**。

## 5.1 Frontend Foundation

- [x] Routingを実装する
- [x] API Clientを実装する
- [x] 共通Error Handlingを実装する
- [x] Loading表示を実装する
- [x] Toastを実装する
- [x] Empty Stateを実装する
- [x] Error Panelを実装する
- [x] Focus表示を確認する
- [x] Semantic HTMLを使用する

## 5.2 App Shell

- [x] Sidebarを実装する
- [x] Headerを実装する
- [x] Dashboard Linkを実装する
- [x] Projects Linkを実装する
- [x] Inbox Linkを実装する
- [x] Approvals Link placeholderを実装する
- [x] Activity Linkを実装する
- [x] Settings Linkを実装する
- [x] Global Search入口を実装する
- [x] MCP Status placeholderを実装する

## 5.3 Dashboard

- [x] Recent Projectsを表示する
- [x] IN_PROGRESS Tasksを表示する
- [x] BLOCKED Tasksを表示する
- [x] DRAFT Decisionsを表示する
- [x] Recent Activityを表示する
- [x] 不要なAnalytics Graphを追加しない

## 5.4 Project UI

- [x] Project Listを実装する
- [x] New Projectを実装する
- [x] Project Filterを実装する
- [x] Project Overviewを実装する
- [x] Project Navigationを実装する

## 5.5 Goal UI

- [x] Goal Treeを表示する
- [x] Goal Detailを表示する
- [x] Goal Createを実装する
- [x] Goal Editを実装する
- [x] Goal Moveを実装する
- [x] Related Tasksを表示する
- [x] Related Decisionsを表示する

## 5.6 Task UI

- [x] Task Listを実装する
- [x] Status Filterを実装する
- [x] Goal Filterを実装する
- [x] Priority Filterを実装する
- [x] Task Createを実装する
- [x] Task Editを実装する
- [x] Status変更を実装する
- [x] Blocked状態を視覚的に区別する

## 5.7 Decision UI

- [x] ACTIVE Sectionを実装する
- [x] DRAFT Sectionを実装する
- [x] HISTORY Sectionを実装する
- [x] Statusを色だけに依存させない
- [x] Decision Detailを実装する
- [x] Decision Draft Reviewを実装する

## 5.8 Context / Inbox UI

- [x] Context Listを実装する
- [x] Context Searchを実装する
- [x] Context Filterを実装する
- [x] Context Detailを実装する
- [x] Inbox Listを実装する
- [x] Note Archiveを実装する
- [x] Convert機能のMVP採用可否を決定する（Phase 5 MVPでは不採用）

## 5.9 Artifact UI

- [x] Artifact Listを実装する
- [x] Upload UIを実装する
- [x] Artifact Detailを実装する
- [x] Version Historyを実装する
- [x] Downloadを実装する
- [x] Upload Errorを安全に表示する

## 5.10 Activity / Context Preview

- [x] Activity Timelineを実装する
- [x] Actor Filterを実装する
- [x] Operation Filterを実装する
- [x] Activity Detailを実装する
- [x] AI Context Previewを実装する
- [x] Selected Itemを表示する
- [x] Selection Reasonを表示する
- [x] Item Budgetを表示する
- [x] Character Budgetを表示する

## Phase 5 Gate

- [x] Web UIだけで主要Project Dataを管理できる
- [x] ACTIVE / DRAFTを誤認しにくい
- [x] Error時にRequest IDを確認できる
- [x] 狭いWindowでも主要操作が可能
- [x] Keyboard Focusを視認できる

---
## Phase 5 Additional Implementation Decisions

Phase 5実装前の設計確認により、以下をPhase 5の追加実装方針として確定する。

既存のPhase 5実装項目およびGateはそのまま維持する。

### Decision

- Phase 5で必要なDecision Schemaを正式Database設計と整合させる
- Decisionの以下の情報をPhase 5で利用可能にする
  - Title
  - Decision Content
  - Reason
  - Related Goal
  - Created By
  - Status
  - Created At
  - Updated At
  - Decided At
  - Supersedes Decision
- DRAFT DecisionのCreate / Detail / Editを実装する
- ACTIVE / DRAFT / HISTORYをUI上で明確に区別する
- OwnerがWeb UIからDRAFT DecisionをACTIVE化できるようにする
- AI / MCPからのDecision直接ACTIVE化はPhase 5対象外とする
- Approval WorkflowはPhase 5対象外とする
- AI / MCPからのDecision Activationは、将来のPROTECTED_WRITE / Approval Workflowで扱う

### Context

- Context List / Search / Filter / Detailを実装する
- Context EditをBackend / APIで可能にする
- Context Edit専用UIはPhase 5 Gateの必須要件としない
- Phase 5ではInternal Contextを対象とし、External Context Source本体は実装しない

### Artifact

- Artifact Uploadを実装する
- Artifact List / Detailを実装する
- Current Versionを管理・表示する
- 新しいArtifact Versionを追加できるようにする
- Version Historyを表示する
- Current VersionをDownloadできるようにする
- Historical VersionをDownloadできるようにする
- Artifact Diff / 高度なPreviewはPhase 5対象外とする

### Frontend

- Static HTML / CSS / JavaScript構成を維持する
- React / Vue等のFrontend FrameworkはPhase 5では導入しない
- Node.js Build Pipelineを必須化しない
- 過剰なFrontend分割を行わない
- 将来的な機能分割を阻害する不要な密結合は避ける
- Single Owner / Multi Projectを基本利用モデルとする
- 複数Projectの作成・管理を正式にサポートする
- Project間のデータ境界を維持する
- Multi User / Team / Organization機能はPhase 5対象外とする

### Migration

- Phase 5でSchema変更が必要な場合はMigration `0005` を使用する
- Phase 3以降のSchema差分を無条件にすべて修正しない
- Phase 5で実際に必要なSchema差分を確定してからMigrationを実装する
- Decisionについては、Phase 5で利用する範囲を正式Database設計へ寄せる
- 既存データ / API / Domain Behaviorへの影響を最小化する
- Migration実装前に、追加・変更するColumn / Constraint / Indexを確定する

---

## Future Improvements — Out of Scope for Phase 5

以下は将来実装候補であり、Phase 5 Gateには含めない。

Phase 5実装時に「ついで」に先行実装しないこと。

### External Context Source

- External Context Sourceの導入
- 外部情報源をProject ContextとしてSearch / Context Packageから利用可能にする
- 外部情報源を原則としてSource of Truthとして扱う

#### Local Markdown

- `LOCAL_MARKDOWN` Source
- Generic Markdown Directory対応
- Obsidian VaultをGeneric Markdownとして利用可能にする
- 特定のObsidian専用形式・APIへの依存を必須としない
- Local MarkdownのIndex / Search統合
- Local MarkdownのContext Package統合
- Local Markdownの更新検出 / 再Index

#### Cloud Context

- Cloud Context Source
- Notion
- Google Drive / Google Docs
- OneDrive
- その他のCloud Memo / Document Service
- Cloud Authentication / Sync
- Provider Adapter
- Provider固有実装をCore Domainへ直接埋め込まない構造を検討する

### Artifact

- Artifact Version Diff
- Artifact DiffのAI Context最適化への利用
- 必要に応じたArtifact Preview
- AIによるArtifact Version操作は、将来の権限設計と合わせて検討する

### Decision / Approval

- AI / MCPからのDecision Activation Request
- PROTECTED_WRITEとの統合
- Approval Workflowとの統合
- AIが提案し、Ownerが承認してACTIVE化するWorkflow

---

# Phase 6 — MCP

## 6.1 MCP Foundation

- [x] Phase 0結果からTransportを確定する — stdio
- [x] MCP Server起動方式を正式化する — Backendとは別Processのstdio Server
- [x] Core Application ServiceをMCPから再利用する
- [x] MCP専用にBusiness Logicを複製しない
- [x] Tool共通Error Formatを定義する — `ok / error.code / error.message / error.recoverable` をMCP Adapter境界で統一
- [x] AI ActorをActivityへ記録する — `AI_AGENT`

## 6.2 READ Tools

- [x] `search_projects`
- [x] `get_project`
- [x] `get_project_state`
- [x] `get_goal`
- [x] `list_tasks`
- [x] `search_knowledge`
- [x] `list_decisions`
- [x] `search_artifacts`
- [x] `get_recent_activity`
- [x] `build_context_package`

## 6.3 WRITE Tools

- [x] `create_task`
- [x] `update_task`
- [x] `add_context`
- [x] `add_note`
- [x] `create_decision_draft`
- [x] `register_artifact` — MCPから内容を渡し、ai-project-os側で保存

## 6.4 MCP Validation

- [x] 全Tool Input Schemaを定義する
- [x] project_idを必要なWRITEで必須にする
- [x] Cross Project Writeを拒否する
- [x] EnumをValidationする
- [x] Limit値をClampまたはRejectする
- [x] 任意SQL Toolを作らない
- [x] 任意File Path Toolを作らない
- [x] AI入力内容によってPermissionが変化しないことをTestする — Prompt Injection文字列をDataとして扱い、公開Tool集合と権限境界が不変であることをテスト

## 6.5 MCP Status UI

- [x] Enabled状態を表示する
- [x] Transportを表示する
- [x] Last Requestを表示する — Phase 6では専用永続化を実装しない
- [x] Last AI Writeを表示する
- [x] 取得不能な情報を捏造表示しない

## Phase 6 Gate

- [x] AI ClientからProjectを検索できる
- [x] Project Stateを取得できる
- [x] Context Packageを取得できる
- [x] Taskを作成・更新できる
- [x] Context / Noteを追加できる
- [x] Decision Draftを作成できる
  - [x] AI WRITEがActivityへ記録される

**Phase 6 COMPLETE** — 2026-09-28。READ 10 / WRITE 6、stdio、共通Error境界、AI_AGENT Activity、strict validation、Project境界、Status UI、Prompt Injection耐性テストを完了。Migration 0006、Approval、Protected WriteはPhase 7以降の対象。

---

# Phase 7 — Approval / Security

## 実装状況 (2026-09-28)

- [x] Migration 0006でApproval Requestを追加する
- [x] `PENDING -> REJECTED` または `PENDING -> APPROVED -> EXECUTED/CONFLICTED` を保持する
- [x] Canonical Decision JSONのSHA-256 fingerprintを要求時に保存し、承認時に再計算する
- [x] fingerprint不一致時はDecisionを変更せずCONFLICTEDにする
- [x] ApprovalとDecision変更を同一DB transactionで実行する
- [x] MCPへ`request_decision_activation` / `request_decision_supersede`のみ追加する
- [x] MCPから直接Protected Operationを公開しない
- [x] HTTP Artifact 250 MiB、MCP decoded artifact 50 MiBの上限を適用する
- [x] 起動ごとのRandom Session Token、URL fragment bootstrap、Origin/Host/Loopback検証を実ランタイムへ適用する
- [x] Approval UIとSecurity Gateの実ブラウザ検証を完了する

> **当時の判定 (2026-09-28): Phase 7 COMPLETE.** Approval / Protected Write、Local HTTP Security、Resource Limits、Approval UI、MCP Security Boundaryを実装し、pytest、Ruff、Frontend構文検査、MCP stdio、実ブラウザのToken bootstrap / reload / 未認証 / 改変Token拒否を確認済み。この時点ではPhase 8以降は未着手。現在のPhase 8判定は後掲のFinal Gateを参照。

## 7.1 Approval Domain

- [x] Approval Entityを実装する
- [x] PENDINGを実装する
- [x] APPROVEDを実装する
- [x] REJECTEDを実装する
- [x] EXECUTEDを実装する
- [x] CONFLICTEDを実装する
- [x] PayloadをValidationする
- [x] Target Fingerprint方式を確定する
- [x] executed_atを実装する

## 7.2 Protected Write

- [x] AI / MCPからDecision Activationを直接実行できないようにする（Owner Direct Actionは許可）
- [x] AI / MCPからDecision Supersedeを直接実行できないようにする（Owner Direct Actionは許可）
- [x] `request_decision_activation` を実装する
- [x] `request_decision_supersede` を実装する
- [x] Owner Approval後のみProtected Operationを実行する
- [x] MCP HandlerからProtected Serviceを迂回できない構造にする

## 7.3 Approval Safety

- [x] 同一Approvalを2回実行できないようにする
- [x] Stale Approvalを検出する
- [x] Approval作成後にTargetが変わった場合CONFLICTにする
- [x] Before / Afterを保存・表示する
- [x] Reject後に実行できないことを確認する

## 7.4 Approval UI

- [x] Pending一覧を表示する
- [x] Sidebar Badgeを表示する
- [x] Review画面を実装する
- [x] Beforeを表示する
- [x] Afterを表示する
- [x] Requested Byを表示する
- [x] Approveを実装する
- [x] Rejectを実装する
- [x] Protected操作を通常Saveと視覚的に区別する

## 7.5 Local HTTP Security

- [x] Loopback Onlyを強制する
- [x] `0.0.0.0` Bindを禁止する
- [x] Session Token方式を確定する
- [x] 起動ごとにTokenを生成する
- [x] Tokenを永続保存しない
- [x] TokenをLogへ出さない
- [x] Origin Validationを実装する
- [x] Host Validationを実装する
- [x] CORSをRestrictedにする
- [x] Cookie利用時はCSRF対策を実装する（Cookie認証を使用しないため対象外）

## 7.6 XSS / Input / Resource Limits

- [x] User TextをEscapeする
- [x] AI TextをEscapeする
- [x] Markdown利用時Raw HTMLを制限する（Markdown rendererを使用しないため対象外）
- [x] javascript: URLを禁止する（User controlled URL sinkを提供しない）
- [x] API Request Body Limitを実装する
- [x] Artifact Size Limitを実装する
- [x] Search Result Limitを実装する
- [x] Context max_itemsを強制する
- [x] Context max_charactersを強制する

## 7.7 Security Test

- [x] 不正Session Tokenを拒否する
- [x] 不正Originを拒否する
- [x] SQL InjectionでQuery構造が変わらない
- [x] XSS文字列が実行されない
- [x] AIがDecisionを直接ACTIVE化できない
- [x] Approval Replayを拒否する
- [x] Stale Approvalを拒否する
- [x] Cross Project Writeを拒否する
- [x] Path Traversalを拒否する
- [x] SecretがLogへ出ない
- [x] Prompt Injection文字列でPermissionが変化しない

## Phase 7 Gate

- [x] Owner承認なしでProtected Stateを変更できない
- [x] Local APIの主要攻撃面に対策が入っている
- [x] Security Testが通る

---

# Phase 8 — Backup / Recovery COMPLETE

2026-10-06: Step 6 Final Gateを通過。
250 MiB実測、6地点の外部Process強制終了と安全な起動拒否、実Launcher再起動を含むBrowser E2Eを確認した。
Backend 207 passed、Frontend 22 passed、MCP safeguards 4 passed。
最終仕様、証跡と未保証事項は[Phase 8 Final Gate](phase8-backup-restore.md)を参照。
物理電源断の耐久性保証、一般UpgradeのPre-Migration Backup、永続的な失敗Backup履歴と追加Activity監査は未実装であり、完了扱いにしない。
今回の完了範囲はLocal Backup / Owner Restoreと、Restore時のWorking DB限定Migrationである。

## 目的

Application Dataを安全かつ整合性を保った状態でBackupし、障害・破損・Migration失敗時に安全にRecoveryできるようにする。

Backup / Restoreでは以下を最優先する。

- DatabaseとArtifact Storageの整合性を維持する
- 稼働中SQLite DBを単純File Copyしない
- 不完全なBackupを正常Backupとして扱わない
- Restore前にBackup自体を検証する
- Restore失敗時にCurrent Dataを破壊しない
- Restore入力をUntrusted Dataとして扱う
- Runtime SecretをBackup / Restore対象に含めない
- Backup / RestoreによってPhase 7 Security Boundaryを迂回させない

---

## 8.1 Backup Core

### Database Snapshot

- [x] SQLite Backup API等を利用して安全なDatabase Snapshotを作成する
- [x] 稼働中DBの単純File Copyを使用しない
- [x] Snapshot作成後にDatabase Integrity Checkを実行する
- [x] Backup時点のSchema Versionを取得する

### Artifact Snapshot

- [x] Database Snapshotを基準にBackup対象Artifact一覧を確定する
- [x] Artifact Versionを含めてBackup対象を確定する
- [x] 対象ArtifactをBackup Working DirectoryへCopyする
- [x] Artifact Sizeを検証する
- [x] Artifact SHA-256を検証する
- [x] Database Metadataに存在するArtifact Fileが実際に存在することを確認する
- [x] Backup対象外のOrphan Fileを誤ってBackupへ混入させない

### Snapshot Consistency

- [x] DatabaseとArtifact Storageの整合したSnapshotを取得する方式を確定する
- [x] Backup中のArtifact Upload / Version追加との競合Policyを確定する
- [x] Backup中のDatabase Writeとの競合Policyを確定する
- [x] Backup中にSnapshot整合性が崩れた場合はBackupを成功扱いしない

---

## 8.2 Backup Manifest

Backup PackageにManifestを含める。

- [x] Backup Format Versionを保存する
- [x] Backup IDを保存する
- [x] Created Atを保存する
- [x] Application Versionを保存する
- [x] Schema Versionを保存する
- [x] Database Hashを保存する
- [x] Artifact Countを保存する
- [x] Artifact検証情報を保存する
- [x] Artifact Sizeを保存する
- [x] Artifact SHA-256を保存する
- [x] Recovery Settingsを保存する
- [x] Backup PackageのRequired Entryを定義する

Manifest自体をRestore時の唯一の信頼源とはせず、実Fileとの再検証を行う。

---

## 8.3 Backup Workflow

BackupはWorking Directoryで構築し、検証完了後のみ正式Backupとして確定する。

```text
Backup Request
↓
Working Directory作成
↓
Database Snapshot
↓
Artifact Snapshot
↓
Manifest生成
↓
Integrity Verification
↓
Final Verification
↓
Backup Rootへ確定
```

- [x] Backup Working Directoryを作成する
- [x] Backup ID単位で作業領域を分離する
- [x] 完成前Packageを正常Backupとして登録しない
- [x] Database Verificationを実行する
- [x] Artifact Verificationを実行する
- [x] Manifest Verificationを実行する
- [x] Final Verificationを実行する
- [x] 成功後にBackup Rootへ移動する
- [x] 成功状態を記録する
- [ ] FAILED状態を記録する
- [ ] Failure Reasonを保持する
- [ ] 異常終了後のWorking Directoryを検出する
- [x] 不完全Working DirectoryをCleanupできるようにする
- [x] Backup失敗によってCurrent Dataを変更しない

FAILED履歴とFailure Reasonの永続保存はFuture Improvement。
失敗は既存Error Contractで応答し、不完全PackageとWorking Areaを正常一覧へ出さない。

---

## 8.4 Backup UI

既存Static HTML / CSS / JavaScript構成を維持する。

- [x] Create Backup Nowを実装する
- [x] Backup一覧を表示する
- [x] Backup IDを表示する
- [x] Created Atを表示する
- [x] Statusを表示する
- [x] Verification Resultを表示する
- [x] Backup Sizeを表示する
- [x] 作成失敗の安全なError / Request IDを表示する（永続失敗履歴は未実装）
- [x] Creating backup状態を表示する（割合Progressは実装しない）
- [x] 正確に算出不能な偽百分率を表示しない
- [x] Backup実行中の二重実行を防止する
- [x] Backup成功と失敗を明確に区別する

---

## 8.5 Restore Validation

Step 3: Application Serviceの入力検証を実装。Step 4でRestore CoreとWorking DB限定Migrationを追加。Step 5でValidation / Restore APIとOwner Review UIを追加。
専用Temporary Directoryへ固定名DBだけを書き出し、Artifactは展開せず照合する。
必要容量は検証DBとWorking Area分を結果へ返す。Step 4ではEmergency分を含む空き容量Gateを実装済み。
旧形式の追加Metadata欠落は実データから補うが、過去Artifact Version欠落は拒否する。

Restore対象は信頼済みDataではなく、Untrusted Inputとして扱う。

Restore開始前にBackup Package全体を検証する。

### Manifest

- [x] Manifestが存在することを確認する
- [x] Manifest SchemaをValidationする
- [x] Backup Format Versionを検証する
- [x] Application / Schema Version互換性を検証する
- [x] Backup IDを検証する
- [x] Required Entryが存在することを確認する

### Database

- [x] Database Hashを検証する
- [x] SQLite Databaseとして有効であることを確認する
- [x] Database Integrity Checkを実行する
- [x] Schema Versionを検証する

### Artifact

- [x] Artifact Countを検証する
- [x] Artifact Sizeを検証する
- [x] Artifact SHA-256を検証する
- [x] Manifestと実File一覧の整合性を検証する
- [x] Missing Artifactを検出する
- [x] Unexpected Artifactを安全に処理する

### Resource

- [x] Restoreに必要なDisk Spaceを確認する
- [x] Restore展開後の総Size上限を確定する
- [x] Restore対象File Count上限を確定する
- [x] Resource Limit超過時はRestoreを開始しない

Validation失敗時はCurrent Dataを変更しない。

---

## 8.6 Restore Input Security

Restore Archive / PackageによってApplication Storage外へFileを書き込めないようにする。

- [x] Archive Path Traversalを拒否する
  - `../`
  - `..\`
  - encoded traversal
- [x] Absolute Pathを拒否する
- [x] Windows Drive Pathを拒否する
- [x] UNC PathをArchive Entryとして許可しない
- [x] Restore Working Area外へ展開できないことを保証する
- [x] Archive内Symlinkの扱いを確定する
- [x] Archive内Hardlinkの扱いを確定する
- [x] Duplicate Entryを検出または安全に処理する
- [x] Case Collisionを安全に処理する
- [x] Archive Bomb対策を実装する
- [x] 異常なCompression Ratioを安全に処理する
- [x] Oversized Backupを拒否する
- [x] 過剰なFile Countを拒否する

### Runtime Secret

以下をBackup / Restore対象へ含めない。

- [x] Session TokenをBackupしない
- [x] Session TokenをRestoreしない
- [x] Runtime-only SecretをBackupしない
- [x] Environment Variable由来SecretをBackupへ書き出さない
- [x] Backup ManifestへSecretを記録しない

Phase 7のSession Security Boundaryを維持する。

---

## 8.7 Restore Workflow

Step 4のCoreを実装。[Restore Core](phase8-restore-core.md)を参照。
Rollback不能時はManual Recoveryとして起動を拒否する。Step 5でRestore API / UIを追加し、Step 6でFinal Gateを確認した。

標準Restoreは現在状態を直接破壊せず、Working Areaで検証後にControlled Switchする。

```text
Restore Request
↓
Backup Package Validation
↓
Disk Space Check
↓
Emergency Backup
↓
Restore Working Area
↓
Database / Artifact展開
↓
Integrity Verification
↓
Migration（必要な場合）
↓
Final Verification
↓
Controlled Switch
↓
Post-Restore Check
```

- [x] Restore前にEmergency Backupを作成する
- [x] Emergency BackupをVerifyする
- [x] Emergency Backup失敗時は標準Restoreを中止する
- [x] Restore Working Areaを作成する
- [x] Current Dataへ直接展開しない
- [x] Working AreaへDatabaseをRestoreする
- [x] Working AreaへArtifactをRestoreする
- [x] Working Areaを検証する
- [x] Restore実行中の二重Restoreを拒否する
- [x] Controlled Switchを実装する
- [x] Post-Restore Checkを実行する
- [x] Restore成功後のみ新状態をCurrentとして扱う
- [x] 切替前失敗でCurrent Dataを維持し、切替中失敗はRollbackを試行する（Rollback不能時はManual Recovery）
- [x] Controlled Switch失敗時のRecovery経路を確認する

Restoreは原則としてBackup時点へのRecoveryとして扱い、Merge Restoreを推測で実装しない。

---

## 8.8 Migration連携

Backup / RestoreとSchema Migrationを安全に連携する。

Step 4のRestoreでは、Emergency Backup検証後にWorking DBだけを0005から0006へMigrationし、失敗時はCurrentを維持する。
以下の一般Upgrade / Pre-Migration項目はLauncher全体の整備を含むため、完了扱いにしない。

- [x] Restore対象Schema Versionを判定する
- [x] Schema Migration必要性を判定する
- [ ] Migration前Backupを必須化する
- [ ] Backup Verify後にMigrationする
- [ ] Migration失敗時に成功扱いしない
- [ ] Migration後にDatabase Integrityを再確認する
- [ ] Migration失敗時に旧状態へ戻す経路を確認する
- [ ] Current Applicationより新しいUnsupported Schemaを開かない
- [x] Unsupported Backup Formatを拒否する
- [x] Unsupported Schema Errorを明確に返す

---

## 8.9 Operation Safety / Audit

### Concurrency

- [x] Backup実行中の二重Backupを防止する
- [x] Restore実行中の二重Restoreを拒否する
- [x] BackupとRestoreの同時実行を拒否する
- [x] Backup / Restore中のArtifact Write競合Policyを確定する
- [x] Backup / Restore中のDatabase Write競合Policyを確定する
- [x] MigrationとBackup / Restoreの競合Policyを確定する

### Audit

- [ ] Backup開始のActivity記録要件を確定する
- [ ] Backup成功のActivity記録要件を確定する
- [ ] Backup失敗のActivity記録要件を確定する
- [x] Restore開始の監査方式を確定する
- [x] Restore成功の監査方式を確定する
- [x] Restore失敗の監査方式を確定する
- [x] RestoreによってDB内Activity自体が過去状態へ戻る場合の監査方式を確定する
- [ ] SecretをAudit Logへ記録しない

---

## 8.10 Backup / Restore Security Boundary

- [x] Backup APIはPhase 7 Local HTTP Securityを通す
- [x] Restore APIはPhase 7 Local HTTP Securityを通す
- [x] Owner以外から破壊的Restoreを実行できないことを保証する
- [x] Restore前にOwner Confirmationを要求する
- [x] Backup / Restore用に認証迂回Endpointを作らない
- [x] AI / MCPへ任意File Path操作を公開しない
- [x] AI / MCPへ直接Restore Toolを推測で追加しない
- [x] Backup Root外への任意Writeを許可しない
- [x] Error ResponseへFilesystem Path / Secret / Stack Traceを露出しない

Phase 7のApproval / MCP / Local HTTP Security Boundaryを維持する。

---

## 8.11 Restore UI

- [x] Backup詳細を表示する
- [x] Verification Resultを表示する
- [x] Restore可能 / 不可能を明確に表示する
- [x] Restore対象Backup ID / Created Atを表示する
- [x] RestoreによってCurrent Dataが置き換わることを明示する
- [x] Restore前Owner Confirmationを実装する
- [x] Restore実行中の二重操作を防止する
- [x] Restore Statusを表示する
- [x] Validation Failureを表示する
- [x] Restore Failureを表示する
- [x] Restore Successを表示する
- [x] Emergency Backup失敗時にRestoreが中止されたことを表示する
- [x] 正確に算出不能な偽Progressを表示しない

Step 5は期限付き一回限りのReview、Package Hash照合、明示同意、Restart / Recovery Blockingを実装。
API / CoreとFrontend DOM / Event Testで回帰を確認する。
Step 5検証: pytest 197 passed（Backend checkpointの196件をすべて含む）、Frontend DOM / Event 22 passed、MCP safeguards 4 passed。
Ruff check / format、diff check、JavaScript Syntaxを確認済み。
隔離した実BrowserでINVALID拒否、Review、Keyboard同意、Restore、2つのEmergency ID、Restart待ちを確認済み。
390pxの横OverflowがないこととFocus表示を確認し、Recovery応答の模擬表示は実Restore検証と区別して確認した。
詳細は[Owner Restore](phase8-restore-owner-ui.md)を参照。
Step 6で250 MiB実測、6地点のProcess強制終了、再起動後の復元データと新Sessionを含む最終Browser Acceptanceを確認した。
物理電源断の耐久性保証とは区別する。

---

## 8.12 NAS Backup（Future Improvement）

現在NAS環境が未構築のため、NAS BackupはPhase 8 MVPの実装範囲およびPhase 8 Gateには含めない。

Phase 8ではLocal Backup / Restoreを完成させる。

NAS環境構築後、Local Backupを基盤としてNASへの安全な転送機能を追加するか別途判断する。

将来実装する場合の候補:

- [ ] Backup RootにUNC Pathを設定できる
- [ ] Backup Root変更はOwnerだけが実行できる
- [ ] AIから任意UNC Pathを指定できない
- [ ] MCPから任意UNC Pathを指定できない
- [ ] BackupをLocalで完成・検証してからNASへ転送する
- [ ] NAS電源OFFを安全に処理する
- [ ] Network切断を安全に処理する
- [ ] Disk Fullを安全に処理する
- [ ] Permission Errorを安全に処理する
- [ ] 転送途中のBackupを正常Backupとして扱わない
- [ ] NAS転送失敗でCurrent Dataを変更しない
- [ ] NAS障害がLocal Backupを破壊しない

NAS自動世代管理・Remote Sync等についても、NAS環境構築後に別途検討する。

---

## 8.13 Tests

### Backup

- [x] SQLite Snapshot Test
- [x] 稼働中DB単純Copyを使用しないことを確認する
- [x] Database Integrity Test
- [x] Artifact Copy Test
- [x] Artifact Size Test
- [x] Artifact SHA-256 Test
- [x] Missing Artifact Test
- [x] Snapshot Consistency Test
- [x] Backup Failure Cleanup Test
- [x] Incomplete Backupを正常扱いしないTest

### Manifest

- [x] Manifest Validation Test
- [x] Backup Format Version Test
- [x] Schema Version Test
- [x] Database Hash Test
- [x] Artifact Count Test
- [x] Artifact Hash Test

### Restore

- [x] 正常Restore Test
- [x] Empty Environment Restore Test
- [x] Existing Data Restore Test
- [x] Emergency Backup Test
- [x] Emergency Backup Failure Test
- [x] Restore Validation Failure Test
- [x] Controlled Switch Test
- [x] Restore Failure時Current Data維持Test
- [x] Post-Restore Integrity Test

### Migration

- [x] Old Supported Schema Restore Test
- [x] Migration Failure Test
- [x] Newer Unsupported Schema拒否Test
- [x] Unsupported Backup Format拒否Test

### Security

- [x] Path Traversal拒否Test
- [x] Absolute Path拒否Test
- [x] UNC Archive Entry拒否Test
- [x] Symlink / Hardlink Test
- [x] Duplicate Entry Test
- [x] Archive Bomb / Expansion Limit Test
- [x] File Count Limit Test
- [x] Runtime Secret非保存Test
- [x] Backup Root外Write拒否Test
- [x] Unauthorized Backup / Restore拒否Test
- [x] Restore Double Submit拒否Test
- [x] Concurrent Backup / Restore拒否Test
- [x] Error Information Leakage Test

### Regression

- [x] Approval / Protected Write Regression
- [x] Local HTTP Security Regression
- [x] Artifact Regression
- [x] MCP safeguards Regression
- [x] Migration Regression
- [x] Frontend Syntax Check
- [x] Browser E2E

---

# Phase 8 Gate

以下をすべて満たした場合のみPhase 8をCOMPLETEとする。

## Backup

- [x] Full Backupを作成できる
- [x] SQLite Snapshotが整合している
- [x] DatabaseとArtifactのSnapshot整合性が保証される
- [x] Backup Verificationが通る
- [x] 不完全Backupを正常Backupとして扱わない

## Restore

- [x] 検証済みBackupを別の空環境へRestoreできる
- [x] Project Dataが一致する
- [x] Artifact Countが一致する
- [x] Artifact Hashが一致する
- [x] Restore後Database Integrityが正常である
- [x] Restore失敗時に元Current Dataを保持できる（Rollback不能時は保持情報を残して起動拒否）
- [x] Emergency Backupが機能する

## Migration

- [x] Restore Working DBのMigration前に検証済みEmergency Backupが機能する
- [x] Supported旧Schemaを安全に扱える
- [x] Unsupported Newer Schemaを拒否できる

一般Launcher UpgradeのPre-Migration Backup統合は8.8の未完了項目として残す。

## Security

- [x] 悪意あるRestore入力からStorage / Working Root外へ書き込めない
- [x] Archive Resource Limitを迂回できない
- [x] Runtime SecretがBackup / Restoreされない
- [x] Unauthorized Restoreを実行できない
- [x] Phase 7 Security Boundaryが維持される

## Verification

- [x] Backup / Restore Security Testが通る
- [x] Full Regressionが通る
- [x] Browser E2Eが通る
- [x] Documentationと実装が一致する
- [x] 250 MiB ArtifactをStreamでBackup / Validate / Restoreできる
- [x] Controlled Switch中の6地点でProcessを強制終了し、危険な再起動を拒否する

---

# Phase 8では原則やらないこと

以下はPhase 8 MVPへ明示採用されない限り実装しない。

- Scheduled Backup
- Incremental Backup
- Differential Backup
- Continuous Backup
- Cloud Backup
- Cloud Sync
- Remote Backup Service
- Backup Replication
- Backup Encryptionの高度なKey Management
- 自動Retention / Rotation
- Multi-user Backup Policy
- Team / Account
- RBAC
- Vector DB
- Embedding Search
- External Context Source
- 独自AI Chat UI
- Public REST API

NAS Backupについては`8.12 NAS Backup（MVP採用時）`で別途採否を確定する。

---

# Phase 9 — Conversational Action Loop / AI Work Continuity

2026-10-06: **Phase 9 COMPLETE**。実stdio / Owner Approval / Process Restart / 別環境Backup・Restore / 既存BrowserのFinal Gateを通過。
Backend 451 passed（Acceptance 7件追加）、Frontend Unit 22 passed、実Edge Browser PASS、Migration Head0007、MCP23 Tool。
検証範囲・最小Bug修正・未公開HTTP Write契約は[Phase 9 Final Gate](phase9-final-gate.md)を参照。次工程はPhase 10。

## 目的

Ownerが自然文で状況を伝えると、AIがProject Contextを取得し、次の行動を提案し、安全に結果をProjectへ戻せる状態を作る。

Task管理やMCP Toolの数を増やすことではなく、`相談 → 状況理解 → 次の行動 → Owner判断 → 実行 → 記録 → 再開` のループを成立させる。

## 9.1 Project Overview Read Model

- [x] Project OverviewのResponse契約を定義する
- [x] Project / Active Goals / 未完了Taskを含める — Step 3 Application Read Model
- [x] Blocked / Due / 長期間未更新Taskを含める
- [x] Decision Draft / Pending Approvalを含める
- [x] Recent Decision / Activity / Artifactを含める
- [x] Last AI Work Sessionと未解決事項を含める
- [x] Project境界を越えないことをTestする

## 9.2 Resume Package

Step 4: Overview / ResumeのRead HTTP APIをApplication Serviceへの薄いAdapterとして公開。任意Session指定は`session_id` UUID Query。Step 5でPhase 9 MCP Toolを公開済み。Work Session Write HTTP APIは契約のみで、今回のGate対象外。

- [x] 前回作業のCompleted / Changed / Blockedを取得する
- [x] Ownerの判断待ちを取得する — reason_kind別Collection、承認操作は実行しない
- [x] 次に推奨される行動候補を格納できるようにする — 既存HandoffのNext ActionをRead、Resume Pointと分離
- [x] Context Item IDと取得理由を返す
- [x] ContextのFreshnessを返す
- [x] `get_project_overview` をMCPへ公開する — Step 5、READ / UNPROTECTED
- [x] `get_resume_package` をMCPへ公開する — Step 5、READ / UNPROTECTED

## 9.3 AI Work Session

- [x] Work SessionのDomain / Schemaを定義する
- [x] Session ID / Project ID / Actorを記録する
- [x] Purpose / Input Query / Started At / Completed Atを記録する
- [x] 参照したContext Itemを記録する
- [x] 作成・更新したEntityを記録する
- [x] Result Summary / Open Questions / Handoffを記録する
- [x] Session失敗時も途中状態を安全に記録する
- [x] ActivityとWork Sessionを区別する

## 9.4 Handoff / Proposed Action

- [x] Completed / Changed / Decision Needed / Blocked / Next Actionを定義する
- [x] Ownerへ渡すHandoffを取得できるようにする
- [x] AI提案とOwner確定内容を区別する
- [x] AI提案からTaskを作成できるようにする — Owner判断後に既存create_taskで明示実行する。Proposalの自動実行はしない
- [x] Decision変更は既存Approval Boundaryを維持する
- [x] HandoffはWork Session内に保持し、`record_work_session`へ統合する — Step 5 HANDOFF Action
- [x] Open QuestionsはResume Packageへ含め、専用MCP ToolをPhase 9では追加しない

## 9.5 AI Write安全性

- [x] AI作成・更新EntityにAI Actorを記録する
- [x] Operation IDで一連の変更を追跡する — 1論理操作ごと、SessionのEntity ChangeからActivityへ辿る
- [x] Cross-project Writeを拒否する
- [x] Protected WriteがApprovalを迂回できないことをTestする
- [x] 一部成功・一部失敗時のError Contractを定義する — 1 Action / 1 Transaction、失敗時rollback
- [x] MCP Errorにcode / recoverable / request_idを含める

## Phase 9 Gate

- [x] AIがProject Overviewだけで現在状況を把握できる
- [x] Resume Packageから前回の続きへ移れる
- [x] Work SessionとActivityを区別して確認できる
- [x] AIの変更Entityを一覧できる
- [x] HandoffをOwnerが確認できる
- [x] Decision Approval Boundaryを維持する
- [x] MCP safeguardsが回帰しない
- [x] Backup / Restore対象へ新しいProject情報を含められる

### Phase 9 Design Contract decisions

- Step 5: 新3 MCP Toolを公開し20→23 Tool。Writeはrecord_ai_actionの8 Actionのみ。Step 6で実stdioとBackup / Restore後の新Process Resumeを含むEnd-to-End Acceptanceを完了。

- Step 5A: [Write Contracts](phase9-work-session-write-contracts.md)を確定し、AI専用Application entryでProject / Actor / Reference / Proposal / atomicityを保証。既存20 MCP ToolのBodyを保持してRequest ID metadataを追加。新Tool公開はStep 5、End-to-End AcceptanceはStep 6で完了。

- Step 3Aで[Read Model Contracts](phase9-read-model-contracts.md)を確定。運用20件 / Recent10件 / Question20件、Active Goals複数、Due <= now、Stale <= now - 7日、Status同順位の最新AI_AGENT Session、構造化Resume Pointと旧文字列互換を採用する。Step 3でRead Model本体を実装済み。

- Work Session Statusは`ACTIVE` / `COMPLETED` / `FAILED` / `ABANDONED`とする。状態遷移は`ACTIVE`から終端Statusへの一方向遷移に限定する。
- `Next Action`は推奨行動、`Resume Point`は実際の中断地点として分離する。Resume PointはEntityを伴わない作業も許可し、構造化された位置情報を必須とする。
- Handoff / Proposed Action / Open QuestionsはPhase 9 MVPでは専用Tableを作らず、Work SessionのVersion付きJSONへ保存する。
- MCPは`get_project_overview`、`get_resume_package`、`record_work_session`の3 Toolを基本とする。
- General Launcher UpgradeのPre-Migration BackupはPhase 8.8の未完了項目として保持し、Phase 13.1で回収する。

---

# Phase 10 — Daily Project Surface / Today / Resume UI

## 目的

Projectを開いた瞬間に、Ownerが「今どうなっているか」「今日何をするか」「どこから再開するか」を理解できる画面を作る。

## Step 3 Design Contract確定（2026-10-14）

D1〜D13と補完案1〜5はOwner承認済み。
Design Contractは既存ファイルへ文書反映済み。
正本ファイル：docs/phase10-step3-design-contract.md。
Design Contractの正本はGitリポジトリ内で管理する。リポジトリ外の既存ファイルは控えとして保持する。
Step 3C（Migration 0008 / Today Repository）はCOMPLETE。3D以降は未着手、S3-01〜16は全件NOT TESTED。
Step 3 COMPLETE、Phase 10 COMPLETEは未達。
今回の文書承認は実装開始承認ではない。

### Step 3Bの準備記録（2026-10-15）

Ownerの別途明示承認に基づき、[3B検証計画](phase10-step3b-test-plan.md)、
`backend/tests/test_phase10_contract_baseline.py`、本TODOの3ファイルだけを編集した。
基準はGitHub main `061a2aac09f37b0827f3d60b91e7d21fdccff086`。
元チェックアウトのmainは変更せず、隔離cloneの `phase10-step3b-preparation` に未コミット差分を保持する。

- [x] Schema列/型/NULL/制約、DTOの入力と応答、Today/Owner状態遷移表、fixture、S3-01〜16対応、3C〜3Gの検証計画を文書化
- [x] 既存Validatorのみの回帰テストを追加し隔離実行：25 PASS（初回0.14s、最終再確認は検証計画参照）
- [x] 関連既存テストを隔離実行：181 PASS、4 warnings、32.54s（今回の実測）
- [x] backend全体のRuff：All checks passed（今回の実測）
- [x] 0008、Today repositoryと隔離DB検証（Step 3C COMPLETE、末尾の最終レビュー参照）
- [ ] Owner/Today Service、HTTP、UIの実装と機能検証（3D以降、別承認）
- [ ] CAS、保存後JSONサイズ、部分更新、no-op、競合、時刻不変、実UI/Accessibility、0008 Backup/Restoreの実証

Validator正規化後の65,536 bytes境界は確認済みだが、保存文字列サイズの保証は未実装。
既存ValidatorのPASSを未実装ServiceのPASSに置き換えない。
S3-01〜16の機能Acceptance、Step 3 COMPLETE、Phase 10 COMPLETEは未達のまま。
Migration 0008の作成/実行、Production Code変更、commit/push、Merge、Deployは未実施。

### Step 3Bレビュー指摘修正（2026-10-15）

Owner承認の範囲で検証計画と本TODOを補完。既存Validator回帰テストは修正不要のため変更しない。
Owner HTTPとAI/MCPの経路分離、本人識別の保証限界、拒否後のDB/Activity不変、認証/Host/Origin、Restore/旧Token、Project分離、Approval/Decision、GET-onlyをSEC01〜20として具体化した。
Today整数revision（未作成0）とHandoff不透明文字列revisionを分離し、型混同/bool/不正値/欠落の拒否を明記した。
追加ケースは3D〜3Gの計画であり、全件NOT TESTED。S3-01〜16も全件NOT TESTEDを維持する。
今回の検証結果と成果物一致は検証計画の「指摘修正後の検証記録」に記録する。
指摘修正時の再実行：Validator25 PASS（0.11s）、関連既存181 PASS（31.97s、既存警告4件）、Ruff check/format PASS。
最終差分と再生成パッチ/ZIP/計画コピーの一致を提出時に確認する。新権限ケースの実行は未実施。
Step 3B再レビュー候補：GO。Step 3B最終完了とGitHub反映はOwnerの別承認が必要。
Production Code/0008/3C以降/commit/push/Merge/Deployは未実施。

### Step 3B最終レビュー・完了（2026-10-15）

Step 3B：COMPLETE。Ownerの「判断OKであれば反映まで行きましょう」という明示承認に基づく最終判定はPASS。
上記の別承認待ち・未コミット・commit/push未実施の記載は各準備時点の履歴であり、今回の承認と完了記録を現在状態とする。
正本のD1〜D13/補完案1〜5、SEC01〜20、revision型、GET read-only、テスト品質を独立レビューした。
修正版ZIPの3ファイルと計画コピーは隔離作業ファイルに一致し、提出パッチの逆適用checkもPASS。
今回再実行：Validator25件＋関連既存181件＝206 PASS、27.43s、既存Alembic警告4件。Ruff check/format、git diff --checkはPASS。
変更は検証計画・既存Validator回帰テスト・本TODOの3ファイルのみ。今回のcommitとmain反映はこの範囲に限定する。
SEC01〜20とS3-01〜16は全件NOT TESTED。Step 3 COMPLETEおよびPhase 10 COMPLETEは未達。
Production Code、Migration 0008、3C以降の実装、Deployは未実施。3C以降は別承認が必要。

### Todayの実装予定

- [ ] 専用bounded query、単一now、4優先区分、全tie-break、SQL LIMIT 21/最大20件/truncated
- [ ] Owner-local日付とtimezone（初期Asia/Tokyo）、DST、日跨ぎ保存拒否、自動繰越なし
- [x] Task参照表1つ、Migration 0008、uniqueとFK/RESTRICT、Taskデータ非複製
- [ ] SELECTED/DEFERRED/HELD/REMOVEDの状態遷移と保存
- [x] Project/date/timezoneごとにREMOVEDを含む20行、枠非回復、並行21行目拒否（Repository経由）
- [ ] 保存対象を候補上限とは独立表示、BLOCKED/Stale注意表示
- [ ] 延期/保留/解除の監査、Task期限/優先度/状態不変
- [ ] 既存Task管理画面への対象遷移、実完了状態と時刻の再取得
- [ ] revision/Task更新時刻、no-op、競合/rollback、再起動/Backup/Restore検証

### Owner Reviewの実装予定

- [ ] 同Project AI_AGENTの全4 Session状態の全Proposed Action Review
- [ ] Bodyのaction_id、採用/修正/却下/保留、DEFERRED再判断、確定3状態保護
- [ ] 元提案/対象外Handoff/Resume Point不変、Owner fieldsのみ更新
- [ ] Session.updated_at/last_seen_at/completed_at/status/operation_id/resume_point_json不変
- [ ] history更新後20件、保存UTF-8 65,536 bytesまで許容、超過拒否と既存データ保持
- [ ] handoff_revision、古いrevision409、現行revision同値no-op、専用判断時刻
- [ ] 判断とActivity同一Transaction、user_approved=NULL、副作用ゼロ
- [ ] GET専用Dashboard/Resume、既存Security/Approval/Decision、MCP23/AI8集合維持
- [ ] Keyboard/Focus/ARIA/390px/実200%、現行S3 Acceptanceと既存回帰（3F COMPLETEは維持。3G正式Acceptanceは未開始）

### 後続Stepの未完了

- [ ] Next Actionの直接判断（Step 3では参照専用）
- [ ] Top Action（10.1の既存未完了項目）
- [ ] Task成熟化（10.4の既存未完了項目）
- [ ] Context Health（10.1および後続品質工程）

後続Step番号は未固定。
10.3の採用/修正/保留と結果保存は、Step 3ではProposed Action専用Owner Reviewとして扱う。
Next Action直接判断を完了扱いにしない。

### Step 2統合後の注記

main基準SHAは037e9cf04ba71fb1c2b72504d732d6f35f16ec49。
下記Step 2実証結果の「Commit、Merge、Push、Deployは未実施」は検証当時の履歴である。
Step 2はこのSHAでmainへ統合済み。今回もCommit/Push/Merge/Deployは行わない。

## Step 2 実証結果（2026-10-14）

**Step 2 COMPLETE、Phase 10全体は未完了。**
既存Overviewに接続するDashboardとRead-only Resumeを実装し、S2-01〜12を確認した。
Backend451（再起動後の既存検証）、Frontend42（P1修正後の最終再実行）、実Edge100%/200%、390pxと既存Browser回帰はPASS。
Owner本人の修正後30秒評価もPASS。
P1の旧Context遅延応答を共通画面世代で拒否し、S2-05・S2-10を再検証してPASS。
Focus Raceの旧FAILは1440pxで非表示のメニューボタンへのfocusを前提にした試験誤りだった。表示中のProject選択欄にfocusが成立したことをassertし、旧成功・失敗後の保持を確認した。
実Edge100%/200%、390px、Keyboard/Focus/ARIA、既存Backup/RestoreのEdge回帰も最終コードでPASS。
Backendは今回再実行していない。Backend/API/Domain/Schema/Migration/MCPの差分なし。
範囲と証拠は[Step 2 Gate](phase10-step2-read-ui-gate.md)を参照。
Today、Owner判断の保存、Task成熟化、Context HealthとPhase 10全体Gateは後工程に残す。
Commit、Merge、Push、Deployは未実施。

## 10.1 Project Dashboard

- [x] Project Overview APIをDashboardへ接続する
- [x] 現在のGoalと状態を表示する（完了率や全件数は追加しない）
- [ ] Top Actionを表示する
- [x] Blocked Taskを表示する
- [x] Pending Approvalを表示する
- [x] Recent Decision / Activityを表示する
- [x] AI Last Sessionを表示する
- [ ] Context Healthを表示する

## 10.2 Today View

- [ ] Today候補の選定ルールを定義する
- [ ] Priority / Due / Blocked / Staleを表示する
- [ ] OwnerがToday対象を選択できる
- [ ] Today対象をTaskへ無理に複製しない
- [ ] 完了・延期・保留を記録する

## 10.3 AI Resume UI

- [x] 前回のHandoffを表示する
- [x] AI提案のNext Actionを表示する
- [ ] Ownerが採用・修正・保留を選択できる
- [ ] 選択結果をActivity / Work Sessionへ記録する
- [x] Open Questionsを表示する

## 10.4 Task最小成熟化

- [ ] Block理由を追加できる
- [ ] Human / AI ownershipを区別できる
- [ ] 次の行動をTaskへ記録できる
- [ ] Subtaskは必要最小限で追加する
- [ ] 依存関係は単純なBlocking関係に限定する
- [ ] Recurring TaskはPhase 10では実装しない

## Phase 10 Gate

- [ ] OwnerがProjectを開いて30秒以内に現在状況を理解できる
- [ ] 今日の候補Taskを確認できる
- [ ] Blocked / Approval / AI作業を発見できる
- [ ] 前回の作業地点から再開できる
- [ ] Dashboardが単なる件数表示になっていない

---

# Phase 11：MarkdownとProject Contextの最小参照

状態：新規範囲は未実装。
既存の内部ContextとMCPを再利用し、外部資料を読むための最小追加に限定する。

## 11.1 Source登録と読取り

- [ ] Ownerが明示した一般Markdown Folderと対象Projectを関連付け、参照を解除できる。
- [ ] 対応Encoding、拡張子、Include／Exclude、ファイル数とサイズの上限を定義する。
- [ ] Read-onlyで読み、原本への書込みを行わず、Root外参照、Path Traversal、Symlink／Junctionによる逸脱を拒否する。
- [ ] Source識別子、相対Path、Modified At、Size、Hash、取得時刻を保持する。
- [ ] 手動再読込で変更を反映し、内部ContextやDecisionを自動上書きしない。

## 11.2 MCPとContextへの最小統合

- [ ] Projectを明示した資料一覧／選択参照と既存Project Context取得をMCPから利用できる。
- [ ] Internal／External、出所、取得時点を区別し、件数と文字数の上限、欠落／切詰めを返す。
- [ ] 外部本文をUntrusted Dataとして扱い、本文中の命令を権限やSystem Instructionへ昇格させない。
- [ ] 別Projectの資料混入と、外部資料によるApproval迂回を拒否する。

## Phase 11 Gate

- [ ] 合成Markdown Folderで登録、手動再読込、MCP参照、解除が再現する。
- [ ] 原本不変、Project境界、Path安全性、上限とPrompt Injection境界を検証する。
- [ ] 登録先が読めない場合に正常な空資料と誤認させない最小エラーを返す。

外部全文のFTS5取り込み、高度なランキング、常時File Watch、多数Provider同期は延期する。
必須取得経路は資料の明示選択で成立させ、既存の内部FTS5検索は維持する。

# Phase 12：情報源と更新状態の基本管理

状態：外部Source管理の新規範囲は未実装。
Phase 11の最小エラーを、UIとMCPで継続的に確認できる状態管理へ整える。

## 12.1 出所と取得状態

- [ ] Sourceと対象Project、原本Path、原本更新日時、最終取得試行／成功時刻を表示する。
- [ ] 未取得、取得成功、変更検出、取得失敗、参照不能、未確認を区別する（状態名は契約時に確定）。
- [ ] 取得失敗時は原因の安全な要約と再読込手段を示し、最終成功データがあればその取得時点と古い可能性を明示する。
- [ ] 削除、権限不足、Encoding不正、上限超過を、資料なしという正常結果と区別する。

## 12.2 更新とContextへの反映

- [ ] 手動確認時のModified At／Size／Hash比較と経過時間に基づく基本判定に限定する。
- [ ] 再読込していない原本の最新性は未確認と表示し、古さと内容の誤りを同一視しない。
- [ ] UIとMCPのContext結果に出所、取得状態、最終成功時刻、欠落と切詰めを伝える。
- [ ] 再取得失敗や部分成功で、過去の正常取得状態を最新成功として更新しない。

## Phase 12 Gate

- [ ] 更新、削除、権限エラー、部分失敗、復旧を合成データで検証する。
- [ ] OwnerとAIが情報の出所、古さ、取得失敗を区別でき、再読込後に状態が回復する。
- [ ] 既存Decision履歴、Context予算と選択理由を回帰確認し、既存機能を再実装しない。

CH-01の高度なContext Health、Inbox→Knowledgeの自動整理、重複候補統合、Task／Decisionの品質採点、検索品質再評価、Hybrid Search、Embedding／Vector DB判断は延期する。
これらをWindows初期実用版のGateにしない。

# Phase 13：Windowsパッケージと安全な日常運用

状態：起動、保存、MCPとBackup／Restoreの基盤は実装済み。
最新製品の配布統合、一般更新の保護と実接続検証は未完了であり、本Phaseで成立させる。

## 13.1 安全な手動更新とPre-Migration Backup

- [ ] 現行／更新先VersionとSchemaを判定し、Unsupported Downgradeを拒否する。
- [ ] 既存DBのSchema変更前にBackupを作成し、検証成功後だけMigrationを開始する。
- [ ] Backup失敗、検証失敗、容量不足でMigrationを開始しない。
- [ ] 更新中のWRITEを制御し、Migration後にIntegrityと主要Dataを検証する。
- [ ] Migration失敗／中断時はRecovery Requiredで停止し、元Packageと検証済みBackupから復旧する手順を用意する。
- [ ] DBだけを旧版へ戻す危険なDowngradeを避け、対応するPackage／Schema／Backupの組を記録する。

## 13.2 Release Buildと初回起動

- [ ] 最新Frontend、Backend、Migrationと必要ResourceをOne-folder Packageへ同梱する。
- [ ] Python／Node.js未導入のClean WindowsでZIP展開後にEXEから起動する。
- [ ] Single Instance、Port競合、Health成功後のBrowser表示、Tray Open／Exitと正常Shutdownを検証する。
- [ ] 起動失敗と復旧待ちをOwnerが確認できるエラー表示／ログを提供し、残存Processを確認する。
- [ ] Version、Commit SHA、Schema、Data／Artifact／Backup Root、最終BackupとMCP状態を診断で確認できる。
- [ ] Version付きZIPとSHA-256、初回利用／終了／手動更新／復旧手順を作成する。

## 13.3 ChatGPT／CodexとのMCP実接続

- [ ] ChatGPTとCodexそれぞれの実Client、Version、接続方式、設定、必要条件と制約を記録する。
- [ ] 現行stdio構成が各Clientで使えるかを実確認し、接続方式の不足は実装前に最小構成を設計する。
- [ ] localhostのstdio ServerがChatGPTから直接利用可能とは仮定しない。Remote公開が必要な案は既存のLocal-only境界を変更するため、別途設計とOwner判断を要する。
- [ ] 最新Packageで各ClientからProject Context／Markdown取得、Overview／Resume、Task等の許可WRITE、Decision Draft→Approvalを確認する。
- [ ] 接続解除、再起動、再接続、エラー通知とデータ保存先の一致を確認する。
- [ ] AIの直接確定禁止、Request／Activity追跡、Project境界を維持する。

## 13.4 保存とBackup／Restoreの総合検証

- [ ] ApplicationとUser Dataを分離し、標準のLOCALAPPDATA相当と明示設定したRootでUI／MCPが同じDataを扱う。
- [ ] Project／Goal／Task／Decision／Context／Artifact、Today、Work Session／Handoffを作成し、終了／再起動後の保持を確認する。
- [ ] 最新PackageでBackup作成、検証、空の隔離環境へのRestore、再起動とAI再開を確認する。
- [ ] 外部Markdown原本をBackup済みと誤認させず、Source登録／Cacheの復元範囲と原本再接続手順を定義する。
- [ ] 対応旧Schemaから更新し、ID、関連、時刻、Artifactと既存履歴の保持を確認する。
- [ ] Process Kill、Port競合、容量不足、破損Backup、Missing Artifact、Stale Approval、不正MCP入力で安全停止／復旧を確認する。

## Phase 13 Gate

- [ ] Phase 11と12の最小範囲がPackage内で利用できる。
- [ ] Clean Windowsで起動、終了、再起動とデータ保持が再現する。
- [ ] ChatGPTとCodex双方で実接続とAI作業再開を確認し、Clientごとの証跡と制約がある。
- [ ] 手動更新前の検証済みBackup、Migration失敗時の停止とRestore復旧が再現する。
- [ ] Core／Approval／Backupの回帰とOwnerの日常操作確認が完了し、Critical Bugと復旧不能状態が残っていない。

接続未検証や更新保護の未実装を、既存MCP Tool／Phase 0 EXE／Phase 8 Restoreの実績で完了へ読み替えない。
試験は隔離Rootと合成データを使い、Owner実データでの切替、公開とDeployは別判断とする。

## 延期項目と実装順序

初期配布はZIP展開とEXE起動、手動更新を基本とする。
Installer、Code Signing、一般販売向け導入体験、Auto Update、Windowsログオン時の自動起動、追加の常駐機能、多人数／組織／Account、Cloud Syncは延期する。
既存TrayとBrowserを閉じた後のBackend動作は継承する。
TX-01 Subtask、TX-02 Task間Blocking、NA-01 Next Action直接判断、軽微なUI改善、W01〜W03と既存留保は独立バックログで追跡し、削除や解決済み扱いにしない。

実装順序は、Phase 10基準固定→Phase 11最小参照→Phase 12基本状態管理→Phase 13総合Gateとする。
Phase 13のPackage成立性、更新保護と両Clientの接続方式調査は独立して先行できる。
高度な検索や知識管理の完了を待たず、最小参照が成立したらPackage統合へ進む。
この順序は旧来の「上位Phaseの全機能を完了してから次へ進む」規則に優先する。


---

# MVP後まで保留する項目

以下はMVPを遅らせないため原則保留する。

- [ ] Dark Theme
- [ ] Kanban View
- [ ] Advanced Analytics
- [ ] Vector Database
- [ ] Embedding Search
- [ ] Knowledge Graph Visualization
- [ ] Cloud Sync
- [ ] Mobile App
- [ ] Team / Account
- [ ] Billing / Subscription
- [ ] Plugin Marketplace
- [ ] Workflow Builder
- [ ] Generic Shell Agent
- [ ] Auto Update
- [ ] Installer
- [ ] Code Signing
- [ ] Incremental Backup
- [ ] Deduplicated Backup
- [ ] Cloud Backup
- [ ] Database Encryption
- [ ] 独自AI Chat UI

---

# MVP最終Acceptance Scenario

以下は最新Windows Packageで再検証する総合Gateであり、既存Core機能がすべて未実装という意味ではない。

- [ ] 最新Release Packageの`AIProjectOS.exe`を起動する（開発Launcherで代替しない）
- [ ] BrowserでProjectを作成する
- [ ] Goal / Task / Decision / Context / Artifactを登録する
- [ ] ChatGPTとCodexそれぞれからMCP実接続する
- [ ] Ownerが自然文でProjectの状況を伝える
- [ ] AIがProject Overviewを取得する
- [ ] AIがResume PackageとContext Packageを取得する
- [ ] AIが次の行動候補を提示する
- [ ] Ownerが候補を採用・修正・保留する
- [ ] AI Work Sessionを開始する
- [ ] AIがTask / Context / Noteを安全に更新する
- [ ] AI WRITEがActivityとWork Sessionへ記録される
- [ ] AIがDecision Draftを作成する
- [ ] AIがActivationを要求する
- [ ] OwnerがBefore / Afterを確認してApproveする
- [ ] DecisionがACTIVEになる
- [ ] HandoffへCompleted / Blocked / Next Actionが残る
- [ ] 別AI SessionからProjectを再開できる
- [ ] Full Backupを作成する
- [ ] 別環境へRestoreする
- [ ] Project Data / Work Session / Handoff / Artifactが復旧する

この一連のScenarioが成立した時点を、個人用AI行動支援OS MVPの完成基準とする。

## Step 3C 隔離実装の停止記録（2026-10-15）

判定：STOP。Step 3Cは未完了。Owner承認内の未コミット実装を隔離cloneへ保持する。
開始時・停止時のGitHub main、およびclone HEADは ad0e13b8a050247568c6d032fdf26ed00ea852d7。
ブランチ：phase10-step3c-implementation。Windowsローカルチェックアウトにはアクセスしていない。
0008、TodayTaskSelectionRow、Today Repository、専用Read/Write UoW、テストを追加したが、動作合格は未確認。

実行環境：Python 3.12.0、既存グローバルsite-packages、依存追加/更新なし。
PYTHONPATHは隔離clone/backend、PYTHONDONTWRITEBYTECODE=1、AI_PROJECT_OS_DATA_DIRとbasetempはchat/work内。
既存autouse fixtureで各テストのデータをtmp_pathへ分離する。

実行コマンド（隔離clone/backend）：
```powershell
python -m ruff format app/infrastructure/today.py app/infrastructure/models.py migrations/versions/0008_today_task_selections.py tests/test_migration_0008.py tests/test_today_repository.py tests/test_today_backup_restore.py tests/test_migration_0007.py tests/test_restore_core.py
python -m pytest -q -x -p no:cacheprovider tests/test_migration_0008.py tests/test_today_repository.py tests/test_today_backup_restore.py tests/test_migration_0007.py tests/test_restore_core.py --basetemp=..\..\step3c-tmp-targeted
```
format：6 files reformatted、2 files left unchanged、exit 0。
pytest：1 failed、1 warning、2.11s、exit 1。-xにより最初の失敗で停止。
empty→0008のFK反映検査でSQLAlchemy InspectorのoptionsにondeleteがなくKeyError。
FK制約不備かInspector検査方法の問題かは未確定。修正・再実行はしていない。
独立接続競合、rollback、Project分離、候補順序/完全tie-break、UTC/DST、旧新Backup/Restore、既存全回帰はNOT TESTED。
Ruff lint/check、全体format checkはNOT TESTED。git diff --check：停止記録を含む差分でPASS（exit 0）。
SEC01〜20、S3-01〜16は全件NOT TESTED。Step 3/Phase 10 COMPLETEではない。
実データMigration、3D以降、commit/push、Merge、Deployは未実施。
停止理由：承認時の検証失敗STOP条件。再開にはFK検査の切り分け・修正と残検証が必要。

## Step 3C 最小修正・再検証 2026-10-15 — STOP

前回ブランチphase10-step3c-implementationと未コミット10ファイルを保持。開始時に前回ZIP10ファイルとのバイト一致を確認。
開始・終了時のGitHub mainとclone HEADはad0e13b8a050247568c6d032fdf26ed00ea852d7。
Design ContractはHEADと一致。3B計画とTODOの既存差分は前回停止記録のみと照合。

原因はテスト前提：SQLAlchemy 2.0.51 / SQLite 3.42.0でinline REFERENCESのInspector optionsが空。
実sqlite_master DDLとPRAGMA foreign_key_listでは両FKがRESTRICT。
使用中SQLiteDialect.get_foreign_keysのソースでinline制約のoptionsを解析しないことも確認。
Migration・製品コードは今回変更しない。
今回の変更：
- test_migration_0008.py：Inspector参照先、PRAGMAのFK2本・参照先・on_delete=RESTRICT、実DDL、foreign_keys=ONを厳密照合。既存参照先削除拒否試験を維持。
- test_today_backup_restore.py：0007 BackupはVALID_REQUIRES_MIGRATION、0008はVALIDへ期待値を修正（正本計画準拠）。
- test_today_repository.py：競合の両実行順、先行rollback、busy、UPDATE後例外・flush失敗rollbackを追加。
- TODOと3B計画に本記録を追記。前回記録は履歴として保持。

実測：
- 修正前単独再現：1 failed、1 warning、1.41s。
- FK修正後単独：1 passed、1 warning、0.78s。
- 初回対象再実行：18 passed、1 failed、19 warnings、4.50s（0007 Backup期待値）。
- 追加Repository検証：12 passed、10 warnings、1.60s。
- 最終対象5ファイル：62 passed、167 warnings、24.03s。
  empty/0007→0008、DB制約/RESTRICT、Repository、並行21件目、rollback、UTC/DST、旧新Backup/Restore、既存0007/Restore試験。
- Backend全体回帰（-x）：88 passed、1 failed、5 warnings、19.29s。
  tests/test_migration_0005.py:115がhead更新後に0007を期待し、実0008と不一致。
  承認10ファイルの範囲外なので未変更、STOP。全体回帰PASSではない。
- Ruff check：PASS。format --check：130 files already formatted。git diff --check：PASS。
- sandbox内の対象/全回帰2実行は出力停止により中断（exit 1、集計なし）。PASSに数えずsandbox外で再実行。
- 警告はAlembic path_separator未設定のDeprecationWarning。

残課題：test_migration_0005.pyの期待値修正は範囲追加の承認が必要。その後全体回帰再実行。
全tie-break/マイクロ秒、同一自然キーの独立接続競合、MISSING/所属不整合の保存読取など、計画全ケースの網羅は未完了。
SEC01〜20、S3-01〜16は全件NOT TESTED。Step 3C、Step 3、Phase 10は未完了。
D:\Git\ai-project-osアクセス、実データMigration、3D以降、承認外編集、依存追加、commit/push、Merge、Deployは未実施。

## Step 3C 再開・完了検証（2026-10-15）

判定：Step 3C範囲 GO。隔離clone HEAD/branchとGitHub mainはad0e13b8a050247568c6d032fdf26ed00ea852d7 / phase10-step3c-implementation。
開始時の未コミット15ファイルは前回manifestと全件SHA-256一致。既存差分を保持。
jsdomは既存package.json/lockfileに宣言済みで、npm ci --ignore-scripts --no-audit --no-fundにより隔離frontendへ39 packagesを復元。宣言・lockfile無変更、node_modulesは既存ignore対象。
製品コード・Migrationの追加変更なし。承認済みtest_today_repository.pyへ全tie-break、µs/当日終端、SQL LIMIT21と上限外高優先Task、同一自然キー独立接続競合、MISSING/所属不整合保存参照の5ケースを追加。
Backend全体回帰：501 passed、466 warnings、190.54秒、exit 0。
全体回帰のcollection後に追加した5ケースは対象5ファイルで独立実行し、最終対象は67 passed、172 warnings、28.69秒、exit 0。既存62件も再検証。製品コードは両実行で同一。
Frontend全体：42 pass、fail/skip/cancel 0、4249.8708ms、exit 0。実ブラウザE2Eは未実行。
Ruff check/formatとgit diff --check：PASS。警告は既存Alembic path_separator未設定。
empty/0007→0008、DB制約、20行上限、独立接続21件目/両順序/rollback、Project分離、候補SQL/UTC/DST、旧新Backup/Restoreと全体回帰を確認。
本記録以前のSTOPとNOT TESTEDは当時の履歴。本記録でStep 3C対象のみ更新する。
SEC01〜20/S3-01〜16は全件NOT TESTED。Service/HTTP/UI/認可の新機能Acceptanceは後工程であり、Step 3/Phase 10全体は未完了。
D:\Git\ai-project-osアクセス、実データMigration、Step3D以降の実装、新規依存追加・lockfile変更、commit/push、Merge、Deployは未実施。差分は未コミット15ファイルで保持する。
成果物：本チャットoutputsの報告・実測log/XML・patch・15ファイルZIP・SHA-256 manifest。


## Step 3C 最終レビュー・完了（2026-10-15）

**Step 3C COMPLETE / GO。** Ownerは最終レビュー、発見不具合の最小修正、全条件PASS時のGitHub main反映まで明示承認済み。
基準SHA：ad0e13b8a050247568c6d032fdf26ed00ea852d7。隔離branch：phase10-step3c-implementation。開始時にmain/HEAD一致、15ファイルの前回manifest/ZIP/patch一致を確認。

独立検証で候補の不正due_at/created_atが共通SQL変換によりNULL扱いされ、計画の停止条件を満たさない不具合を再現（3 PASS/2 FAIL）。Ownerの継続修正指示後、Today Repositoryで同じsnapshotの候補母集団にEXISTS検査を追加し、並べ替えとLIMIT21より前にValidationErrorで停止するよう修正した。共通read_time.py・既存Dashboard/Resumeは無変更。
上限外の不正時刻、timezoneなし時刻、実在しない日付、他Project/Archive/終端の除外を18ケース追加。修正前の独立テストは変更せず5 PASSとなった。
初回の独立検証にはdefault値の引用符表記とWITHOUT ROWID表に関する検証スクリプト側の2失敗もあったが、意味同値の正規化と全行比較へ修正して製品問題と切り分けた。Migration/Metadata実体の不一致はない。

最終実測：
- Backend全体：524 passed, 489 warnings in 155.19s (0:02:35)、exit 0。対象5ファイル85 PASSをこの全体実行に含む（別加算しない）。
- 独立検証：5 PASS、6 warnings、1.41秒、exit 0。実Migration/Metadata、PK/NOT NULL、全表読取不変性、不正時刻停止。
- Frontend全体：42 PASS、fail/skip/cancel 0、4399.3599ms、exit 0。frontendのコード・依存宣言・lockfileは基準SHAと同一。
- Ruff check/format：PASS（130 files already formatted）。git diff --check：PASS。
- empty/0007→0008、DB制約、REMOVED含む20行上限、独立接続21件目/両順序/先行rollback、条件付きUPDATE、Project分離、SQL完全順序/LIMIT21、UTC/DST、旧新Backup/Restoreを確認。

差分は既存15ファイルの範囲内。最終レビューで更新したコードはtoday.pyとtest_today_repository.pyのみ。既存Migration履歴、共通時刻処理、Service/API/MCP、既存Frontend、依存は変更しない。
候補20件/truncated、入力・業務状態遷移・Task更新時刻・revision/no-op判断・Activity原子性は3D、Owner認可/HTTPは3Eの責務として保持。Repositoryの条件付きUPDATEをService/HTTP Acceptanceの合格とは扱わない。
SEC01〜20およびS3-01〜16は全件NOT TESTED。実ブラウザ/Accessibility/Owner評価は未実施。Step 3全体・Phase 10全体は未完了。
実データMigration、Step3D以降の実装、Deployは実施しない。先行する未着手・STOP・未コミット保持・反映未承認の各記載は当時の履歴であり、本節をStep3Cの現在状態とする。
本節はcommit直前の完了記録で、push成功自体を先取りしない。反映Commit、remote SHA、push後cleanの実測は提出する最終報告に記録する。


## Step 3D Application Service 完了検証（2026-10-15）

判定：Step 3D範囲 GO。基準main/隔離clone HEAD：bb1de6f8c17b2d3c88f5b89d8780785a94489e4d。branch：phase10-step3d。
Owner確定6判断に従い、TodayService.read/write、OwnerReviewService.read/decide、厳密入力、revision/no-op、原文Handoff CAS、Activity原子性を実装。
全Handoff writerを列挙し、record_handoffとrecord_ai_action(HANDOFF)の両経路をロック後検証・Owner履歴保護・保存UTF-8上限検査で保護。初期Session生成はHandoffなし。
Todayは既存3C UoW/Repositoryを利用し、Migration/Metadata/Repository/DB leaseの既存実装は変更しない。
Owner判断はhandoff_jsonのみ条件付きUPDATE。Session全時刻/status/operation_id/resume_point_json、他actionと対象外JSON値を保持。
Backend全体：692 passed, 489 warnings in 210.49s (0:03:30)。新規Service 168件を全体に含む。別実行168 PASSを重複加算しない。
Frontend全体：42 PASS、fail/skip/cancel 0、5649.4402ms。既存lockfileどおり39 packages復元、依存宣言・lockfile無変更。
Ruff check/format（135 files）とgit diff --check：PASS。
初回新規テスト4失敗は終端Session完了時刻と正規化サイズを含まないfixtureが原因。fixtureを契約どおり修正し、制約・assert・上限検査を維持。追加テストのimport不足も修正。
sandbox内Backend全体は最初のAPI試験で進行せず中断、exit1・集計なし。sandbox外で同一隔離cloneと別一時DBを使って再実行し上記結果。中断をPASS扱いしない。
新Migration/依存/lockfile/認証境界変更、実データ操作、対象外Production Code変更なし。既存テストの削除/skip/弱体化なし。
差分は未コミットで保持。commit/push、Merge、Deployは禁止に従い未実施。
3E HTTP/Owner認証ルーティング、3F UI、3G機能Acceptance、MCP公開変更は未実施。
SEC01〜20/S3-01〜16は全件NOT TESTED。既存回帰PASSを新機能Acceptance PASSへ置き換えない。Step 3/Phase 10全体は未完了。
初回全体683 PASS/9 FAILは、PYTHONPATH不足によるsubprocess7件と旧Owner fixture2件が原因。参照パスを明示し、既存2テストのfixtureだけ実Owner Serviceへ変更して全回帰を再実行。元assertと拒否検査を維持。
詳細実測・変更一覧は今回outputs/phase10-step3d-report.md、log/XML/patch/ZIP/manifestへ記録。


## Step 3D 最終独立レビュー・完了（2026-10-15）

**Step 3D COMPLETE / GO。** Ownerは最終レビュー、承認済み範囲の修正、全条件PASS時のGitHub mainへのcommit/pushを今回明示承認した。
開始時のGitHub mainと隔離clone HEADはbb1de6f8c17b2d3c88f5b89d8780785a94489e4d、branchはphase10-step3d。未コミット10ファイルを前回manifest/ZIP/patchと全件照合し一致、追加変更混入なし。
正本Design Contract/3B計画/TODO、3C Repository/Migration、全Handoff writer、Activity、Validator/Read Model、Approval/Decision/MCP/DB leaseとテストを実装差分からレビューした。
独立6ケースは修正前1 PASS/5 FAIL。既存Validatorが許容するproposed_actions:nullでTypeErrorになる互換性不具合と、未知DB障害がSQL/内部情報付き例外のままService外へ出る不具合を再現した。
前者は既存Validatorの意味に従い、読取り時だけ空提案として扱う。保存原文のnullは読取りや拒否時に変更しない。従来/AI writerの既存raw比較も同じ扱いにした。
後者は既知SQLite BUSY/RECOVERY/SNAPSHOT/TIMEOUTだけConflictError、それ以外のSQLAlchemy障害は安全なInternalErrorへ変換。Readにも適用し、再送なし。HTTP/認証/MCPの公開境界は変更しない。
回帰12ケースを承認済みtest_phase10_services.pyへ追加。既存未知DB障害の期待を安全なInternalErrorへ厳密化し、秘密文字列非公開のassertを追加。テスト削除/skip/弱体化なし。
最終Backend全体：704 passed, 489 warnings in 197.96s (0:03:17)、fail/error/skip=0。Service180件を含み重複加算しない。
独立6件を含む対象再実行：186 PASS、34.61秒。Frontend全体：42 PASS、fail/skip/cancel=0、4536.2038ms。
Ruff check/format（135 files）とdiff --check、最終10ファイル/ZIP/SHA-256/patchの整合性検査：PASS。
全Handoff writerでOwner判断/原proposal保持、原文CAS、Session保護列/対象外値不変、Activity原子性、独立接続の両順序、DB leaseを確認した。
新Migration/0008変更/依存/lockfile/範囲外Production Code変更はない。Frontend/Router/MCP公開/Approval/Decision/旧Read Model/DB leaseは基準SHAと同一。
本節はcommit直前の完了記録。push成功を先取りせず、反映Commit/remote SHA/内容一致/cleanは今回outputs/phase10-step3d-final-review-report.mdへ実測で記録する。
過去の未コミット保持/反映禁止/Step3D未着手は当時の履歴であり、今回承認と本節をStep3Dの現在状態とする。
SEC01〜20/S3-01〜16は全件NOT TESTED。Step3E以降、実データMigration、Deployは未実施、別承認。Step3/Phase10全体は未完了。


## Step 3E HTTP APIとSecurityの完了検証（2026-10-16）

**Step 3E COMPLETE / GO（HTTPと承認済みSecurity修正の範囲）。**
基準mainと隔離clone HEADは61150d359937aeb231fb9535a37963576755035b。
branchはphase10-step3e-http-security。
開始時と完了前のremote mainを照合し、基準SHAと一致した。
D:\Git\ai-project-osは使用していない。

Today GET/PUT、Owner Review GET、Owner Decisions POSTの4 APIを既存Serviceへ接続した。
成功とno-opは200、GET date必須、未知queryと重複queryは422とする。
厳密DTO、nullと欠落、Task時刻、revision、opaque Handoff CASを維持する。
入力と未知例外の秘匿処理は新APIに限定する。
Service、Repository、既存認証policy、MCP公開集合は変更していない。

先行試験でContent-Length過少申告、負数、Request ID不正値を再現し、Ownerから共通Middlewareの最小修正承認を得た。
実受信bytesの事前上限検査、Lengthの厳密検証と実長照合、不正Request IDの安全なUUID置換を実装した。
正規multipartの既存例外を維持し、JSON parameterへのmultipart文字列偽装は例外としない。
Bearer、Host、Origin policyと1 MiB上限を維持する。
実HTTPパーサーはLengthで要求を区切るため、過少申告時にASGIが受信していない余剰bytesまで同一要求とみなす保証はしない。
前回のauto指定試験はhttptoolsであり、Length:1から下流へ渡る本文は1 byteだった。
前回のh11表記は今回の最終独立レビューで訂正した。

実測Backend全体：865 passed、fail/error/skip=0、181.378秒。
新HTTP API 143件とSecurity 18件を含む（別加算しない）。
Frontend全体：42 PASS、fail/skip/cancel=0、4339.7574ms。
Ruff check、format --check（139 files）、git diff --checkはPASS。
既存MCP 23 ToolとAI 8 Actionを名称集合で検証し、新Owner操作は公開していない。
実Service HTTP、実HTTPサーバー4 API、攻撃入力、独立SQLite接続競合、20行上限、Activity flush/commit rollback、HTTP/DB lease、Restore marker/世代拒否、別プロセス旧Token拒否を確認した。
最終レビューで深いJSONが共通Envelopeを返さない不具合を再現（5 PASS/1 FAIL）し、新API内で修正後6 PASS、最終全体回帰で再確認した。

変更は上記APIとMiddleware、対応3テストと3文書の計11ファイル。
Migration、依存宣言、lockfile、Service、Repository、Frontend、MCP公開に差分なし。
commit/push/Merge/Deployは禁止どおり未実施で、隔離ブランチに未コミット差分を保持する。
SEC01〜20/S3-01〜16は全件NOT TESTED。
3F UI、3G Final Gate、実データMigration、Deployは未実施。
Step 3全体とPhase 10全体は未完了。
過去のSTOP記録は当時の履歴であり、今回の承認と検証でStep 3E対象のみ更新する。


## Step 3E 最終独立レビューと反映承認（2026-10-16）

**Step 3E COMPLETE / GO。**
Ownerは今回、最終レビュー、承認済み範囲の最小修正、全条件PASS時のGitHub mainへのcommit/pushを明示承認した。
開始時remote main、隔離branch phase10-step3e-http-securityのHEADは61150d359937aeb231fb9535a37963576755035b。
前回manifest/ZIPと未コミット11ファイルをすべて照合し一致した。
未承認ファイルの混入なし。D:\Git\ai-project-osは使用していない。

契約第1〜10節、Service、HTTP差分、共通Security、lease、MCP集合とテスト内容を独立レビューした。
前回報告のh11表記は誤りで、autoが選んだ実装はhttptoolsだった。
今回両パーサーを明示指定し、4 API、サイズ、chunked、Request IDを検証した。
Length:1と大量の余剰bytesに対しhttptoolsは本文1 byteを処理し、h11は今回の試験で前段400を返した。
ASGIに届かない余剰bytesをMiddlewareが413にする保証とは区別する。
前段の拒否Status、header正規化、アプリEnvelope/Request IDが付かない応答をMiddlewareの保証へ含めない。

異常認証入力2件で未処理例外を再現した。
非ASCIIのBearer値によるTypeError、構文不正OriginのURL parser ValueErrorを同じMiddleware内で扱い、既存の401/403拒否policyを維持した。
正常Bearer/Host/Originの許可条件、Origin欠落許容、GETのOrigin非検査、session.pyは変更していない。
再現2 FAIL→修正後2 PASS、両実HTTPパーサーを含む14件もPASS。
子プロセス試験のimportパス依存も、同じテストファイルで明示PYTHONPATHを設定して修正した。
既存assertを削除せず、元のhttptools期待値を維持してh11用の前段拒否期待と下流bytes検査を追加した。

最終Backend全体：923 passed, 491 warnings in 287.96s (0:04:47)、fail/error/skip=0。
HTTP API148件、共通Security71件を上記に含む（別加算しない）。
Frontend全体：42 PASS、fail/skip/cancel=0、20005.2613ms。
分割受信の1 MiB境界、実bytes超過と不正Lengthで下流未呼出し、正常本文のbyte同一性、切断時未実行を独立検証した。
GET/POST/PUTの正常/早期拒否のRequest ID、Activityへ安全な値だけが渡ることも確認した。
既存API、CAS/rollback、HTTP/DB Restore lease、旧Token、MCP23/AI8名称集合の回帰はPASS。
Ruff check/format（139 files）、git diff --check、許可11ファイル集合、ZIP/SHA-256/patchの整合性を確認した。

新規Migration、依存宣言、lockfile、Service/Repository、MCP公開、Frontendに差分なし。
本節はcommit直前の完了記録であり、push成功を先取りしない。
反映Commit、push後remote main、内容一致、cleanの実測は今回outputs/phase10-step3e-final-review-report.mdへ記録する。
過去の反映禁止や未コミット保持は当時の履歴であり、今回承認と本節を現在状態とする。
SEC01〜20/S3-01〜16は全件NOT TESTED。
Step 3F UI、3G Final Gate、実データMigration、Deployは未実施。
Step 3全体とPhase 10全体は未完了。

## Step 3F Today／Owner Review UI 隔離実装（2026-10-16）

本節は先行実装時の判定履歴。最新のOwner決定と完了状態は末尾「最新Owner決定：Phase 10アクセシビリティ方針」を正とする。

**条件付きGO／Owner実聴待ち。Step 3F COMPLETEではない。**
Owner承認済み計画と推奨案6項目を採用。実聴はOwnerのWindows実機で別途検証する方式へ変更済み。
基準main／隔離clone HEAD：aa4a58253da2971a1cb1ddab5b55d55b595ab56c、branch：phase10-step3f-ui。
Today／Owner Review／確認dialog、Task対象遷移、CAS409、結果不明GET照合、日跨ぎ、timezone別計画、画面世代、Restore遮断、離脱確認を実装。
変更はFrontend3、テスト2、文書3の8ファイル。Backend、Migration、依存宣言・lockfile、MCP公開は変更しない。
Frontend全体66 PASS（新規24を含む）、fail/skip/cancel=0、4568.4292ms。
Backend全体923 PASS、491 warnings、239.58秒、fail/error/skip=0。
実API／実Edge、390px、実200%（DPR2）、Keyboard／ARIA、既存Dashboard／Resume、既存Backup／Restore回帰はPASS。
Screen reader実聴はNOT TESTED（Owner実機検証待ち）。ARIAで代替PASSとしない。
SEC01〜20／S3-01〜16、Step 3G Final GateはNOT TESTED。Step 3全体・Phase 10全体は未完了。
commit／push／merge、Deploy、実データMigrationは未実施・未承認。D:\Git\ai-project-osは使用しない。
修正履歴、保証範囲、未検証事項とOwner実聴手順は[Step 3F UI Gate](phase10-step3f-ui-gate.md)へ記録。

## 履歴：Step 3F Gate再評価（先行Owner決定、最新方針は末尾）

**Step 3F COMPLETE候補／Ownerの正式承認待ち。COMPLETEには変更しない。**
Narrator実聴は3Fの任意・推奨検証（Non-blocking）へ変更。
Keyboard、Focus、ARIA、390px、実200%、API、Security、Restore、Owner Review機能は必須のまま。
Owner報告済みのToday Tab移動・項目名と内容の読み上げ・通常保存・timezone取消／承諾・未保存変更非引継ぎはPASS。
通常情報はOwner確認済み部分だけPASS。未確認のOwner Review／特殊状態／拡大時等の実聴はNOT TESTED（Non-blocking）。
「4の1」とクリック位置不一致は原因未確定の観察事項として残し、ARIAで代替PASSや解決済みにはしない。
既存実装・テストの提出時SHA-256一致と保存ログ／JSONを再照合した。今回はテスト再実行なし。
先行実測Frontend66 PASS、Backend923 PASS、実API／Edge、Keyboard／ARIA／390px／実200%、Security／Restore、既存画面回帰を根拠に、3F必須Gateの未完了項目なしと評価。
Owner Review機能は先行DOM／Backend／実API・Edgeで検証済み。未実施のOwner本人の実聴と混同しない。
更新はGate文書・TODO・09_ui・Design Contract・3B検証計画の5文書のみ。機能、テスト、Backend、依存、Security Boundaryは変更しない。
撤去済みの追加Owner実聴fixtureは再作成せず、その試験を今回の必須Gate根拠に追加しない。
SEC01〜20／S3-01〜16、Step 3G Final GateはNOT TESTED。正式AcceptanceとS3-13 Coverageは省略しない。
Step 3全体・Phase 10全体は未完了。commit／push／merge、Deploy、実データMigrationは未実施。
必須Gate対応表とOwner実聴の限定範囲は[3F UI Gate](phase10-step3f-ui-gate.md)を参照。

## 最新Owner決定：Phase 10アクセシビリティ方針（2026-10-16）

**Step 3F COMPLETEのOwner承認を維持。Step 3G正式Acceptanceは未開始。**
Windows Narratorを含むScreen reader実聴をPhase 10の必須Gate・Acceptance・未完了項目・任意を含む検証予定から削除する。
以前の実聴待ち、Non-blockingの未実施一覧、今後の実聴予定は現行TODOに引き継がない。
先行判断・過去の実測・Ownerの実施済みPASS・原因未確定の観察事項は履歴として保持し、未実施をPASSへ変更しない。

- [x] 実聴要件の撤去を3F Gate、UI仕様、Design Contract第7／8節、3B計画G01と本TODOへ反映
- [x] Keyboard／Focus／ARIA／390px／実200%、API／Security／Restore、Owner Review機能の要件を維持
- [ ] Step 3G：現行SEC01〜20／S3-01〜16の正式Acceptance（今回未開始、NOT TESTED）
- [ ] Step 3G Final Gate、Step 3全体・Phase 10全体の完了判定

Acceptance差分はS3-13の実聴部分のみ。G01からも同部分を削除する。
SEC01〜20と他のS3条件、S3-16の30秒Owner評価は変更しない。
今回の変更は5文書だけ。Production Code・テスト実装・Security Boundary・依存関係・Migrationは変更しない。
テスト再実行、Step 3G正式Acceptance、commit／push／merge、本番Deploy、実データMigrationは行わない。
詳細は[3F UI Gate](phase10-step3f-ui-gate.md)の最新方針と[Design Contract](phase10-step3-design-contract.md)の現行S3-13を参照する。


## Step 3F COMPLETE・最終統合承認（2026-10-16）

**Step 3F COMPLETE。OwnerがGitHub mainへのcommit・安全な統合・通常Pushを承認。**
直前までの「反映未承認」「テスト再実行なし」は各先行作業時点の監査履歴である。

- [x] 提出済みFrontend・テストと最新方針文書のハッシュ一致、承認範囲10ファイルを確認
- [x] origin/mainは基準aa4a58253da2971a1cb1ddab5b55d55b595ab56cと一致し、基準以降の変更なし
- [x] Frontend全体66 PASS、Backend全体923 PASS（491 warnings、246.48秒）を今回再実行
- [x] Ruff check PASS／format --check 139 files、実API・実Edge Today／Owner Review E2E PASS
- [x] Keyboard／Focus／ARIA、390px、実200%（DPR2）、API／Security／Restore、既存画面回帰 PASS
- [x] Backend/API契約、Security Boundary、Migration、依存、MCP集合への変更なし、差分検査PASS
- [x] Step 3F必須Gate全件PASS、COMPLETE承認を最終評価へ反映
- [ ] Step 3G：SEC01〜20／S3-01〜16正式Acceptance（未開始、NOT TESTED）
- [ ] Step 3G Final Gate、Step 3全体・Phase 10全体の完了判定（次のOwner指示待ち）

Screen reader実聴はGate・Acceptance・未完了項目・検証予定から除外済み。過去の実施結果と観察は保持する。
S3-13の実聴部分と対応G01以外のAcceptance条件は維持する。
統合・Push結果と最終SHA、remote一致・Working Tree cleanは作業出力の最終報告に記録する。
本番Deploy、実データMigration、実Owner Data操作は実施しない。
詳細な実測・保証範囲は[Step 3F UI Gate](phase10-step3f-ui-gate.md)末尾を参照。

## Owner決定：UI日本語化とS3-16再評価（2026-10-17）

今後のUIは原則日本語。メニュー、画面タイトル、項目名、ボタン、状態、説明、エラーを対象にする。
API／DB Schema／Enum内部値／MCP Tool名／権限境界は変更しない。技術上必要な識別子・固有名詞・入力本文は維持する。
対象一覧と優先順位は[UI日本語化一覧](ui-japanese-inventory.md)を参照する。

- [x] 既存画面の英語表示を調査し、S3-16関連と後続翻訳を分離する
- [x] S3-16関連の作業再開／再開地点／次にやることを日本語化し、上部表示と概要からの導線を改善する
- [ ] S3-16：Ownerが案内なしで30秒以内に対象・理由・Blocked・判断待ち・再開地点を識別し、採用と実行/正式Decision確定を区別できるか再評価する（今回まだPASSにしない）
- [ ] UI日本語化・別改善タスクP1：残るメニューとProject/Goal/Task/Decision等の一覧・詳細・dialog・filterを日本語化する
- [ ] UI日本語化・別改善タスクP1：Approval/Backup/Restoreと共通エラーを、承認/実行/復旧の意味を保持して日本語化する
- [ ] UI日本語化・別改善タスクP2：Context/Note/Artifact/Activity/Preview/検索/設定/接続状態と残る検証・toastを日本語化する

S3-16と無関係な画面全体の翻訳は今回実装しない。SEC04／S3-10の専用エラー修正は保持する。
Owner再評価まではS3-16 FAIL、Step 3G全体NO-GO、Phase 10未完了を維持する。
commit／push／merge、本番Deploy、実データMigrationは行わない。

## 最新Owner決定：通常操作の日本語UIと正式な後続計画（2026-10-18）

AI Project OSの主な利用言語を日本語とする。通常操作のメニュー/タイトル/項目/ボタン/状態/説明/通知/エラー/確認ダイアログを、英語を読めなくても意味と結果が分かる日本語にする。
一般的なカタカナ語は使用可能。設定・開発者向け診断・技術情報の必要な英語は許容する。API/DB/Enum/MCP/route/IDと利用者・AIの入力原文は変更しない。
この最新区分で前節のP1/P2を整理し直す。全画面の日本語化はStep 3Gの合格条件へ追加しない。

今回のS3-16：
- [x] 見出しと評価用語を「利用者の判断待ち」に揃え、「対応待ちのタスク」との違いを説明する
- [x] 採用は判断の記録である説明を通常表示と確認ダイアログで一致させる
- [x] [Owner評価手順](phase10-step3g-owner-evaluation.md)を改訂し、案内なし/追加確認/案内後を分ける
- [ ] 改訂版のUI・手順でOwner再評価を行う。実装・自動試験だけではS3-16 PASSにしない

正式な後続開発タスク（詳細：[段階計画](ui-japanese-inventory.md)）：
- [ ] JP-00／P1：残存英語の個別台帳を作成し、通常操作/診断/原文/識別子と翻訳対象・例外を監査する
- [ ] JP-01／P1：用語と操作結果を意味から定義し、対訳をレビューする
- [ ] JP-02／P1：共通メニュー・通知・接続状態・入力検証・エラー・確認文を画面タイトルと揃える
- [ ] JP-03／P1：プロジェクト/目標/タスク/決定を画面単位で修正し、保存・状態遷移・正確な送信を回帰する
- [ ] JP-04／P1：承認・実行・バックアップ/復元・再起動/復旧を意味レビューし、安全境界と失敗時の回復を隔離試験する
- [ ] JP-05／P1：参考情報/メモ/成果物/検索/確認/活動の通常操作を修正し、原文・XSS・Read-only・保存権限を回帰する
- [ ] JP-06／P2：通常画面の残存英語・用語・長文・390px/実200%・Keyboard/Focus/ARIAを横断検証し、診断の許容英語と区分する

各段階でFrontend/関連Backend/実API・Edge/Owner確認を変更に応じて記録する。単語置換・抽出完了だけで実装完了にしない。
先行SEC04/S3-10の修正と既存の保存・承認・復元・認可契約を維持する。停止済みのアプリは今回再起動しない。
改訂版のOwner評価未実施、S3-16 FAIL、Step 3G NO-GO、Phase 10未完了を維持する。commit/push/merge、Deploy、実データMigrationは行わない。


## 最新Owner決定・実装承認（2026-10-21）

通常操作画面の全面日本語化（従来のP1/P2）をStep 3Gの追加完了条件へ組み込む。
過去の「後続タスク」「Step 3Gへ追加しない」は当時の履歴として保存し、この決定を現行方針とする。
S3-16の実測FAILを保持し、Ownerの受容はEXCEPTION_ACCEPTEDとして別記する。30秒以内の全条件達成はNOT_VERIFIEDであり、通常PASSには変更しない。
UI改善・質問/操作段階の問題・自己申告時間・案内後の発見・学習効果を区別する。
日本語化、回帰、最終Owner実画面確認が揃うまでStep 3G NO-GO、Phase 10未完了を維持する。
API/DB/Enum/MCP/route/ID/送信値/入力原文、Approval/Restore安全性、Dashboard/Resume Read-only、SEC04/S3-10を維持する。
実装は表示層と関連試験・文書に限定。commit/push/merge、Deploy、実Owner Data、実データMigrationは禁止。
Screen reader実聴は必須Gateへ戻さない。
追加条件・実施状況は[Step 3G Final Gate](phase10-step3g-final-gate.md)を参照。


## Step 3G 全面日本語化の実装・隔離検証（2026-10-21）

- [x] 25分類の表示実装と、既知値/原文/技術情報の区分を反映
- [x] Frontend79件、Backend968件、実API read/write・承認/復元E2Eを確認
- [x] viewport:nullの実Edgeで通常/最大化/復元、実200%/390 CSS px、Keyboard/Focus/ARIAを確認
- [x] S3-16を過去FAIL＋Owner例外承認として記録（通常PASSへ変更しない）
- [ ] JP-F01：成果物の現行版ダウンロード401。既存の認証ヘッダー欠落。表示範囲外の通信修正をOwnerへ提示
- [ ] 機能上の未解決を解消またはOwner判断として正式記録し、最終Owner実画面確認を実施
- [ ] Final Gateの最終承認。Step 3G NO-GO、Phase 10未完了を維持

Backend製品/DB/Schema/公開API/MCP/権限境界は変更なし。SEC04/S3-10と既存CSSを保全。commit/push/merge、Deploy、実Owner Data、実データMigrationは未実施。


## JP-F01追加承認対応（2026-10-21、現在）

- [x] Ownerの通信修正・隔離検証の追加承認を記録
- [x] download()だけに既存セッションのBearerを付け、現行/過去版の取得・内容・既存保存名を確認
- [x] Tokenなし/実際の旧Tokenを401拒否、新Tokenは成功、照会IDと非露出を確認
- [x] Frontend81件、HTTP安全性74件、成果物API1件の回帰。JP-F01 RESOLVED、S3-14 PASS
- [ ] JP-G06：正常な実Edgeでの日本語UI最終Owner確認
- [ ] Owner最終承認。Step 3G NO-GO、Phase 10未完了を維持

前節のJP-F01未修正・追加判断待ちは当時の履歴。変更は今回追加承認の通信処理に限定し、Backend/API/DB/MCP/認証契約を変えていない。commit/push/merge、Deploy、実データMigration、実Owner Data操作は行っていない。


## 最終Owner確認：修正が必要（2026-10-21）

- [ ] Ownerから具体的な画面・文言・表示・操作の指摘を受け取り、範囲を確定する
- [ ] 指摘に対応して関連回帰を実施し、再度Owner確認する

JP-G06 NEEDS_CHANGES、Step 3G NO-GO。過去のS3-16 FAIL＋Owner例外承認、JP-F01解消を維持。具体指摘が届くまでは製品を変更しない。


### 2026-10-21 Owner指摘・日時表示の修正

ISO形式の期限・時刻を日本語日時とタイムゾーン明示へ修正。Frontend 82 PASS、Backend関連40 PASS、実Edge日本語UI・Today/Owner Review回帰PASS。API原値・自由入力・CAS送信値は維持。Owner再確認待ちのためStep 3G NO-GOを維持。S3-16の過去FAILと例外承認は変更しない。詳細: outputs/step3g-datetime-ui-20261021/report.md。


## 2026-10-21 日時修正後のOwner承認（最新）

Owner回答「今回のUIを承認する」を記録。JP-G06のOwner実画面確認はAPPROVED。前回のNEEDS_CHANGESと日時指摘は履歴として保持する。36項目は35 PASS、S3-16は元実測FAIL＋EXCEPTION_ACCEPTEDを維持し、通常PASSへ変更しない。

全面日本語化・追加修正・Owner実画面確認は承認済み。GitHub統合・Deploy・Phase 10 COMPLETEの承認は含まれない。これまでのStep 3G NO-GOを自動的にGOへ変更せず、最終Gate判定・クローズはOwnerの次の判断待ちとする。確認用環境は停止する。


## Step 3G クローズ確定・統合待ち（2026-10-21）

- [x] Step 3GのOwner正式クローズ承認を記録（35 PASS／S3-16過去FAIL＋例外承認）
- [x] 全面日本語化・日時修正・Owner UI承認・最終回帰を確定
- [x] 警告491件の内訳と既知性・残存リスクを追跡可能にする
- [ ] W01〜W03の警告対応（別作業、未修正）
- [ ] GitHub main統合の実行計画にOwner承認を得る
- [ ] 承認後に限定ファイルcommit・通常push・ff-only統合と照合を実施

Phase 10全体の完了確定は本記録に含めない。
