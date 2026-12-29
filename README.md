# AllSearch

<p align="center">
  <img src="assets/banner.svg" alt="AllSearch — Evidence-checked MCP web search and forum comment reader for AI agents" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Windrunner20/allsearch/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Windrunner20/allsearch/tests.yml?branch=main&style=flat-square&label=tests" alt="Tests status"></a>
  <a href="https://github.com/Windrunner20/allsearch/releases/tag/v0.3.2"><img src="https://img.shields.io/badge/release-v0.3.2-0891b2?style=flat-square" alt="Release v0.3.2"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-0f766e?style=flat-square" alt="Python 3.11, 3.12, 3.13"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/MCP_SDK-1.26.0-155e75?style=flat-square" alt="MCP Python SDK 1.26.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Windrunner20/allsearch?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ja.md">日本語</a>
</p>

**AllSearch** is a client-agnostic Model Context Protocol (MCP) search server (`stdio` and `Streamable HTTP`) that gives AI coding and research agents verifiable primary-source web search, structured developer forum comments, and strict context-window bounds.

## Why AllSearch When Agents Already Have Built-in Search?

Modern frontier agents ship with fast 3-second built-in search for everyday syntax checks. AllSearch is built for the two places where built-in search falls short:

1. **BYOK and open-harness CLI agents without native search** (such as **Pi**, custom MCP hosts, or third-party model setups) that need a complete, reliable search + page-reading stack out of the box.
2. **Deep engineering verification and community dissent lookup**, where generic search returns second-hand blog summaries or opaque redirect links instead of exact GitHub issues, official PEPs/RFCs, and verbatim Hacker News / V2EX / Stack Exchange comments with IDs and authors.

What makes it different from a thin search-API wrapper:

- **Evidence-driven stop rules**: Checks whether your query's named sites, comparison sides, comment requirements, and recency window are actually covered—and runs targeted supplements only for what is missing.
- **Native developer forum readers**: Reads posts and BM25-ranked comment trees directly from **Hacker News**, **V2EX**, **Stack Exchange**, and **Wikipedia** public APIs (plus **Reddit** when OAuth credentials are configured), returning comment IDs, authors, timestamps, and parent links.
- **Bounded 8 KB context output**: Returns a strict UTF-8 byte-capped summary (`≤ 8 KB` by default) plus a `result_id`. Agents page through full text or hundreds of comments locally via `read_result` (`≤ 16 KB/page`) at zero extra provider cost.
- **Anti-loop session ledger & honest wall codes**: Tracks repeated calls and consecutive zero-new-evidence turns; reports login walls, CAPTCHAs, and paywalls as explicit codes (`login_required`, `captcha`, `paywall`) instead of feeding login HTML to your model.

## Benchmarks

AllSearch includes both a head-to-head blind evaluation against modern built-in search grounding and an offline-reproducible 39+9 case benchmark suite in [`benchmarks/`](benchmarks/README.md).

### 1. Head-to-Head Blind Bake-off (5 Hard Engineering Tasks, 100-Point Rubric)

> The five-task comparison is a historical summary without a full per-task judging archive. The separate 39+9 archive can be rescored offline. Its three tool rounds used different candidate commits.

Three search configurations answered the exact same 5 engineering research prompts (cross-language HN + V2EX SQLite write-contention dissent, Python 3.13/3.14 free-threaded PEP 703/779 audit, macOS OrbStack vs Docker Desktop memory/IO/VPN production pitfalls, MCP Python SDK Streamable HTTP disconnect issues, and Chinese walled-platform developer tool comparisons). Outputs were anonymized and graded blindly by an independent LLM judge on 4 dimensions (`0–5` each, `20` per task, `100` total) with live HTTP verification on cited URLs:

