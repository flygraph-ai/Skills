---
name: flygraph
description: Coordinate agent state through a local event-sourced ledger whose projected view is a typed, leased directed multigraph (flygraph 3.x CLI). Use when an agent records multi-kind nodes, typed edges, expiring claims, or event history in $CWD/.flygraph/.
license: MIT
compatibility: Requires the flygraph 3.x CLI on macOS, Linux, or Windows. Keep the store in $CWD/.flygraph/ or in an explicit --dir path on a local disk.
---

# flygraph

Preflight. Before the first write, run `flygraph --version`.
Version 0.2.0 prints plain text. Version 3.x prints JSON. Stop when the binary is not 3.x.
Run `flygraph status`. The default store is `$CWD/.flygraph/`; there is no parent search. `init` in a subdirectory creates a second store. In a subdirectory, pass `--dir PATH` (the project `.flygraph/`) to every command.

- Exit 0: the store is ready.
- Exit 3 `notFound`: the store is missing, or `detail` `headerOnly` means a log with a header and no genesis event. Run `flygraph init`.
- Exit 6 `torn` or `lockMissing`: if `hint` is `run flygraph init to repair the store` (with `--dir`: `run flygraph --dir 'PATH' init to repair the store`), run that command, then `flygraph status` with the same `--dir`. Stop on hint `the lock file is absent`.
- Stop on `badVersion`, exit 2 `legacyStore`, and every other failure, including `init` exit 6 and a failed following `status`.

Pass `--wait 1000` to concurrent `init` commands.

Retired values stay readable through `--as-of` and history, so a stored secret cannot be removed.

Flygraph is an append-only event log. The live view is a typed, leased directed multigraph folded from that log. The program has no daemon, query language, or built-in traversal.

## Mental model

- **Append-only log, serialized writers.** Every write appends an event under an exclusive lock. The 12 ops terminate and never erase or rewrite history. Multiple callers can share one store.
- **Express through the vocabulary.** Use `vocab add`, multi-kind nodes, typed edges, and expiring claims. Put a related id on an edge or a claim. Keep descriptive text in `--value`. Put `node ready` state in a kind.
- **Summary nodes.** Summarize a settled subgraph as a summary node linked to its inputs, then retire working nodes. `edge list` needs both endpoints live. Store the pre-retire sequence id on the summary node; use `edge list --src ID --as-of SEQ`. To keep live edges, tag settled nodes and filter with `--exclude-kind` or `--done-kind`.
- **Deterministic `--as-of` cuts.** `--as-of ID` reads the exact prefix state after event `ID` without mutating the log. Map a timestamp to an id with `event list`. Pass `--now MS` to evaluate lease expiry at that clock.

JSON is the default stdout. Errors are JSON on stderr. Run each command as one process. Read the JSON object and the exit code.

Read `flygraph --help` and `flygraph GROUP SUBCOMMAND --help` for flags. Read `docs/guide.md` for migration, topology examples, and the command reference.

## Permissions

Allow the `flygraph` command prefix. In Claude Code, allow `Bash(flygraph:*)`. A pipe such as `flygraph node list | jq` does not match that allow rule.

## Store

Install the `flygraph` 3.x binary from `https://github.com/flygraph-ai/flygraph/releases`. Put it on `PATH`. Keep `.flygraph/` out of version control.

```
flygraph status
flygraph init
flygraph status
flygraph --dir ./store init
```

`status` and `store` return the same metadata. A missing store is exit 3. A version 1 log is `badVersion`. A directory with `flygraph.db`, with or without `log`, is a legacy 0.x store: every command returns exit 2 `legacyStore`. Version 3 does not convert that store. The 0.2.0 and 1.x recipes are in `docs/guide.md`.

`init` writes `created`. `init` and each write command write `repairs`, also when a write fails after the store opens. `repairs[].kind` is `recreatedLock`, `truncatedTorn` (with `bytes`), or `completedGenesis`.

`--now MS` sets Unix milliseconds. `--wait MS` waits for the store lock. Without `--now`, claim observers use the `--as-of` checkpoint time. Write commands refuse `--as-of`.

## Vocabulary and nodes

Register every node kind and edge kind before use. `batch` writes many ops (see Batch and history).

```
flygraph vocab add task
flygraph vocab add depends
flygraph vocab add done
flygraph node create --key t1 --kind task --value write-spec
flygraph node create --key t2 --kind task --value review-spec
flygraph node list --kind task
flygraph node set-kind --key t1 --kind task --value write-spec-v2
flygraph node set-kind --key t2 --kind done
flygraph node unset-kind --key t2 --kind done
```

Each write except `init` and `batch` returns a log-assigned integer `id`. `--key KEY` names a node on these `node` commands: `create`, `get`, `list`, `set-kind`, `unset-kind`, `retire`, and `history`. `--kind KIND=VALUE` sets that kind value. Repeat `--kind` to write more than one kind. A value that starts with `--` needs `--value=--TEXT`. `--value-file PATH` and `--value-file -` keep a trailing newline. `--value TEXT` does not add a newline.

`node list --kind` keeps nodes with any of the given kinds. `--all-of` keeps nodes that have every named kind. `--exclude-kind` drops that kind and wins over `--kind`. `--value TEXT` matches exact kind text. `--value-kind KIND` limits that match to one kind.

