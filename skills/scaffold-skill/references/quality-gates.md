# Skill quality gates

Use this before finalizing a skill you wrote in a repository.

## Description quality

The description is the activation surface. It should answer:

1. What does this skill do?
2. When should an agent use it?
3. What user phrasings, artifacts, file types, tools, or domains should trigger it?
4. What adjacent task should not trigger it, if the boundary is easy to confuse?

Good pattern:

```yaml
description: Review Workers code and wrangler config for type correctness, API usage, binding consistency, and deployability. Use when reviewing Cloudflare Workers, Durable Objects, D1, R2, KV, Queues, or wrangler.jsonc/toml changes.
```

Bad pattern:

```yaml
description: Helps with code.
```

## Body quality

A strong `SKILL.md` body is procedural and compact:

- Start with the default workflow.
- Include only facts that change agent behavior.
- Give concrete commands and paths.
- Include gotchas that agents would otherwise miss.
- Include validation steps and a completion standard.
- Use templates for required output formats.
- Link to references with specific load conditions.

Avoid long generic advice, broad menus with no default, and “best practices” without project-specific content.

## Resource quality

### References

References are good when they prevent context bloat and are clearly gated:

```md
Read `references/api-errors.md` only if the API returns a non-2xx response or the task involves retry behavior.
```

References are weak when they are a dumping ground:

```md
See references/ for more.
```

### Scripts

Scripts should be included when the same deterministic logic would otherwise be regenerated.

Check each script:

- [ ] Noninteractive.
- [ ] Has `--help`.
- [ ] Handles missing/invalid args with useful errors.
- [ ] Emits parseable data on stdout when useful.
- [ ] Sends diagnostics to stderr.
- [ ] Has safe defaults.
- [ ] Supports dry-run/confirm flags for destructive work.
- [ ] Was actually run at least once.

### Assets

Assets are for output resources, not docs. Include templates, icons, screenshots, fonts, sample data, or boilerplate project files only if the skill consumes them.

## Validation levels

### Basic validation

- `SKILL.md` exists.
- YAML frontmatter parses.
- `name` and `description` exist and are strings.
- `name` matches directory.
- Description is non-empty and <=1024 chars.
- Referenced local files exist.

### Strict portable validation

Run `skills-ref validate <skill-dir>` when available. It rejects non-portable frontmatter fields.

### Repository validation

Run this skill's validator:

```bash
python3 scripts/validate_skill_repo.py <repo> --targets vercel,claude,codex --strict-frontmatter
```

### Target smoke tests

- Vercel discovery and install: `npx skills add <repo> --list` then `npx skills add <repo> -y` (or local path). `add` is the documented install command; `install` is a CLI alias for `add`.
- Publishable repos: `README.md` has `## Install` with `npx skills add owner/repo` as the first command.
- Codex plugin validation: use `${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py` when present.
- Claude plugin: confirm `.claude-plugin/plugin.json` paths resolve and marketplace install docs match manifest names.

## Trigger evals

For important skills, write 8-10 should-trigger prompts and 8-10 near-miss should-not-trigger prompts. Include realistic paths, tool names, casual phrasing, and noisy context.

Revise `description` based on train prompts, then verify on held-out prompts. Do not overfit by copying exact failed query wording into the description.

## Output evals

For high-value skills, create `evals/evals.json` with realistic prompts, expected output, input files, and assertions. Compare runs with and without the skill or against the previous skill version. Grade with evidence, not vibes.

## Anti-patterns to reject

- Client-specific frontmatter in a public portable skill without an explicit reason.
- `SKILL.md` that is mostly background explanation.
- Hidden requirements buried only in a reference file.
- Scripts that block for input.
- Placeholder plugin manifests.
- Publishable skill repo with no `README.md` install path or a README that omits `npx skills add`.
- README-only “skills” with no `SKILL.md`.
- Broad skills that would trigger on almost every engineering task.
- Narrow skills with no realistic trigger path.
