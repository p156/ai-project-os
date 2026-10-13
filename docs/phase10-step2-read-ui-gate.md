# Phase 10 Step 2 修正と再検証

2026-10-14（Asia/Tokyo）
判定：COMPLETE（Phase 10 Step 2のみ）。Phase 10全体はINCOMPLETE。

## P1修正後の最終再評価（2026-10-14）

この節を最新の検証結果とする。後続のFrontend38件・再起動後の451件等はP1修正前の履歴である。
S2-05・S2-10は最終コードでPASS。Frontend42/42、fail/cancel/skip0、JS構文とdiff整形PASS。
共通画面世代・route・Project・Restore状態で旧成功/失敗とfocusを拒否するP1修正を保持。
追加4unit（内部17ケース）はContext→Dashboard/Resume/同一route復帰、Project切替、再取得、Restore停止、現在エラー表示、Goal tree/Settingsを確認する。
実EdgeのContext→Dashboard/Resume×成功/失敗4ケースは本文とfocus保持PASS。
旧focus FAILは非表示メニューボタンがfocusされず、旧応答解放前からactiveElement=mainだった試験前提誤り。focus呼出し記録も解放後の追加呼出しなし。試験を表示中のProject選択欄へ変更し、解放前のfocus成立もassertした。今回はProduction Code追加変更なし。
最終実Edge100%、390px、Keyboard/Focus/ARIA、200%と既存Backup/Restore回帰はPASS。
200%はDashboard/ResumeともDPR2、innerWidth708、scrollWidth700、単列652.5px。
Backendは今回未再実行。既存451PASSの記録を維持し、Backend/API/Domain/Schema/Migration/MCP差分なしを確認した。Owner30秒評価は既存記録で、今回再実施していない。
S2-01〜04/06〜09の表示・安全境界は最終unitとEdgeで再確認。S2-11は最終Frontend/構文/diffと既存Backend/Ruff証拠、S2-12は既存Owner証拠を使用する。12項目PASSはすべてを今回新規実行した意味ではない。
証拠: C:/Users/yuuic/Documents/Codex/2026-10-14/referenced-chatgpt-conversation-this-is-an/outputs/focus-final-edge/phase10-edge-results.json、browser.json、200%画像。
原因証拠: 同outputs/focus-reproduction/initial-focus.json（active=main、menuDisplay=none、menuRects=0）とfocus-trace.json（追加focus呼出しなし）。
開始時9ファイルは同workspaceのwork/focus-beforeへコピー・SHA256・tracked patchで保護。Commit/Push/Merge/Deployなし。
Step2 COMPLETE、Phase10全体未完了。新たな回帰は確認していない。

## 作業状態と保護

対象はD:/Git/ai-project-os、originはp156/ai-project-os。
作業ブランチはphase10-step2-read-ui、HEADはb9791f8b22ff5cdce8a20990d269ffd81ebd9157。
開始時の未Commit6ファイルをコピーし、SHA256とtracked binary patchを保存してから修正した。
再起動後にも同じブランチ、HEAD、6ファイルの差分を確認した。
index.htmlとpackage.jsonは開始時のハッシュと一致する。
既存continuityの12試験とrestoreの22試験は保持し、追加試験を末尾へ加えた。

Commit、Merge、Push、Deployは未実施。
Backend、API、Domain、Schema、Migration、MCPに変更はない。
OwnerのDBは使用せず、試験専用のtemporary data rootだけを使用した。

## 再現原因

S2-09の旧FAILは「Edge 200%拡大時のレイアウトと可読性の問題」とする。
要素が欠落したとは断定しない。
今回のFixtureでは修正前にもdocument全体の横overflowは検出しなかったが、狭いカードと識別子の並びで読み取りにくい状態を再現した。
前回本人の画面そのもの、window寸法、データとの完全一致は未確認である。

