# Step 3G Backend警告追跡

クローズ時の記録日：2026-10-21。状態：既知・追跡中、クローズを妨げないが修正済みではない。計491件、すべてDeprecationWarning。

| ID | 件数 | 発生元・意味 | 既知性・残存リスク | 後続対応 |
|---|---:|---|---|---|
| W01 | 489 | Alembic config.py:604。path_separator未指定でprepend_sys_pathをlegacy分割 | 日本語化最終回帰・最終監査で同一。設定はmainから不変。現行試験は成功。将来更新時の分割仕様変更リスクは推論 | path_separator明示の適否を別作業で調査し、Migration／Backup／Restoreを回帰 |
| W02 | 1 | websockets legacy/__init__.py:6。websockets.legacy非推奨 | 前回・今回同一。HTTP httptools試験の依存importで発生。将来legacy削除の互換性リスクは推論 | W03と依存互換性・起動／HTTP回帰を検討 |
| W03 | 1 | uvicorn websockets_impl.py:17。WebSocketServerProtocol非推奨 | 前回・今回同一。将来import／起動互換性のリスクは推論。WebSocket全機能の成功を意味しない | W02と一体で依存更新候補を別検証 |

W01のファイル別件数：

| テストファイル | 件数 |
|---|---:|
| tests/test_continuity_stdio.py | 3 |
| tests/test_migration_0005.py | 2 |
| tests/test_migration_0007.py | 2 |
| tests/test_migration_0008.py | 12 |
| tests/test_phase8_acceptance.py | 27 |
| tests/test_phase9_acceptance.py | 13 |
| tests/test_project_read_models.py | 1 |
| tests/test_restore_api.py | 132 |
| tests/test_restore_core.py | 134 |
| tests/test_restore_validation.py | 118 |
| tests/test_today_backup_restore.py | 9 |
| tests/test_today_repository.py | 33 |
| tests/test_work_session_write_boundary.py | 3 |

実行環境のバージョン：alembic 1.20.0, uvicorn 0.49.0, websockets 16.0, mcp 1.28.0, pytest 8.4.2, sqlalchemy 2.0.51。


警告メッセージ・集計・バージョンは[機械可読記録](evidence/phase10-step3g/warnings.json)。元backend.log／XMLのSHAは[証拠ハッシュ](evidence/phase10-step3g/source-evidence-hashes.json)。日本語化最終回帰と監査の両方で968 PASS／491 warningsを確認した。mainの同条件警告数を新たに実行して確認したものではない。依存設定ソースのmain不変と、過去ログでの同一性を根拠として区別する。

後続タスクは以下。未実施を完了扱いにせず、warnings filterで隠さない。今回修正していないため、追加のLibrary仕様調査や設定・依存更新を行ったとも主張しない。

- [ ] W01の設定修正案と互換性を調査・レビューする
- [ ] W02/W03の依存関係と将来削除リスクを調査する
- [ ] 隔離環境で変更前後の全Backend・Migration／Restore・HTTP／MCPを比較する
- [ ] 件数・メッセージ・試験結果・リスクを更新し、Ownerレビュー後に解消を確定する