## Edges

```
flygraph edge record --src-key t1 --dst-key t2 depends
```

`edge record SRC DST KIND` records a typed edge. The `src` node depends on the `dst` node when that kind is a blocker. `--src-key KEY` and `--dst-key KEY` name endpoints. A second live edge with the same `src`, `dst`, and kind is `edgeExists`. `edge list` and `edge get` write integer `src`/`dst` and `srcKey`/`dstKey`.

## Ready work

Bare `node ready` treats every active edge kind as a blocker. With more than one edge kind, always pass `--depends-on KIND`.

`--done-kind KIND` lets a live `dst` with that kind unblock dependants and drops nodes that carry that kind from the ready list.

```
flygraph node ready --depends-on depends
```

An active edge blocks `src` when `--depends-on` is empty or contains that edge kind, `dst` is live, and `dst` has no `--done-kind`. `node unclaimed` returns live nodes with no active claim and does not inspect edges. `--strict` fails when a filter kind is unknown. Without `--strict`, an unknown filter kind keeps exit 0 and JSON appends `unknownKinds`.

## Claims

```
flygraph claim acquire --node-key t1 agent-a --ttl-ms 60000
flygraph claim list --node-key t1
```

`claim acquire` and `claim transfer` need exactly one of `--expires-at MS` or `--ttl-ms MS`. `--node-key KEY` names the node. `claim transfer` retires the old claim and writes a new claim id. `claim get` writes `leased`, `expired`, or `retired`. `node retire` drops that node's leases from `claim list`. `--as-of` before the retire still lists them. `claim get` still returns the stored row.

Complete leased work in this order: `claim list`, `claim retire CLAIM`, then `node set-kind` with the done kind, or `node retire` when the node must leave the live set.

## Batch and history

```
flygraph event list --tail 10
flygraph --as-of 2 node list
flygraph batch <<'JSON'
[{"op":"addKind","kind":"note"}]
JSON
```

`event list --after ID` returns only the events after `ID`.

`batch` reads a JSON array or one JSON object per line on stdin. Each object needs `"op"` and that op's fields. A batch op can name a node with `node`, `nodeKey`, or `nodeOp`, and an edge endpoint with `src` / `srcKey` / `srcOp` and `dst` / `dstKey` / `dstOp`. `nodeOp`, `srcOp`, and `dstOp` are 0-based indexes of an earlier op in the same batch. A rejected op leaves the whole batch unwritten. Repeating a successful `addKind` batch exits 5 `kindExists`. `--expect-last-id N` refuses the batch when the last event id is not `N`. `batch --replay` writes each op at that op's `time`. Create the target store with `--now` equal to the source genesis time before `batch --replay`.

| CLI command | `op` | Fields |
|---|---|---|
| `vocab add` | `addKind` | `kind` |
| `vocab retire` | `retireKind` | `kind` |
| `node create` | `createNode` | `key`, `kind`, `value` |
| `node set-kind` | `setNodeKind` | `node` or `nodeKey` or `nodeOp`, `kind`, `value` |
| `node unset-kind` | `unsetNodeKind` | `node` or `nodeKey` or `nodeOp`, `kind` |
| `node retire` | `retireNode` | `node` or `nodeKey` or `nodeOp` |
| `edge record` | `createEdge` | `src` or `srcKey` or `srcOp`, `dst` or `dstKey` or `dstOp`, `kind` |
| `edge label` | `labelEdge` | `edge`, `kind` |
| `edge retire` | `retireEdge` | `edge` |
| `claim acquire` | `acquireClaim` | `node` or `nodeKey` or `nodeOp`, `holder`, `expiresAt` |
| `claim transfer` | `transferClaim` | `claim`, `holder`, `expiresAt` |
| `claim retire` | `retireClaim` | `claim` |

## Exit codes

| Code | Meaning |
|---|---|
| 0 | The command succeeds. |
| 2 | Arguments or batch input are invalid, or the store is legacy. |
| 3 | The store, a header-only log, or the id is not found. |
| 4 | A conflict occurs. |
| 5 | An invariant fails. |
| 6 | A storage fault occurs: a torn tail on a read or header-only write, or no `lock` on a read. |

Match `category` or `exit`. On exit 3, an id lookup writes `kind` as `store`, `node`, `edge`, `claim`, `event`, or `key`. `kind` is an entity type, not a vocabulary kind name. `flygraph entity ID` writes that type.

Kind-name write rejects (`kindInactive`, `kindUnknown`, `kindAlreadyRetired`, `kindWasRetired`, `kindExists`, `nodeKindNotPresent`) write `kindName`. `message` adds that name (`kindInactive status`). Key-name write rejects (`keyExists`, `keyWasRetired`) write `key`. `message` adds that key (`keyExists t/1`).

## Agent workflow

Run the preflight. Then use the 12 ops as the work requires: `vocab add`, `node create --key`, `edge record`, `node ready --depends-on KIND`, `claim acquire`, `node set-kind`, `claim retire`, and `--as-of` or `event list`. Pass `--wait MS` when another writer may hold the lock.
