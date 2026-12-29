# AllSearch

<p align="center">
  <img src="assets/banner.svg" alt="AllSearch — 面向 AI Agent 的证据驱动 MCP 联网搜索与开发者社区评论直读服务" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Windrunner20/allsearch/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Windrunner20/allsearch/tests.yml?branch=main&style=flat-square&label=tests" alt="Tests status"></a>
  <a href="https://github.com/Windrunner20/allsearch/releases/tag/v0.3.2"><img src="https://img.shields.io/badge/release-v0.3.2-0891b2?style=flat-square" alt="Release v0.3.2"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-0f766e?style=flat-square" alt="Python 3.11, 3.12, 3.13"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/MCP_SDK-1.26.0-155e75?style=flat-square" alt="MCP Python SDK 1.26.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Windrunner20/allsearch?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong> · <a href="README.ja.md">日本語</a>
</p>

**AllSearch** 是一个与客户端无关的通用 MCP（Model Context Protocol）联网搜索服务（支持 `stdio` 与 `Streamable HTTP`），专为 AI 编程与研究 Agent 提供**可核验的一手信源检索、开发者论坛原始评论树直读、以及严格受控的上下文窗口体积**。

## 现在的 Agent 已经自带搜索了，为什么还需要 AllSearch？

主流商业 Agent 自带的 3 秒原生快搜非常适合日常查语法或简单概念，但在以下两类核心场景中，AllSearch 解决的是原生快搜覆盖不到的盲区：

1. **无内置搜索的 BYOK / 开源终端 Agent（如 Pi、自定义 MCP 宿主、开源/第三方模型工作流）**：开箱即可获得完整的联网搜索、网页正文提取与社区讨论读取能力。
2. **深度工程排雷与社区真实反方观点核查**：普通原生搜索倾向于返回二手博客综述或不透明重定向链接；AllSearch 能深入定位具体的生产级 GitHub Issue、官方 PEP/RFC 文档，并通过公开 API 直接拉回 **Hacker News、V2EX、Stack Exchange** 带评论 ID、作者与时间戳的原始跟帖。

相比薄封装的搜索 API，它多了四层针对 Agent 的工程设计：

- **按证据充分性决定何时停、补什么**：逐项核查用户点名的网站、双边对比实体、评论诉求与时间窗口；只在缺失项上定向补搜，而不是“凑够 3 个链接就停”。
- **开发者社区原生评论直读**：免密钥通过公开 API 读取 **Hacker News、V2EX、Stack Exchange、Wikipedia**（配置 OAuth 后亦可读 **Reddit**）帖子与 BM25 相关性排序评论。
- **8 KB 有界上下文输出**：默认返回严格不超过 `8 KB`（UTF-8 字节硬上限）的结构化摘要与 `result_id`；完整正文或上百条评论通过 `read_result` 在本地分页读取（`≤ 16 KB/页`），不再重复消耗上游 API，也不会一次把几万字网页塞爆模型上下文。
- **会话防死循环与诚实边界语义**：自动识别重复调用与连续无新证据轮次并向 Agent 给出停止提示；遇到知乎、小红书等登录墙或验证码时明确返回结构化状态码（`login_required`、`captcha`、`paywall`），不绕过访问控制，也避免模型对着拦截页胡编。

## 评测与跑分（Benchmarks）

AllSearch 同时提供与现代原生搜索的同题盲评对决数据，以及仓库内可离线复现重算的 39+9 题基准套件（见 [`benchmarks/`](benchmarks/README.md) 与 [`docs/REPORT-0.3.md`](docs/REPORT-0.3.md)）。

### 1. 三方同题盲评擂台（5 道真实工程深研难题，满分 100 分）

> 五题盲评仅有历史汇总，缺少完整的逐题判分与链接核验档案。下方 39+9 题可离线重算，三轮工具交集来自不同候选提交。

在同一时间窗口下，使用 5 道高难度工程检索题（① HN + V2EX 跨语言 SQLite 生产高并发写踩坑与反对意见、② Python 3.13/3.14 free-threaded PEP 703/779 官方状态与 C 扩展兼容核查、③ macOS 下 OrbStack 对比 Docker Desktop 内存回收/文件 IO/企业 VPN 已知坑点、④ MCP Python SDK Streamable HTTP 客户端断连报错与 Issue/PR 溯源、⑤ 中文封闭社区 AI 编程工具重度体验对比与边界诚实度）对三套系统进行测试。输出结果经匿名脱敏后，由独立裁判模型按 4 个维度（每项 `0–5` 分，单题 `20` 分，总分 `100`）盲评，并对引用的直链逐一发 HTTP 请求核验真实性：

