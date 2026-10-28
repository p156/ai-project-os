# Phase 10 Owner UI改善候補

## 最新Owner承認：Phase 10正式COMPLETE（2026-10-28）

[Phase 10正式完了記録](phase10-complete.md)を現在状態の正とする。
Owner本人の実用性評価に基づく正式承認と、完了記録のcommitおよびGitHub origin/mainへの通常pushを承認済み。
7Dの30秒評価FAIL／EXCEPTION_ACCEPTED、有人未検証、既知の留保は原記録のまま保持する。
以下の未完了、判断待ち、Git未承認表示は保存当時の履歴であり、全P10項目を通常PASSへ変更しない。
公開、Deploy、実Owner Data／Backup変更、環境削除は未承認。

2026-10-27。base `d72c50d8d231af9858f91485b07272b734f3a431`に対するOwner依頼の候補差分。
Git未統合。Step 7D再評価と7Eは未完了。過去の契約・試験結果は履歴として保持する。

## Ownerが今回選択した契約変更

Today候補、保存済みの当日対象、Top ActionをTask.priority昇順へ統一する。
期限・進行状況・保存順・sort_orderで優先度を上書きしない。
同じpriorityの表示を安定させる場合だけTask.created_atのUTC instant、Task.idを使う。
候補上限20、保存枠20、候補外の保存対象、無効対象の除外、当日境界は維持する。
期限や対応待ちは注意情報として表示する。
Top Actionのselection_methodは`TODAY_PRIORITY_ORDER`であり、旧`TODAY_SAVED_ORDER`の結果を現契約と偽って受け入れない。

AI提案の新規「保留を記録」をUIの選択肢から外す。
未判断のまま後で判断できる。旧DEFERRED状態とその履歴は削除・移行せず表示し、採用・修正・却下を改めて選べる。
APIの後方互換、認可、CAS、履歴上限、正式Approvalとの独立性は変えない。
TodayのHELD/DEFERRED操作は別の当日状態であり、今回のAI提案の変更と混同しない。

## 表示と未保存入力

行動の具体文を先に強調し、非実行・非確定判断の注記を後置する。
Taskの次の行動と前回作業の続きのメモを言葉で区別する。どちらも自動実行・自動同期はしない。
遷移はanchorのままボタン状にし、keyboard/Tab順/URLの意味を保持する。
提案選択を初期値に戻し修正文も空なら未保存draftを除く。隠れている修正文、孤立draft、保存中・結果不明の要求は保護する。

## 評価環境の再発防止

Ownerへの引渡しはfrontend/tests/helpers/native-owner-browser.cjsを使用する。
freshな専用profileの通常Edgeで準備し、準備接続を切ってから渡す。接続中のPlaywrightがconfirmを自動拒否した旧手順は有人評価に使わない。
HTMLの判断保存確認とnativeの離脱確認を別々に検査し、表示・取消・許可・focusを確認する。
自動acceptでOwnerの入力を捨てたり、confirmを置換したりして成功に見せない。

## 合格状態

この差分で過去の7C GOを変更後製品へ自動適用しない。技術回帰とOwnerの新fixture評価が必要。
初回7D FAIL/旧例外/未検証を保持し、P10全件PASSや正式承認を認定しない。
