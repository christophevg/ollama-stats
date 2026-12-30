# Contributing to ollama-stats

Thank you for your interest in contributing to ollama-stats! This guide
covers the practical steps for setting up a development environment, making
changes, and submitting pull requests.

## Project Overview

ollama-stats is a macOS menu bar app (rumps + AppKit) that shows Ollama
cloud usage stats — balance, 5h/weekly quota, 24h spend and tokens, 7-day
top models — with an optional notification when the balance runs low.

For a map of the codebase, module structure, and architectural conventions,
read [AGENTS.md](AGENTS.md) — it is the primary reference for anyone working
on the codebase.

## Development Setup

### Prerequisites

- macOS (the app is rumps/AppKit-based; CI also verifies the
  platform-neutral modules on ubuntu)
- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/) for dependency management
- Git

### Getting Started

```bash
git clone https://github.com/christophevg/ollama-stats.git
cd ollama-stats
make env-dev   # Create virtual environment and install all dependencies
```

This creates a `.venv/` with all development and test dependencies
installed. Activate it with `source .venv/bin/activate` or prefix commands
with `uv run`.

### Useful Make Targets

| Target | Description |
|--------|-------------|
| `make test` | Run tests with pytest |
| `make test TEST=file` | Run a specific test file |
| `make test TEST=file::test_name` | Run a single test function |
| `make test-all` | Run tests on all supported Python versions (tox) |
| `make format` | Format code and fix linting issues |
| `make format-check` | Check formatting without fixing |
| `make lint` | Run linting (ruff) |
| `make typecheck` | Run type checking (mypy) |
| `make check` | Run all quality checks (format + lint + typecheck + test) |
| `make run` | Run the menu bar app |
| `make build` | Build distribution packages |
| `make pre-publish` | Pre-publication checks |
| `make publish` | Publish to PyPI |
| `make clean` | Remove build artifacts |
| `make clean-all` | Remove virtualenv and lock file |

## Code Conventions

### Indentation

**Two spaces** in all file types — Python, Markdown, TOML, YAML. This is
non-negotiable and enforced by the formatter (ruff, line length 100).

### Platform Boundary

AppKit and rumps imports are allowed only in `src/ollama_stats/app.py`,
`src/ollama_stats/bar.py` and the `launchctl` parts of
`src/ollama_stats/launcher.py`. Platform-neutral modules (`client`,
`config`, `cli`) must never import them — CI typechecks and tests on ubuntu
as well.

### Configuration

Configuration flows through [Clevis](https://github.com/christophevg/clevis)
(`get_config(..., cli=False)`) with keyring interpolation. Never read
secrets directly from the TOML. Key resolution order: config file value →
macOS keychain (`ollama-stats/api-key`) → `OLLAMA_API_KEY` environment
variable — see the `src/ollama_stats/config.py` module docstring.

## Quality Workflow

Before submitting a PR, ensure all checks pass:

```bash
make check
```

This runs:

1. **Format check** — verifies code is properly formatted
2. **Lint** — checks for linting issues
3. **Typecheck** — runs mypy type checking
4. **Tests** — runs the full test suite

If any check fails, fix the issue and re-run. You can auto-fix formatting
and linting issues with `make format`.

## Contributing Process

### 1. Fork and Branch

```bash
# Fork the repo on GitHub, then:
git clone https://github.com/<your-username>/ollama-stats.git
cd ollama-stats
git remote add upstream https://github.com/christophevg/ollama-stats.git
git checkout -b my-feature-branch
```

Branch from `master` for all work.

### 2. Implement

Write your code following the conventions above. Add or update tests as
needed — they live in `tests/` and mirror the `src/ollama_stats/` structure.
Ensure `make check` passes before moving on.

### 3. Create a Pull Request

```bash
git add <changed-files>
git commit -m "feat: add X"     # see commit conventions below
git push origin my-feature-branch
```

Open a PR on GitHub. In the PR description:

- Explain what the PR does and why
- Reference issue numbers it resolves
- Note any breaking changes

### 4. Review and Iterate

- Wait for feedback from maintainers
- Make changes as requested and re-run `make check`
- Keep your branch up to date with `upstream/master`
- Request re-review when ready

### 5. Merge

After approval, a maintainer will merge your PR. Squash-merge is preferred
to keep the commit history clean.

## Commit Conventions

### Atomic Commits

Each commit should represent one logical change. If a PR addresses multiple
concerns, split them into separate commits (or separate PRs).

### Conventional Format

Use [Conventional Commits](https://www.conventionalcommits.org/) format:

```
<type>: <description>

[optional body]

[optional footer]
```

Common types:

| Type | Use for |
|------|---------|
| `feat` | New features |
| `fix` | Bug fixes |
| `docs` | Documentation changes |
| `refactor` | Code restructuring without behavior change |
| `test` | Adding or updating tests |
| `chore` | Maintenance tasks (deps, CI, etc.) |

### Agent-Made Commits

When a commit is created by an agent (e.g., via Yoker itself), add this
trailer line:

```
🤖 Implemented together with Yoker
```

Do **not** use `Co-authored-by` format.

## Documentation

Documentation is a first-class contribution. If your change affects
user-facing behavior, update the relevant documentation:

| Document | What it covers |
|----------|---------------|
| `README.md` | Project overview, installation, quick start |
| `CONTRIBUTING.md` | This file — how to contribute |
| `AGENTS.md` | Codebase map and conventions for code agents |
| `TODO.md` | Overall plan and pending items |
| `examples/` | Example configuration |

## Testing

- Write tests for new features and bug fixes.
- Tests live in `tests/` and mirror the `src/ollama_stats/` structure.
- Use pytest. Run specific tests with `make test TEST=path/to/test_file.py`,
  or a single function with `make test TEST=path/to/test_file.py::test_name`.
- Focus on testing **behavior**, not implementation details.

## Questions?

- Open an issue on
  [GitHub](https://github.com/christophevg/ollama-stats/issues) for bugs,
  feature requests, or questions.
- Read [AGENTS.md](AGENTS.md) for detailed codebase conventions.
