# Contributing to mcp-mydata-gr

Thank you for your interest in contributing. This document explains the workflow
and expectations.

## Development setup

```bash
git clone https://github.com/cmendezs/mcp-mydata-gr.git
cd mcp-mydata-gr
uv sync --all-extras
```

## Running the test suite

```bash
uv run pytest
```

Run with verbose output:

```bash
uv run pytest -v
```

## Linting and type checking

```bash
uv run ruff check src/ tests/ audit/
uv run ruff format --check src/ tests/ audit/
uv run mypy src
```

To auto-fix lint issues:

```bash
uv run ruff check --fix src/ tests/ audit/
uv run ruff format src/ tests/ audit/
```

## Tool reference

The tool reference in `docs/TOOLS.md` is generated from the running MCP server.
If you add, remove, or change a tool or its parameters, regenerate it:

```bash
uv run python scripts/gen_tool_reference.py
```

The publish workflow regenerates it at release time, and `--check` mode reports
drift without writing:

```bash
uv run python scripts/gen_tool_reference.py --check
```

## Updating specification documents (spec-update)

If you can supply an updated or missing document (see "Pending specs" in `specs/README.md`):

1. Open an issue with the
   [Spec Update issue template](https://github.com/cmendezs/mcp-mydata-gr/issues/new?template=spec-update.yml), naming the
   document, its official source URL, version and retrieval date.
2. Deliver it by pull request: add the file under `specs/`, add a row to "Sources and
   versions", and confirm that it is an official, freely redistributable publication.

## Pull request checklist

- [ ] All tests pass (`pytest`)
- [ ] No lint errors (`ruff check`)
- [ ] No type errors (`mypy src`)
- [ ] New or changed behaviour is covered by tests
- [ ] Any rule cited in a fix traces to an AADE error code, XSD element or legal article
- [ ] `docs/TOOLS.md` regenerated if any tool or parameter changed
- [ ] `CHANGELOG.md` updated under `[Unreleased]`

## Commit style

Use [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add a new validation tool
fix: normalize party identifiers with leading zeros
docs: update README with configuration details
test: add fixture for a credit note
```

## Reporting issues

Please open an issue at https://github.com/cmendezs/mcp-mydata-gr/issues and include:

- The tool name and input you used
- The expected result
- The actual result (full error message or unexpected output)
- The AADE error code or XSD element involved, if known

Security issues follow a different path: see [SECURITY.md](SECURITY.md) and
report privately rather than in a public issue.
