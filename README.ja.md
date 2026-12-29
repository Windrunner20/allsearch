# AllSearch

<p align="center">
  <img src="assets/banner.svg" alt="AllSearch — AI エージェント向けの証跡検証付き MCP Web 検索・技術フォーラムコメント取得サーバー" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Windrunner20/allsearch/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Windrunner20/allsearch/tests.yml?branch=main&style=flat-square&label=tests" alt="Tests status"></a>
  <a href="https://github.com/Windrunner20/allsearch/releases/tag/v0.3.2"><img src="https://img.shields.io/badge/release-v0.3.2-0891b2?style=flat-square" alt="Release v0.3.2"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-0f766e?style=flat-square" alt="Python 3.11, 3.12, 3.13"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/MCP_SDK-1.26.0-155e75?style=flat-square" alt="MCP Python SDK 1.26.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Windrunner20/allsearch?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a> · <strong>日本語</strong>
</p>

**AllSearch** は、クライアント非依存の Model Context Protocol (MCP) 検索サーバー（`stdio` および `Streamable HTTP` 対応）です。AI コーディング／リサーチエージェントに対し、**検証可能な一次情報 URL、技術フォーラムの構造化コメントツリー、および厳格なコンテキスト上限（8 KB）**を提供します。

## エージェント標準の Web 検索がある時代に、なぜ AllSearch か？

最新の商用エージェントに組み込まれた 3 秒の高速検索は日常的な構文確認には十分ですが、次の 2 つの領域では限界があります。

1. **標準検索を持たない BYOK / オープン CLI エージェント（Pi、独自 MCP ホスト、外部モデル環境など）**：設定ひとつで本格的な Web 検索・本文取得・フォーラム読解基盤を追加できます。
2. **一次ソースの裏付けと技術コミュニティの反論・運用トラブル調査**：一般的な内蔵検索は二次ブログの要約や不透明なリダイレクト URL で止まりがちですが、AllSearch は実際の GitHub Issue、公式 PEP/RFC、さらに **Hacker News・V2EX・Stack Exchange** のコメント ID・投稿者・タイムスタンプ付き原文を直接取得します。

単なる検索 API ラッパーとの違い：

- **証跡ベースのカバレッジ判定**：指定されたサイト、比較対象の両サイド、コメント要件、期間指定が実際に満たされたかを項目ごとに検査し、不足分だけを追加検索します。
- **技術フォーラムのネイティブ読解**：公開 API 経由で **Hacker News・V2EX・Stack Exchange・Wikipedia**（OAuth 設定時は **Reddit** も対応）のスレッドと BM25 順のコメントを API キー不要で直接取得します。
- **8 KB 上限のコンパクト出力**：デフォルトで UTF-8 `8 KB` 以内の要約と `result_id` を返却。全文や大量のコメントは `read_result`（最大 `16 KB/ページ`）でローカルキャッシュから追加 API コストなしでページング取得でき、コンテキストウィンドウの肥大化を防ぎます。
- **無限ループ抑止と誠実な制限エラー**：同一呼び出しや新規証跡のない連続検索を検知してエージェントに通知。ログイン壁・CAPTCHA・ペイウォールは突破せず、構造化エラーコード（`login_required`、`captcha`、`paywall`）として正確に返します。

## ベンチマーク（Benchmarks）

AllSearch は、最新の内蔵検索グラウンディングとの同一課題ブラインド比較と、リポジトリ内でオフライン再計算可能な 39+9 問のベンチマークスイート（[`benchmarks/`](benchmarks/README.md)・[`docs/REPORT-0.3.md`](docs/REPORT-0.3.md)）を備えています。

### 1. 3 方式ブラインド比較（高難度エンジニアリング調査 5 課題・100 点満点）

> 5 課題の比較は過去の集計で、全採点記録はありません。別の 39+9 課題はオフラインで再集計できます。3 回の候補コミットは異なります。

同一の 5 つの実務調査課題（① HN + V2EX における SQLite 本番高並行書き込みへの反論・障害事例、② Python 3.13/3.14 free-threaded PEP 703/779 公式ステータスと C 拡張互換性、③ macOS での OrbStack vs Docker Desktop のメモリ解放・ファイル I/O・企業 VPN 既知不具合、④ MCP Python SDK Streamable HTTP 切断時エラーと GitHub Issue/PR 追跡、⑤ ログイン制限のある中国語圏 SNS 上の開発ツール比較と未検証範囲の明示）を 3 構成で実行。システム名を伏せた状態で独立した審査 LLM が 4 軸（各 `0–5` 点、1 問 `20` 点、計 `100` 点）で採点し、引用 URL への実 HTTP アクセス検証を行いました。

