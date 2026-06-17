# Production examples and what to copy from them

Use this when choosing a pattern. The examples below summarize production/shared repositories that were inspected while authoring this skill. Paths are intentionally not hard-coded; use `verify_reference_facts.py --production-repo <path>` with your local checkouts when re-verifying.

## `effective-html` — best all-target publishable example

Reference checkout to inspect: `effective-html`

Important files:

```text
README.md
skills.sh.json
.claude-plugin/plugin.json
.claude-plugin/marketplace.json
.codex-plugin/plugin.json
.agents/plugins/marketplace.json
skills/html/SKILL.md
skills/html/agents/openai.yaml
skills/html-diagram/SKILL.md
skills/html-diagram/agents/openai.yaml
skills/html-plan/SKILL.md
skills/html-plan/agents/openai.yaml
```

Patterns worth copying:

- Skills under `skills/<skill-name>/`.
- Each skill includes `agents/openai.yaml` for Codex/OpenAI UI metadata.
- Repo includes both Claude and Codex plugin manifests.
- Repo includes `skills.sh.json` groupings.
- README leads with `## Install` and `npx skills add owner/repo` as the first copy-paste command.
- References are bundled inside each skill so generated artifacts can be produced without external browsing.

Caveat verified by validation: `effective-html` uses `disable-model-invocation: true` in `SKILL.md`. That is useful in its local/client context but strict Agent Skills validation and the local Codex plugin validator reject it. For new portable repos, prefer Codex `agents/openai.yaml` policy fields rather than non-portable frontmatter.

## `dev-skills` — curated multi-skill repo

Reference checkout to inspect: `dev-skills`

Patterns worth copying:

- Skills grouped by category: `skills/general/...`, `skills/code-review/...`.
- `.claude-plugin/plugin.json` curates exactly which skills are exposed.
- `skills.sh.json` groups public presentation by category.
- README makes the install path obvious and lists skill names with one-line purposes.

Use this pattern when a repo has several related but distinct skills.

## `mattpocock/skills` local checkout — large curated repo

Reference checkout to inspect: `mattpocock/skills` or local folder named `skills` with `skills/engineering/tdd/SKILL.md`

Patterns worth copying:

- Category directories under `skills/engineering`, `skills/productivity`, etc.
- A repo-level README explains why the skills exist and when to use them.
- `.claude-plugin/plugin.json` exposes a curated subset instead of every in-progress/deprecated skill.
- Some skills intentionally disable model invocation for explicit slash-command style usage, but that is client-specific and should not be used in strict portable scaffolds unless requested.

Use this pattern when publishing a library of skills with stable, in-progress, and deprecated groups.

## Cloudflare docs project skills — project-local domain expertise

Reference checkout to inspect: a project repo with `.agents/skills`, such as Cloudflare docs skills

Patterns worth copying:

- Project-local skills encode repository-specific validation sources, such as local schemas and type definitions.
- Good skills say exactly where to retrieve authoritative facts instead of relying on model pretraining.
- Review skills include output format and “what not to flag” sections.

Use this pattern for repo-specific skills that should travel with a project.

## `roughdraft` slog skill — script-backed deterministic workflow

Reference checkout to inspect: a script-backed project skill such as `roughdraft/.codex/skills/slog`

Patterns worth copying:

- Skill includes a concrete script-backed workflow.
- Instructions define per-run file naming, log shape, commands, and completion standard.
- The skill does not stop at setup; it requires running the loop and reading results.

Use this pattern when the skill should reliably perform an operational loop.

## Vercel `skills/find-skills` — ecosystem discovery skill

Reference checkout to inspect: `vercel/skills/skills/find-skills/SKILL.md`

Patterns worth copying:

- Description includes realistic user phrases that should trigger the skill.
- Body gives a clear step sequence and install commands.
- The skill teaches how to verify quality before recommending installable skills.

Use this pattern for skills that orchestrate an external ecosystem.

## Choosing between patterns

- **One polished domain skill**: copy `effective-html` single/multi-surface structure.
- **Many small workflow skills**: copy `dev-skills` or `mattpocock/skills` category structure.
- **Project-specific guardrails**: copy Cloudflare-style `.agents/skills` with local authoritative references.
- **Repeatable deterministic operation**: copy roughdraft-style scripts plus completion standard.
