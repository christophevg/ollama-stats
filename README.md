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

![ollama-stats bar widget in the macOS menu bar](https://raw.githubusercontent.com/christophevg/ollama-stats/master/media/menubar.png)

The menu bar shows live progress bars that fill as your quota is used —
5-hour session on top, weekly below:

![ollama-stats menu with quota details and actions](https://raw.githubusercontent.com/christophevg/ollama-stats/master/media/menu.png)

The menu lists the details behind the bars: quota and reset times, 24h
requests, 7-day top models, the API-key action, launch-at-login, a manual
refresh, the app version and a link to the GitHub project.

## Requirements

- macOS
- Python 3.11 or later
- An [Ollama API key](https://ollama.com/settings/keys)

## Installation

```bash
pip install ollama-stats
```

If you prefer [uv](https://docs.astral.sh/uv/) (this repo's own Makefile
uses it too):

```bash
uv tool install ollama-stats
```

## Quick Start

```bash
ollama-stats            # runs the menu bar app
```

The very first time, a short wizard greets you and asks for your Ollama API
key (get one at <https://ollama.com/settings/keys>):

```text
% ollama-stats
Welcome to ollama-stats! 👋
Let's set up your Ollama API key (found at https://ollama.com/settings/keys).
API key (leave empty to skip):
✓ API key stored in your keychain (service 'ollama-stats').
✓ Config scaffolded at /Users/xtof/.ollama-stats.toml (0600, edit freely).
```

The wizard stores the key in the macOS keychain (service `ollama-stats`,
user `api-key`) — never in a plain file — and scaffolds an optional config
file at `~/.ollama-stats.toml`. Prefer to skip? Just press **Enter** — you
can set the key at any time later, via the app's **Set the API key…** menu
item.

That's it. The app appears in your menu bar (🦙 with a hint until a key is
set) and polls Ollama every 60 seconds.

To stop it, use the menu's **Quit** item (or `Ctrl+C` in the terminal).

### Foreground vs. run at login

Running `ollama-stats` in a terminal blocks it — quit the terminal and the
app goes with it. That's ideal for a first look. For permanent use, hand
the app to macOS:

```bash
% ollama-stats install-startup
Installed LaunchAgent: /Users/xtof/Library/LaunchAgents/com.christophevg.ollama-stats.plist
```

This installs a LaunchAgent: from then on, macOS starts the app in the
background at every login (logs land in `~/Library/Logs/ollama-stats.log`),
freeing your terminal. If no instance is running when you install the
agent, it starts one right away; if you still have a terminal instance,
it keeps the menu bar until you quit it, and the background copy appears
at your next login.

To remove the login item again, choose **Disable at start** in the app's
menu — or from any terminal:

```bash
ollama-stats uninstall-startup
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
| Set the API key… / Change the API key… | Store (or replace) your key in the macOS keychain |
| Enable at start / Disable at start | Toggle launch-at-login (LaunchAgent) |
| Refresh Now | Poll immediately instead of waiting for the timer |
| GitHub Project… | Open the project page on GitHub |
| Version / Check for Updates… | The installed version; check PyPI for a newer release |
| Upgrade to X… | Appears when a newer release exists — upgrades via `uv tool` (or pip), quit + relaunch to apply |

### Configuration

`~/.ollama-stats.toml` (optional, processed with
[Clevis](https://github.com/christophevg/clevis)):

```toml
[ollama]
# Explicit keyring reference (alternative to "Set the API key…"):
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
it; `ollama-stats startup-status` reports the current state. Both actions
are also in the menu (**Enable at start** / **Disable at start**).

## Testing

```bash
make test
```

## Contributing

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## Disclaimer

ollama-stats is an unofficial, independent project. It is not related to,
affiliated with, or endorsed by Ollama. It is provided purely as a
convenience wrapper around the official Ollama Usage and Balance APIs.

## License

[MIT](LICENSE)