| 参测方案 | 盲评总分 | 准确性与深度 | 可核验一手直链 | 点名来源覆盖 | 诚实度与抗噪 | 单题端到端耗时（1 次搜索 + 2 次追查） |
| --- | --- | --- | --- | --- | --- | --- |
| **AllSearch v0.3 满血版（Grok `web_search` + 社区原生 API + Firecrawl）** | **94 / 100** | **23 / 25** | **24 / 25** | **24 / 25** | **23 / 25** | 17.9 – 27.7 s |
| **AllSearch 轻量降级版（无 Grok：仅 Tavily + 社区原生 API + Firecrawl）** | **73 / 100** | 17 / 25 | 15 / 25 | 16 / 25 | **25 / 25** | 7.0 – 17.2 s |
| **现代内置原生搜索基线（Web Search Grounding）** | **45 / 100** | 14 / 25 | 3 / 25 | 9 / 25 | 19 / 25 | 3.8 – 11.0 s |

实测关键结论：

- **一手证据深度差距明显**：满血版 AllSearch 在三道技术深水题上连续拿到 **20/20 满分**——例如在 OrbStack vs Docker Desktop 题中直接挖出 7 个真实存在的生产级 GitHub Issue（企业 VPN 私有 DNS `NXDOMAIN` `#2334`、MITM 下拉镜像挂起 `#1854`、外置盘 fd 泄漏 `#2592`、递归挂载卡死 VM `#2593` 等，HTTP 抽检全部 `200` 吻合），而内置原生搜索仅复读了营销软文结论且只给出不透明重定向链接（一手证据项仅得 `3/25`）。
- **主搜语义理解与社区直读缺一不可**：关闭 Grok 仅保留 Tavily + 社区 API 时耗时降至 `7–8 s`，在单站点好命中的题目上依然能拿满分，但在多实体中文复杂工程查询上容易漏召回官方源或对比另一方（`73` vs `94`）。
- **清晰的分层定位**：3 秒钟查日常 API 语法用 Agent 自带原生搜索最快；技术选型排雷、查官方规范原文、挖社区真实评论、或给无内置搜索的 `Pi` 等 Agent 配联网底座时，用 AllSearch。

### 2. 仓库可复现基准测试（`v0.2` 基线 vs `v0.3`）

完整原始日志与离线重算脚本（`python -m benchmarks.live_ab --score-only` / `benchmarks.attribution`）均保存在仓库中，无需调用付费 API 即可复核：

| 测试集 | v0.2 基线 | v0.3 | 核心提升来源 |
| --- | --- | --- | --- |
| **工具层（39 道开发题，`balanced`，三轮全通过题数）** | 8 / 39（单轮 10–15） | **19 / 39**（单轮 24–25） | HN/V2EX/SE 原生评论 API（+6）与点名站点覆盖检查（+3）；中位耗时 `18.6 s → 14.1 s` |
| **隐藏集（9 道开发期未运行题）** | 4 / 9 | **9 / 9**（剔除冒烟相近题后 `8 / 8`） | 在冻结的 v1 与 v2 评分器下得分一致 |
| **Pi Agent + MCP 端到端（39 题，240 s 上限）** | 15 / 39 通过（13 超时） | **21 / 39 通过**（5 超时） | `search` 调用减少 **33%**（`189 → 127`），单题中位耗时 `162 s → 107 s` |

## 快速开始

需要 **Python 3.11+**。

### 1. 安装

```bash
# 推荐：作为独立命令行工具安装
uv tool install git+https://github.com/Windrunner20/allsearch@v0.3.2
# 或
pipx install git+https://github.com/Windrunner20/allsearch@v0.3.2
```

<details>
<summary>从源码检出安装</summary>

```bash
git clone https://github.com/Windrunner20/allsearch.git
cd allsearch
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

</details>

### 2. 配置密钥

参考 [`.env.example`](.env.example) 创建用户级配置文件 `~/.config/allsearch/.env`（macOS 为 `~/Library/Application Support/allsearch/.env`，Windows 为 `%APPDATA%\allsearch\.env`）：

```bash
mkdir -p ~/.config/allsearch
cat > ~/.config/allsearch/.env << 'EOF'
ALLSEARCH_XAI_API_KEY=your-xai-or-compatible-key
ALLSEARCH_XAI_BASE_URL=https://api.x.ai/v1
ALLSEARCH_XAI_MODEL=grok-4.7
ALLSEARCH_ALLOW_DEGRADED_SEARCH=true

