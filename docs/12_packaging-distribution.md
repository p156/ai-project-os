# 12. Packaging / Distribution設計

## 12.1 目的

本章では、AI Project OSをWindows上で開発環境なしに起動・利用できる形へPackagingするための仕様を定義する。

最終的な利用イメージ：

```text
AIProjectOS.exe
      │
      ├─ Single Instance確認
      ├─ Data Directory確認
      ├─ Database Migration確認
      ├─ Local Server起動
      └─ Browser起動
             │
             ▼
      http://127.0.0.1:<port>/
```

OwnerがPython、Node.js、pnpm等を個別に起動する必要がない状態を目標とする。

---

# 12.2 配布対象

第一対象：

```text
Windows 11 x64
```

Windows 10等の追加対応は実装・動作確認後に判断する。

MVPでは以下を対象外とする。

- macOS
- Linux Desktop
- Android
- iOS
- Web Hosting
- Docker必須構成

Core Applicationは可能な範囲でOS依存を局所化するが、MVP配布はWindowsを優先する。

---

# 12.3 Application構成

論理構成：

```text
AIProjectOS.exe
      │
      ├─ Launcher
      ├─ Python Runtime / Backend
      │    ├─ FastAPI
      │    ├─ Application Service
      │    ├─ SQLite
      │    ├─ Context Engine
      │    └─ Backup / Recovery
      │
      ├─ Frontend Static Assets
      │    ├─ HTML
      │    ├─ JavaScript
      │    └─ CSS
      │
      └─ MCP Entry / Adapter
```

FrontendはBuild済みStatic Assetとして同梱し、実行環境でNode.js Development Serverを起動しない。

---

# 12.4 Backend Runtime

BackendはPythonを第一候補とする。

候補：

- Python 3.12系または実装時点で採用する固定Version
- FastAPI
- Uvicorn
- SQLite

Python Versionは「最新だから」という理由だけで更新せず、Dependency・PyInstaller等との互換性を確認して固定する。

---

# 12.5 Frontend Build

Frontend Frameworkは別途技術選定で確定する。

配布時：

```text
Frontend Source
      │
      ▼
Build
      │
      ▼
Static Assets
      │
      ▼
Python Packageへ同梱
      │
      ▼
FastAPIから配信
```

本番EXE利用時に以下を要求しない。

- npm install
- pnpm install
- npm run dev
- Vite Dev Server

---

# 12.6 Same-Origin構成

Web UIとREST APIを同じLocal Serverから配信する。

例：

```text
http://127.0.0.1:43127/
http://127.0.0.1:43127/api/v1/...
```

これにより：

- CORS構成簡略化
- Origin制御簡略化
- 配布構成簡略化
- Browser起動先一本化

を図る。

Port番号43127は例であり固定仕様ではない。

---

# 12.7 Port選択

起動時：

1. 設定済みPortがあれば確認
2. 使用中なら安全な代替Portを探索
3. LoopbackへBind
4. 実際のPortをLauncherへ通知

固定Portへ固執して起動不能にしない。

ただしPort探索範囲には上限を設ける。

---

# 12.8 Browser Auto Open

Server Ready後に既定Browserを開く。

```text
Start EXE
   │
   ▼
Server Start
   │
   ▼
Health Check
   │
   ▼
Browser Open
```

Server起動完了前にBrowserを開いてConnection Errorを見せない。

設定でAuto Openを無効化可能とする。

---

# 12.9 Single Instance

同一Data Directoryに対して複数Instanceを起動しない。

第一候補：

- Windows Mutex

補助：

- Local Port
- Runtime State File

二重起動時：

```text
Second EXE
   │
   ▼
Existing Instance検出
   │
   ├─ Existing UIをBrowserで開く
   └─ Second Process終了
```

Stale Lockだけで起動不能にならない設計とする。

---

# 12.10 Data Directory

実行ファイルとUser Dataを分離する。

推奨：

```text
%LOCALAPPDATA%\AIProjectOS\
├─ data/
│  └─ project-os.sqlite3
├─ artifacts/
├─ backups/
├─ logs/
├─ temp/
└─ runtime/
```

実際のDirectory名は実装時に確定する。

Program Files配下へDatabaseやArtifactを書き込まない。

---

# 12.11 Portable Mode

MVPでPortable Modeを必須としない。

