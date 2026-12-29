# flygraph-ai/skills

Agent skills for Flygraph.

## Skills

- `skills/flygraph/SKILL.md`: CLI skill for `flygraph` 2.x.
- `skills/flygraph-research/SKILL.md`: research starter vocabulary. Requires `skills/flygraph/SKILL.md`.

## Install

Claude Code:

```
/plugin marketplace add flygraph-ai/skills
/plugin install flygraph@flygraph
/plugin install flygraph-research@flygraph
```

Pi:

```
pi install git:github.com/flygraph-ai/skills
```

Codex and other Agent Skills hosts:

```
npx skills add flygraph-ai/skills --skill flygraph
npx skills add flygraph-ai/skills --skill flygraph-research
```