| 要因 | 確認結果と作用 |
| --- | --- |
| 画面幅 | 元のmainはmax-width:1340px。広い画面ではmainの外側に余白が残る |
| 200%の列配置 | 実倍率2.0、CSS viewport 708×454でSidebarが215pxを占有し、カードが約210pxの2列になる。単列化の700px規則の外側だった |
| 識別子 | factsのラベル幅が100px固定。parent_goal_idなどが細かく折れ、値のための幅も狭くなる |
| 情報階層 | Object.entriesをそのまま使うため、IDや内部項目がtitle、purpose、statusより先に並ぶ |
| カード間の空白 | gridの同じ行の高さが長いカードに依存するため、短いカードの側に空白が残る。狭い表示を単列にすることで緩和する |

## 修正内容

DashboardとResumeにcontinuity-surfaceを設け、この範囲だけmainの上限幅を解除した。
表示領域が1100px以下ならカードを単列化し、701〜1050pxではSidebarを既存メニューボタンから開く配置にした。
560px以下の表示領域ではラベルと値を縦に並べる。
長いID、URL、日本語、構造化値は全文を保持して折り返す。
Loadingにも同じsurfaceを付ける。

title、name、purpose、text、result_summary、statusを先に表示し、主な内容を太字にした。
parent_goal_id、goal_id、sort_orderなどには読みやすいラベルを付けた。
fieldの表示順だけを変え、collectionの分類、項目順、重複、全fieldは保持している。
情報の削除、切捨て、再分類、Backend側の仕様変更はしていない。

## 変更ファイル

基準HEADからの既存6ファイルに、確定計画の文書3ファイルを追加した。

| ファイル | 今回の変更 |
| --- | --- |
| frontend/app.js | fieldの情報階層とラベル、幅追従用surface、Loadingのsurface |
| frontend/app.css | scope内の幅追従、単列化、Sidebar折畳み、ラベルとIDの折返し |
| frontend/index.html | 前回のResume nav追加を保持。今回変更なし |
| frontend/package.json | 前回の全unit実行対象を保持。今回変更なし |
| frontend/tests/continuity.test.cjs | 4試験を追加。境界と遅延応答の内部マトリクスを含む |
| frontend/tests/phase10-read-e2e.cjs | 既存実API検証を保持し、実200%の計測とKeyboard検証を追加 |
| docs/TODO.md | Step 2だけの完了と残るPhase 10機能を記録 |
| docs/13_implementation-plan.md | UI先行Step 2と後工程の順序を記録 |
| docs/phase10-step2-read-ui-gate.md | 全12項目の部分Gateを記録 |

## Acceptance

| ID | 判定 | 根拠 |
| --- | --- | --- |
| S2-01 | PASS | Overviewの11collectionを20/21、Recent10/11で検証。APIが返すlimit件の項目とtruncatedを保持。Questionsの項目上限と探索Session10/11を独立した4組合せで検証。既存Backend N/N+1試験もPASS |
| S2-02 | PASS | 全Resume表示区画、Session metadata、AI申告、Activity、4種の判断待ち、Project全体ラベル、Next Action、構造化Resume Point、Context選択、取得時刻を検証。実APIと表示も照合 |
| S2-03 | PASS | Session null、継続情報なし、PENDINGなし、null Next/Pointを区別。ACTIVE/FAILED/ABANDONEDをそのまま表示する試験を保持 |
| S2-04 | PASS | 最新、明示UUID、既存IDのリンク、最新へ戻る、Project切替query除去。OWNER/別Project422、不在404、不正UUIDを検証 |
| S2-05 | PASS | Overview/Resume × 成功/失敗 × Project/route/再取得/Restore busy/restart/recoveryの24組合せで、古い応答が現在の画面を変えないことを確認 |
| S2-06 | PASS | GET-only、共通Bearer、追加永続化なし、AI起動と判断mutationなし。Approvalは既存Reviewへ移動し、参照だけではPENDING不変 |
| S2-07 | PASS | HTML/属性/script風文字列、長い日本語、UUID、URL、nested position/stateをunitと実Edgeで検証。NONE/AVAILABLE/ARCHIVED/MISSINGを保持し、AI URLをリンク化しない |
| S2-08 | PASS | Loading、Empty、通信失敗、401/403/404/422/500、Request ID、maintenance/restart/recovery、再試行を検証。安全なError表示を保持 |
| S2-09 | PASS | 実Edge100%/200%、390×844、広い画面、Keyboard、再取得、Focus、ARIA、heading、状態文字を確認。本人も200%表示に問題なしと回答 |
| S2-10 | PASS | 既存各画面のNavigation、Search/Preview、Approval、Backup/Restore、旧Token拒否、Artifactの現行版と過去版を実Edgeで検証。Restore22unitもPASS |
| S2-11 | PASS | Backend451、Frontend38、Ruff check/format、JS構文、diff check。既存Migration0007とMCP23のassertもPASS |
| S2-12 | PASS | 修正後の隔離実画面について、本人が「5項目を30秒以内に識別でき、200%表示も問題なし」と回答。具体的秒数は未申告 |

