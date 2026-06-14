# Portable skill format

Use this reference when writing `SKILL.md` and deciding which files belong inside a skill directory.

## Required shape

```text
<skill-name>/
├── SKILL.md          # required
├── scripts/          # optional executable helpers
├── references/       # optional docs loaded on demand
├── assets/           # optional output resources/templates/media
└── agents/           # optional product-specific metadata, e.g. openai.yaml
```

The portable unit is the skill directory, not the repository. A repository can contain one skill at the root, many skills under `skills/<skill-name>/`, or curated skill paths declared by plugin manifests.

## `SKILL.md` frontmatter

Strict portable fields from the Agent Skills spec:

```yaml
---
name: skill-name
description: What the skill does. Use when the user asks for the task, mentions relevant artifacts, or needs this workflow.
license: MIT                         # optional
compatibility: Requires Node.js 20+   # optional
metadata:                             # optional string key/value map
  author: example
allowed-tools: Bash(git:*) Read       # optional, experimental support varies
---
```

Rules:

- `name` is required, 1-64 chars, lowercase letters/digits/hyphens, no leading/trailing hyphen, no consecutive hyphens, and should match the directory name.
- `description` is required, non-empty, max 1024 chars, and must include both capability and trigger contexts.
- Keep public/portable frontmatter strict. Client-specific fields may work in one client but fail strict validation or plugin ingestion elsewhere.

## Body content

Write for another agent, not for an end-user reading documentation.

Good body content includes:

- Step-by-step workflow.
- Concrete defaults and commands.
- Gotchas the model is likely to miss.
- Validation loops and completion criteria.
- References to bundled files with clear “when to read” conditions.
- Output templates when format matters.

Avoid:

- Generic explanations the model already knows.
- Large pasted docs that apply only rarely.
- Hidden requirements only in references.
- A body-only “When to use” section as the only trigger guidance.
- Extra process notes, changelogs, or README files inside the skill unless the skill consumes them.

## Progressive disclosure

Skills work by loading progressively:

1. Catalog: `name` + `description` at session start.
2. Activation: full `SKILL.md` when the task matches.
3. Resources: `scripts/`, `references/`, and `assets/` only when called for.

Design implications:

- Put trigger language in `description`.
- Keep `SKILL.md` compact; under 500 lines is a good ceiling.
- Move detailed API docs, schemas, long examples, and variants into `references/`.
- In `SKILL.md`, name each reference and the condition for loading it.

## Resource conventions

### `scripts/`

Use scripts when deterministic behavior matters or agents would repeatedly rewrite the same code.

Script requirements:

- Noninteractive.
- `--help` output.
- Clear argument errors.
- Structured stdout when practical; diagnostics on stderr.
- Meaningful exit codes.
- Idempotent or dry-run/confirm flags for destructive actions.
- Pinned or inline dependencies when dependencies are needed.

### `references/`

Use references for detailed docs that should not always load.

Reference requirements:

- Keep files focused and one level deep when possible.
- Include a short table of contents in long files.
- Avoid deep reference chains.
- Do not duplicate the same facts in both `SKILL.md` and references unless the fact is a critical gotcha.

### `assets/`

Use assets for files consumed by outputs, such as templates, logos, screenshots, starter projects, fonts, schemas, or boilerplate. Do not instruct the agent to read binary/large assets into context unless the task specifically requires it.

### `agents/`

Use `agents/` for product-specific metadata. It is outside the portable spec but useful for UI/harness metadata such as `agents/openai.yaml` for Codex/OpenAI-facing skill chips.
