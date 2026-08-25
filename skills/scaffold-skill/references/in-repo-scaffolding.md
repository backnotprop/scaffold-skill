# In-repo skill scaffolding
Use this when adding a skill to a repository the user is already working in. The
default job is to write a small skill directory by hand, not to create a new
publishable repo.

## Inspect before writing
Before creating files, inspect the repo for:
- Existing skill directories under `.agents/skills/`, `skills/`, `.claude/skills/`, or similar.
- Existing `SKILL.md` conventions: frontmatter fields, headings, reference naming, scripts, assets.
- Root `README.md` and docs that may already describe plugin or skill usage.
- Packaging directories: `skills.sh.json`, `.claude-plugin/`, `.codex-plugin/`, `.agents/plugins/`.
- Client-local directories such as `.agents/skills/`, `.claude/skills/`, `.codex/skills/`, or `.cursor/`.
- Package files and lock files, only to understand repo type.
- Naming collisions with the requested skill name.
- Whether the repo appears to ship skills as source, consume skills locally, or both.

If a destination file already exists, read it first. If the user's request does not
explicitly ask to replace it, skip it and report that it was skipped.

## Placement decision tree
Start with the user's intent, then choose the smallest useful layout.

1. Project-local skill for agents working in this repo:
```text
.agents/skills/<skill-name>/
└── SKILL.md
```

Use this when the skill is a private helper for the current project. This is the
default when the user says "add a skill to this repo" and does not mention
publishing.

2. Repo ships reusable skills as source:
```text
skills/<skill-name>/
├── SKILL.md
├── references/
├── scripts/
├── assets/
└── agents/
    └── openai.yaml
```

Use this when the repository itself is a skill collection, package, or plugin
source. Create only resource directories that have real content.

3. Full plugin layout for publishing only:
```text
README.md                 # ## Install with npx skills add owner/repo
skills/<skill-name>/SKILL.md
skills.sh.json
.claude-plugin/plugin.json
.codex-plugin/plugin.json
.agents/plugins/marketplace.json
```

Use this only when the user asks to publish, expose the skill through a plugin, or
make the repo installable through a marketplace/client. Packaging files are not
needed for project-local skills.

## Minimum viable scaffold
Most skills start with only:
```text
<chosen-root>/<skill-name>/SKILL.md
```
Add `references/` for longer guidance, examples, or API details that do not belong
in the main instruction file.
Add `scripts/` only for deterministic helpers an agent should execute rather than
reimplement.
Add `assets/` only for files copied or used as source material.
Add `agents/openai.yaml` only when Codex/OpenAI-specific behavior is requested.

## DO NOT TOUCH
Do not edit these unless the user explicitly asks or packaging work requires it:
- Root `README.md` — except to add or update an `## Install` section when creating or completing publishable packaging.
- Existing `skills.sh.json`.
- Existing `.claude-plugin/`, `.codex-plugin/`, or `.agents/plugins/` manifests.
- Package manager lock files.
- Existing skills unrelated to the requested skill.
- Existing user docs, examples, outputs, or config files.
- The requested skill's own pre-written content. A scaffolding, packaging, or
  validation request is not permission to rewrite a `SKILL.md`, description, or
  resource the user already wrote. Audit and suggest; edit only after the user
  approves a specific change.

If packaging is requested, update only the manifests for the requested surfaces and
validate those surfaces specifically. Always add or verify `README.md` `## Install`
with `npx skills add owner/repo` as the first command. See `references/distribution-targets.md`.

## README install template (publishable repos)

```markdown
## Install

\`\`\`bash
npx skills add owner/repo
\`\`\`

List available skills first:

\`\`\`bash
npx skills add owner/repo --list
\`\`\`

Install a specific skill (multi-skill repos only):

\`\`\`bash
npx skills add owner/repo --skill <skill-name>
\`\`\`
```

## SKILL.md template
```markdown
---
name: <skill-name>
description: <What the skill helps the agent do. Use when the user asks for X, mentions Y, or needs Z in this repo.>
---

# <Human Title>

Use this skill when working on <repo/domain/task>. Start by inspecting current files
and following existing project conventions.

## Workflow

1. Clarify any missing inputs that block the work.
2. Read the relevant project files before editing.
3. Make the smallest useful change in the repo.
4. Run the repo's existing validation for the files touched.
5. Report files changed, validation results, and any skipped work.

## Project defaults

- Prefer existing helpers and patterns in this repo.
- Do not overwrite user files unless explicitly asked.
- Keep copied artifacts out of the repo unless they are requested.
```

## agents/openai.yaml template
```yaml
interface:
  display_name: "<Human Title>"
  short_description: "<Short action-focused summary>"
  default_prompt: "Use $<skill-name> to <perform the repo-specific workflow>."
policy:
  allow_implicit_invocation: true
```
