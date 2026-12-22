# ICARUS Local LLM training data

This directory contains operational records that may later be curated into training datasets. A JSON record is not automatically a training example.

## Existing records

- `tasks/`: one privacy-bounded JSON record per Coding Harness run.
- Task Companion execution events: immutable suggestions in the adjacent `tasks.json.events/` directory, applied only after explicit user confirmation.
- `events/YYYY/MM/`: one immutable JSON file per meaningful Personal Companion action, as defined by `schemas/action-event.schema.json`.

## Action journal rules

Record user requests, assistant decisions (short summaries only), tool lifecycle, approvals, mutations, task/calendar changes, provider selection, failures, checkpoint/rollback, and completed responses. Each event has a unique ID and may share conversation/task/run IDs for correlation.

Never store secrets, credentials, raw environment variables, raw file contents, raw tool arguments, or hidden chain-of-thought. Use bounded redacted summaries and optional SHA-256 content hashes. Write atomically with restrictive permissions and do not mutate existing event files.

## Task Companion history projection

Task Companion may be configured with this directory as an optional read-only source. Its versioned `/api/v5/tasks` response retains the v3 run-history projection and adds a unified timeline with Action Journal metadata when that second source is explicitly configured. Timeline records are correlated by exact `task_id`, ordered newest first, and limited to five run records plus ten action events per task. Shared `run_id` / `proposal_id` values are correlation hints only; ordering does not claim causality. It does not expose task text, summaries, tool names, file paths, file contents, tool arguments, raw output, credentials, or environment values. The reader rejects symlinked path components, symlink files, non-regular files, malformed records, and records larger than 1 MiB. It never mutates a task record or TaskStore state. The Coding Harness validator remains the canonical full-record contract; this is a separate read-only UI projection.

## Curation

Before training, a separate human-reviewed pipeline must validate schemas, redact, deduplicate, classify outcomes, remove private material, and explicitly approve selected records. Failed, denied, and rejected actions may be useful for diagnostics but must not silently become positive training examples.

Capture can be disabled by the user. Export and deletion controls are part of the Personal Companion delivery plan.

## Proposal and approval correlation

Personal Companion AI proposal and decision events share a server-issued `proposal_id` (`P-` plus 32 lowercase hexadecimal characters). The ID is held in a short-lived in-memory approval registry for 15 minutes and is consumed by the first approval or rejection. The action-event schema permits this optional field so the Local LLM activity journal can join the original proposal to the user decision without storing the task text, raw prompt, or model messages. This action journal is separate from the Coding Harness one-record-per-run dataset; legacy Coding Harness agents remain quarantined.


## Retrieval diagnostics are not task records

Semantic-cache source-freshness summaries are ephemeral Context Engine
diagnostics, not Coding Harness runs, Action Journal events, or training
examples. They must never be copied into `tasks/` or `events/`. Only the
versioned `TaskDatasetWriter` creates one task JSON file for an actual
completed or step-limited AgentRuntime run; diagnostic commands and retrieval
metadata do not create dataset records.
The freshness counts are a pre-write snapshot from the same cache read used for vector reuse; a stale item may be refreshed during that retrieval.

## Task record contracts

`schemas/task-run.schema.json` describes both supported record generations:

- `1.0.0` is retained for historical task summaries created before the runtime emitted stable `run_id` values. It accepts the two privacy-policy shapes already present in the repository and bounded audit metadata such as changed paths, CI workflow summaries, and static diff review.
- `1.1.0` is written by `TaskDatasetWriter` and requires a 32-character lowercase hexadecimal `run_id`. Task Companion launches also include `task_id`.

The Coding Harness validates each newly generated payload before opening the dataset directory or writing a file. Its standard-library validator rejects unknown fields, invalid status/review values, malformed correlation IDs, duplicate tool names, and any declared privacy flag that permits sensitive payloads. New 1.1.0 records use the explicit `redacted` policy and exclude raw prompts, file contents, tool arguments, and raw tool output. One historical 1.0.0 record uses a compact legacy policy that records raw-prompt, file-content, tool-argument, and secret exclusions but has no explicit raw-tool-output flag; it remains readable for audit and must still pass human curation. The Coding Harness CI validates every checked-in JSON file in `tasks/` so historical records cannot silently drift away from the supported contract.

A valid record is still only an operational history item. It is not automatically approved as a training example; the separate human curation process above remains mandatory.


## Unified Task Companion timeline

API v5 combines the safe run projection from tasks/ and the safe action projection from events/YYYY/MM/ into a read-only chronological view. It does not merge the underlying files, promote Action Journal telemetry into training examples, infer causal relationships, or change task/approval state. API v1-v4 remain available for compatibility.

## Operational diagnostics are not task-run records

Provider-health, semantic-embedding, and semantic-cache integrity reports are operational
diagnostics, not Coding Harness task records and not training examples.
Running icarus-harness doctor (including --probe-embeddings) does not run
AgentRuntime, does not call TaskDatasetWriter, and must not create a file
under tasks/. It also does not create Action Journal events.

The tasks/ directory remains one privacy-bounded JSON file per actual
completed Coding Harness run. New records are written only by the runtime's
TaskDatasetWriter, validated against the versioned task-run contract, and
remain subject to separate human curation before any training use. Do not
hand-copy provider reports, vectors, model responses, or synthetic health
probes into this dataset.


## Unified Harness event eligibility

The unified Task Engine accepts a Coding Harness execution suggestion only while its target task is active (inbox, next, in_progress, or waiting). A late result for a completed or archived task is rejected with a conflict response; ingestion must not reopen, complete, or otherwise mutate task state. This eligibility check is independent of the historical one-record-per-real-AgentRuntime-run dataset rule above.


