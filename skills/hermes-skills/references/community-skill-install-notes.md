# Community Skill Install Notes

## Anthropic-Cybersecurity-Skills
- Repo: `https://github.com/mukul975/Anthropic-Cybersecurity-Skills.git`
- Tap added successfully.
- Install outcome: `DANGEROUS` verdict on every skill inspected.
- Triggered by API-key examples and outbound HTTP in `references/api-reference.md` and `scripts/*`.
- `--force` does not override.
- Workaround: if desired, manually copy selected SKILL.md files into `~/.hermes/skills/<skill-name>/`.

## hermes-skill-factory
- Repo: `https://github.com/Romanescu11/hermes-skill-factory.git`
- Not surfaced by `hermes skills search`.
- Install via `hermes skills install <url>` failed.
- Worked via tap add + manual copy:
  - skill: `~/.hermes/skills/meta/skill-factory/SKILL.md`
  - plugin: `~/.hermes/hermes-agent/plugins/skill_factory.py`
- Note: this Hermes build lacks `skills reload` and `skills enable`; plugin/slash-command registration may require a newer build or explicit plugin loading path.

## youtube-skills
- Repo: `https://github.com/ZeroPointRepo/youtube-skills.git`
- Not surfaced by `hermes skills search`.
- `hermes skills install` cannot fetch directly from GitHub URL.
- Workaround: clone repo, then manually install desired skill folder into `~/.hermes/skills/<category>/<skill-name>/`.
- Installed: `youtube-full` under `~/.hermes/skills/media/youtube-full/`.
- Dependency: `TRANSCRIPT_API_KEY` from `https://transcriptapi.com`.
- Free tier: 100 credits, no card required.
- Skill is functional from Hermes once env var is persisted.

## General Notes
- When `hermes skills search` returns nothing for a known GitHub repo, fall back to `git ls-remote`/`git clone` and manual local install.
- When `hermes skills install` returns `Could not fetch ... from any source.` for a GitHub URL, prefer `hermes skills tap add <git-url>` or manual copy.
- Verify registration with `hermes skills list | grep <name>`.
