# AGENTS.md — ollama-stats

macOS menubar app (rumps + AppKit) showing Ollama cloud usage stats.
Published to PyPI as `ollama-stats`; installs as a `uv tool`; runs at login
via a LaunchAgent. Python 3.11+ (dev on 3.13), uv-managed, hatchling build.

## Need to know → where the truth lives

| Need to know | Look at |
|---|---|
| Overall plan / pending items | `TODO.md` |
| Config schema + key resolution order | `src/ollama_stats/config.py` docstring |
| API endpoints + response shaping | `src/ollama_stats/client.py` |
| Menu bar visual (NSImage bar widget) | `src/ollama_stats/bar.py` |
| rumps app, menu, notification | `src/ollama_stats/app.py` |
| LaunchAgent plist + status logic | `src/ollama_stats/launcher.py` |
| CLI surface (start/install-startup/…) | `src/ollama_stats/cli.py` |
| Config file syntax, keyring interpolation | https://github.com/christophevg/clevis |
| CI workflow | `.github/workflows/ci.yml` |

## Non-negotiables

- **AppKit-only code stays in `app.py` + `bar.py`** (and `launcher.py`'s
  launchctl calls). Platform-neutral modules (`client`, `config`, `cli`) must
  never import AppKit or rumps — CI runs typecheck/test on ubuntu legs.
- **Format/lint/typecheck/tests must stay green** (`make check`, verify-only;
  `make format` mutates — never in CI).
- Config flows through **Clevis** (`get_config(..., cli=False)`) with keyring
  interpolation; never read secrets from the TOML directly.
- Indentation is **2 spaces**; ruff line-length 100.

## Make targets

`make help` (default) lists everything: `env-dev`, `test` (TEST=), 
`test-all` (tox), `format` / `format-check`, `lint`, `typecheck`, `check`,
`build`, `pre-publish`, `publish`, `clean`, `clean-all`.

## Portals

- Local checkout of the config library: `../clevis`
- Session notes: `SESSION.md` (gitignored, not committed)
