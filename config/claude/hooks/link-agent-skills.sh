#!/usr/bin/env bash
# Links any new skills from ~/.agents/skills into ~/.claude/skills.
for d in ~/.agents/skills/*/; do
  name=$(basename "$d")
  [ "$name" = "code-review" ] && continue
  [ -e ~/.claude/skills/"$name" ] || ln -s "${d%/}" ~/.claude/skills/"$name"
done
exit 0

