# Agent setup (Claude Code and Codex)

All agent config lives in stow packages under `config/`:

| Package  | Target      | Contents                                                        |
| -------- | ----------- | --------------------------------------------------------------- |
| `agents` | `~`         | `~/.agents/AGENTS.md` (the global instructions), shared skills  |
| `claude` | `~/.claude` | `CLAUDE.md`, `settings.json`, `skills/`, `hooks/`               |
| `codex`  | `~/.codex`  | `config.toml`, `AGENTS.md`                                      |

## Install

`claude` and `codex` have their own `.stowrc` with the target set, so run stow from inside the package:

```bash
cd ~/Code/machine-setup/config
stow agents
(cd claude && stow claude)
(cd codex && stow codex)
```

Stow refuses to overwrite real files. Move an existing `~/.codex/AGENTS.md`, `~/.claude/CLAUDE.md` or hook script out of the way first.

## Global instructions

`~/.agents/AGENTS.md` is the only real copy.

- **Claude Code** imports it: `config/claude/CLAUDE.md` contains `@~/.agents/AGENTS.md`.
- **Codex** only reads `~/.codex/AGENTS.md` and has no setting for another path. `config/codex/AGENTS.md` is a relative symlink to `../agents/.agents/AGENTS.md`, so stow links it into `~/.codex`.

Check Codex picks it up, from a folder without its own `AGENTS.md`:

```bash
codex exec --skip-git-repo-check "Without running commands or reading files, list the headings in your global instructions."
```

Codex gotchas:

- `~/.codex/AGENTS.override.md` takes priority over `AGENTS.md`, so don't leave one lying around.
- Don't use `model_instructions_file` (replaces Codex's built-in instructions) or `CODEX_HOME` (moves auth, sessions and config too) to point at the file.
- A `global_agents_file` setting is proposed in [openai/codex#42601](https://github.com/openai/codex/issues/42601). If it ships, it could replace the symlink.

## Skills

Claude Code reads personal skills from `~/.claude/skills`, not `~/.agents/skills`. A `SessionStart` hook in `settings.json` runs `hooks/link-agent-skills.sh`, which symlinks any new skill from `~/.agents/skills` into `~/.claude/skills`. It skips `code-review`, which clashes with the built-in `/code-review`.

Your own skills live in the `ai-skills` repo. Clone it to `~/Code/ai-skills` and link each skill into `~/.agents/skills`; the hook picks it up:

```bash
ln -s ~/Code/ai-skills/skills/pilot ~/.agents/skills/pilot
```

- New skills may not appear until the session after you install them.
- Don't point `~/.claude/skills` at `~/.agents/skills`. Claude Code keeps its `synced` skills in that folder.
