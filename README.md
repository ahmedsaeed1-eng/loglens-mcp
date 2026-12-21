![LogLens diagnostic focusing diagram](assets/logo.svg)

# LogLens MCP

<!-- mcp-name: io.github.ahmedsaeed1-eng/loglens-mcp -->

**Keep the evidence. Bound the output. Make omissions visible.**

[![GitHub stars](https://img.shields.io/github/stars/ahmedsaeed1-eng/loglens-mcp?style=flat-square&color=f4ae62)](https://github.com/ahmedsaeed1-eng/loglens-mcp/stargazers) [![CI](https://github.com/ahmedsaeed1-eng/loglens-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmedsaeed1-eng/loglens-mcp/actions/workflows/ci.yml)

| ![runtime](https://img.shields.io/badge/runtime-offline-287c65?style=for-the-badge) | ![version](https://img.shields.io/badge/version-0.1.0-2f7a96?style=for-the-badge) | ![license](https://img.shields.io/badge/license-MIT-c27635?style=for-the-badge) |
| :---: | :---: | :---: |

LogLens is an offline tool for explicitly supplied, benign compilation and unit-test
logs. It classifies familiar diagnostic lines, groups exact repeated lines,
retains numbered excerpts and reports omissions. It never runs the build,
retrieves logs, intercepts tools, operates sessions, or accesses files and networks.
It is not a security log analyzer.

## Motivation

Reports in [Codex issue #44305](https://github.com/openai/codex/issues/44305)
and [Claude Code issue #49048](https://github.com/anthropics/claude-code/issues/49048)
describe context growth from tool loops or request output filtering.
LogLens is an independent implementation of bounded build/test log summaries,
not an official fix for either product. It measures actual JSON output
characters and UTF-8 bytes, not token counts, savings, or cost.

## Input → report

| Stage | Behavior |
| --- | --- |
| Accept | Explicit UTF-8 log string (up to 256 KiB / 10,000 lines) |
| Recognize | Common TypeScript, Dart, Gradle/Kotlin, pytest, Jest/Vitest, Rust compiler and Go test failure line shapes |
| Group | Exact repeated raw diagnostic lines, not inferred root cause |
| Preserve | Source line numbers, excerpts, raw-line SHA-256 identity |
| Bound | Explicit omission counts, coverage totals, maximum JSON characters |
| Report | Diagnostics detected, incomplete, or no recognized diagnostic lines |

The parser is deliberately conservative and line-oriented. It does not parse
all tool versions, stack traces or multiline exceptions. Rust diagnostic headers
retain the compiler code when present; source pointers remain separate evidence.
Go recognizes standard failing test, example, benchmark and fuzz headers, not
arbitrary package output. Unknown lines are
not discarded silently; they are counted and some are included with evidence
line numbers. ANSI color codes are stripped for display and other control
characters escaped; raw grouping still uses the original line. Each group
retains the first 12 line numbers and counts any remaining ones. Excerpts are
limited to 220 characters plus an ellipsis.

Output status `no_recognized_diagnostics` is not a successful build verdict.
It requires the caller to explicitly attest the input is complete, a recognized
positive summary line, and no diagnostics, unknown content or omissions. If there are
recognized failures, `diagnostics_detected` is reported even for incomplete
input; consult `coverage.incomplete` separately. Missing or truncated evidence
never becomes a clean result.

## Quick start

Python 3.10+. Install from source so the official MCP SDK dependency is present;
package access is needed only for installation.

```sh
git clone https://github.com/ahmedsaeed1-eng/loglens-mcp.git
cd loglens-mcp
python -m venv .venv
# Activate the virtual environment for your OS.
python -m pip install .
python -m loglens_mcp serve
```

For a client supporting stdio MCP, adapt this configuration to its documentation:

```json
{
  "mcpServers": {
    "loglens": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-m", "loglens_mcp", "serve"]
    }
  }
}
```

On Windows use the virtual environment's Python executable and escape backslashes
in JSON. The official Python MCP SDK client was tested; specific Codex and Claude
product UIs were not tested.

## Example

The CLI reads an explicit JSON object from stdin and writes compact JSON to stdout.
It does not read source paths or invoke commands. The example file is supplied
by the caller via shell redirection.

```sh
python -m loglens_mcp summarize < examples/build.json
```

MCP tool: `summarize_build_log(log, complete=false, max_chars=16000)`.
The returned string is compact JSON. `max_chars` (1,000–100,000) strictly
bounds the returned JSON content, not protocol framing. Oversized input is
rejected rather than silently truncated. Omission counts report groups,
underlying diagnostic occurrences, unknown lines, summary lines and omitted
numbered occurrences in retained groups. Diagnostic excerpts are prioritized
by severity, then source position, before summaries and unknown excerpts.

The metadata reports input/output characters and UTF-8 bytes and signed
reductions. Negative reductions mean the report is larger than the input, which
is common for short logs. Repeated large logs can yield smaller output,
depending on budget and structure; no token-saving estimate is made.

Avoid submitting secrets, private records, or security/network/attack logs.
LogLens is not a redaction or data-classification service. It processes the
supplied strings as data and cannot validate that their details are safe to share.

## Tests

```sh
python -m unittest discover -s tests -v
```

Tests cover repeated diagnostics, supported formats, line accounting, unknown
content, limits, omitted evidence, byte/character metrics, CLI, and a real
MCP stdio session using the official SDK. Local Python 3.12 tests passed;
CI is configured for Python 3.10/3.12 on Windows, Linux and macOS.
Remote workflow status is reflected by its live badge.

MIT. [License](LICENSE) · [Credits](THIRD_PARTY.md)

## Distribution and MCP launch

After installation, `loglens-mcp` starts the same stdio MCP server as the module invocation above.
Once the version is published to PyPI, an MCP client with `uvx` can launch it using:

```sh
uvx loglens-mcp==0.1.0
```

This repository contains registry metadata and a manually dispatched packaging workflow.
Package and MCP registry publication are separate steps; the metadata alone does not publish them.
