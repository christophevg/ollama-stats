# ollama-stats

[![PyPI](https://img.shields.io/pypi/v/ollama-stats.svg)](https://pypi.org/project/ollama-stats/)
[![Python](https://img.shields.io/pypi/pyversions/ollama-stats.svg)](https://pypi.org/project/ollama-stats/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://docs.astral.sh/uv/)
[![License](https://img.shields.io/github/license/christophevg/ollama-stats.svg)](https://github.com/christophevg/ollama-stats/blob/master/LICENSE)
[![Agentic](https://img.shields.io/badge/workflow-agentic-blueviolet?style=flat-square)](https://christophe.vg/about/Agentic-Workflow)

> Ollama usage stats in the macOS menu bar — stop refreshing the ollama.com dashboard.

Watch your Ollama cloud balance, 5h/weekly quota, 24h spend and tokens, and
7-day top models from the comfort of your menu bar, with an optional
notification when your balance runs low. No browser tabs involved.

![ollama-stats bar widget in the macOS menu bar](media/menubar.png)

The menu bar shows live progress bars that fill as your quota is used —
5-hour session on top, weekly below:

![ollama-stats menu with quota details and actions](media/menu.png)

The menu lists the details behind the bars: quota and reset times, 24h
requests, 7-day top models, the API-key prompt, launch-at-login with its
current state, and a manual refresh.

## Requirements

- macOS (menu bar + keychain + LaunchAgent)
- Python 3.11+ (3.13 recommended, [uv](https://docs.astral.sh/uv/) to install)
- An [Ollama API key](https://ollama.com/settings/keys)

## Installation

```bash
uv tool install ollama-stats
```

## Quick Start

```bash
ollama-stats            # runs the menu bar app
```

1. Find **ollama-stats** in the menu bar — progress bars once your API key
   is set; before that it shows 🦙 with a "no key" hint.
2. Choose **Set API Key…** and paste your Ollama API key.
   It is stored in the macOS keychain (service `ollama-stats`, user
   `api-key`) — never in a plain file.
3. That's it. The app polls every 60 seconds.

To start the app at login:

```bash
ollama-stats install-startup    # installs a LaunchAgent (see below)
```

## How to Use

The menu bar shows your available balance (or quota percentages), and the
menu lists:

| Menu item | Meaning |
|-----------|---------|
| Balance / 5h Session | Included balance + allowance, or remaining quota |
| Purchased Credits / Resets in | Extra credits, or when the plan resets |
| 24h Spend · 24h Tokens | Usage over the last 24 hours |
| Top Models (7d) | Your most-used models over the last 7 days |
| Set API Key… | Store your API key in the macOS keychain |
| Startup | Toggle launch-at-login (LaunchAgent) |
| Refresh Now | Poll immediately instead of waiting for the timer |

### Configuration

`~/.ollama-stats.toml` (optional, processed with
[Clevis](https://github.com/christophevg/clevis)):

```toml
[ollama]
# Explicit keyring reference (alternative to "Set API Key…"):
api_key = "${keyring:ollama-stats/api-key}"

poll_seconds = 60        # /api/balance allows 10 req/min
notify_below_usd = 3.0   # notify when balance drops below $3
```

Key resolution order: config file value → macOS keychain
(`ollama-stats/api-key`) → `OLLAMA_API_KEY` environment variable.

### Launch-at-login

`ollama-stats install-startup` writes
`~/Library/LaunchAgents/com.christophevg.ollama-stats.plist`, loads it into
your GUI launchd domain and runs it from your next login (RunAtLoad, logs to
`~/Library/Logs/ollama-stats.log`). `ollama-stats uninstall-startup` removes
it; `ollama-stats startup-status` reports the current state. Both commands
are also in the menu under **Startup**.

## Testing

```bash
make test
```

## License

[MIT](LICENSE)