| Configuration | Total Score | Accuracy & Depth | Verifiable Primary Links | Requested Source Coverage | Honesty & Low Noise | Typical Latency (1 search + 2 follow-ups) |
| --- | --- | --- | --- | --- | --- | --- |
| **AllSearch v0.3 (Full: Grok `web_search` + Site APIs + Firecrawl)** | **94 / 100** | **23 / 25** | **24 / 25** | **24 / 25** | **23 / 25** | 17.9 – 27.7 s |
| **AllSearch (Degraded / No-Grok: Tavily + Site APIs + Firecrawl)** | **73 / 100** | 17 / 25 | 15 / 25 | 16 / 25 | **25 / 25** | 7.0 – 17.2 s |
| **Built-in Web Search Grounding Baseline** | **45 / 100** | 14 / 25 | 3 / 25 | 9 / 25 | 19 / 25 | 3.8 – 11.0 s |

Key empirical takeaways:

- **Primary-source depth**: Full AllSearch scored **20/20** across three consecutive technical audits—surfacing 7 verified production GitHub issues on OrbStack VPN/mount edge cases (`#1050`, `#1447`, `#1854`, `#2334`, `#2592`, `#2593`), exact PEP 703/779 acceptance thresholds, and the full MCP SDK `ClosedResourceError` issue/PR lineage (`#2064`, `PR #2257`, `#3142`), whereas built-in search grounding summarized high-level blog claims with opaque redirect links (`3/25` on verifiable primary evidence).
- **Why Grok + Site APIs work together**: Disabling Grok drops latency to ~7–8 s and still excels on single-site HN/GitHub lookups, but loses recall on complex multi-entity Chinese technical queries (`73` vs `94`).
- **Right tool for the job**: Use your agent's built-in search for 3-second everyday syntax checks; use AllSearch when you need primary citations, real forum comment trees, or full web search for BYOK agents.

### 2. Reproducible Repository Benchmark (`v0.2` Baseline vs `v0.3`)

Full raw logs and offline re-scoring scripts live in [`benchmarks/README.md`](benchmarks/README.md) and [`docs/REPORT-0.3.md`](docs/REPORT-0.3.md):

| Suite | v0.2 Baseline | v0.3 | Key Improvement |
| --- | --- | --- | --- |
| **Tool-level (39 dev cases, `balanced`, 3-round stable pass)** | 8 / 39 (10–15 per round) | **19 / 39** (24–25 per round) | +6 from native HN/V2EX/SE comment APIs, +3 from named-site coverage; median latency `18.6 s → 14.1 s` |
| **Holdout set (9 unseen cases)** | 4 / 9 | **9 / 9** (`8 / 8` excl. smoke topic) | Held up under both frozen v1 and v2 graders |
| **End-to-end Pi Agent + MCP (39 cases, 240 s cap)** | 15 / 39 pass (13 timeouts) | **21 / 39 pass** (5 timeouts) | Search calls **-33%** (`189 → 127`), median task time `162 s → 107 s` |

## Quick Start

Requires **Python 3.11+**.

### 1. Install

```bash
# Recommended: isolated CLI install via uv or pipx
uv tool install git+https://github.com/Windrunner20/allsearch@v0.3.2
# or
pipx install git+https://github.com/Windrunner20/allsearch@v0.3.2
```

<details>
<summary>Install from source checkout</summary>

```bash
git clone https://github.com/Windrunner20/allsearch.git
cd allsearch
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

</details>

### 2. Configure API Keys

Create `~/.config/allsearch/.env` (Linux), `~/Library/Application Support/allsearch/.env` (macOS), or copy [`.env.example`](.env.example) to `.env`:

```bash
mkdir -p ~/.config/allsearch
cat > ~/.config/allsearch/.env << 'EOF'
ALLSEARCH_XAI_API_KEY=your-xai-or-compatible-key
ALLSEARCH_XAI_BASE_URL=https://api.x.ai/v1
ALLSEARCH_XAI_MODEL=grok-4.7
ALLSEARCH_ALLOW_DEGRADED_SEARCH=true

