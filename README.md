# FinMCP

**A personal finance and investment research MCP server for Claude Desktop.**

FinMCP brings portfolio monitoring and stock research into a conversational interface through the Model Context Protocol (MCP). It combines read-only Groww brokerage data, YFinance market data, Python financial calculations and local SQLite storage so users can explore their investments without a separate web application or dashboard.

Claude Desktop acts as the MCP client and reasoning interface. The server does not integrate another LLM API or place, modify or cancel orders.

## Why FinMCP?

Monitoring investments often requires checking a brokerage account, researching individual companies and calculating portfolio metrics separately. FinMCP exposes these workflows as reusable MCP tools, allowing an AI client to retrieve relevant data and explain it in context.

## Features

- **Brokerage account:** retrieve holdings, available funds, positions, orders, order details and available order-linked trades through Groww's official REST API.
- **Portfolio analytics:** calculate invested amount, estimated market value, unrealised profit and loss, and returns for available priced holdings.
- **Stock research:** retrieve available prices, historical market data, company fundamentals, technical indicators and corporate events.
- **Portfolio research:** review concentration, sector exposure and historical volatility; research selected holdings.
- **Synchronisation:** refresh account and portfolio information on demand, reuse cached data and identify stale data when a refresh fails.
- **Portfolio history:** retain local SQLite snapshots for historical analysis.
- **Read-only brokerage operations:** use the information for research and decision support without executing trades.

Brokerage-dependent features require valid API access. Market-data availability, price timestamps and completeness vary by instrument. Historical or delayed prices must not be described as live quotes.

## Architecture

```mermaid
flowchart TD
    A[Claude Desktop] <-->|MCP over STDIO| B[FinMCP - FastMCP]
    B --> C[Market and portfolio tools]
    C --> D[Groww service]
    C --> E[Market and research services]
    C --> F[Portfolio and risk services]
    D --> G[Groww official REST API]
    E --> H[YFinance]
    F --> I[SQLite cache and history]
    D --> I
    E --> F
```

FinMCP is a local MCP process, not a hosted dashboard or HTTP backend. Claude launches the process and communicates with it through standard input and output.

## Technology stack

| Technology | Role |
|---|---|
| Python 3.12 | Application logic |
| FastMCP | MCP server and tool registration |
| HTTPX | Direct REST API integration |
| YFinance | Market data and stock research |
| Pandas | Financial data processing and calculations |
| SQLite | Local cache and portfolio history |
| Python-dotenv | Local environment configuration |
| UV | Dependency and virtual environment management |
| Claude Desktop | MCP client and natural-language interface |
| Pytest / Ruff | Testing, formatting and linting |

The Groww Python SDK is deliberately avoided. Direct REST calls keep the integration independent of the SDK's dependency constraints.

## Project structure

```text
FinMCP/
├── server.py              # MCP server entry point
├── tools/                 # MCP tool registration
│   ├── market.py
│   └── portfolio.py
├── services/              # Brokerage, analytics and research logic
│   ├── groww_service.py
│   ├── market_service.py
│   ├── portfolio_service.py
│   ├── sync_service.py
│   ├── technical_service.py
│   ├── risk_service.py
│   ├── events_service.py
│   └── research_service.py
├── database/              # SQLite access and persistence code
│   └── db.py
├── portfolio_cache.py     # Additional standalone cache module
├── test_cache.py          # Standalone cache smoke test
├── tests/                 # Test directory
├── .env.example           # Safe environment variable template
├── .gitignore
├── .python-version
├── pyproject.toml
├── uv.lock
└── README.md
```

The tree lists the main files visible in the initial project structure; other modules may also be present. Private configuration, brokerage data, databases and local virtual environments are not part of the public repository.

## MCP tools

The following are examples of tools exposed by the server.

| Category | Tools or operations |
|---|---|
| Market research | `get_stock_price`, `get_stock_history`, company fundamentals and stock comparisons |
| Stock events | `get_stock_news`, `get_earnings_events`, `get_dividend_history`, `get_corporate_actions` |
| Account information | Holdings, funds and `get_positions` |
| Order research | `get_orders`, `get_order_details`, `get_trades` |
| Portfolio monitoring | Portfolio valuation, synchronisation and snapshot history |
| Risk analysis | Concentration, diversification and portfolio volatility |
| Investment research | `analyse_stock`, `analyse_portfolio` |