将来：

```text
AIProjectOS/
├─ AIProjectOS.exe
└─ data/
```

のような構成を追加可能。

ただしPortable ModeではUSB等からの実行、権限、Backup、Path変更等の検証が必要になる。

まずInstalled / User Data分離方式を優先する。

---

# 12.12 EXE化候補

Python ApplicationのPackaging候補：

- PyInstaller
- Nuitka

MVP第一候補はPyInstallerとする。

理由：

- Python Applicationの配布実績
- FastAPI等との統合情報が多い
- 初期構築が比較的単純
- One-folder構成でDebugしやすい

ただし最終採用は実装Spikeで確認する。

---

# 12.13 One-file vs One-folder

PyInstaller：

```text
One-file
AIProjectOS.exe

One-folder
AIProjectOS/
├─ AIProjectOS.exe
├─ runtime files...
└─ assets...
```

MVP開発初期はOne-folderを推奨する。

理由：

- 起動が比較的単純
- Static Asset同梱を確認しやすい
- Troubleshootingしやすい
- 一時展開挙動を減らせる

完成後にOne-file化の利点が大きい場合のみ検討する。

「EXEで使えること」と「物理的に1ファイルだけであること」は別要件として扱う。

---

# 12.14 推奨MVP配布構成

```text
AIProjectOS/
├─ AIProjectOS.exe
├─ _internal/
└─ LICENSE
```

User Data：

```text
%LOCALAPPDATA%\AIProjectOS\
```

OwnerはAIProjectOS.exeを起動するだけでよい。

---

# 12.15 Installer

MVP初期はZIP配布でもよい。

将来Installer候補：

- Inno Setup
- WiX Toolset
- MSIX

個人利用段階ではInstaller開発を先行させない。

必要になった時点で：

- Start Menu
- Desktop Shortcut
- Uninstall
- File Association
- Auto Update

等を検討する。

---

# 12.16 Startup Sequence

```text
Process Start
    │
    ▼
Load Runtime Configuration
    │
    ▼
Single Instance Check
    │
    ▼
Initialize Directories
    │
    ▼
Initialize Logging
    │
    ▼
Database Exists?
    │
    ├─ No → Create Database
    │
    └─ Yes
    │
    ▼
Schema Version Check
    │
    ├─ Current → Continue
    │
    └─ Migration Required
    │          │
    │          ▼
    │   Pre-Migration Backup
    │          │
    │          ▼
    │       Migration
    │
    ▼
Maintenance Check
    │
    ▼
Start Application Services
    │
    ▼
Start Local HTTP Server
    │
    ▼
Health Check
    │
    ▼
Open Browser
```

---

# 12.17 Shutdown Sequence

Browserを閉じただけではApplication Processを即終了しない。

理由：

- 複数Tab
- MCP接続
- Backup Job
- Browser誤Close

終了方法候補：

- System Tray
- Settings > Exit
- Launcher Window
- Process Control

MVPではSystem Trayを採用候補とする。

---

# 12.18 System Tray

Tray機能候補：

```text
AI Project OS
──────────────
Open
MCP Status
Create Backup
──────────────
Exit
```

Browserを閉じてもBackendが動作中であることをOwnerが把握しやすい。

Tray実装LibraryのPackaging互換性をSpikeで確認する。

---

# 12.19 Exit

Exit時：

1. 新規Request受付停止
2. Background Job確認
3. MCP接続終了
4. HTTP Server停止
5. Database Connection終了
6. Runtime File Cleanup
7. Process終了

Backup / Restore中は安全な終了方法を選択する。

---

# 12.20 Crash Recovery

異常終了後の次回起動時：

- Stale Runtime File
- Temporary Upload
- Backup Working Directory
- Restore Working Directory
- Database Integrity

を必要に応じて確認する。

異常終了しただけで自動的に古いBackupへRestoreしない。

---

# 12.21 Versioning

Application VersionはSemantic Versioningを基本候補とする。

例：

```text
0.1.0
0.2.0
1.0.0
```

MVP開発中：

```text
0.x.y
```

Database Schema VersionはApplication Versionと分離する。

---

# 12.22 Build Metadata

Release Buildへ最低限以下を埋め込む。

- Application Version
- Git Commit SHA
- Build Date
- Build Type

Diagnosticsから確認可能にする。

例：