# Optional supplements (skipped automatically when empty)
ALLSEARCH_TAVILY_API_KEY=
ALLSEARCH_FIRECRAWL_API_KEY=
ALLSEARCH_ANYSEARCH_API_KEY=
EOF
chmod 600 ~/.config/allsearch/.env
```

Hacker News, V2EX, Stack Exchange, and Wikipedia require **no API keys**.

### 3. Verify Installation

```bash
allsearch --version
allsearch check
```

Expected success signal: `allsearch --version` prints `allsearch 0.3.2`, and `allsearch check` prints the resolved JSON configuration (with `"api_key": true` under `"xai"` and zero secret values exposed).

### 4. Connect Your MCP Client

**Claude Code:**

```bash
claude mcp add allsearch --scope user \
  --env ALLSEARCH_ENV_FILE="$HOME/.config/allsearch/.env" \
  -- allsearch --transport stdio --log-level WARNING
```

**Pi Coding Agent (`~/.pi/agent/mcp.json`) / Generic `mcpServers` JSON:**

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

Ready-to-use configs for Cursor, VS Code, Claude Desktop, MCP Inspector, and remote Streamable HTTP are in [`examples/clients/`](examples/clients/README.md).

## MCP Tools

| Tool | Purpose |
| --- | --- |
| `search` | Multi-source evidence-checked search. Returns `status`, bounded `answer`, `results`, `citations`, `coverage` (per-requirement verdict), `threads` (top ranked forum comments), `next_steps`, `session`, and `result_id`. |
| `fetch` | Read a known URL. Uses native public APIs for HN / V2EX / Stack Exchange (and OAuth Reddit) to return structured comment trees; uses Firecrawl for general web pages. Reports walls via structured error codes (`login_required`, `captcha`, `paywall`, `site_not_supported`). |
| `read_result` | Locally paginate the stored full record by `result_id` (`fields`: `answer`, `results`, `citations`, `comments`, `threads`, `content`, `coverage`, `route`) with zero network/provider calls. |
| `health` | Inspect provider configuration, circuit breakers, cache stats, and optional live zero-credit `/models` probe (`probe=true`). |

Common `search` parameters: `query`, `depth` (`fast` < `balanced` < `verify` < `deep`), `include_domains` / `exclude_domains`, `max_results`, `fresh`.

## How It Works

```mermaid
flowchart LR
    Q["Agent Query"] --> I["Intent & Session Ledger"]
    I --> P["Grok web_search + Public Forum APIs"]
    P --> C{"Coverage Sufficient?"}
    C -- "Missing site / entity / recency" --> S["Targeted Tavily / Native Supplement"]
    C -- "All requirements met" --> T["Thread & Page Reader (BM25 / Firecrawl)"]
    S --> T
    T --> B["Compact Summary (<= 8 KB) + Local Record"]
    B --> R["read_result Paging (<= 16 KB/page, 0 API cost)"]
