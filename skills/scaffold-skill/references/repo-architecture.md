# Repository architecture for skills

Use this when choosing where to create skill files in a repository. Start with the
smallest layout that matches the user's intent; add publishing metadata only when
the user asks for a publishable or plugin-installable surface.

## Project-local install shape

When adding a skill for agents working inside the current project, prefer the
universal project-local path unless the user asks for a client-specific location:

```text
.agents/skills/<skill-name>/SKILL.md
```

This keeps the skill close to the repo it describes without changing root packaging
metadata. Common client-specific project paths include:

- Claude Code: `.claude/skills/<skill-name>/SKILL.md`
- Codex via Vercel CLI project installs: `.agents/skills/<skill-name>/SKILL.md`
- Pi: `.pi/skills/<skill-name>/SKILL.md`
- OpenCode/Cursor/GitHub Copilot and several others: often `.agents/skills/<skill-name>/SKILL.md`

## Repository-shipped skills

Use `skills/<skill-name>/SKILL.md` when the repository itself ships reusable skills
as source, even if it is not yet packaged for a marketplace.

```text
my-repo/
└── skills/
    └── my-skill/
        ├── SKILL.md
        ├── agents/
        │   └── openai.yaml
        ├── scripts/
        ├── references/
        └── assets/
```

Create only the resource directories that have real content.

## Recommended all-target single-skill repo

Use this only when the user wants one repo to publish the skill across Vercel,
Claude Code plugin, and Codex plugin surfaces.

```text
my-skill-repo/
├── README.md
├── skills.sh.json
├── .claude-plugin/
│   ├── plugin.json
│   └── marketplace.json
├── .codex-plugin/
│   └── plugin.json
├── .agents/
│   └── plugins/
│       └── marketplace.json
└── skills/
    └── my-skill/
        ├── SKILL.md
        ├── agents/
        │   └── openai.yaml
        ├── scripts/
        ├── references/
        └── assets/
```

This mirrors the production `effective-html` pattern: portable skills under `skills/<name>/`, Vercel/skills.sh presentation at repo root, Claude plugin metadata under `.claude-plugin`, Codex plugin metadata under `.codex-plugin`, and Codex marketplace metadata under `.agents/plugins/marketplace.json`.

## Multi-skill repo

```text
my-skills/
├── README.md
├── skills.sh.json
├── .claude-plugin/plugin.json
├── .codex-plugin/plugin.json
└── skills/
    ├── skill-a/
    │   └── SKILL.md
    ├── skill-b/
    │   └── SKILL.md
    └── category/
        └── skill-c/
            └── SKILL.md
```

Vercel's CLI discovers both `skills/<skill>/SKILL.md` and one extra category level such as `skills/<category>/<skill>/SKILL.md`. Plugin manifests can curate exactly which skills are exposed.

## User/global install shape

Common global locations on this machine and in the inspected tooling:

- Codex: `$CODEX_HOME/skills` or `~/.codex/skills`
- Claude Code: `$CLAUDE_CONFIG_DIR/skills` or `~/.claude/skills`
- Universal/shared: `~/.agents/skills` or XDG config variants for some clients

Do not hard-code these into repo content except as install examples. Let installers or clients decide scan paths.

## Choosing which files to create

Create only the files needed for the requested surface:

| Target | Create |
| --- | --- |
| Portable skill only | `skills/<skill>/SKILL.md` plus needed resources |
| Vercel / `npx skills` | portable skill(s), `README.md` with `## Install` and `npx skills add owner/repo`, optional `skills.sh.json` |
| Claude plugin | portable skill(s), `.claude-plugin/plugin.json`, optional `.claude-plugin/marketplace.json`, `README.md` install section when publishing |
| Codex plugin | portable skill(s), `agents/openai.yaml`, `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `README.md` install section when publishing |
| Full publishable repo | all of the above |

## Collision and portability rules

- Keep directory names equal to `name` in `SKILL.md`.
- Avoid two skills with the same `name` in one repo unless intentionally testing collision behavior.
- Use symlinks only as installation details, not in source repos, unless the repo explicitly expects them.
- Keep source repos free of installed copies and lock files unless the repo is itself a consuming project.