Inspect the server in MCP Inspector or Claude Desktop for the current tool list and parameter schemas. Brokerage operations remain read-only.

## Getting started

### 1. Prerequisites

- Python 3.12 and [UV](https://docs.astral.sh/uv/).
- Git.
- [Claude Desktop](https://claude.com/download), or a compatible local MCP client.
- A Groww account with API access if using account-related tools.

### 2. Clone the project

Once the repository is published:

```bash
git clone https://github.com/Abhishxk04/FinMCP.git
cd FinMCP
uv sync
```

### 3. Configure brokerage access

For a new installation only, copy the environment template:

```bash
if [ ! -f .env ]; then cp .env.example .env; fi
```

Open the local `.env` file and set the credentials using the variable names in the project's template and Groww service module.

Groww's official API requires an active trading API subscription and supported authentication. Refer to the [Groww REST API documentation](https://groww.in/trade-api/docs/curl) and [subscription information](https://groww.in/trade-api) for the current access requirements and token lifecycle. No API keys, secrets or portfolio files should be committed to Git.

### 4. Run the server

```bash
uv run python server.py
```

STDIO servers wait for protocol messages from an MCP client; an ordinary browser is not required. Press Ctrl+C to stop a manually started process.

To interactively discover and test tools:

```bash
uv run fastmcp dev server.py
```

## Connect to Claude Desktop (macOS)

Inside the project, find the absolute paths:

```bash
pwd
which uv
```

In Claude Desktop, open **Claude → Settings → Developer → Edit Config**.

Add the FinMCP entry to the existing `mcpServers` object in:

```text
~/Library/Application Support/Claude/claude_desktop_config.json
```

Example configuration (replace both absolute paths with your own):

```json
{
  "mcpServers": {
    "finmcp": {
      "command": "/absolute/path/to/uv",
      "args": [
        "--directory",
        "/absolute/path/to/FinMCP",
        "run",
        "python",
        "server.py"
      ]
    }
  }
}
```

Keep existing Claude settings and other servers intact; do not paste a second top-level JSON object. Validate the JSON if necessary, completely quit Claude Desktop, and reopen it. Claude launches FinMCP automatically.

For configuration and troubleshooting, see the [official MCP local-server guide](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

## Example prompts

- "Use FinMCP to retrieve the latest available closing price for RELIANCE.NS and include the price date."
- "Analyse the available fundamentals and historical price trends for TCS.NS."
- "Compare TCS and Infosys using available financial metrics."
- "Show my portfolio holdings and estimated unrealised profit and loss."
- "Analyse the concentration and diversification of my portfolio."
- "Research my portfolio and explain the available evidence, risks and missing information."

Account-dependent prompts require valid Groww credentials. Ask Claude to identify data sources and dates, and distinguish stale or incomplete information from successfully retrieved data.

## Development and testing

```bash
uv run ruff format --check .
uv run ruff check .
uv run pytest -v
```

For the standalone cache smoke test:

```bash
uv run python test_cache.py
```

Use MCP Inspector and Claude Desktop for integration checks. Automated test coverage, integration availability and lint status should be reviewed before claiming a production-ready release.

## Security and limitations

- Brokerage operations are intended for reading account data only.
- Keep credentials in a private local environment file; do not include them in chat, screenshots or Git commits.
- Treat portfolio holdings, order history, balances and SQLite snapshots as private financial data.
- Market prices and company fundamentals may be delayed, incomplete, unavailable or expressed in different currencies.
- A stale cache is not a current account balance or current portfolio.
- The system supports investment research, not guaranteed returns. It does not automatically execute investment decisions.
- Without valid Groww API access, live brokerage synchronisation is unavailable.
- A CSV portfolio-import fallback may be added separately; it is not advertised as an implemented integration in this release.

## Roadmap

- Improve regression tests and graceful error handling.
- Refine README examples and prepare a demo using synthetic or redacted financial data.
- Expand fallback portfolio-import workflows where needed.
- Improve cache and history management as required.

## Author

**Abhishek Bhardwaj** — [GitHub](https://github.com/Abhishxk04) · [LinkedIn](https://www.linkedin.com/in/abhishekbhardwaj2004/)