```

| Depth | Supplement Strategy | Full-Page Scrape (Firecrawl) |
| --- | --- | --- |
| `fast` | Tavily fallback if primary insufficient; reads 1 forum thread when comments requested | None |
| `balanced` | Targeted supplements only for unmet coverage requirements; reads up to 2 threads | On-demand via `fetch` |
| `verify` | Targeted supplements + always cross-checks with Tavily | Top 2 pages |
| `deep` | Same as `verify` | Top 3 pages |

## Remote Deployment (Streamable HTTP & Docker)

AllSearch refuses to bind to non-loopback interfaces without Bearer authentication.

```bash
allsearch hash-token alice          # Prints client bearer token + hashed token file line
echo 'alice sha256:...' >> tokens && chmod 600 tokens
ALLSEARCH_HTTP_TOKENS_FILE=./tokens allsearch --transport streamable-http --host 127.0.0.1 --port 8000
```

- Clients authenticate with `Authorization: Bearer <token>`; unauthenticated `GET /healthz` returns `{"status": "ok"}` with zero sensitive metadata.
- Per-principal token-bucket rate limiting (`120 req/min`, burst `30`), `1 MB` request body cap, and per-principal `result_id` isolation (`0700` dir / `0600` atomic files).
- Container setup: see [`Dockerfile`](Dockerfile) and [`deploy/docker-compose.yml`](deploy/docker-compose.yml).

## Configuration Reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `ALLSEARCH_XAI_API_KEY` / `_BASE_URL` / `_MODEL` | — / `https://api.x.ai/v1` / `grok-4.5` | Primary `web_search` provider (`grok-4.7` recommended) |
| `ALLSEARCH_ALLOW_DEGRADED_SEARCH` | `false` | Set `true` to fall back to Tavily + native APIs if primary is unavailable |
| `ALLSEARCH_TAVILY_API_KEY` / `_API_KEYS` | Empty | Optional Tavily key or comma-separated rotation pool |
| `ALLSEARCH_FIRECRAWL_API_KEY` | Empty | Optional full-page markdown scraping for `fetch` and `verify`/`deep` |
| `ALLSEARCH_ANYSEARCH_API_KEY` | Empty | Optional vertical search supplement |
| `ALLSEARCH_TOTAL_BUDGET_SECONDS` | `60` | Per-search wall-clock budget (primary uses up to 65%) |
| `ALLSEARCH_OUTPUT_MODE` | `compact` | `compact` (`≤ 8 KB` + `read_result`) or `full` (legacy v0.2 payload) |
| `ALLSEARCH_NATIVE_SOURCES` | `true` | Enable free HN / V2EX / Stack Exchange / Wikipedia APIs |
| `ALLSEARCH_REDDIT_CLIENT_ID` / `_SECRET` | Empty | Optional Reddit OAuth app credentials for comment reading |
| `ALLSEARCH_HTTP_TOKENS_FILE` | Empty | Hashed bearer tokens file for `streamable-http` |

Full variable catalog: [`.env.example`](.env.example).

### Records and deployment

Use a dedicated private `ALLSEARCH_RECORD_DIR`. Existing directory permissions are preserved. Common credential patterns are masked. Queries and page text can still contain sensitive information and providers receive search terms or URLs. Records are plaintext, expire after an hour by default and are pruned while running. Review older files separately. Set `ALLSEARCH_OUTPUT_MODE=full` to disable server record storage and paging. The legacy Pi bridge writes separate artifacts.

When `data.items_truncated` is true, request a single results, comments or threads field with a zero-based `item_index`. Page through `data.content` using character offsets and `next_offset`. Results without body text use the snippet. The byte limit applies to each JSON text block. Optional session hints may be shortened. Fresh reads update native caches. See [deployment notes](deploy/README.md) for quotas, token rotation and Compose.

## Security, Limitations & Testing

- **Security**: SSRF protection blocks non-HTTP(S) schemes, loopback, private RFC1918, CGNAT, link-local, IPv4-mapped IPv6, and credentialed URLs. Provider errors and stored records redact common secret patterns. AllSearch never bypasses login walls, CAPTCHAs, or paywalls.
- **Known limitations**: Walled platforms (Zhihu full answers behind login, Xiaohongshu notes, Weibo, Tieba, WeChat) are discovered by URL/snippet and flagged as restricted rather than scraped with user cookies; pair with a local logged-in Browser MCP when interactive viewing is needed. Rate limits, caches, and session counters are per-process in memory.
- **Offline test suite**:

```bash
pytest -q          # 374 offline unit, contract, and stdio/HTTP integration tests (0 paid API calls)
```

## Contributing

Issues and pull requests are welcome. Never include real API keys, `.env` files, or unsanitized private queries in commits or issue reports. See [`CHANGELOG.md`](CHANGELOG.md) for release history.

## License

Released under the [MIT License](LICENSE).