## Execution retry payload consistency

A repeated Harness `run_id` is idempotent only when it refers to the same task and the same result contract, including the redacted bounded summary. Reusing a run ID with a changed task, outcome, proposed status, or summary is a conflict (HTTP 409); it must not be accepted as a successful retry. The original event remains the sole pending suggestion.

## Atomic active-task eligibility

The unified Task Engine checks task eligibility in the same SQLite INSERT statement that creates a pending execution event. This closes the gap between the initial task-status read and event insertion: if the task becomes completed or archived before the insert executes, no suggestion is created. A rejected late event is not a Coding Harness run record and must not be copied into `tasks/`.


## Execution event identifier collisions

The native ingestion API rejects reuse of an existing `event_id` for a different run or task with a conflict response. The original pending suggestion remains the only stored event; a collision is not treated as an idempotent retry. Idempotent retries are correlated by the original `run_id` and must match the original task and run outcome.


## Distinguishing the two Task Companion event workflows

This repository currently contains two separate suggestion workflows and they must not be conflated:

- The standalone Coding Harness dashboard workflow stores file-backed feedback under the selected TaskStore's adjacent `.events/` directory and applies decisions through that dashboard's CSRF-protected accept/reject handlers.
- The unified ICARUS Task API workflow stores native Harness suggestions in the ICARUS SQLite `execution_events` table and exposes a read-only projection through `GET /api/v2/tasks`. The current unified Planner UI is read-only; it does not call the standalone file-backed decision handlers. Unified SQLite approval/rejection remains unavailable until a dedicated atomic decision API is implemented.

The Local LLM `tasks/` JSON dataset remains independent of both workflows and contains only validated records written by `TaskDatasetWriter` for actual AgentRuntime runs. Neither suggestion workflow nor its approval decision creates a task-run training record.


## SQLite transaction boundary for unified decisions

The unified Task Engine uses IcarusDB.transaction() for multi-statement state changes that must commit or roll back together. The context acquires the database lock, starts BEGIN IMMEDIATE, and yields the underlying SQLite connection. Callers must execute every statement in that unit through the yielded connection; IcarusDB.execute() is explicitly rejected inside the block because that helper normally commits each call. Nested transactions are rejected. If SQLite rejects the final commit (for example, a deferred constraint violation), the helper rolls back before re-raising so the connection is reusable. This primitive is groundwork only: it does not add an execution-event approval endpoint or change pending-event behavior.


## DAG transition boundary for future unified decisions

DAG node completion is calculated by the pure `advance_dag_node_state()` helper before persistence. It returns a copied node snapshot and the aggregate completion flag without writing to SQLite, creating tasks, or exporting snapshots. Future atomic Task Companion decisions must keep persistence and any dependent task synchronization inside one transaction; the existing higher-level DAG synchronization path is not yet transaction-aware and must not be called from inside `IcarusDB.transaction()` until that boundary is refactored.

## Human decision audit fields for unified execution events

The SQLite `execution_events` table reserves nullable `decided_at` and
`decided_by` fields for an explicit Task Companion decision. Startup performs
an additive, idempotent migration for existing databases; historical pending
suggestions retain NULL decision metadata. These columns are audit metadata,
not proof of authorization. The decision endpoint must authenticate the actor,
enforce the pending-only transition, and write event/task/DAG changes in one
transaction before populating them. No task-run JSON or training example is
created by this schema migration.

## Pure DAG readiness transition

`refresh_dag_node_readiness()` is the side-effect-free dependency projection used by the Task Engine before it creates tasks for newly ready DAG nodes. It returns a copied node snapshot and candidate ready-node IDs. Completed nodes remain terminal; every other node is marked `ready` only when all declared `depends_on` entries are completed, otherwise it is marked `blocked`. Task creation and persistence remain separate side effects, so this extraction does not yet make DAG/task synchronization atomic.


## Malformed DAG dependency data

The pure DAG readiness projection fails closed when a non-completed node has
malformed `depends_on` data: the value must be a list of string node IDs,
and every referenced ID must exist among completed nodes. Null values,
strings, non-string list members, and unknown dependency IDs keep the node
blocked rather than raising an exception or making it eligible for Task
creation. Completed nodes remain terminal and are preserved. This validation
does not create a Coding Harness run record or a Local LLM training example.

## Transaction-aware task insertion

The unified Task Engine prepares task metadata (including taxonomy and policy
evaluation) before writing, then inserts the row through the SQLite connection
yielded by `IcarusDB.transaction()`. The insertion helper refuses a connection
that is not already in a transaction. Snapshot exports happen only after the
transaction commits. This is a reusable persistence boundary for future DAG
synchronization; the current DAG sync still performs its multiple task and
snapshot writes as separate operations and is not yet atomic as a whole.


## Transaction-scoped batch task insertion

The Task Engine exposes a connection-scoped batch insert helper for already
prepared task rows. It requires the caller's active SQLite transaction and
uses one executemany operation; it never commits or exports snapshots itself.
If any row violates a database constraint, the surrounding transaction must
roll back the entire batch. The single-row helper remains as a compatibility
wrapper. This prepares DAG synchronization to insert multiple newly-ready
tasks in one transaction, but the current DAG synchronization path has not
yet been migrated to the batch helper.


An empty batch is a valid no-op: the helper still requires an active
transaction, performs no SQL insert, and leaves commit/rollback ownership with
the caller. This makes callers' batch preparation logic safe when no DAG nodes
become newly ready; it does not imply that DAG synchronization itself is
already atomic.