```text
Version: 0.1.0
Commit: abcdef1
Build: Release
```

Build Dateの再現可能Buildへの影響はCI設計時に検討する。

---

# 12.23 Database Migration

Migration Tool候補：

- Alembic

Application起動時にSchema Versionを確認する。

Migrationが必要な場合：

```text
Backup
  ↓
Verify
  ↓
Migration
  ↓
Post-Migration Validation
```

Backup失敗時にMigrationを強行しない。

---

# 12.24 Downgrade

Application Downgrade時に新Schemaを旧Applicationで無理に開かない。

例：

```text
Database Schema = 5
Application Supports <= 4

→ Startup拒否
```

Ownerへ対応VersionまたはBackup Restoreを案内する。

---

# 12.25 Update方式

完全個人利用MVPでは自動Updateを必須としない。

初期：

```text
GitHub Releases
      │
      ▼
Ownerが新Version取得
      │
      ▼
Application更新
      │
      ▼
起動時Migration
```

Auto Updaterは公開配布の必要性が出てから検討する。

---

# 12.26 GitHub Releases

Release Artifact候補：

```text
AIProjectOS-v0.1.0-win-x64.zip
SHA256SUMS.txt
```

将来Installer追加時：

```text
AIProjectOS-Setup-v1.0.0.exe
```

Source CodeはGitHub Repositoryで管理する。

---

# 12.27 Release Hash

Release PackageのSHA-256を生成する。

例：

```text
SHA256SUMS.txt
```

目的：

- Download破損確認
- Release Artifact識別
- 改ざん確認補助

Code Signingとは別機能である。

---

# 12.28 Code Signing

個人利用MVPでは必須としない。

公開配布時に検討する。

未署名EXEではWindowsが警告を表示する可能性があることを前提とする。

署名用Private KeyをRepositoryやBuild Artifactへ含めない。

---

# 12.29 Windows Defender / SmartScreen

Packaging方式や署名状態によって警告が出る可能性がある。

「警告を回避するためにSecurity機能を無効化する」手順を標準運用にしない。

公開配布時はCode Signing等の正規手段を検討する。

---

# 12.30 Dependency固定

Release BuildではDependencyを固定する。

候補：

```text
pyproject.toml
lock file
frontend lock file
```

Buildごとに無条件で最新版Dependencyを取得しない。

---

# 12.31 Reproducibility

完全なbit-for-bit Reproducible BuildはMVP必須としない。

ただし以下は追跡可能にする。

- Source Commit
- Python Version
- Dependency Version
- Frontend Dependency Version
- Packaging Tool Version

---

# 12.32 Development起動

開発時：

```text
Backend Dev Server
+
Frontend Dev Server
```

を許可する。

Releaseでは：

```text
Single Local Application Server
```

とする。

Development構成とRelease構成を混同しない。

---

# 12.33 Release Build Pipeline

概念：

```text
Checkout
   │
   ▼
Install Locked Dependencies
   │
   ▼
Run Backend Tests
   │
   ▼
Run Frontend Tests
   │
   ▼
Build Frontend
   │
   ▼
Copy Static Assets
   │
   ▼
Package Python Application
   │
   ▼
Smoke Test
   │
   ▼
Create ZIP
   │
   ▼
Generate SHA-256
   │
   ▼
Publish Release
```

---

# 12.34 GitHub Actions

将来的にGitHub ActionsでRelease Buildを自動化可能。

ただしMVP最初のBuildはLocalでPackagingを検証してからCIへ移行する。

CIへ移す前に：

- Build手順
- Dependency固定
- Asset Path
- Test
- Version付与

を安定させる。

---

# 12.35 Smoke Test

Release Packageに最低限以下を確認する。

1. EXE起動
2. Local Server起動
3. Browser表示
4. Health API成功
5. Database作成
6. Project作成
7. 再起動後Data保持
8. Artifact登録
9. Backup作成
10. 正常終了

MCP同梱後：

11. MCP Server起動
12. READ Tool成功
13. WRITE Tool成功
14. Approval境界維持

---

# 12.36 Fresh Install Test

開発PCではDependencyが既に存在するため、Release検証には不十分。

以下のような環境で確認する。

```text
Python未導入
Node.js未導入
Git未導入
Project Sourceなし
```

その環境でEXEから起動できることを確認する。

VM等を利用可能。

