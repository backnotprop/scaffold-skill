# Verification process

Use this whenever the skill needs to state facts about the Agent Skills spec, Vercel `skills` CLI behavior, plugin manifests, or production repository patterns.

## Principle

Treat packaging facts as source-backed claims. Before writing or changing a scaffold, inspect the current source or run a validator. If a source is unavailable, clearly separate “verified in this environment” from “fallback based on bundled reference.”

## Source-backed checks

Run:

```bash
python3 scripts/verify_reference_facts.py
```

If auto-discovery cannot find the source checkouts, pass explicit paths:

```bash
python3 scripts/verify_reference_facts.py \
  --agentskills <path-to-agentskills> \
  --vercel-skills <path-to-vercel-skills> \
  --production-repo <path-to-effective-html-or-other-production-skill-repo>
```

The script verifies the presence of important files and searches for key facts in:

- Agent Skills specification and client implementation docs.
- Vercel `skills` CLI README and source files.
- Production repos with real manifests and skill layouts.

If paths differ, pass the correct local paths. If the user does not have these repos locally, ask for reference repo paths or clone/fetch sources if allowed.

## What to verify manually when facts change

### Agent Skills format

Inspect:

```text
agentskills/docs/specification.mdx
agentskills/docs/skill-creation/best-practices.mdx
agentskills/docs/skill-creation/optimizing-descriptions.mdx
agentskills/docs/skill-creation/evaluating-skills.mdx
agentskills/docs/skill-creation/using-scripts.mdx
agentskills/docs/client-implementation/adding-skills-support.mdx
```

Confirm:

- Required `name` and `description` fields.
- Allowed portable optional frontmatter.
- Current name and description constraints.
- Progressive disclosure guidance.
- Script/resource guidance.
- Discovery/activation guidance for clients.

### Vercel `skills` behavior

Inspect:

```text
vercel/skills/README.md
vercel/skills/src/agents.ts
vercel/skills/src/skills.ts
vercel/skills/src/plugin-manifest.ts
vercel/skills/src/installer.ts
vercel/skills/src/cli.ts
```

Confirm:

- Supported agent paths for target clients.
- Discovery roots and depth behavior.
- Plugin manifest discovery rules.
- Project vs global install behavior.
- Canonical `.agents/skills` behavior.
- `skills init`, `add` (install), `use`, `list`, `update`, and `remove` commands.
- Publishable repos document `npx skills add owner/repo` in README `## Install`.

### Codex plugin behavior

Inspect current local system skill docs if available:

```text
~/.codex/skills/.system/plugin-creator/SKILL.md
~/.codex/skills/.system/plugin-creator/references/plugin-json-spec.md
~/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py
~/.codex/skills/.system/skill-creator/references/openai_yaml.md
```

Confirm:

- `.codex-plugin/plugin.json` accepted fields.
- Required `interface` fields.
- `.agents/plugins/marketplace.json` shape.
- `agents/openai.yaml` fields and policy behavior.
- Validation errors for unsupported fields.

### Production examples

Inspect real repos, not only docs:

```text
effective-html/README.md
effective-html/skills.sh.json
effective-html/.claude-plugin/plugin.json
effective-html/.claude-plugin/marketplace.json
effective-html/.codex-plugin/plugin.json
effective-html/.agents/plugins/marketplace.json
effective-html/skills/*/SKILL.md
effective-html/skills/*/agents/openai.yaml
```

Use additional production repos such as `dev-skills` and `mattpocock/skills` for multi-skill curation patterns.

## Validation sequence after writing skill files

1. Run this skill's validator:

```bash
python3 scripts/validate_skill_repo.py <repo> --targets vercel,claude,codex --strict-frontmatter
```

2. Run Vercel discovery:

```bash
npx skills add <repo> --list
```

3. Run Codex plugin validation if available:

```bash
CODEX_PLUGIN_VALIDATOR="${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py"
if [ -f "$CODEX_PLUGIN_VALIDATOR" ]; then
  uv run --with pyyaml python "$CODEX_PLUGIN_VALIDATOR" <repo>
fi
```

4. If packaging was added, inspect README install commands and make sure names match manifest names.

5. If any validation cannot run, state why and include the remaining validation evidence.

## Reporting standard

In the final answer, report:

- Source facts verified and from which paths.
- Files created or changed.
- Validation commands run and results.
- Known caveats, especially client-specific fields or unverified install paths.