| 構成 | 合計スコア | 正確性と深さ | 検証可能な一次 URL | 指定ソース網羅性 | 誠実さと低ノイズ | 所要時間（検索 1 回 + 追加取得 2 回） |
| --- | --- | --- | --- | --- | --- | --- |
| **AllSearch v0.3 フル構成（Grok `web_search` + サイト API + Firecrawl）** | **94 / 100** | **23 / 25** | **24 / 25** | **24 / 25** | **23 / 25** | 17.9 – 27.7 秒 |
| **AllSearch 軽量フォールバック構成（Grok なし：Tavily + サイト API + Firecrawl）** | **73 / 100** | 17 / 25 | 15 / 25 | 16 / 25 | **25 / 25** | 7.0 – 17.2 秒 |
| **エージェント内蔵 Web 検索グラウンディング（ベースライン）** | **45 / 100** | 14 / 25 | 3 / 25 | 9 / 25 | 19 / 25 | 3.8 – 11.0 秒 |

主な知見：

- **一次情報の網羅力**：フル構成の AllSearch は技術深掘り 3 課題すべてで **20/20 満点**を獲得。たとえば OrbStack vs Docker Desktop では企業 VPN DNS `NXDOMAIN`（`#2334`）、MITM 環境での `docker pull` 停止（`#1854`）、外付けドライブ fd リーク（`#2592`）、再帰マウントによる VM 停止（`#2593`）など実在する 7 件の GitHub Issue を特定（すべて HTTP 200 検証済み）した一方、内蔵検索はブログ記事の要約とリダイレクト URL のみに留まりました（一次証跡スコア `3/25`）。
- **使い分けの指針**：3 秒で済む日常の API 確認にはエージェント内蔵検索を使い、技術選定の地雷調査・公式仕様の裏取り・フォーラム議論の深掘り・BYOK エージェントへの検索付与には AllSearch を使うのが最適です。

### 2. リポジトリ内再現ベンチマーク（`v0.2` vs `v0.3`）

生ログとオフライン採点スクリプトは [`benchmarks/README.md`](benchmarks/README.md) および [`docs/REPORT-0.3.md`](docs/REPORT-0.3.md) で公開されています。

| スイート | v0.2 ベースライン | v0.3 | 主な改善点 |
| --- | --- | --- | --- |
| **ツール単体（開発課題 39 問、`balanced`、3 回連続合格数）** | 8 / 39（単回 10–15） | **19 / 39**（単回 24–25） | HN/V2EX/SE コメント API（+6）と指定サイト網羅チェック（+3）。中央値 `18.6 s → 14.1 s` |
| **ホールドアウト課題（未学習 9 問）** | 4 / 9 | **9 / 9**（近似課題除外時 `8 / 8`） | 凍結済み v1 / v2 両採点器で一貫して向上 |
| **Pi エージェント + MCP 実運用（39 問、上限 240 秒）** | 15 / 39 合格（13 タイムアウト） | **21 / 39 合格**（5 タイムアウト） | `search` 呼び出し **-33%**（`189 → 127`）、課題中央値 `162 s → 107 s` |

## Quick Start

**Python 3.11 以上**が必要です。

### 1. インストール

```bash
# 推奨：uv または pipx で独立した CLI としてインストール
uv tool install git+https://github.com/Windrunner20/allsearch@v0.3.2
# または
pipx install git+https://github.com/Windrunner20/allsearch@v0.3.2
```

<details>
<summary>ソースコードからインストールする場合</summary>

```bash
git clone https://github.com/Windrunner20/allsearch.git
cd allsearch
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

</details>

### 2. API キーの設定

[`.env.example`](.env.example) を参考に、`~/.config/allsearch/.env`（macOS は `~/Library/Application Support/allsearch/.env`、Windows は `%APPDATA%\allsearch\.env`）を作成します。

```bash
mkdir -p ~/.config/allsearch
cat > ~/.config/allsearch/.env << 'EOF'
ALLSEARCH_XAI_API_KEY=your-xai-or-compatible-key
ALLSEARCH_XAI_BASE_URL=https://api.x.ai/v1
ALLSEARCH_XAI_MODEL=grok-4.7
ALLSEARCH_ALLOW_DEGRADED_SEARCH=true

# 任意の補助プロバイダー（空欄の場合は自動スキップ）
ALLSEARCH_TAVILY_API_KEY=
ALLSEARCH_FIRECRAWL_API_KEY=
ALLSEARCH_ANYSEARCH_API_KEY=
EOF
chmod 600 ~/.config/allsearch/.env
```

Hacker News、V2EX、Stack Exchange、Wikipedia の公開 API は**キー不要**で利用できます。

### 3. 動作確認

```bash
allsearch --version
allsearch check
```

成功時の出力：`allsearch --version` が `allsearch 0.3.2` を表示し、`allsearch check` が解決済みの設定 JSON を出力します（シークレット文字列は一切表示されず、`"api_key": true` と表示されます）。

### 4. MCP クライアントへの接続

**Claude Code：**

```bash
claude mcp add allsearch --scope user \
  --env ALLSEARCH_ENV_FILE="$HOME/.config/allsearch/.env" \
  -- allsearch --transport stdio --log-level WARNING