---

# 12.37 Upgrade Test

最低限：

```text
v0.1.0
   ↓
Data作成
   ↓
v0.2.0へ更新
   ↓
Migration
   ↓
Data確認
```

をRelease前に検証する。

Schema変更がないReleaseでも既存Data Directoryで起動確認する。

---

# 12.38 Data削除

Application本体を削除・UninstallしてもUser Dataを自動削除しない方針を推奨する。

Uninstaller導入時：

```text
Remove application
[ ] Also delete all project data and backups
```

のように明示確認を必要とする。

誤ってBackupまで削除するDefaultにしない。

---

# 12.39 Support Link

支援導線を追加する場合、Application本体の利用条件と分離する。

About：

```text
AI Project OS
Version 0.1.0

Free for personal use.

[Source Repository]
[Support Development]
```

Supportの有無でMVP機能をLockしない。

---

# 12.40 License

RepositoryへLicense Fileを配置する。

具体的Licenseは公開方針確定時に選択する。

完全個人利用だけでRepositoryを非公開にする場合でも、Third-party Dependency Licenseの確認は必要。

---

# 12.41 Third-party License

配布時に利用LibraryのLicense条件を確認する。

対象例：

- Python Runtime
- FastAPI
- Uvicorn
- Frontend Framework
- UI Library
- Packaging Tool
- Tray Library
- MCP SDK

必要に応じてThird-party Noticesを同梱する。

---

# 12.42 MCP Packaging

MCP接続方式によってPackagingを分ける可能性がある。

候補A：

```text
AIProjectOS.exe
  └─ MCP機能内蔵
```

候補B：

```text
AIProjectOS.exe
AIProjectOS-MCP.exe
```

stdio方式ではClientが直接MCP Processを起動することが多いため、候補Bが扱いやすい可能性がある。

ただしCore Business Logicを複製しない。

実装Spikeで確定する。

---

# 12.43 MCP Client設定

将来、SettingsからClient設定例を表示可能にする。

ただし特定AI Client専用設計にしない。

```text
Executable:
C:\...\AIProjectOS-MCP.exe

Arguments:
...
```

Clientごとの設定Formatは実装時点の公式仕様を確認する。

---

# 12.44 Release DirectoryとData Directory

明確に分離する。

```text
Application
C:\Program Files\AIProjectOS\
または
任意の展開Directory

Data
%LOCALAPPDATA%\AIProjectOS\
```

Application更新でData Directoryを上書きしない。

---

# 12.45 Path Migration

将来Data Directory構成を変更する場合：

- Migration前Backup
- Source確認
- Destination確認
- Copy
- Verification
- 切替
- 旧Dataを即削除しない

を基本とする。

---

# 12.46 Configuration

Machine ConfigurationとProject Dataを分離する。

候補：

```text
config.json
```

保存候補：

- Browser Auto Open
- Backup Root
- Artifact Root
- Log Level
- UI設定
- MCP Enabled

保存しない：

- Runtime Session Token
- Secretの平文

---

# 12.47 Environment Variable

Development用途ではEnvironment Variableを利用可能。

Release利用ではOwnerがEnvironment Variable設定をしなくても動作することを目標とする。

Secret連携等で必要になった場合は別途Credential管理を設計する。

---

# 12.48 Diagnostics

配布版で以下を確認可能にする。

```text
Application Version
Commit SHA
Schema Version
Data Directory
Artifact Root
Backup Root
Server Address
MCP Status
Last Backup
Database Integrity
```

Supportや自己診断に利用する。

---

# 12.49 Log Directory

例：

```text
%LOCALAPPDATA%\AIProjectOS\logs\
```

Log Rotationを導入する。

無制限に増加させない。

Secret Maskingは10_security.mdに従う。

---

# 12.50 Crash Log

Unhandled Exception時：

- Error ID
- Timestamp
- Application Version
- Stack Trace
- Request ID

等をLocal Logへ保存可能。

Project本文やSecretを無条件にDumpしない。

自動外部送信はMVPでは行わない。

---

# 12.51 Offline動作

Core機能はInternet接続なしで利用可能とする。

対象：

- Project管理
- Goal
- Task
- Decision
- Context
- Artifact
- Search
- Backup
- Restore
- Local MCP

外部AI Client自体の通信要件はAI Project OSの責務外。