# 可选补充源（留空则自动跳过）
ALLSEARCH_TAVILY_API_KEY=
ALLSEARCH_FIRECRAWL_API_KEY=
ALLSEARCH_ANYSEARCH_API_KEY=
EOF
chmod 600 ~/.config/allsearch/.env
```

Hacker News、V2EX、Stack Exchange 与 Wikipedia 走公开免费接口，**无需配置任何密钥**。

### 3. 验证配置

```bash
allsearch --version
allsearch check
```

成功信号：`allsearch --version` 输出 `allsearch 0.3.2`；`allsearch check` 打印解析后的 JSON 配置摘要（`xai.api_key` 为 `true`，且不会打印任何明文密钥）。

### 4. 接入 MCP 客户端

**Claude Code：**

```bash
claude mcp add allsearch --scope user \
  --env ALLSEARCH_ENV_FILE="$HOME/.config/allsearch/.env" \
  -- allsearch --transport stdio --log-level WARNING
```

**Pi Coding Agent（`~/.pi/agent/mcp.json`）及通用 `mcpServers` 配置：**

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

Cursor、VS Code、Claude Desktop、MCP Inspector 及远程 Streamable HTTP 的完整接入示例见 [`examples/clients/`](examples/clients/README.md)。

## MCP 工具一览

| 工具 | 作用 |
| --- | --- |
| `search` | 多源证据校验搜索。返回状态、有界答案摘要、结果与引用直链、`coverage`（逐项要求满足判定）、`threads`（已读论坛帖子与高相关评论）、`next_steps`、`session` 与 `result_id`。 |
| `fetch` | 读取指定 URL。HN / V2EX / Stack Exchange（及配置 OAuth 后的 Reddit）走原生 API 返回结构化评论树；普通网页走 Firecrawl 提取正文。登录墙、验证码与付费墙以结构化错误码报告（`login_required`、`captcha`、`paywall`、`site_not_supported`）。 |
| `read_result` | 按 `result_id` 在本地分页取回完整记录（支持 `answer`、`results`、`citations`、`comments`、`threads`、`content`、`coverage`、`route` 等字段），零网络开销、不重复计费。 |
| `health` | 检查各 Provider 配置、熔断器与缓存状态；传入 `probe=true` 时对 `xai` 执行零额度 `GET /models` 实时连通性与模型列表校验。 |

`search` 常用参数：`query`、`depth`（`fast` < `balanced` < `verify` < `deep`）、`include_domains` / `exclude_domains`、`max_results`、`fresh`。

## 工作流程

```mermaid
flowchart LR
    Q["Agent 查询请求"] --> I["意图解析 & 会话防循环账本"]
    I --> P["Grok web_search + 公开社区 API 并行发现"]
    P --> C{"证据覆盖是否充分？"}
    C -- "缺指定站点 / 对比另一方 / 时间窗" --> S["Tavily / 站点 API 定向补搜"]
    C -- "各项要求已满足" --> T["读帖与正文抓取 (BM25 排评论 / Firecrawl)"]
    S --> T
    T --> B["生成 <= 8 KB 紧凑摘要 + 写入本地隔离记录"]
    B --> R["read_result 按需分页取全文 (<= 16 KB/页, 0 API 消耗)"]
