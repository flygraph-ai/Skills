#!/usr/bin/env python3
"""Validate the flygraph-ai/skills repository layout.

Stdlib only. Exit 0 on success, 1 on any failed check.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = ROOT / "skills"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
PACKAGE_JSON = ROOT / "package.json"
MAX_SKILL_BYTES = 10_000
NAME_RE = re.compile(r"^[a-z0-9-]+$")
MAX_NAME_CHARS = 64
MAX_DESCRIPTION_CHARS = 500


class Failures:
    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, message: str) -> None:
        self.items.append(message)

    def exit_if_any(self) -> None:
        if not self.items:
            return
        for item in self.items:
            print(f"FAIL: {item}", file=sys.stderr)
        print(f"{len(self.items)} check(s) failed", file=sys.stderr)
        raise SystemExit(1)


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def load_json(path: Path, failures: Failures) -> object | None:
    if not path.is_file():
        failures.add(f"{rel(path)} is missing")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        failures.add(f"{rel(path)} is not valid UTF-8: {exc}")
        return None
    except json.JSONDecodeError as exc:
        failures.add(f"{rel(path)} is not valid JSON: {exc}")
        return None


def parse_frontmatter(text: str) -> dict[str, str] | None:
    if not text.startswith("---"):
        return None
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = None
    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            end = index
            break
    if end is None:
        return None
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return None
        key, raw = line.split(":", 1)
        key = key.strip()
        value = raw.strip()
        if not key:
            return None
        if value[:1] in {"|", ">"}:
            fields[key] = value
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        fields[key] = value
    return fields


def skill_dirs(failures: Failures) -> list[Path]:
    if not SKILLS_DIR.is_dir():
        failures.add("skills/ directory is missing")
        return []
    dirs: list[Path] = []
    for entry in sorted(SKILLS_DIR.iterdir(), key=lambda p: p.name):
        if entry.is_symlink():
            failures.add(f"skills/{entry.name} must not be a symlink")
            continue
        if entry.is_dir():
            dirs.append(entry)
            continue
        failures.add(
            f"skills/ must contain only <name>/SKILL.md entries; extra path: skills/{entry.name}"
        )
    if not dirs:
        failures.add("skills/ has no skill subdirectories")
    return dirs


def check_skills_payload(dirs: list[Path], failures: Failures) -> None:
    for skill_dir in dirs:
        extras: list[str] = []
        skill_md = skill_dir / "SKILL.md"
        if skill_md.is_symlink():
            failures.add(f"{rel(skill_md)} must not be a symlink")
        for child in sorted(skill_dir.iterdir(), key=lambda p: p.name):
            if child.name == "SKILL.md" and child.is_file() and not child.is_symlink():
                continue
            extras.append(f"skills/{skill_dir.name}/{child.name}")
        if extras:
            failures.add(
                "skills/<name>/ must contain only SKILL.md; extra path(s): "
                + ", ".join(extras)
            )


def check_skill_files(dirs: list[Path], failures: Failures) -> None:
    for skill_dir in dirs:
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            failures.add(f"{rel(skill_dir)}/ does not contain SKILL.md")
            continue
        size = skill_md.stat().st_size
        if size >= MAX_SKILL_BYTES:
            failures.add(
                f"{rel(skill_md)} is {size} bytes; must be strictly < {MAX_SKILL_BYTES} bytes"
            )
        try:
            text = skill_md.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            failures.add(f"{rel(skill_md)} is not valid UTF-8: {exc}")
            continue
        fields = parse_frontmatter(text)
        if fields is None:
            failures.add(f"{rel(skill_md)} does not start with YAML frontmatter (--- ... ---)")
            continue
        name = fields.get("name")
        description = fields.get("description")
        if name is None:
            failures.add(f"{rel(skill_md)} frontmatter is missing name")
        else:
            if "\n" in name or name[:1] in {"|", ">"}:
                failures.add(f"{rel(skill_md)} name must be a single-line value")
            if not NAME_RE.fullmatch(name):
                failures.add(
                    f"{rel(skill_md)} name {name!r} must match ^[a-z0-9-]+$"
                )
            if len(name) > MAX_NAME_CHARS:
                failures.add(
                    f"{rel(skill_md)} name is {len(name)} chars; must be <= {MAX_NAME_CHARS}"
                )
            if name != skill_dir.name:
                failures.add(
                    f"{rel(skill_md)} name {name!r} does not match directory {skill_dir.name!r}"
                )
        if description is None:
            failures.add(f"{rel(skill_md)} frontmatter is missing description")
        else:
            if "\n" in description or description[:1] in {"|", ">"}:
                failures.add(f"{rel(skill_md)} description must be a single-line value")
            if description.strip() == "":
                failures.add(f"{rel(skill_md)} description must be non-empty")
            if len(description) > MAX_DESCRIPTION_CHARS:
                failures.add(
                    f"{rel(skill_md)} description is {len(description)} chars; "
                    f"must be <= {MAX_DESCRIPTION_CHARS}"
                )


def check_no_plugin_json(failures: Failures) -> None:
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [name for name in dirnames if name != ".git"]
        for filename in filenames:
            if filename.lower() == "plugin.json":
                found.append(rel(Path(dirpath) / filename))
    if found:
        failures.add("plugin.json files are not allowed: " + ", ".join(sorted(found)))


def normalize_skill_path(raw: str) -> str:
    path = raw.strip()
    if path.startswith("./"):
        path = path[2:]
    return path.rstrip("/")


def check_marketplace(dirs: list[Path], failures: Failures) -> None:
    data = load_json(MARKETPLACE, failures)
    if data is None:
        return
    if not isinstance(data, dict):
        failures.add(".claude-plugin/marketplace.json must be a JSON object")
        return
    if not isinstance(data.get("name"), str) or not data.get("name"):
        failures.add(".claude-plugin/marketplace.json is missing top-level name")
    owner = data.get("owner")
    if not isinstance(owner, dict) or not isinstance(owner.get("name"), str) or not owner.get("name"):
        failures.add(".claude-plugin/marketplace.json is missing owner.name")
    plugins = data.get("plugins")
    if not isinstance(plugins, list):
        failures.add(".claude-plugin/marketplace.json is missing a plugins list")
        return

    listed: set[str] = set()
    for index, plugin in enumerate(plugins):
        prefix = f".claude-plugin/marketplace.json plugins[{index}]"
        if not isinstance(plugin, dict):
            failures.add(f"{prefix} must be an object")
            continue
        skills = plugin.get("skills")
        if skills is None:
            continue
        if not isinstance(skills, list):
            failures.add(f"{prefix}.skills must be a list")
            continue
        for skill_index, skill_path in enumerate(skills):
            item = f"{prefix}.skills[{skill_index}]"
            if not isinstance(skill_path, str):
                failures.add(f"{item} must be a string path")
                continue
            if not skill_path.startswith("./"):
                failures.add(f"{item} path {skill_path!r} must start with ./")
                continue
            resolved = (ROOT / skill_path[2:]).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                failures.add(f"{item} path {skill_path!r} escapes the repository")
                continue
            if not resolved.is_dir():
                failures.add(f"{item} path {skill_path!r} is not an existing directory")
                continue
            if not (resolved / "SKILL.md").is_file():
                failures.add(f"{item} path {skill_path!r} does not contain SKILL.md")
                continue
            listed.add(normalize_skill_path(skill_path))

    expected = {f"skills/{skill_dir.name}" for skill_dir in dirs}
    missing = sorted(expected - listed)
    if missing:
        failures.add(
            "every skills/<name> directory must be listed in at least one plugin entry; missing: "
            + ", ".join(missing)
        )


def check_package_json(failures: Failures) -> None:
    data = load_json(PACKAGE_JSON, failures)
    if data is None:
        return
    if not isinstance(data, dict):
        failures.add("package.json must be a JSON object")
        return
    keywords = data.get("keywords")
    if not isinstance(keywords, list) or "pi-package" not in keywords:
        failures.add('package.json keywords must include "pi-package"')
    pi = data.get("pi")
    if not isinstance(pi, dict):
        failures.add("package.json is missing a pi object")
        return
    skills = pi.get("skills")
    if not isinstance(skills, list) or not skills:
        failures.add("package.json pi.skills must list existing directory path(s)")
        return

    covers_skills_root = False
    covered_dirs: set[str] = set()
    for index, skill_path in enumerate(skills):
        item = f"package.json pi.skills[{index}]"
        if not isinstance(skill_path, str):
            failures.add(f"{item} must be a string path")
            continue
        normalized = normalize_skill_path(skill_path)
        resolved = (ROOT / normalized).resolve()
        try:
            resolved.relative_to(ROOT)
        except ValueError:
            failures.add(f"{item} path {skill_path!r} escapes the repository")
            continue
        if not resolved.is_dir():
            failures.add(f"{item} path {skill_path!r} is not an existing directory")
            continue
        if normalized in {"skills", ""}:
            covers_skills_root = True
        if normalized.startswith("skills/"):
            covered_dirs.add(normalized)

    if covers_skills_root:
        return
    expected = set()
    if SKILLS_DIR.is_dir():
        expected = {
            f"skills/{entry.name}"
            for entry in SKILLS_DIR.iterdir()
            if entry.is_dir()
        }
    missing = sorted(expected - covered_dirs)
    if missing or not expected:
        failures.add(
            "package.json pi.skills must cover ./skills; missing: "
            + (", ".join(missing) if missing else "./skills")
        )


def main() -> int:
    failures = Failures()
    dirs = skill_dirs(failures)
    check_skills_payload(dirs, failures)
    check_skill_files(dirs, failures)
    check_no_plugin_json(failures)
    check_marketplace(dirs, failures)
    check_package_json(failures)
    failures.exit_if_any()
    print("validate_skills.py: all checks passed")
    for skill_dir in dirs:
        skill_md = skill_dir / "SKILL.md"
        print(f"  {rel(skill_md)}: {skill_md.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
