# Claude Desktop MCPB

AI Project OSの標準MCP ServerをClaude Desktop用のMCP Bundle (.mcpb) として配布する。

## 方針

Claude専用のTool実装は作らない。既存の `ping` / `get_app_info` を標準MCP経由で公開し、MCPBは配布・起動用ラッパーとして扱う。

Windows向けMCPBにはPyInstallerで生成した自己完結型MCP Server EXEを同梱する。これにより、Claude Desktop側でプロジェクトのvenvやPython package構成に依存しない。

## Build

Repository Rootで:

```powershell
.\backend\.venv\Scripts\Activate.ps1
.\packaging\claude\build.ps1
```

生成物:

```text
dist\claude\ai-project-os.mcpb
```

Build scriptは以下を実行する。

1. `AIProjectOSMCP.exe` をPyInstallerで生成
2. MCPB staging directoryを作成
3. `manifest.json` とMCP Server EXEを配置
4. `@anthropic-ai/mcpb` でmanifestをvalidate
5. `.mcpb` をpack

## Claude DesktopへInstall

Claude Desktop:

```text
設定
→ 拡張機能
→ 詳細設定
→ 拡張機能開発者
→ 拡張機能をインストール
→ dist\claude\ai-project-os.mcpb
```

Install後、Claudeから `ping` と `get_app_info` を呼び出して確認する。