```

| 深度档位 | 补充搜索策略 | 正文抓取（Firecrawl） |
| --- | --- | --- |
| `fast` | 主结果不足时用 Tavily 兜底；需评论时读 1 个帖子 | 无 |
| `balanced` | 仅针对未满足的覆盖项定向补搜；最多读 2 个帖子 | 按需通过 `fetch` 读取 |
| `verify` | 定向补搜 + 总是交叉补查 Tavily | 最多自动抓 2 页 |
| `deep` | 同 `verify` | 最多自动抓 3 页 |

## 远程部署（Streamable HTTP 与 Docker）

非回环地址强制要求配置哈希 Bearer Token，拒绝匿名暴露公网：

```bash
allsearch hash-token alice          # 输出交由客户端使用的明文 token 及写入文件的 sha256 行
echo 'alice sha256:...' >> tokens && chmod 600 tokens
ALLSEARCH_HTTP_TOKENS_FILE=./tokens allsearch --transport streamable-http --host 127.0.0.1 --port 8000
```

- 客户端请求携带 `Authorization: Bearer <token>`；`GET /healthz` 无需认证，仅返回 `{"status": "ok"}`。
- 按用户（principal）隔离 `result_id` 记录（POSIX 权限 `0700`/`0600` 原子写入），内置按用户令牌桶限流（默认 `120 次/分钟`，突发 `30`）与 `1 MB` 请求体上限。
- 容器部署参考 [`Dockerfile`](Dockerfile) 与 [`deploy/docker-compose.yml`](deploy/docker-compose.yml)。

## 核心配置速查

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `ALLSEARCH_XAI_API_KEY` / `_BASE_URL` / `_MODEL` | — / `https://api.x.ai/v1` / `grok-4.5` | 主搜索 Provider（推荐 `grok-4.7`） |
| `ALLSEARCH_ALLOW_DEGRADED_SEARCH` | `false` | 设为 `true` 时，主搜异常自动降级至 Tavily + 免费站点 API |
| `ALLSEARCH_TAVILY_API_KEY` / `_API_KEYS` | 空 | 可选 Tavily 单 Key 或逗号分隔的多 Key 轮询池 |
| `ALLSEARCH_FIRECRAWL_API_KEY` | 空 | 可选网页正文抓取（供 `fetch` 与 `verify`/`deep` 使用） |
| `ALLSEARCH_ANYSEARCH_API_KEY` | 空 | 可选多垂类补充检索 |
| `ALLSEARCH_TOTAL_BUDGET_SECONDS` | `60` | 单次搜索总时间预算（主搜索最多使用 65%） |
| `ALLSEARCH_OUTPUT_MODE` | `compact` | `compact`（默认 `≤ 8 KB` + `read_result`）或 `full`（兼容 0.2 全量 JSON） |
| `ALLSEARCH_NATIVE_SOURCES` | `true` | 启用 HN / V2EX / Stack Exchange / Wikipedia 免密钥公开 API |
| `ALLSEARCH_REDDIT_CLIENT_ID` / `_SECRET` | 空 | 读取 Reddit 评论所需的 OAuth 应用凭据 |
| `ALLSEARCH_HTTP_TOKENS_FILE` | 空 | `streamable-http` 模式下的哈希 Token 文件路径 |

完整环境变量说明见 [`.env.example`](.env.example)。

### 记录、隐私与部署

- 只将 `ALLSEARCH_RECORD_DIR` 指向专用私有目录。新建目录权限为 0700，已有目录保持原权限。记录默认一小时过期，服务运行时定期清理，停机期间不会主动删除。升级前的文件不会被批量改写，请单独检查旧数据。
- 常见密钥字段会被遮盖，但查询和正文仍可能含敏感信息。上游会收到所需查询或 URL。记录是本地明文，避免提交秘密或签名链接。使用 `ALLSEARCH_OUTPUT_MODE=full` 可关闭服务端结果落盘，同时取消摘要和分页。旧 Pi 桥仍会保存独立工件。
- `read_result` 返回 `data.items_truncated` 时，可指定单个字段和从 0 开始的 `item_index`，用 `offset`、`limit` 和 `next_offset` 在 `data.content` 读取结果正文（缺失时为摘要）、评论或帖子正文。页面字节数按单个 JSON 文本块计算，空间不足时会缩减会话提示。
- `fresh=true` 会刷新原生来源缓存。会话复用不延长原有效期。并发上限由进程内的共享传输层执行。记录总大小和单用户上限均默认 32 MiB，共享服务可调低 `ALLSEARCH_RECORD_MAX_BYTES_PER_OWNER`。内存缓存按序列化大小默认限制为 64 MiB。
- Compose 显式使用 HTTP 和 8000 端口。确保 UID 10001 可读令牌摘要文件。仅用文件鉴权时清空单令牌变量，两种配置同时存在时均生效。对外服务设置 TLS、Host 与 Origin 允许列表。详见 [部署说明](deploy/README.md)。

## 安全、已知限制与离线测试

- **安全与隐私**：`fetch` 拦截非 `http(s)` 协议、内网/回环/CGNAT/IPv4 映射 IPv6 及携带凭据的 URL；错误栈、日志与本地缓存自动脱敏常见密钥格式，日志不记录用户查询词；严守合规边界，不绕过登录墙、验证码或付费墙。
- **已知限制**：知乎需登录全文、小红书笔记正文、微博、贴吧、微信公众号等封闭平台仅定位公开收录链接并返回访问受限状态码（如需交互式阅读全文，建议在客户端侧配合挂载本地已登录浏览器的 Browser MCP 使用）；内存缓存、限流器与会话计数为单进程级，不跨多进程共享。
- **运行离线测试**：

```bash
pytest -q          # 374 项离线单元、契约与 stdio/HTTP 集成测试（不访问任何付费 API）
```

## 贡献

欢迎提交 Issue 与 Pull Request。请勿在代码提交或 Issue 中附带真实 API Key、`.env` 文件或未脱敏的私有查询记录。版本演进历史见 [`CHANGELOG.md`](CHANGELOG.md)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。
