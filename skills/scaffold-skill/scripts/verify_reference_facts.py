#!/usr/bin/env python3
"""Verify skill-scaffolding facts against local source repositories.

This script does not prove every behavior. It verifies that the important source
files are present and contain the key concepts this skill relies on, then reports
what production examples were inspected.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


class CheckReport:
    def __init__(self) -> None:
        self.passed: list[str] = []
        self.failed: list[str] = []
        self.warnings: list[str] = []

    def pass_(self, message: str) -> None:
        self.passed.append(message)

    def fail(self, message: str) -> None:
        self.failed.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    @property
    def ok(self) -> bool:
        return not self.failed


def read(path: Path, report: CheckReport) -> str | None:
    if not path.exists():
        report.fail(f"Missing required source file: {path}")
        return None
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        report.fail(f"Could not read {path}: {exc}")
        return None


def require_contains(path: Path, needles: list[str], report: CheckReport, label: str) -> None:
    text = read(path, report)
    if text is None:
        return
    missing = [needle for needle in needles if needle not in text]
    if missing:
        report.fail(f"{label}: {path} missing expected text: {missing}")
    else:
        report.pass_(f"{label}: {path} contains expected facts")


def has_markers(root: Path, markers: list[str]) -> bool:
    return root.exists() and all((root / marker).exists() for marker in markers)


def discover_repo(relative_path: str, markers: list[str]) -> Path | None:
    """Find a sibling/ancestor repo only if repo-specific marker files match.

    Marker checks prevent false positives such as resolving this skill repo's own
    `skills/` directory when looking for the external `mattpocock/skills` repo.
    """
    candidates: list[Path] = []
    here = Path(__file__).resolve()
    bases = [Path.cwd(), *Path.cwd().parents, here.parent, *here.parents]
    for base in bases:
        candidates.append(base / relative_path)
        candidates.append(base.parent / relative_path)
    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if has_markers(resolved, markers):
            return resolved
    return None


def resolve_optional_repo(
    *,
    label: str,
    explicit: Path | None,
    discovered: Path | None,
    markers: list[str],
    allow_missing: bool,
    report: CheckReport,
) -> Path | None:
    if explicit is None:
        return discovered
    root = explicit.expanduser().resolve()
    if not root.exists():
        message = f"{label} repo does not exist: {root}"
        if allow_missing:
            report.warn(message + " (skipped because --allow-missing was set)")
        else:
            report.fail(message)
        return None
    if not has_markers(root, markers):
        report.fail(f"{label} repo at {root} is missing expected marker files: {markers}")
        return None
    return root


def verify_agentskills(root: Path | None, report: CheckReport) -> None:
    if root is None:
        report.warn("Agent Skills repo not provided/found; skipped spec source verification")
        return
    require_contains(
        root / "docs" / "specification.mdx",
        ["name", "description", "allowed-tools", "Progressive disclosure", "scripts/", "references/", "assets/"],
        report,
        "Agent Skills spec",
    )
    require_contains(
        root / "docs" / "client-implementation" / "adding-skills-support.mdx",
        [".agents/skills", "Project", "User", "Activate skills", "file-read", "activate_skill"],
        report,
        "Agent Skills client implementation guide",
    )
    require_contains(
        root / "docs" / "skill-creation" / "best-practices.mdx",
        ["Start from real expertise", "progressive disclosure", "scripts/", "references/", "assets/"],
        report,
        "Agent Skills best practices",
    )


def verify_vercel(root: Path | None, report: CheckReport) -> None:
    if root is None:
        report.warn("Vercel skills repo not provided/found; skipped CLI source verification")
        return
    require_contains(
        root / "README.md",
        ["npx skills add", "npx skills use", "skills.sh", "Plugin Manifest Discovery", "Supported Agents"],
        report,
        "Vercel skills README",
    )
    require_contains(
        root / "src" / "agents.ts",
        ["claude-code", "codex", ".agents/skills", ".claude/skills", ".codex"],
        report,
        "Vercel agent path table",
    )
    require_contains(
        root / "src" / "skills.ts",
        ["discoverSkills", "skills/.curated", "skills/.experimental", ".agents/skills", "getPluginSkillPaths"],
        report,
        "Vercel discovery implementation",
    )
    require_contains(
        root / "src" / "plugin-manifest.ts",
        [".claude-plugin/marketplace.json", ".claude-plugin/plugin.json", "skills", "./"],
        report,
        "Vercel plugin manifest discovery",
    )
    require_contains(
        root / "src" / "installer.ts",
        ["getCanonicalSkillsDir", "symlink", "copy", "installSkillForAgent"],
        report,
        "Vercel installer implementation",
    )


def verify_effective_html(root: Path, report: CheckReport) -> None:
    required = [
        "README.md",
        "skills.sh.json",
        ".claude-plugin/plugin.json",
        ".claude-plugin/marketplace.json",
        ".codex-plugin/plugin.json",
        ".agents/plugins/marketplace.json",
        "skills/html/SKILL.md",
        "skills/html/agents/openai.yaml",
        "skills/html-diagram/SKILL.md",
        "skills/html-diagram/agents/openai.yaml",
        "skills/html-plan/SKILL.md",
        "skills/html-plan/agents/openai.yaml",
    ]
    missing = [rel for rel in required if not (root / rel).exists()]
    if missing:
        report.fail(f"effective-html production example missing expected files: {missing}")
    else:
        report.pass_(f"effective-html production example has all-target skill/plugin shape: {root}")


def verify_generic_production_repo(root: Path, report: CheckReport) -> None:
    skill_files = [p for p in root.rglob("SKILL.md") if ".git" not in p.parts and "node_modules" not in p.parts]
    if not skill_files:
        report.warn(f"Production repo has no SKILL.md files: {root}")
        return
    report.pass_(f"Production repo contains {len(skill_files)} skill(s): {root}")
    if (root / ".claude-plugin" / "plugin.json").exists():
        report.pass_(f"Production repo has Claude plugin manifest: {root}")
    if (root / "skills.sh.json").exists():
        report.pass_(f"Production repo has skills.sh.json: {root}")
    if (root / ".codex-plugin" / "plugin.json").exists():
        report.pass_(f"Production repo has Codex plugin manifest: {root}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agentskills", type=Path, help="Path to agentskills repo")
    parser.add_argument("--vercel-skills", type=Path, help="Path to vercel/skills repo")
    parser.add_argument(
        "--production-repo",
        action="append",
        type=Path,
        default=[],
        help="Production/shared skill repo to verify; repeatable",
    )
    parser.add_argument(
        "--allow-missing",
        action="store_true",
        help="Treat absent optional source repos as warnings; validation failures in found repos still fail",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()

    report = CheckReport()
    agentskills_markers = ["docs/specification.mdx", "docs/client-implementation/adding-skills-support.mdx"]
    vercel_markers = ["README.md", "src/skills.ts", "src/agents.ts"]
    production_markers = {
        "effective-html": ["skills/html/SKILL.md", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json"],
        "dev-skills": ["skills.sh.json", ".claude-plugin/plugin.json", "skills/general/bro/SKILL.md"],
        "skills": [".claude-plugin/plugin.json", "skills/engineering/tdd/SKILL.md"],
    }

    agentskills = resolve_optional_repo(
        label="Agent Skills",
        explicit=args.agentskills,
        discovered=discover_repo("agentskills", agentskills_markers),
        markers=agentskills_markers,
        allow_missing=args.allow_missing,
        report=report,
    )
    vercel_skills = resolve_optional_repo(
        label="Vercel skills",
        explicit=args.vercel_skills,
        discovered=discover_repo("vercel/skills", vercel_markers),
        markers=vercel_markers,
        allow_missing=args.allow_missing,
        report=report,
    )

    verify_agentskills(agentskills, report)
    verify_vercel(vercel_skills, report)

    production_repos: list[Path] = []
    if args.production_repo:
        for raw_repo in args.production_repo:
            repo = raw_repo.expanduser().resolve()
            if not repo.exists():
                message = f"Production repo does not exist: {repo}"
                if args.allow_missing:
                    report.warn(message + " (skipped because --allow-missing was set)")
                else:
                    report.fail(message)
                continue
            production_repos.append(repo)
    else:
        for name, markers in production_markers.items():
            found = discover_repo(name, markers)
            if found:
                production_repos.append(found)

    if not production_repos:
        report.warn("No production repos provided/found; skipped production example verification")
    for repo in production_repos:
        if repo.name == "effective-html":
            verify_effective_html(repo, report)
        else:
            verify_generic_production_repo(repo, report)

    payload = {
        "ok": report.ok,
        "passed": report.passed,
        "warnings": report.warnings,
        "failed": report.failed,
        "sources": {
            "agentskills": str(agentskills.resolve()) if agentskills else None,
            "vercel_skills": str(vercel_skills.resolve()) if vercel_skills else None,
            "production_repos": [str(p) for p in production_repos],
        },
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for message in report.passed:
            print(f"OK: {message}")
        for message in report.warnings:
            print(f"WARN: {message}")
        for message in report.failed:
            print(f"FAIL: {message}")
        print("Reference fact verification " + ("passed" if payload["ok"] else "failed"))

    sys.exit(0 if payload["ok"] else 1)


if __name__ == "__main__":
    main()