---

# 12.52 起動失敗時

Local Server起動失敗：

```text
AI Project OS could not start.

Reason:
Port allocation failed.

[Retry]
[Open Diagnostics]
[Exit]
```

Browserだけ開いて何も表示されない状態で終わらせない。

初期MVPでNative Error Windowが難しい場合はLog + Console fallbackも許容する。

---

# 12.53 Console Window

Release版でConsole Windowを常時表示する必要はない。

ただしDebug BuildではConsole付きBuildを用意可能。

例：

```text
AIProjectOS.exe
AIProjectOS-debug.exe
```

MVPではBuild Flavorを増やしすぎず、必要ならCommand Line OptionでLog Levelを変更する。

---

# 12.54 CLI

将来的なRecovery / Diagnostics用途として最低限のCLIを持つことを検討する。

候補：

```text
AIProjectOS.exe --diagnostics
AIProjectOS.exe --check-db
AIProjectOS.exe --backup
AIProjectOS.exe --no-browser
```

通常利用でCLIを要求しない。

---

# 12.55 推奨MVP方針

初期実装では以下を採用候補とする。

```text
OS               Windows 11 x64
Backend          Python + FastAPI
Database         SQLite
Frontend         Build済みStatic Assets
HTTP             127.0.0.1 only
Packaging        PyInstaller
Package Style    One-folder
User Data        %LOCALAPPDATA%
Distribution     ZIP
Update           Manual
Release Hosting  GitHub Releases
Auto Update      No
Code Signing     No
Installer        No
```

これは実装Spikeで変更可能だが、MVP開始時の基準構成とする。

---

# 12.56 実装Spike

本格実装前に小規模Prototypeで以下を確認する。

1. FastAPIをPyInstallerでPackagingできる。
2. Static Frontendを同梱できる。
3. SQLiteへUser Data Directoryからアクセスできる。
4. BrowserをServer Ready後に開ける。
5. Single Instance制御できる。
6. TrayをPackagingできる。
7. Backupを実行できる。
8. MCP stdio接続をPackaging環境から利用できる。
9. Python / Node未導入環境で起動できる。
10. Windows再起動後もDataが保持される。

このSpike成功後にApplication本体実装へ進む。

---

# 12.57 Test Matrix

最低限：

| Test | Fresh | Existing Data | Upgrade |
|---|---:|---:|---:|
| EXE起動 | ✓ | ✓ | ✓ |
| Browser表示 | ✓ | ✓ | ✓ |
| DB Open | ✓ | ✓ | ✓ |
| Project操作 | ✓ | ✓ | ✓ |
| Artifact | ✓ | ✓ | ✓ |
| Backup | ✓ | ✓ | ✓ |
| Migration | - | - | ✓ |
| MCP | ✓ | ✓ | ✓ |
| Exit | ✓ | ✓ | ✓ |

Release前に実際のClean Environmentで確認する。

---

# 12.58 MVP完了条件

Packaging観点でMVP完了とみなす条件：

1. ZIPを展開できる。
2. AIProjectOS.exeを起動できる。
3. Pythonを別途導入する必要がない。
4. Node.jsを別途導入する必要がない。
5. Browserが自動的に開く。
6. Projectを作成・編集できる。
7. 再起動してもDataが残る。
8. Artifactを保存できる。
9. Backupを作成できる。
10. MCP Clientから接続できる。
11. 二重起動でDatabase競合しない。
12. Upgrade時にMigration前Backupが作成される。

---

# 12.59 次章への引き継ぎ

13 実装計画では、ここまでの設計を実際の開発Taskへ分解する。

主なPhase：

```text
Phase 0  Technical Spike
Phase 1  Core / Database
Phase 2  Project / Goal / Task
Phase 3  Decision / Context / Artifact
Phase 4  Search / Context Engine
Phase 5  Web UI
Phase 6  MCP
Phase 7  Approval / Security
Phase 8  Backup / Recovery
Phase 9  Conversational Action Loop / AI Work Continuity
Phase 10 Daily Project Surface / Today / Resume UI
Phase 11 Local Markdown Source / External Context
Phase 12 Knowledge Lifecycle / Context Quality
Phase 13 Upgrade-safe Packaging / Operations
```

各Phaseで「何を実装すれば完了か」を定義し、実装順序と依存関係を確定する。
