# ICARUS Local LLM Data Pipeline

This directory stores task-level records produced by the coding harness for later inspection, curation, evaluation, and (only after explicit quality review) model training.

## Layout
- Train Data/tasks/: one JSON record per harness task run.
- Train Data/schemas/: JSON Schema contracts for stored records.
- config/pipeline.json: local capture and retention policy.

The harness writes records beneath the selected workspace root. The default path is Local LLM/Train Data/tasks/.

## What is recorded
Each record contains the task prompt (with common credential patterns redacted), run status, final summary, step count, tool names, and verification/review indicators. It deliberately does not store file contents, patch contents, raw model messages, tool arguments, terminal output, API keys, or environment variables.

A task rerun creates a new uniquely named record; records are not silently overwritten. New schema 1.1.0 records include a stable run_id; Task Companion-launched runs also include task_id. The same run_id is included in the corresponding execution-feedback event, allowing the task record and event to be joined without storing raw tool output. Direct prompt runs omit task_id. Legacy schema 1.0.0 records remain valid.

## Training quality and privacy
A task record is an execution trace, not automatically a good training example. Failed, incomplete, unreviewed, or weakly verified runs must be curated before training. The pipeline does not train or fine-tune a model and does not upload data anywhere.

Do not place secrets or personal data in task prompts. Common credential formats are redacted as defense in depth, not as a complete secret scanner. Keep this directory local and review it before sharing or committing it.

## Disable capture
Set ICARUS_TRAINING_DATA=0 for a run to disable task record creation. The default is enabled.


## Cross-component verification
The Coding Harness test suite includes a loopback OpenAI-compatible HTTP fixture that exercises the real HTTP client, runtime, task-run writer, and feedback-event writer in one run. It verifies shared task_id/run_id values and confirms that the test API key is not written to the task record. The Task Companion consumer also treats a run_id as a one-time decision key for both acceptance and dismissal. The fixture is deterministic and does not claim to run an actual local model.

## Model endpoint diagnostics

The Coding Harness command `icarus-harness doctor` checks the configured OpenAI-compatible server with a bounded `GET /models` request. It does not create a task-run JSON record or an execution-feedback event. It never sends a chat-completion request; actual inference remains unavailable while the agent runtime is quarantined. See the Coding Harness report schema at `Harness/Coding(turng_Mirza)/icarus-coding-harness/schemas/harness-doctor.v1.schema.json`.

## Four-route provider health

The Coding Harness can inspect the Personal Companion `providers.local.json` file with `icarus-harness doctor --providers-config PATH`. The default check inspects enabled routes, skips disabled routes, and emits `provider-health.v1` without sending inference requests. The explicit `--probe-local-inference` option emits `provider-health.v2` and sends one bounded Chat Completions probe only to enabled local routes on loopback hosts. Neither mode creates files under `Train Data/tasks/` or `events/`; these are diagnostics, not task runs. API keys remain environment-only and are never copied into the report. See the Coding Harness provider health schema and docs for the exact checks.

## Semantic cache source freshness

The Coding Harness Context Engine may include a count-only
`semantic_cache.source_freshness` summary in retrieval metadata. It compares
the current bounded candidate documents with cached digests of the exact
redacted semantic representation used for embedding. This is operational
retrieval metadata only: it is not written as a task-run record or Action
Journal event, and it contains no paths, digests, vectors, source text, model
responses, endpoints, or credentials. The comparison is scoped to the current
candidate set (at most 48 files) and does not infer that unobserved cache
entries represent deleted source files.
The freshness summary is captured before any cache write in that retrieval; a stale candidate may be refreshed during the same call.

## Provider health report handoff

A provider-doctor report can be saved separately and displayed in Task Companion:

~~~bash
icarus-harness doctor --providers-config "Harness/Tools/Personal Companion/config/providers.local.json" \
  --output ~/.local/share/icarus/provider-health.json
icarus-tasks --provider-health-report ~/.local/share/icarus/provider-health.json
~~~

The report file is operational diagnostics, not a Coding Harness task record. It must not be placed in Train Data/tasks/ or treated as a training example. Task Companion reads only a sanitized route-status projection and never sends a new network request. Provider-health.v1 confirms configuration/model-list connectivity only. The explicit `--probe-local-inference` option produces provider-health.v2 after bounded loopback-only inference checks; Task Companion projects only probe status and freshness, not response text.