## 実行結果

| 試験 | 結果 |
| --- | --- |
| Backend全回帰 | 再起動後451 PASS、435 warnings、184.70秒。前回も451 PASS |
| Frontend全unit | 再起動後38 PASS。既存34と追加4、fail/skipなし |
| 実APIとEdge | 再起動後、新画面ハーネスと既存phase8-e2eがPASS。実200%も自動計測でPASS |
| 表示ストレス | 100%/実200%/390px/1920px、Dashboard/Resume、長文と識別子、Keyboard/Focus/ARIAがPASS |
| Ruff check/format | 再起動後PASS、124ファイルformat確認 |
| JS構文とdiff整形 | PASS。CRLF正規化warningのみ |

BackendはPython312本体の直接起動と既存venvの依存を使用し、依存更新やskipを行っていない。
再起動後のBackend実行はpytest -q -p no:cacheprovider、隔離basetempを使用した。
435 warningsは既存Alembicのpath_separator非指定に関するDeprecationWarning。

実200%は専用Edge profileのZoom設定を使い、devicePixelRatio=2、CSS viewport幅708を実測した。
CSS zoomや単なるviewport縮小を200%のPASS根拠にしていない。
専用profileの辞書形式は[Chromium公式ソース](https://raw.githubusercontent.com/chromium/chromium/main/chrome/browser/ui/zoom/chrome_zoom_level_prefs.cc)で確認した。
最終実APIでDashboardとResumeはいずれもscrollWidth700≤innerWidth708、カード1列652.5px。

## 残る範囲とリスク

Phase 10全体は未完了であり、Today、Owner判断の保存、Task成熟化、Context Healthは後工程に残る。
修正は未Commitなので、取り込みや公開の状態ではない。
全fieldの保持を優先するため、長いFixtureでは縦スクロールが増える。
Screen readerの実聴と全WCAG項目の監査は未実施。
確認したEdge以外のBrowserやWindowsの全DPI設定は未検証。
200%ハーネスはこのWindows環境のDPR=2をassertするため、異なるOSの表示倍率では検証側の調整が必要になり得る。
右側の余白を減らしたが、広い画面の2列では内容量が異なるカードの下に余白が残り得る。

前回最後のチェックは自動承認レビューの利用上限で未実行になった。
PC再起動後にそのチェックを実行し、結果を今回のGateに反映した。
新たな回帰は検出していない。

## 保存した証拠

証拠の保存先は C:/Users/yuuic/Documents/Codex/2026-10-13/referenced-chatgpt-conversation-this-is-an-3/outputs。

- restarted-edge/phase10-edge-results.json：再起動後の実APIと実200%
- restarted-edge/browser.json：再起動後の既存Browser回帰
- restarted-edge/real-dashboard-200.png、real-resume-200.png：実APIでの200%画面
- visual-metrics.json：Fixtureによる修正前後の100%/200%/390px/1920px寸法
- after-dashboard-200-native.png、after-resume-200-native.png：長文Fixtureの実200%画面
- final-state.json、final-working-tree.patch：最終ハッシュとtracked差分

スクリーンショットはすべて隔離Fixtureである。
Playwrightの通常viewport screenshotにはnative Zoom時の切取り差があったため、実200%の証拠には直接キャプチャしたnative/real画像を使用する。
