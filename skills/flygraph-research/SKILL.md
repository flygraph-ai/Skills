---
name: flygraph-research
description: Suggested node kinds and edge kinds for research notes in a flygraph 2.x store. Use with the flygraph skill when the work is research, and an agent records findings and the sources that those findings cite. Do not use for work that only tracks tasks, items, or their state.
license: MIT
compatibility: Requires the flygraph skill and the flygraph 2.x CLI on macOS, Linux, or Windows. Keep the store in $CWD/.flygraph/ or in an explicit --dir path on a local disk.
---

# flygraph-research

This skill requires the `flygraph` skill. Read the `flygraph` skill for the commands, the claims, `batch`, the exit codes, and the `node ready` rules.

## When to use these kinds

Use these kinds when the work is to answer a question from sources and to record which sources each finding cites. For other work, do not add these kinds. Choose kinds that name the items and the relations in that work. If a store holds research and other work, use these kinds only for the research.

Do not create a finding that repeats a fact that another node already holds. Keep that fact on its own node.

## Vocabulary

Flygraph defines none of the kinds below. You can rename or skip any of them. Before you add a kind, run `flygraph vocab list`, and reuse a listed kind that has the meaning that you need. `vocab add` of an active kind fails with `kindExists`. `vocab add` of a retired kind fails with `kindWasRetired`. Add only the kinds that the work needs.

- **`finding` (node kind).** A statement that the research records. Keep the statement text in the kind value.
- **`source` (node kind).** An item that a finding cites, such as a document, a log, or an observation. Keep the source text in the kind value.
- **`cites` (edge kind).** Record a `cites` edge only from a finding node to a source node. Flygraph does not enforce this rule. For a link between other nodes, use an edge kind that names that relation. The `cites` edge records that the finding cites the source. The edge does not record agreement. A source that contradicts the finding is still a source that the finding cites, so the same edge links it.

Do not use `claim` as a node kind. In Flygraph, a claim is a lease.

## Example

This example runs in an empty store. It links one finding to one source that supports the finding and to one source that contradicts the finding.

```
flygraph init
flygraph vocab list
flygraph vocab add finding
flygraph vocab add source
flygraph vocab add cites
flygraph node create --key f1 --kind finding --value "Log replay is deterministic"
flygraph node create --key s1 --kind source --value "Replay test log, 2026-12-20"
flygraph node create --key s2 --kind source --value "Counterexample: replay order differs"
flygraph edge record --src-key f1 --dst-key s1 cites
flygraph edge record --src-key f1 --dst-key s2 cites
flygraph edge list --src-key f1
```

`edge list --src-key f1` lists the two `cites` edges from `f1`, one to `s1` and one to `s2`. `edge list --kind cites --dst-key s2` lists the edges from the findings that cite `s2`.

## Ready list

Bare `node ready` treats every active outgoing edge as a blocker. A finding with a live `cites` edge to a live source is not in the bare `node ready` list. The `flygraph` skill gives the `--depends-on` rule for `node ready`.
