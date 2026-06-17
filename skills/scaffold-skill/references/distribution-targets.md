# Distribution targets

Use this when making a skill installable through `npx skills`, Claude Code plugins, or Codex plugins.

For platform behavior (commands, flags, agents, lock files, source formats), read the Vercel `skills` CLI source when available — especially `vercel/skills/README.md` and `vercel/skills/src/cli.ts`. In this workspace that checkout is typically `../vercel/skills` relative to sibling OSS repos.

## Vercel `skills` CLI and skills.sh

**`npx skills add` is the documented install command.** The CLI also accepts `install` as an alias for `add`. `experimental_install` only restores from `skills-lock.json`.

Minimum source shape:

```text
skills/<skill-name>/SKILL.md
```

Every publishable skill repo needs a root `README.md` with an `## Install` section. Lead with the one-liner users can copy:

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
npx skills add owner/repo --skill my-skill
\`\`\`
```

Rules:

- Single-skill repos: `npx skills add owner/repo` is enough. Do not require `--skill` unless the repo ships multiple skills.
- Multi-skill repos: keep the one-liner for the default/all-skills install, then show `--list` and `--skill` examples.
- Replace `owner/repo` with the real GitHub slug from the repo's remote or marketplace manifest.
- Smoke-test before shipping: `npx skills add <repo> --list` and `npx skills add <repo> -y` (or a local path checkout).

Optional skills.sh grouping file:

```json
{
  "$schema": "https://skills.sh/schemas/skills.sh.schema.json",
  "notGrouped": "bottom",
  "groupings": [
    {
      "title": "My Skills",
      "description": "Skills for a coherent domain.",
      "skills": ["my-skill"]
    }
  ]
}
```

Useful commands:

```bash
npx skills add owner/repo              # install (primary command)
npx skills add owner/repo --list       # discover without installing
npx skills add owner/repo --skill my-skill
npx skills add owner/repo -g -y        # global, non-interactive
npx skills use owner/repo@my-skill     # one-off use without installing
npx skills list                        # list installed skills
npx skills update                      # update installed skills
npx skills remove my-skill             # uninstall
```

Local smoke test while authoring:

```bash
npx skills add ./my-skill-repo --list
```

Important behavior verified in Vercel `skills` source:

- Discovers `SKILL.md` files under `skills/`, `.agents/skills/`, `.claude/skills/`, and many client-specific dirs.
- Walks common skill containers one extra category level.
- Reads `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` for declared local skill paths.
- Installs canonical copies to `.agents/skills/<skill>` or a global canonical store, then symlinks/copies to agent-specific locations where appropriate.
- Writes `skills-lock.json` for project installs and `~/.agents/.skill-lock.json` for global installs.

## Claude Code plugin

Plugin manifest at repo root:

```text
.claude-plugin/plugin.json
```

Minimal skill-only plugin:

```json
{
  "name": "my-plugin",
  "skills": [
    "./skills/my-skill"
  ]
}
```

Marketplace manifest for repository installation:

```text
.claude-plugin/marketplace.json
```

GitHub-backed example:

```json
{
  "name": "my-marketplace",
  "owner": {
    "name": "my-org"
  },
  "description": "Skills for my domain.",
  "plugins": [
    {
      "name": "my-plugin",
      "source": {
        "source": "github",
        "repo": "my-org/my-skill-repo"
      },
      "description": "My skill plugin.",
      "homepage": "https://github.com/my-org/my-skill-repo",
      "repository": "https://github.com/my-org/my-skill-repo",
      "license": "MIT",
      "keywords": ["skills"],
      "category": "productivity"
    }
  ]
}
```

Local/root plugin example seen in production-style repos:

```json
{
  "name": "my-marketplace",
  "plugins": [
    {
      "name": "my-plugin",
      "source": "./",
      "description": "My plugin."
    }
  ]
}
```

Claude install flow:

```text
/plugin marketplace add owner/repo
/plugin install my-plugin@my-marketplace
```

## Codex plugin

Codex plugin manifest:

```text
.codex-plugin/plugin.json
```

Baseline skill-only plugin:

```json
{
  "name": "my-plugin",
  "version": "0.1.0",
  "description": "My plugin description.",
  "author": {
    "name": "my-org"
  },
  "homepage": "https://github.com/my-org/my-skill-repo",
  "repository": "https://github.com/my-org/my-skill-repo",
  "license": "MIT",
  "keywords": ["skills"],
  "skills": "./skills/",
  "interface": {
    "displayName": "My Plugin",
    "shortDescription": "Short subtitle for plugin UI",
    "longDescription": "Longer plugin description shown in Codex.",
    "developerName": "my-org",
    "category": "Productivity",
    "capabilities": ["Write"],
    "defaultPrompt": [
      "Use my skill to help with this task."
    ]
  }
}
```

Codex marketplace manifest for repo-published plugins:

```text
.agents/plugins/marketplace.json
```

Example following the inspected `effective-html` pattern:

```json
{
  "name": "my-marketplace",
  "interface": {
    "displayName": "My Marketplace"
  },
  "plugins": [
    {
      "name": "my-plugin",
      "source": {
        "source": "url",
        "url": "https://github.com/my-org/my-skill-repo.git"
      },
      "policy": {
        "installation": "AVAILABLE",
        "authentication": "ON_INSTALL"
      },
      "category": "Productivity"
    }
  ]
}
```

Codex install flow:

```bash
codex plugin marketplace add owner/repo
codex plugin add my-plugin@my-marketplace
```

Codex skill UI metadata lives inside each skill:

```text
skills/<skill-name>/agents/openai.yaml
```

```yaml
interface:
  display_name: "My Skill"
  short_description: "Short UI blurb within 25-64 chars"
  default_prompt: "Use $my-skill to perform the workflow."

policy:
  allow_implicit_invocation: true
```

Set `allow_implicit_invocation: false` for explicit-only skills. This is preferable to non-portable frontmatter when targeting Codex.

## Validation commands

```bash
python3 scripts/validate_skill_repo.py <repo> --targets vercel,claude,codex --strict-frontmatter
npx skills add <repo> --list
CODEX_PLUGIN_VALIDATOR="${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py"
if [ -f "$CODEX_PLUGIN_VALIDATOR" ]; then
  uv run --with pyyaml python "$CODEX_PLUGIN_VALIDATOR" <repo>
fi
```

If a command is unavailable in the user's environment, report it as skipped and run the remaining checks.
