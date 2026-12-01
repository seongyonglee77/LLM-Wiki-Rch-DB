#!/usr/bin/env python3
"""Install the llm-wiki research skills for Claude Code, Codex and other agents.

Run it from a downloaded llm-wiki folder. The folder's own location is the database
path; pass --db-root only to point somewhere else.

    python scripts/install_research_tools.py              # asks questions in a terminal
    python scripts/install_research_tools.py --yes-preview   # preview only, no questions
    python scripts/install_research_tools.py --apply         # write

It writes only: the chosen skill folders, ~/.rch/search.json, and the marked
"Local installation" block in this database's AGENTS.md. Existing skills that this
installer did not create are left alone unless --force is given (a backup is kept).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
MANAGED_BY = "llm-wiki-install_research_tools"
ALL_SKILLS = ("db-research", "project-init", "project-literature", "llm-wiki-ops")
CLIENTS = ("claude", "codex", "gjc")
# Skills that changed their name: new name -> former name.
RENAMED = {"db-research": "rch-search"}
BLOCK_BEGIN = "<!-- rch:local-install:begin -->"
BLOCK_END = "<!-- rch:local-install:end -->"


class InstallError(RuntimeError):
    """User-facing installation failure."""


def running_under_wsl() -> bool:
    if os.environ.get("WSL_DISTRO_NAME") or os.environ.get("WSL_INTEROP"):
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8").lower()
    except OSError:
        return False


def system_label() -> str:
    if os.name == "nt":
        return "Windows"
    if running_under_wsl():
        return "WSL"
    return "macOS" if sys.platform == "darwin" else "Linux"


def inside(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def validate_db(db_root: Path) -> None:
    for required in ("km-config.json", "registry", "scripts/db_research.py", "templates/research-skills"):
        if not (db_root / required).exists():
            raise InstallError(f"Not a complete llm-wiki folder (missing {required}): {db_root}")


def detect_clients(home: Path) -> list[str]:
    found = []
    if (home / ".claude").is_dir() or shutil.which("claude"):
        found.append("claude")
    if (home / ".codex").is_dir() or shutil.which("codex"):
        found.append("codex")
    if (home / ".gjc").is_dir():
        found.append("gjc")
    return found


def skill_folder(home: Path, client: str, name: str) -> Path:
    if client == "claude":
        return home / ".claude" / "skills" / name
    if client == "gjc":
        return home / ".gjc" / "agent" / "skills" / name
    # Codex documents ~/.agents/skills. Keep an existing ~/.codex/skills copy where it is,
    # so that one skill never appears twice.
    legacy = home / ".codex" / "skills" / name
    return legacy if legacy.exists() else home / ".agents" / "skills" / name


def render_source(source: Path, db_text: str) -> dict[str, str]:
    """Return {relative path: content} for one skill template folder."""
    if not (source / "SKILL.md").is_file():
        raise InstallError(f"Missing skill template: {source / 'SKILL.md'}")
    files = {}
    for path in sorted(source.rglob("*")):
        if path.is_file() and not path.is_symlink():
            files[path.relative_to(source).as_posix()] = read(path).replace("{{DB_ROOT}}", db_text)
    return files


def managed(folder: Path) -> bool:
    binding = folder / "binding.json"
    if not binding.is_file():
        return False
    try:
        return json.loads(read(binding)).get("managed_by") == MANAGED_BY
    except (json.JSONDecodeError, AttributeError):
        return False


def backup(path: Path, apply: bool, actions: list[dict[str, str]]) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = path.with_name(f"{path.name}.{stamp}.bak")
    actions.append({"action": "backup", "path": str(target)})
    if apply:
        shutil.copy2(path, target)


def write_file(path: Path, content: str, apply: bool, actions: list[dict[str, str]], keep_backup: bool = True) -> None:
    if path.is_symlink():
        raise InstallError(f"Refusing to write through a symlink: {path}")
    if path.exists() and read(path).replace("\r\n", "\n") == content.replace("\r\n", "\n"):
        actions.append({"action": "unchanged", "path": str(path)})
        return
    if path.exists() and keep_backup:
        backup(path, apply, actions)
    actions.append({"action": "write", "path": str(path)})
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


def install_skill(
    db_root: Path, home: Path, client: str, name: str, apply: bool, force: bool, actions: list[dict[str, str]]
) -> None:
    folder = skill_folder(home, client, name)
    if inside(folder.resolve(), db_root):
        raise InstallError(f"Skill folders must be outside the database: {folder}")
    db_text = db_root.as_posix()
    files = render_source(db_root / "templates" / "research-skills" / name, db_text)
    if folder.is_symlink():
        raise InstallError(f"Refusing a symlinked skill folder: {folder}")
    if (folder / "SKILL.md").exists() and not managed(folder) and not force:
        actions.append({"action": "skipped: existing skill not made by this installer (use --force)", "path": str(folder)})
        return
    for relative, content in files.items():
        write_file(folder / relative, content, apply, actions)
    binding = {"schema_version": SCHEMA_VERSION, "managed_by": MANAGED_BY, "db_root": db_text}
    write_file(folder / "binding.json", json.dumps(binding, indent=2) + "\n", apply, actions, keep_backup=False)


def retire_former_skill(home: Path, client: str, name: str, apply: bool, actions: list[dict[str, str]]) -> None:
    """Move a renamed skill this installer created out of the skill folders, so it is not listed twice."""
    former = RENAMED.get(name)
    if not former:
        return
    roots = {
        "claude": [home / ".claude" / "skills"],
        "codex": [home / ".codex" / "skills", home / ".agents" / "skills"],
        "gjc": [home / ".gjc" / "agent" / "skills"],
    }[client]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for number, root in enumerate(roots):
        folder = root / former
        if not folder.is_dir() or folder.is_symlink():
            continue
        if not managed(folder):
            actions.append({"action": f"left in place: {former} was not made by this installer", "path": str(folder)})
            continue
        target = home / ".rch" / "retired" / f"{client}-{number}-{former}-{stamp}"
        actions.append({"action": f"retire renamed skill {former} -> {target}", "path": str(folder)})
        if apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(folder), str(target))


def write_search_config(
    home: Path, db_root: Path, workspaces: list[tuple[str, Path]], apply: bool, force: bool, actions: list[dict[str, str]]
) -> Path:
    path = home / ".rch" / "search.json"
    config: dict[str, Any] = {}
    if path.is_file():
        try:
            config = json.loads(read(path))
        except json.JSONDecodeError as exc:
            raise InstallError(f"Fix or move the unreadable search config first: {path}: {exc}") from exc
    current = config.get("db_root")
    if current and Path(current).resolve() != db_root and not force:
        raise InstallError(f"{path} already points to another database ({current}). Use --force to change it.")
    config["db_root"] = db_root.as_posix()
    kept = [w for w in config.get("workspaces", []) if isinstance(w, dict)]
    for identifier, folder in workspaces:
        kept = [w for w in kept if w.get("id") != identifier]
        kept.append({"id": identifier, "path": folder.as_posix()})
    config["workspaces"] = kept
    config.setdefault("projects", [])
    config.setdefault("project_files", ["AGENTS.md", "STATUS.md", "PROJECT.md", "literature-evidence.json"])
    write_file(path, json.dumps(config, indent=2, ensure_ascii=False) + "\n", apply, actions)
    return path


def record_in_agents(db_root: Path, installed: list[str], apply: bool, actions: list[dict[str, str]]) -> None:
    """Keep one line per operating system, so Windows and WSL can share one synced folder."""
    path = db_root / "AGENTS.md"
    if not path.is_file():
        raise InstallError(f"AGENTS.md not found in the database folder: {path}")
    raw = path.read_bytes().decode("utf-8-sig")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    lines: dict[str, str] = {}
    if BLOCK_BEGIN in text and BLOCK_END in text:
        old = text.split(BLOCK_BEGIN, 1)[1].split(BLOCK_END, 1)[0]
        for line in old.splitlines():
            if line.startswith("- ") and ": DB root " in line:
                lines[line[2:].split(":", 1)[0]] = line
    label = system_label()
    lines[label] = (
        f"- {label}: DB root `{db_root.as_posix()}`; search config `~/.rch/search.json`; "
        f"skills for {', '.join(installed) or 'no client'}"
    )
    block = "\n".join(
        [
            BLOCK_BEGIN,
            "## Local installation",
            "",
            "Written by `scripts/install_research_tools.py`. These lines contain local paths: remove them before publishing this file.",
            "",
            *[lines[key] for key in sorted(lines)],
            BLOCK_END,
        ]
    )
    if BLOCK_BEGIN in text and BLOCK_END in text:
        head, rest = text.split(BLOCK_BEGIN, 1)
        updated = head + block + rest.split(BLOCK_END, 1)[1]
    else:
        updated = text.rstrip("\n") + "\n\n" + block + "\n"
    if updated == text:
        actions.append({"action": "unchanged", "path": str(path)})
        return
    actions.append({"action": "record local path", "path": str(path)})
    if apply:
        path.write_bytes((updated.replace("\n", "\r\n") if crlf else updated).encode("utf-8"))


def parse_workspace(value: str) -> tuple[str, Path]:
    identifier, _, folder = value.partition("=")
    if not folder or not identifier.replace("-", "").isalnum() or identifier != identifier.upper():
        raise InstallError(f"--workspace must look like PHD=<folder> (ID in capitals): {value}")
    return identifier, Path(folder).expanduser()


def choose(values: str | None, allowed: tuple[str, ...], default: list[str], label: str) -> list[str]:
    if values is None:
        return default
    chosen = [v.strip() for v in values.split(",") if v.strip()]
    if chosen == ["none"]:
        return []
    unknown = [v for v in chosen if v not in allowed]
    if unknown:
        raise InstallError(f"Unknown {label}: {', '.join(unknown)}. Choose from {', '.join(allowed)}.")
    return chosen


def install(
    db_root: Path,
    home: Path,
    clients: list[str],
    skills: list[str],
    workspaces: list[tuple[str, Path]],
    apply: bool,
    force: bool = False,
    record: bool = True,
) -> dict[str, Any]:
    db_root = db_root.expanduser().resolve()
    validate_db(db_root)
    checked = []
    for identifier, folder in workspaces:
        folder = folder.resolve()
        if not folder.is_dir():
            raise InstallError(f"Workspace folder not found: {folder}")
        if folder == home.resolve() or folder.parent == folder:
            raise InstallError("A workspace must be a research folder, not a home or drive root")
        checked.append((identifier, folder))
    actions: list[dict[str, str]] = []
    for client in clients:
        for name in skills:
            install_skill(db_root, home, client, name, apply, force, actions)
            retire_former_skill(home, client, name, apply, actions)
    config = write_search_config(home, db_root, checked, apply, force, actions)
    if record:
        record_in_agents(db_root, clients if skills else [], apply, actions)
    return {
        "applied": apply,
        "system": system_label(),
        "db_root": db_root.as_posix(),
        "clients": clients,
        "skills": skills,
        "search_config": str(config),
        "workspaces": [{"id": i, "path": p.as_posix()} for i, p in checked],
        "actions": actions,
    }


def ask(prompt: str, default: str) -> str:
    answer = input(f"{prompt} [{default or 'skip'}]: ").strip()
    return answer or default


def interactive(args: argparse.Namespace, home: Path, default_db: Path) -> int:
    print("llm-wiki research tools setup. Press Enter to accept the value in brackets.\n")
    db_root = Path(ask("Database folder", str(args.db_root or default_db)))
    clients = ask("Install for (claude,codex,gjc)", ",".join(detect_clients(home)) or "claude,codex")
    skills = ask(f"Skills ({','.join(ALL_SKILLS)}; or none)", ",".join(ALL_SKILLS))
    research = ask("Research folder to include in search (blank to skip)", "")
    workspaces = [("PHD", Path(research).expanduser())] if research else []
    plan = (
        db_root,
        home,
        choose(clients, CLIENTS, [], "client"),
        choose(skills, ALL_SKILLS, [], "skill"),
        workspaces,
    )
    preview = install(*plan, apply=False, force=args.force)
    print("\nPlanned changes:")
    for item in preview["actions"]:
        print(f"  {item['action']}: {item['path']}")
    if input("\nApply these changes? (y/N): ").strip().lower() != "y":
        print("Nothing was written.")
        return 0
    install(*plan, apply=True, force=args.force)
    print("Done. Restart your coding agent, then ask it: 'run db-research doctor'.")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db-root", help="llm-wiki folder; default is the folder containing this script.")
    parser.add_argument("--clients", help="Comma list of claude,codex,gjc. Default: the ones found on this computer.")
    parser.add_argument("--skills", help=f"Comma list of {','.join(ALL_SKILLS)}, or none. Default: all.")
    parser.add_argument("--workspace", action="append", default=[], help="Research folder to search, as ID=PATH.")
    parser.add_argument("--home", help="Home folder to install into (for testing).")
    parser.add_argument("--no-record", action="store_true", help="Do not write the local path into AGENTS.md.")
    parser.add_argument("--force", action="store_true", help="Replace skills or config not made by this installer.")
    parser.add_argument("--apply", action="store_true", help="Write changes. Without it only a preview is printed.")
    parser.add_argument("--yes-preview", action="store_true", help="Print the preview without asking questions.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parse_args(argv)
    default_db = Path(__file__).resolve().parents[1]
    home = Path(args.home).expanduser() if args.home else Path.home()
    try:
        if not argv and sys.stdin.isatty():
            return interactive(args, home, default_db)
        clients = choose(args.clients, CLIENTS, detect_clients(home), "client")
        skills = choose(args.skills, ALL_SKILLS, list(ALL_SKILLS), "skill")
        result = install(
            Path(args.db_root) if args.db_root else default_db,
            home,
            clients,
            skills,
            [parse_workspace(v) for v in args.workspace],
            apply=args.apply,
            force=args.force,
            record=not args.no_record,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except InstallError as exc:
        print(f"install_research_tools: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
