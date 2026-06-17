#!/usr/bin/env python3
"""Validate an Agent Skill repository scaffold.

The validator is intentionally dependency-free. It is stricter than many clients
for portable `SKILL.md` files, and it validates the common Vercel/Claude/Codex
repo surfaces used for skill packaging.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PORTABLE_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
VALID_TARGETS = {"vercel", "claude", "codex"}
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+][0-9A-Za-z.-]+)?$")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class Reporter:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.notes: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def note(self, message: str) -> None:
        self.notes.append(message)

    @property
    def ok(self) -> bool:
        return not self.errors


def parse_targets(raw: str | None, repo: Path) -> list[str]:
    if raw:
        targets = [part.strip().lower() for part in raw.split(",") if part.strip()]
        unknown = sorted(set(targets) - VALID_TARGETS)
        if unknown:
            raise SystemExit(f"Unknown target(s): {', '.join(unknown)}")
        return targets
    inferred: list[str] = []
    if (repo / "skills.sh.json").exists() or (repo / "skills").exists():
        inferred.append("vercel")
    if (repo / ".claude-plugin" / "plugin.json").exists():
        inferred.append("claude")
    if (repo / ".codex-plugin" / "plugin.json").exists():
        inferred.append("codex")
    return inferred or ["vercel"]


class SimpleYamlError(ValueError):
    pass


def indent_of(line: str, source: str, line_no: int) -> int:
    if "\t" in line:
        raise SimpleYamlError(f"{source}:{line_no}: tabs are not allowed in YAML indentation")
    return len(line) - len(line.lstrip(" "))


def parse_scalar(raw: str, source: str, line_no: int) -> Any:
    value = raw.strip()
    if value == "":
        return ""
    if value.startswith('"'):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise SimpleYamlError(f"{source}:{line_no}: invalid double-quoted scalar: {exc}") from exc
        if not isinstance(parsed, str):
            raise SimpleYamlError(f"{source}:{line_no}: expected a string scalar")
        return parsed
    if value.startswith("'"):
        if len(value) < 2 or not value.endswith("'"):
            raise SimpleYamlError(f"{source}:{line_no}: unterminated single-quoted scalar")
        return value[1:-1].replace("''", "'")
    lower = value.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in {"null", "~"}:
        return None
    if value.startswith(("[", "{")):
        try:
            return json.loads(value)
        except json.JSONDecodeError as exc:
            raise SimpleYamlError(
                f"{source}:{line_no}: inline collections must be valid JSON in this validator"
            ) from exc
    if ": " in value or value.endswith(":"):
        raise SimpleYamlError(
            f"{source}:{line_no}: unquoted scalar contains ': '; quote the value to avoid invalid YAML"
        )
    if " #" in value:
        raise SimpleYamlError(
            f"{source}:{line_no}: trailing comments in scalars are not supported; put comments on their own line"
        )
    return value


def next_content_line(lines: list[str], index: int) -> int | None:
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped and not stripped.startswith("#"):
            return index
        index += 1
    return None


def parse_block_scalar(lines: list[str], index: int, base_indent: int, style: str) -> tuple[str, int]:
    collected: list[str] = []
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            collected.append("")
            index += 1
            continue
        current_indent = indent_of(line, "YAML", index + 1)
        if current_indent <= base_indent:
            break
        collected.append(line[base_indent + 2 :] if len(line) >= base_indent + 2 else "")
        index += 1
    if style.startswith(">"):
        return " ".join(part.strip() for part in collected if part.strip()), index
    return "\n".join(collected).rstrip("\n"), index


def parse_mapping(lines: list[str], index: int, indent: int, source: str) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            index += 1
            continue
        current_indent = indent_of(line, source, index + 1)
        if current_indent < indent:
            break
        if current_indent > indent:
            raise SimpleYamlError(f"{source}:{index + 1}: unexpected indentation")
        content = line[indent:]
        if content.startswith("- "):
            break
        if ":" not in content:
            raise SimpleYamlError(f"{source}:{index + 1}: expected 'key: value'")
        key, raw_value = content.split(":", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise SimpleYamlError(f"{source}:{index + 1}: invalid key {key!r}")
        value = raw_value.strip()
        if value in {"|", "|-", "|+", ">", ">-", ">+"}:
            parsed, index = parse_block_scalar(lines, index + 1, indent, value)
        elif value == "":
            child_index = next_content_line(lines, index + 1)
            if child_index is None or indent_of(lines[child_index], source, child_index + 1) <= indent:
                parsed = {}
                index += 1
            else:
                child_indent = indent_of(lines[child_index], source, child_index + 1)
                if lines[child_index][child_indent:].startswith("- "):
                    parsed, index = parse_sequence(lines, child_index, child_indent, source)
                else:
                    parsed, index = parse_mapping(lines, child_index, child_indent, source)
        else:
            parsed = parse_scalar(value, source, index + 1)
            index += 1
        result[key] = parsed
    return result, index


def parse_sequence(lines: list[str], index: int, indent: int, source: str) -> tuple[list[Any], int]:
    result: list[Any] = []
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            index += 1
            continue
        current_indent = indent_of(line, source, index + 1)
        if current_indent < indent:
            break
        if current_indent > indent:
            raise SimpleYamlError(f"{source}:{index + 1}: unexpected sequence indentation")
        content = line[indent:]
        if not content.startswith("- "):
            break
        item_raw = content[2:].strip()
        if item_raw == "":
            child_index = next_content_line(lines, index + 1)
            if child_index is None:
                result.append({})
                index += 1
            else:
                child_indent = indent_of(lines[child_index], source, child_index + 1)
                if child_indent <= indent:
                    result.append({})
                    index += 1
                else:
                    parsed, index = parse_mapping(lines, child_index, child_indent, source)
                    result.append(parsed)
        elif re.fullmatch(r"[A-Za-z0-9_-]+:.*", item_raw):
            key, raw_value = item_raw.split(":", 1)
            item: dict[str, Any] = {key: parse_scalar(raw_value.strip(), source, index + 1)}
            child_index = next_content_line(lines, index + 1)
            if child_index is not None:
                child_indent = indent_of(lines[child_index], source, child_index + 1)
                if child_indent > indent:
                    more, index = parse_mapping(lines, child_index, child_indent, source)
                    item.update(more)
                else:
                    index += 1
            else:
                index += 1
            result.append(item)
        else:
            result.append(parse_scalar(item_raw, source, index + 1))
            index += 1
    return result, index


def parse_simple_yaml_mapping(text: str, source: str) -> dict[str, Any]:
    lines = text.splitlines()
    parsed, index = parse_mapping(lines, 0, 0, source)
    trailing = next_content_line(lines, index)
    if trailing is not None:
        raise SimpleYamlError(f"{source}:{trailing + 1}: trailing content after YAML mapping")
    return parsed


def parse_frontmatter(text: str, source: str) -> tuple[dict[str, Any] | None, str | None]:
    match = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", text, re.DOTALL)
    if not match:
        return None, "SKILL.md must contain closed YAML frontmatter delimited by --- lines"
    try:
        return parse_simple_yaml_mapping(match.group(1), source), None
    except SimpleYamlError as exc:
        return None, str(exc)


def find_skills(repo: Path) -> list[Path]:
    roots: list[Path] = []
    direct = repo / "SKILL.md"
    if direct.exists():
        roots.append(repo)
    skills_dir = repo / "skills"
    if skills_dir.exists():
        for skill_md in sorted(skills_dir.rglob("SKILL.md")):
            if ".git" in skill_md.parts or "node_modules" in skill_md.parts:
                continue
            roots.append(skill_md.parent)
    agents_dir = repo / ".agents" / "skills"
    if agents_dir.exists():
        for skill_md in sorted(agents_dir.rglob("SKILL.md")):
            roots.append(skill_md.parent)
    # Deduplicate while preserving order.
    seen: set[Path] = set()
    result: list[Path] = []
    for root in roots:
        resolved = root.resolve()
        if resolved not in seen:
            seen.add(resolved)
            result.append(root)
    return result


def validate_name(name: Any, expected_dir: str, reporter: Reporter, label: str) -> None:
    if not isinstance(name, str) or not name.strip():
        reporter.error(f"{label}: frontmatter 'name' must be a non-empty string")
        return
    if len(name) > 64:
        reporter.error(f"{label}: name exceeds 64 chars")
    if not NAME_RE.fullmatch(name):
        reporter.error(f"{label}: name must be lowercase kebab-case with no consecutive hyphens")
    if name != expected_dir:
        reporter.error(f"{label}: name '{name}' must match directory '{expected_dir}'")


def validate_description(description: Any, reporter: Reporter, label: str) -> None:
    if not isinstance(description, str) or not description.strip():
        reporter.error(f"{label}: frontmatter 'description' must be a non-empty string")
        return
    if len(description) > 1024:
        reporter.error(f"{label}: description exceeds 1024 chars")
    if "use when" not in description.lower() and "use this" not in description.lower():
        reporter.warn(f"{label}: description should include trigger language such as 'Use when ...'")


def validate_skill_dir(skill_dir: Path, strict_frontmatter: bool, reporter: Reporter) -> dict[str, str] | None:
    skill_md = skill_dir / "SKILL.md"
    label = str(skill_md)
    if not skill_md.exists():
        reporter.error(f"{skill_dir}: missing SKILL.md")
        return None
    text = skill_md.read_text(encoding="utf-8")
    data, error = parse_frontmatter(text, label)
    if error or data is None:
        reporter.error(f"{label}: {error}")
        return None

    validate_name(data.get("name"), skill_dir.name, reporter, label)
    validate_description(data.get("description"), reporter, label)

    if strict_frontmatter:
        extra = sorted(set(data) - PORTABLE_FIELDS)
        if extra:
            reporter.error(f"{label}: non-portable frontmatter fields: {', '.join(extra)}")
    for string_field in ("license", "compatibility", "allowed-tools"):
        if string_field in data and not isinstance(data[string_field], str):
            reporter.error(f"{label}: frontmatter '{string_field}' must be a string")
    metadata = data.get("metadata")
    if metadata is not None:
        if not isinstance(metadata, dict):
            reporter.error(f"{label}: frontmatter 'metadata' must be a mapping")
        else:
            for key, value in metadata.items():
                if not isinstance(key, str) or not isinstance(value, str):
                    reporter.error(f"{label}: frontmatter metadata values must be strings")

    body_match = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", text, re.DOTALL)
    body = text[body_match.end() :] if body_match else ""
    if not body.strip():
        reporter.warn(f"{label}: SKILL.md body is empty")
    for kind in ("references", "scripts", "assets"):
        for match in re.findall(rf"`({kind}/[^`]+)`", body):
            rel = referenced_path_token(match, kind)
            if not (skill_dir / rel).exists():
                reporter.error(f"{label}: references missing path `{rel}`")

    openai = skill_dir / "agents" / "openai.yaml"
    if openai.exists():
        validate_openai_yaml(openai, data.get("name"), reporter)

    return {"name": str(data.get("name", "")), "description": str(data.get("description", ""))}


def read_json(path: Path, reporter: Reporter) -> Any | None:
    if not path.exists():
        reporter.error(f"Missing JSON file: {path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        reporter.error(f"{path}: invalid JSON: {exc}")
        return None


def normalize_rel_path(raw: str) -> str:
    return raw[2:] if raw.startswith("./") else raw


def is_relative_safe(raw: str) -> bool:
    if not isinstance(raw, str) or not raw.strip():
        return False
    path = Path(raw)
    if path.is_absolute():
        return False
    return ".." not in path.parts


def local_path_exists_under(repo: Path, raw: str) -> bool:
    if not is_relative_safe(raw):
        return False
    return (repo / normalize_rel_path(raw)).exists()


def is_http_url(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_github_repo_slug(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", value) is not None


def referenced_path_token(raw: str, kind: str) -> str:
    """Extract only the file path from inline command examples.

    `scripts/foo.py --help` should validate `scripts/foo.py`, not a literal
    filename containing the arguments.
    """
    stripped = raw.rstrip(".,;:").strip()
    try:
        parts = shlex.split(stripped)
    except ValueError:
        parts = stripped.split()
    if parts and parts[0].startswith(f"{kind}/"):
        return parts[0].rstrip(".,;:")
    return stripped.split()[0].rstrip(".,;:") if stripped else stripped


def reject_unknown_keys(payload: dict[str, Any], allowed: set[str], label: str, reporter: Reporter) -> None:
    extra = sorted(set(payload) - allowed)
    if extra:
        reporter.error(f"{label}: unknown key(s): {', '.join(extra)}")


def validate_openai_yaml(path: Path, skill_name: Any, reporter: Reporter) -> None:
    text = path.read_text(encoding="utf-8")
    try:
        payload = parse_simple_yaml_mapping(text, str(path))
    except SimpleYamlError as exc:
        reporter.error(f"{path}: invalid YAML subset: {exc}")
        return
    reject_unknown_keys(payload, {"interface", "policy", "dependencies"}, str(path), reporter)

    interface = payload.get("interface")
    if not isinstance(interface, dict):
        reporter.error(f"{path}: interface must be a mapping")
        return
    reject_unknown_keys(
        interface,
        {"display_name", "short_description", "icon_small", "icon_large", "brand_color", "default_prompt"},
        f"{path}: interface",
        reporter,
    )
    for field in ("display_name", "short_description"):
        if not isinstance(interface.get(field), str) or not interface[field].strip():
            reporter.error(f"{path}: interface.{field} must be a non-empty string")
    short = interface.get("short_description")
    if isinstance(short, str) and not 25 <= len(short) <= 64:
        reporter.warn(f"{path}: short_description is {len(short)} chars; recommended 25-64")
    prompt = interface.get("default_prompt")
    if prompt is not None:
        if not isinstance(prompt, str) or not prompt.strip():
            reporter.error(f"{path}: interface.default_prompt must be a non-empty string")
        elif isinstance(skill_name, str) and f"${skill_name}" not in prompt:
            reporter.warn(f"{path}: default_prompt should mention ${skill_name}")
    brand = interface.get("brand_color")
    if brand is not None and (not isinstance(brand, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", brand)):
        reporter.error(f"{path}: interface.brand_color must be #RRGGBB")

    policy = payload.get("policy")
    if policy is not None:
        if not isinstance(policy, dict):
            reporter.error(f"{path}: policy must be a mapping")
        else:
            reject_unknown_keys(policy, {"allow_implicit_invocation"}, f"{path}: policy", reporter)
            value = policy.get("allow_implicit_invocation")
            if value is not None and not isinstance(value, bool):
                reporter.error(f"{path}: policy.allow_implicit_invocation must be boolean")

    dependencies = payload.get("dependencies")
    if dependencies is not None:
        if not isinstance(dependencies, dict):
            reporter.error(f"{path}: dependencies must be a mapping")
        else:
            reject_unknown_keys(dependencies, {"tools"}, f"{path}: dependencies", reporter)
            tools = dependencies.get("tools")
            if tools is not None and not isinstance(tools, list):
                reporter.error(f"{path}: dependencies.tools must be a list")


def is_publishable_skill_repo(repo: Path) -> bool:
    """True when validating a repo root meant for distribution, not a single skill directory."""
    if (repo / "SKILL.md").exists():
        return False
    if (repo / "skills.sh.json").exists():
        return True
    if (repo / "skills").is_dir():
        return True
    if (repo / ".claude-plugin" / "plugin.json").exists():
        return True
    if (repo / ".codex-plugin" / "plugin.json").exists():
        return True
    return False


def extract_install_section(text: str) -> str | None:
    match = re.search(r"^## Install\s*$([\s\S]*?)(?=^## |\Z)", text, re.MULTILINE)
    if match:
        return match.group(1)
    match = re.search(r"^# Install\s*$([\s\S]*?)(?=^# |\Z)", text, re.MULTILINE)
    if match:
        return match.group(1)
    return None


def validate_readme_install(repo: Path, skill_names: set[str], reporter: Reporter) -> None:
    if not is_publishable_skill_repo(repo):
        return
    readme = repo / "README.md"
    if not readme.exists():
        reporter.error("Vercel target: README.md is required with an ## Install section")
        return
    text = readme.read_text(encoding="utf-8", errors="replace")
    install_section = extract_install_section(text)
    if install_section is None:
        reporter.error("README.md: missing ## Install section")
        return
    first_add_line: str | None = None
    for line in install_section.splitlines():
        stripped = line.strip()
        if stripped.startswith("npx skills add"):
            first_add_line = stripped
            break
    if first_add_line is None:
        reporter.error("README.md ## Install: missing npx skills add command")
        return
    if len(skill_names) == 1 and "--skill" in first_add_line:
        reporter.error(
            "README.md ## Install: single-skill repo should lead with bare "
            "npx skills add owner/repo (no --skill flag)"
        )


def validate_vercel(repo: Path, skill_names: set[str], reporter: Reporter) -> None:
    if not skill_names:
        reporter.error("Vercel target: no skills found")
    validate_readme_install(repo, skill_names, reporter)
    grouping = repo / "skills.sh.json"
    if grouping.exists():
        payload = read_json(grouping, reporter)
        if not isinstance(payload, dict):
            reporter.error("skills.sh.json: root must be an object")
            return
        schema = payload.get("$schema")
        if schema is not None and not isinstance(schema, str):
            reporter.error("skills.sh.json: $schema must be a string when present")
        not_grouped = payload.get("notGrouped")
        if not_grouped is not None and not isinstance(not_grouped, str):
            reporter.error("skills.sh.json: notGrouped must be a string when present")
        groupings = payload.get("groupings")
        if groupings is None:
            reporter.warn("skills.sh.json: no groupings defined")
            return
        if not isinstance(groupings, list):
            reporter.error("skills.sh.json: groupings must be a list")
            return
        seen_grouped: set[str] = set()
        for index, group in enumerate(groupings):
            label = f"skills.sh.json groupings[{index}]"
            if not isinstance(group, dict):
                reporter.error(f"{label}: must be an object")
                continue
            title = group.get("title")
            if not isinstance(title, str) or not title.strip():
                reporter.error(f"{label}: title must be a non-empty string")
            description = group.get("description")
            if description is not None and not isinstance(description, str):
                reporter.error(f"{label}: description must be a string when present")
            skills = group.get("skills")
            if not isinstance(skills, list) or not skills:
                reporter.error(f"{label}: skills must be a non-empty list")
                continue
            for skill_index, name in enumerate(skills):
                if not isinstance(name, str) or not name.strip():
                    reporter.error(f"{label}.skills[{skill_index}]: must be a non-empty string")
                    continue
                if name not in skill_names:
                    reporter.error(f"skills.sh.json references unknown skill '{name}'")
                if name in seen_grouped:
                    reporter.warn(f"skills.sh.json references skill '{name}' in multiple groups")
                seen_grouped.add(name)


def validate_claude_marketplace_source(source: Any, repo: Path, label: str, reporter: Reporter) -> None:
    if isinstance(source, str):
        if not source.startswith("./"):
            reporter.error(f"{label}: local string source must start with './'")
            return
        if not local_path_exists_under(repo, source):
            reporter.error(f"{label}: local source path does not exist: {source}")
        return
    if not isinstance(source, dict):
        reporter.error(f"{label}: source must be a local './' string or an object")
        return
    kind = source.get("source")
    if not isinstance(kind, str) or not kind.strip():
        reporter.error(f"{label}: source.source must be a non-empty string")
        return
    if kind == "github":
        if not is_github_repo_slug(source.get("repo")):
            reporter.error(f"{label}: github source requires repo as owner/repo")
    elif kind == "url":
        if not is_http_url(source.get("url")):
            reporter.error(f"{label}: url source requires http(s) url")
    elif kind == "git-subdir":
        if not is_http_url(source.get("url")):
            reporter.error(f"{label}: git-subdir source requires http(s) url")
        if not isinstance(source.get("path"), str) or not source["path"].strip():
            reporter.error(f"{label}: git-subdir source requires path")
    else:
        reporter.error(f"{label}: unsupported source.source '{kind}'")


def validate_claude(repo: Path, skill_names: set[str], reporter: Reporter) -> None:
    manifest_path = repo / ".claude-plugin" / "plugin.json"
    payload = read_json(manifest_path, reporter)
    if not isinstance(payload, dict):
        return
    if not isinstance(payload.get("name"), str) or not payload["name"].strip():
        reporter.error(f"{manifest_path}: missing non-empty name")
    skills = payload.get("skills")
    if isinstance(skills, str):
        skills = [skills]
    if not isinstance(skills, list) or not skills:
        reporter.error(f"{manifest_path}: skills must be a non-empty string or list")
        return
    for raw in skills:
        if not isinstance(raw, str) or not raw.startswith("./"):
            reporter.error(f"{manifest_path}: skill path must start with './': {raw!r}")
            continue
        target = repo / normalize_rel_path(raw)
        if not target.exists():
            reporter.error(f"{manifest_path}: skill path does not exist: {raw}")
        elif (target / "SKILL.md").exists():
            # Good.
            pass
        elif target.is_dir():
            found = list(target.glob("*/SKILL.md"))
            if not found:
                reporter.error(f"{manifest_path}: skill container has no child SKILL.md files: {raw}")
    marketplace = repo / ".claude-plugin" / "marketplace.json"
    if marketplace.exists():
        mp = read_json(marketplace, reporter)
        if not isinstance(mp, dict):
            reporter.error(f"{marketplace}: root must be an object")
            return
        if not isinstance(mp.get("name"), str) or not mp["name"].strip():
            reporter.error(f"{marketplace}: missing marketplace name")
        owner = mp.get("owner")
        if owner is not None:
            if not isinstance(owner, dict):
                reporter.error(f"{marketplace}: owner must be an object when present")
            elif "name" in owner and (not isinstance(owner["name"], str) or not owner["name"].strip()):
                reporter.error(f"{marketplace}: owner.name must be a non-empty string when present")
        if "description" in mp and not isinstance(mp["description"], str):
            reporter.error(f"{marketplace}: description must be a string when present")
        plugins = mp.get("plugins")
        if not isinstance(plugins, list) or not plugins:
            reporter.error(f"{marketplace}: plugins must be a non-empty list")
            return
        manifest_name = payload.get("name")
        marketplace_names: set[str] = set()
        for index, plugin in enumerate(plugins):
            label = f"{marketplace}: plugins[{index}]"
            if not isinstance(plugin, dict):
                reporter.error(f"{label}: must be an object")
                continue
            name = plugin.get("name")
            if not isinstance(name, str) or not name.strip():
                reporter.error(f"{label}: name must be a non-empty string")
            else:
                marketplace_names.add(name)
            if "source" not in plugin:
                reporter.error(f"{label}: source is required")
            else:
                validate_claude_marketplace_source(plugin["source"], repo, f"{label}.source", reporter)
            for optional_string in ("description", "homepage", "repository", "license", "category"):
                if optional_string in plugin and not isinstance(plugin[optional_string], str):
                    reporter.error(f"{label}: {optional_string} must be a string when present")
            keywords = plugin.get("keywords")
            if keywords is not None and (not isinstance(keywords, list) or not all(isinstance(item, str) for item in keywords)):
                reporter.error(f"{label}: keywords must be a list of strings when present")
        if isinstance(manifest_name, str) and manifest_name not in marketplace_names:
            reporter.error(f"{marketplace}: no plugin entry matches .claude-plugin/plugin.json name '{manifest_name}'")


def validate_codex_marketplace_source(source: Any, repo: Path, label: str, reporter: Reporter) -> None:
    if not isinstance(source, dict):
        reporter.error(f"{label}: source must be an object")
        return
    kind = source.get("source")
    if kind == "local":
        path = source.get("path")
        if not isinstance(path, str) or not path.strip():
            reporter.error(f"{label}: local source requires path")
        elif not local_path_exists_under(repo, path):
            reporter.error(f"{label}: local source path does not exist or escapes repo: {path}")
    elif kind == "url":
        if not is_http_url(source.get("url")):
            reporter.error(f"{label}: url source requires http(s) url")
    else:
        reporter.error(f"{label}: source.source must be 'local' or 'url'")


def validate_codex(repo: Path, skill_names: set[str], reporter: Reporter) -> None:
    manifest_path = repo / ".codex-plugin" / "plugin.json"
    payload = read_json(manifest_path, reporter)
    if not isinstance(payload, dict):
        return
    for field in ("name", "version", "description"):
        if not isinstance(payload.get(field), str) or not payload[field].strip():
            reporter.error(f"{manifest_path}: missing non-empty {field}")
    if isinstance(payload.get("version"), str) and not SEMVER_RE.fullmatch(payload["version"]):
        reporter.error(f"{manifest_path}: version should be semver")
    author = payload.get("author")
    if not isinstance(author, dict) or not isinstance(author.get("name"), str) or not author["name"].strip():
        reporter.error(f"{manifest_path}: author.name is required")
    skills_path = payload.get("skills")
    if skills_path is not None:
        if not isinstance(skills_path, str) or not (repo / normalize_rel_path(skills_path)).exists():
            reporter.error(f"{manifest_path}: skills path does not exist: {skills_path!r}")
    interface = payload.get("interface")
    if not isinstance(interface, dict):
        reporter.error(f"{manifest_path}: interface object is required")
    else:
        for field in ("displayName", "shortDescription", "longDescription", "developerName", "category", "capabilities"):
            if field == "capabilities":
                if not isinstance(interface.get(field), list):
                    reporter.error(f"{manifest_path}: interface.capabilities must be a list")
            elif not isinstance(interface.get(field), str) or not interface[field].strip():
                reporter.error(f"{manifest_path}: interface.{field} is required")
        if "defaultPrompt" not in interface and "default_prompt" not in interface:
            reporter.error(f"{manifest_path}: interface.defaultPrompt is required")
    marketplace = repo / ".agents" / "plugins" / "marketplace.json"
    if marketplace.exists():
        mp = read_json(marketplace, reporter)
        if not isinstance(mp, dict):
            reporter.error(f"{marketplace}: root must be an object")
            return
        if not isinstance(mp.get("name"), str) or not mp["name"].strip():
            reporter.error(f"{marketplace}: missing marketplace name")
        interface_mp = mp.get("interface")
        if interface_mp is not None:
            if not isinstance(interface_mp, dict):
                reporter.error(f"{marketplace}: interface must be an object when present")
            elif "displayName" in interface_mp and (
                not isinstance(interface_mp["displayName"], str) or not interface_mp["displayName"].strip()
            ):
                reporter.error(f"{marketplace}: interface.displayName must be a non-empty string when present")
        plugins = mp.get("plugins")
        if not isinstance(plugins, list) or not plugins:
            reporter.error(f"{marketplace}: plugins must be a non-empty list")
            return
        manifest_name = payload.get("name")
        marketplace_names: set[str] = set()
        for index, plugin in enumerate(plugins):
            label = f"{marketplace}: plugins[{index}]"
            if not isinstance(plugin, dict):
                reporter.error(f"{label}: must be an object")
                continue
            name = plugin.get("name")
            if not isinstance(name, str) or not name.strip():
                reporter.error(f"{label}: name must be a non-empty string")
            else:
                marketplace_names.add(name)
            if "source" not in plugin:
                reporter.error(f"{label}: source is required")
            else:
                validate_codex_marketplace_source(plugin["source"], repo, f"{label}.source", reporter)
            category = plugin.get("category")
            if not isinstance(category, str) or not category.strip():
                reporter.error(f"{label}: category must be a non-empty string")
            policy = plugin.get("policy")
            if not isinstance(policy, dict):
                reporter.error(f"{label}: policy must be an object")
            else:
                if policy.get("installation") not in {"NOT_AVAILABLE", "AVAILABLE", "INSTALLED_BY_DEFAULT"}:
                    reporter.error(f"{label}: invalid policy.installation")
                if policy.get("authentication") not in {"ON_INSTALL", "ON_USE"}:
                    reporter.error(f"{label}: invalid policy.authentication")
                products = policy.get("products")
                if products is not None and (not isinstance(products, list) or not all(isinstance(item, str) for item in products)):
                    reporter.error(f"{label}: policy.products must be a list of strings when present")
        if isinstance(manifest_name, str) and manifest_name not in marketplace_names:
            reporter.error(f"{marketplace}: no plugin entry matches .codex-plugin/plugin.json name '{manifest_name}'")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="Repository root to validate")
    parser.add_argument("--targets", help="Comma-separated targets; defaults to inferred surfaces")
    parser.add_argument("--strict-frontmatter", action="store_true", help="Reject non-portable SKILL.md frontmatter")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    repo = Path(args.repo).expanduser().resolve()
    reporter = Reporter()
    if not repo.exists() or not repo.is_dir():
        reporter.error(f"Repo path is not a directory: {repo}")
    targets = parse_targets(args.targets, repo) if reporter.ok else []

    skill_names: set[str] = set()
    for skill_dir in find_skills(repo):
        props = validate_skill_dir(skill_dir, args.strict_frontmatter, reporter)
        if props and props["name"]:
            if props["name"] in skill_names:
                reporter.error(f"Duplicate skill name: {props['name']}")
            skill_names.add(props["name"])

    if not skill_names:
        reporter.error("No SKILL.md files found")

    if "vercel" in targets:
        validate_vercel(repo, skill_names, reporter)
    if "claude" in targets:
        validate_claude(repo, skill_names, reporter)
    if "codex" in targets:
        validate_codex(repo, skill_names, reporter)

    report = {
        "ok": reporter.ok,
        "repo": str(repo),
        "targets": targets,
        "skills": sorted(skill_names),
        "errors": reporter.errors,
        "warnings": reporter.warnings,
        "notes": reporter.notes,
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        if reporter.ok:
            print(f"Skill repo validation passed: {repo}")
        else:
            print(f"Skill repo validation failed: {repo}")
        for error in reporter.errors:
            print(f"ERROR: {error}")
        for warning in reporter.warnings:
            print(f"WARN: {warning}")
        if skill_names:
            print("Skills: " + ", ".join(sorted(skill_names)))
    sys.exit(0 if reporter.ok else 1)


if __name__ == "__main__":
    main()