```

**Pi Coding Agent（`~/.pi/agent/mcp.json`）および汎用 `mcpServers` 設定：**

```json
{
  "mcpServers": {
    "allsearch": {
      "type": "stdio",
      "exposure": "direct",
      "command": "allsearch",
      "args": ["--transport", "stdio", "--log-level", "WARNING"],
      "timeout": 180,
      "env": {
        "ALLSEARCH_ENV_FILE": "/path/to/.env"
      }
    }
  }
}
```

Cursor、VS Code、Claude Desktop、MCP Inspector、およびリモート Streamable HTTP の設定例は [`examples/clients/`](examples/clients/README.md) を参照してください。

## 提供される MCP ツール

| ツール | 役割 |
| --- | --- |
| `search` | 証跡チェック付きマルチソース検索。ステータス、上限付き要約、結果・引用 URL、`coverage`（要件ごとの充足判定）、`threads`（取得済みスレッドと高関連コメント）、`next_steps`、`session`、`result_id` を返します。 |
| `fetch` | 指定 URL の読み取り。HN / V2EX / Stack Exchange（および OAuth 設定済み Reddit）は公開 API で構造化コメントを返し、一般 Web ページは Firecrawl で本文を取得。ログイン壁や CAPTCHA は `login_required`・`captcha`・`paywall`・`site_not_supported` として報告します。 |
| `read_result` | `result_id` を指定してローカル保存済みの完全な結果をページング取得します（`answer`、`results`、`citations`、`comments`、`threads`、`content` など）。外部 API は再呼び出ししません。 |
| `health` | プロバイダー設定、サーキットブレーカー、キャッシュ状態の確認。`probe=true` 指定時はクレジット消費なしの `GET /models` で `xai` の疎通と提供モデルを検証します。 |

## アーキテクチャと処理フロー

```mermaid
flowchart LR
    Q["エージェントのクエリ"] --> I["意図解析 & セッション台帳"]
    I --> P["Grok web_search + 公開フォーラム API"]
    P --> C{"カバレッジ充足？"}
    C -- "サイト・比較対象・期間が不足" --> S["Tavily / サイト API で不足分のみ補完"]
    C -- "要件充足" --> T["スレッド & 本文読解 (BM25 / Firecrawl)"]
    S --> T
    T --> B["コンパクト要約 (<= 8 KB) + ローカル記録"]
    B --> R["read_result ページング取得 (<= 16 KB/頁, 追加 API 0)"]
```

## リモートデプロイ（Streamable HTTP & Docker）

非ループバックアドレスで公開する場合、ハッシュ化 Bearer トークン認証が必須となります。

```bash
allsearch hash-token alice          # クライアント用トークンと tokens ファイル用の sha256 行を出力
echo 'alice sha256:...' >> tokens && chmod 600 tokens
ALLSEARCH_HTTP_TOKENS_FILE=./tokens allsearch --transport streamable-http --host 127.0.0.1 --port 8000
```

- クライアントは `Authorization: Bearer <token>` を送信。認証不要の `GET /healthz` は機密情報を含まない `{"status": "ok"}` のみを返します。
- プリンシパル単位のレート制限（デフォルト `120 回/分`、バースト `30`）、リクエストサイズ上限（`1 MB`）、所有者ごとに隔離された `result_id` ストレージを備えています。
- コンテナ構成は [`Dockerfile`](Dockerfile) と [`deploy/docker-compose.yml`](deploy/docker-compose.yml) を参照してください。

### 保存と運用

`ALLSEARCH_RECORD_DIR` には専用の非公開ディレクトリを使用してください。既存の権限は変更しません。一般的なキーをマスクしますが、検索語と本文には機密情報が残る可能性があります。検索語や URL はプロバイダーに送られます。平文の記録は既定で 1 時間後に期限切れとなり、稼働中に削除されます。旧ファイルは別途確認してください。`ALLSEARCH_OUTPUT_MODE=full` でサーバーの保存とページングを無効化できます。旧 Pi ブリッジは別途保存します。

`data.items_truncated` の場合は results、comments、threads の一つを選び、0 起点の `item_index` と `next_offset` で `data.content` を読みます。バイト制限は JSON テキスト単位です。[運用手順](deploy/README.md) も確認してください。

## セキュリティ・制限事項・テスト

- **セキュリティ**：SSRF 防御により、非 HTTP(S)、ループバック、プライベート IP、CGNAT、IPv4 マップド IPv6、認証情報付き URL を拒否します。エラーやログ内の一般的な API キー形式は自動マスクされ、検索クエリ本文はログ出力されません。ログイン壁・CAPTCHA・ペイウォールの回避は一切行いません。
- **既知の制限**：ログイン必須プラットフォーム（知乎の全文、小紅書、Weibo、WeChat など）は公開インデックス上の URL 発見と制限ステータスの報告までを行います（全文閲覧が必要な場合はローカルのログイン済み Browser MCP 等と併用してください）。キャッシュ・レート制限・セッション集計は単一プロセス内のメモリで管理されます。
- **オフラインテスト**：

```bash
pytest -q          # 有料 API 呼び出しなしのオフライン単体・契約・統合テスト 374 件
```

## コントリビューション

Issue や Pull Request を歓迎します。実際の API キー、`.env` ファイル、未マスクのプライベートなクエリは含めないでください。変更履歴は [`CHANGELOG.md`](CHANGELOG.md) を参照してください。

## License

[MIT License](LICENSE) の下で公開されています。