The `--output` option writes the diagnostic JSON atomically with restrictive
permissions (mode `0600` on POSIX). It does not create a task-run record.
Task Companion's `/api/v2/provider-health` projection reports whether the
saved file is fresh (within 24 hours), stale, or has unknown freshness. The
existing `/api/v1/provider-health` projection remains unchanged.

## Semantic embedding health handoff

The Coding Harness can explicitly test its separately configured semantic
embedding endpoint and save a privacy-bounded report:

~~~bash
icarus-harness doctor --workspace /path/to/ICARUS --probe-embeddings \
  --output ~/.local/share/icarus/embedding-health.json
icarus-tasks --semantic-health-report ~/.local/share/icarus/embedding-health.json
~~~

Task Companion reads the report only through GET /api/v1/semantic-health.
It shows the probe outcome, vector dimension count, report freshness, and
whether the semantic cache is configured. cache_status=not_checked is
intentional: the doctor does not read or write .icarus/context-index.json.
The report never contains embedding inputs, vectors, model names, endpoints,
credentials, or response bodies.

Embedding health reports are operational diagnostics, not harness task-run
records. They must not be copied into Train Data/tasks/ or treated as
training examples. The probe sends one fixed synthetic token only when the
operator explicitly enables --probe-embeddings; a disabled configuration
does not contact an endpoint.


## Semantic cache integrity diagnostics

The Coding Harness can opt in to a read-only integrity check of the local
semantic vector cache with `--probe-semantic-cache` alone. This cache-only
mode derives the provider identity from local configuration, requires no API
credential, and sends no network request. Adding `--probe-embeddings` is a
separate opt-in that also sends one synthetic embedding request. The resulting
`icarus.embedding-health.v2` report contains only the cache status, entry
count, vector dimension count, and bounded index byte size. In cache-only
mode `probe_status` is `skipped` and aggregate status is `warning`, because
embedding connectivity was not tested. The report never contains cache paths,
digests, vectors, source text, provider identity, model names, endpoints,
credentials, or response bodies.

Task Companion exposes this through `GET /api/v2/semantic-health` and
keeps `GET /api/v1/semantic-health` unchanged. The cache inspection does not
write to `.icarus/context-index.json` and does not create a task-run record.
A structurally valid cache is not proof of semantic retrieval quality.

## Unified Task Companion v3 snapshot bridge

The Coding Harness task bridge accepts exported read-only snapshots from
`GET /api/v1/tasks` and `GET /api/v2/tasks` in addition to the legacy
`icarus.tasks.v1` file. Save a snapshot locally, then pass it with
`icarus-harness run --task-store PATH --task-id ID`. The bridge validates the
versioned envelope and active task fields before constructing the bounded
prompt. The snapshot is never modified.

The unified ICARUS Agent OS now accepts the same
`icarus.execution-event.v1` envelope at
`POST /api/tasks/{task_id}/execution-events`. The endpoint requires the
server-side `ICARUS_HARNESS_EVENT_TOKEN` (at least 32 characters), validates
the task/run correlation, redacts the bounded summary, and stores an immutable
pending suggestion in SQLite. Repeated submissions for the same `run_id` and
task are idempotent. The event is exposed through `GET /api/v2/tasks`; it
does not change task status and still requires explicit user approval.

The Coding Harness CLI does not submit to this native endpoint yet. For
read-only API snapshots it continues to skip the legacy file writer and
reports the remaining client-side limitation; it never creates an orphan
`.events` directory or treats an API snapshot as writable. The endpoint
does not call AgentRuntime or TaskDatasetWriter and does not create a file
under `Train Data/tasks/`.


## Coding Harness → Task Companion native event bridge

The Coding Harness may submit a completed or step-limited run as a pending
`icarus.execution-event.v1` suggestion to the unified Task Engine. Submission
is opt-in (`icarus-harness run --submit-task-event`) and requires both
`ICARUS_TASK_API_URL` and `ICARUS_HARNESS_EVENT_TOKEN` in the Harness
process environment. The CLI asks for explicit approval before sending and
uses HTTPS for remote servers; loopback HTTP is permitted for local development.
The Task Engine stores the redacted suggestion in SQLite with run-level
idempotency. This transport does not create a Local LLM training record and
does not change Task status. The Task Companion user decision remains the
only approval path for applying the proposed status.
