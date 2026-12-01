# Research tools setup

How to install and check the helper skills of a downloaded llm-wiki database. `<DB>` is the folder that contains this repository.

## Easiest way: ask your agent

Open `<DB>` in Claude Code or Codex and say `Set up this folder for me` (`이 폴더를 설치해 줘`). The agent follows “Setup requests” in `AGENTS.md`.

## Installer

```sh
python3 "<DB>/scripts/install_research_tools.py"                       # asks questions in a terminal
python3 "<DB>/scripts/install_research_tools.py" --yes-preview         # preview, no questions
python3 "<DB>/scripts/install_research_tools.py" --apply               # write
```

| Option | Meaning |
|---|---|
| `--clients claude,codex,gjc` | Default: the agents found on this computer |
| `--skills db-research,project-init,project-literature,llm-wiki-ops` | Default: all four. Leave out what you do not want; `none` installs no skill |
| `--workspace PHD=<folder>` | A research folder that `db-research` may search (repeatable) |
| `--db-root <folder>` | Default: the folder containing the script |
| `--force` | Replace a skill or search config this installer did not create; a backup is kept |
| `--no-record` | Do not write the local path into `AGENTS.md` |
| `--apply` | Write. Without it only a preview is printed |

### What it writes

| Target | Content |
|---|---|
| Claude Code | `~/.claude/skills/<name>/` |
| Codex | `~/.agents/skills/<name>/`; an existing `~/.codex/skills/<name>/` is updated in place so a skill never appears twice |
| GJC | `~/.gjc/agent/skills/<name>/` |
| Search settings | `~/.rch/search.json` (one per computer, shared by all agents) |
| `<DB>/AGENTS.md` | the “Local installation” block, one line per operating system |

Each installed skill gets the database path in its text and a `binding.json`. Nothing else is installed: no server, bot, scheduler, credentials or Python packages.

Install once in each operating system. Windows and WSL can point to the same synced database with their own paths. Restart or reload the agent, then ask it to run `db-research doctor`. The installer can show that files were written; it cannot prove that every app has reloaded its skill list.

If you move the database, run the installer again from the new folder with `--force`.

## db-research

```sh
python3 "<DB>/scripts/db_research.py" doctor
python3 "<DB>/scripts/db_research.py" db "<query 1>" "<query 2>" [--deep] [--sources]
python3 "<DB>/scripts/db_research.py" projects "<query>" [--id PHD] [--files]
python3 "<DB>/scripts/db_research.py" all "<query>" [--web] [--since 2024]
python3 "<DB>/scripts/db_research.py" web "<query>" [--providers crossref,eric,openalex,semantic_scholar]
python3 "<DB>/scripts/db_research.py" register-project --id P-ALPHA --path "<project>"
```

`~/.rch/search.json`:

```json
{
  "db_root": "/path/to/llm-wiki",
  "workspaces": [{"id": "PHD", "path": "/path/to/research"}],
  "projects": [{"id": "P-ALPHA", "path": "/path/to/one/project"}],
  "project_files": ["AGENTS.md", "STATUS.md", "PROJECT.md", "literature-evidence.json"],
  "exclude": ["archive"]
}
```

- The engine is a built-in lexical ranker (BM25-style) with rank fusion over several queries. It is not semantic search.
- `search-synonyms.json` in the database adds translations and synonyms.
- Workspace search reads Markdown only. It skips tooling folders, names that suggest data, interviews, participants, students or personal material, transcript-like text, cloud-only placeholder files, files over 1 MB and folders containing `.rch-ignore`. `exclude` adds your own words. These are heuristics; keep sensitive material outside searched folders.
- External APIs may rate-limit without keys (`OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`). `source_status` reports failures.
- The skill can use a separately installed `paper-search` skill and `aside-browser` skill for deeper discovery and publisher checks. They are not part of this repository.

## Ingest requirements

PDF ingest needs PyYAML and Docling in an environment **outside** cloud-synced folders; each operating system needs its own. The mandatory publisher check uses an available browser; Aside is optional. See `docs/metadata-verification.md`.

## Project initialization

From a project session say `Initialize this project with the standard template` (`이 프로젝트 표준 초기화해 줘`).

```sh
python3 "<DB>/scripts/project_init.py" --project "<project>"
python3 "<DB>/scripts/project_init.py" --project "<project>" --apply
```

| Option | Result |
|---|---|
| (default) | only `AGENTS.md`, `CLAUDE.md`, `STATUS.md`; no folders |
| `--literature` | also `project-config.json`, required by the literature tools |
| `--full` | the complete set plus `citation-packets/`, `drafts/`, `outlines/` |
| `--folder <name>` | an extra folder (repeatable) |

The generated `AGENTS.md` records the database path. Existing files are preserved, conflicting bindings are refused, and targets inside the database are rejected.

## Project literature commands

`literature-evidence.json` is the canonical record. `literature-evidence.md`, `citation-packets/` and `references.bib` are generated.

```sh
python3 "<DB>/scripts/project_literature.py" --project "<project>" validate
python3 "<DB>/scripts/project_literature.py" --project "<project>" upsert --input "<update.json>"
python3 "<DB>/scripts/project_literature.py" --project "<project>" upsert --input "<update.json>" --approve-selection
python3 "<DB>/scripts/project_literature.py" --project "<project>" render
python3 "<DB>/scripts/project_literature.py" --project "<project>" packet --record-id "<record-id>"
python3 "<DB>/scripts/export_project_bib.py" --project "<project>"
```

`--approve-selection` is required for records marked `selected`. Evidence states are `source_text` (exact quote in the parsed source), `page_verified` (quote under a matching page marker) and `unverified`. These checks do not prove that a quote supports a claim.

## Checks after setup

```sh
python3 "<DB>/scripts/db_research.py" doctor
python3 "<DB>/scripts/project_init.py" --project /tmp/llm-wiki-project-preview
python3 -m pytest "<DB>/tests"
```

## What is not claimed

- No agent app is tested end to end by the installer.
- No Discord or Telegram bot, MCP server, OAuth connection, scheduler or daemon is installed.
- No semantic index is built.
- External search happens only when the user asks.
- Project-side tools never edit the database's canonical files.
