# ICARUS Coding Harness

An original, approval-first coding-agent runtime developed alongside 119 pinned reference repositories in ../sample. Relevant projects are consulted selectively for each feature; ICARUS is an integration layer, not a fork of any single project.

## Current execution state

> **Agent quarantine (current default):** the Coding Harness agent runtime is disabled by a code-level kill switch. `icarus-harness run` stops before any model request, tool description/dispatch, workspace mutation, Task Companion feedback, or training-data capture. Read-only commands such as `inspect` and `status` remain available. The gate lives in `icarus_harness/agent_gate.py`; workspace config and environment variables cannot re-enable it. Re-activation is reserved for an explicit change in the next architecture phase.

## Features
- OpenAI-compatible model endpoint, including local model servers.
- Bounded agent/tool loop with typed tool schemas.
- Workspace-contained file listing, reading, writing, and text search.
- Unified diff patch proposals with source-version checks and per-hunk approval.
- Local Git checkpoints stored in private refs; path-scoped rollback with per-path approval.
- Read-only test and dependency-ecosystem discovery across Python, JavaScript/TypeScript, Rust, Go, Java, .NET, PHP, Ruby, Dart/Flutter, Swift, C/C++, Elixir, Haskell, and R. pnpm is the default JavaScript package manager.
- Bounded source-read-only context retrieval with static Python, relative JS/TS, Go module-local, and basic Rust dependency edges; optional hybrid semantic reranking plus a private incremental vector cache (both disabled by default).
- Separate, read-only model review of changed files, with a runtime gate requiring a fresh review after mutations.
- Privacy-bounded JSON task-run capture in the repository's Local LLM/Train Data/tasks/ directory; one record per run.
- Task Companion launch bridge plus opt-in execution feedback events.
- Allowlisted test/build commands; writes and commands require approval by default.
- Git status/diff inspection and workspace-local project memory.
- Python standard library only; Python 3.11+.

## Quick start
    python -m venv .venv
    source .venv/bin/activate
    pip install -e .
    icarus-harness init --workspace .

Set environment:
    export ICARUS_BASE_URL=http://localhost:11434/v1
    export ICARUS_MODEL=qwen2.5-coder:7b
    export ICARUS_API_KEY=local

Run a direct task:
    icarus-harness run "Inspect the project and fix the parser bug" --workspace .

Run an active Task Companion task:
    icarus-harness run --workspace /path/to/project --task-store ~/.local/share/icarus/tasks.json --task-id T-0123456789ab

The bridge reads the icarus.tasks.v1 store and accepts only one active task. Each runtime invocation creates a stable 32-character run_id; Task Companion launches also carry the selected task_id into the Local LLM record and the optional feedback event. The CLI prints both IDs so records can be correlated without storing source files or tool payloads. After a completed or step-limited run, the CLI asks before writing a separate result suggestion to tasks.json.events/E-*.json. Event summaries pass through the same common-credential redaction helper as Local LLM task records. The selected task-store path is resolved to its canonical location first, so legitimate symlinked parent paths work consistently with TaskStore reads. The adjacent .events directory itself must be a real directory and is opened with no-follow flags; event files are size-bounded and malformed records are skipped without blocking the inbox. File creation, atomic rename, cleanup, and sync use the pinned directory descriptor. Unsupported platforms fail closed for event capture without failing the coding run. This event does not modify the task. The Task Companion dashboard exposes pending suggestions with TaskStore.pending_execution_events() and provides explicit accept/reject actions. Accepting calls TaskStore.apply_execution_event(event, user_approved=True) after the CSRF-protected form submission. The store records handled event IDs, preventing replay. A stale event for a task that is no longer active is rejected.

## Read-only model diagnostics

Check the configured OpenAI-compatible endpoint without enabling the agent runtime:

    icarus-harness doctor --workspace .

The command validates the model URL, configured model name, timeout, and API-key environment-variable setting, then performs only `GET <base_url>/models`. It reports whether the configured model ID is present. JSON output follows `schemas/harness-doctor.v1.schema.json`; exit code is 0 for `ok` or `warning`, and 2 for `error`.

It never prints API-key values, follows endpoint redirects, sends Chat Completions requests, writes task-run records, or changes the workspace. It refuses non-loopback plain-HTTP endpoints rather than sending authorization in cleartext; use HTTPS for remote model servers. The report shows only the endpoint origin, not the configured URL path. A missing model ID is a warning because some compatible servers expose partial model lists. Chat Completions response compatibility and actual inference remain unverified until a separately approved runtime smoke test; the agent kill switch remains closed.

## Four-route provider health

Check the four Personal Companion routes from its local provider configuration:

    icarus-harness doctor --providers-config "Harness/Tools/Personal Companion/config/providers.local.json" \
      --output ~/.local/share/icarus/provider-health.json

The command validates the complete four-route configuration and its safety invariants, then checks only enabled routes with bounded `GET /models` requests. Disabled routes are reported as skipped and are never contacted. API routes require their configured environment-variable credential; local routes use their configured key variable or the existing ICARUS_API_KEY/local fallback. The aggregate JSON report follows `schemas/provider-health.v1.schema.json`.

The default provider health check does not send Chat Completions requests, instantiate AgentRuntime, change provider settings, create Task Companion events, or write Local LLM task records. It refuses non-loopback plain HTTP and never includes credential values or configured URL paths in the report. A healthy model-list response does not prove inference compatibility.

## Local LLM task data
Every completed or step-limited harness run creates a JSON record under Local LLM/Train Data/tasks/. Schema 1.1.0 records contain a stable run_id and, for Task Companion launches, the task_id. The same run_id is copied to the optional execution-feedback event; record_id remains the unique ID for the individual JSON file. Legacy 1.0.0 task summaries remain supported, including their existing bounded CI/review metadata and both privacy-policy variants. New 1.1.0 records contain a redacted task prompt, final summary, status, step count, tool names, and test/review indicators; file contents, tool arguments, raw tool output, raw model messages, and environment variables are excluded. A compact privacy-policy variant exists in one historical 1.0.0 record and does not explicitly carry a raw-tool-output flag, so historical records still require human curation. Capture is enabled by default; set ICARUS_TRAINING_DATA=0 to disable it. The writer validates each payload against the supported record contract before opening the output directory. CI also validates every checked-in task JSON file to catch historical schema drift. Records require human curation before being used as training examples. See Local LLM/README.md.

On POSIX systems, the writer opens each directory component with no-follow flags and creates/renames files relative to the pinned directory descriptor. This prevents a path swap from redirecting a record write through a symlink. Capture fails closed on platforms without POSIX directory-descriptor support; a telemetry failure does not fail the coding run.

## Package ecosystems and test discovery
The discover_tests tool reports detected dependency manifests, lockfiles, package managers, candidate install commands, test commands, and likely related test files. JavaScript/TypeScript uses pnpm rather than npm. Discovery is read-only: it does not install packages, contact registries, or execute test commands. The catalog describes package ecosystems; it does not vendor or bundle every third-party library.

## Checkpoint workflow
The agent calls create_checkpoint before a risky task. Checkpoints refuse untracked files and unresolved index conflicts, and they do not change the working tree. The returned ID can later be passed to rollback_checkpoint. Rollback refuses if HEAD has moved, asks approval for each captured path, and restores only approved paths. Checkpoints remain local; they are not backups on GitHub.

## Patch workflow
The agent calls propose_patch with an existing workspace-relative path and complete proposed UTF-8 content. This returns a unified diff and patch ID without writing. It then calls apply_patch; ICARUS verifies the source has not changed and asks for approval for each changed hunk.

## Independent review workflow
After a mutating tool or command, the runtime requires a successful review_changes pass before accepting a final response. The reviewer receives a bounded Git diff and reviewable untracked text files, but has no tools and cannot edit files or run commands. It returns structured findings and explicitly reports that it did not run tests. Any subsequent mutation invalidates the previous review.

## Safety
The agent only sees files inside the selected workspace. File writes require interactive approval by default. Commands must match configured allowlist prefixes and require approval by default. There is no unrestricted shell tool, automatic commit, or automatic push. Review Git diff and test output before accepting changes.

## Development
    python -m unittest discover -s tests -v

See docs/ARCHITECTURE.md, docs/PROVIDER_HEALTH.md, and docs/ROADMAP.md.


## Local integration verification
The integration test starts a deterministic OpenAI-compatible HTTP fixture on loopback and exercises the real urllib client, AgentRuntime, TaskDatasetWriter, and Task Companion event writer in one bounded run. It verifies that task_id and run_id match across the task-run JSON and feedback event. This is a transport and contract integration test; it does not claim that a real model or Ollama weights were executed. The Task Companion consumer separately enforces one decision per run_id, including dismissal, while legacy events without run_id remain supported.


If stdin reaches EOF or raises an input error at the optional Task Companion feedback prompt, ICARUS treats that prompt as a decline, does not write an event, and still prints the completed run's JSON result and exit status.

## Optional semantic context retrieval

Semantic reranking is disabled by default. To enable it, add an `embeddings`
section to `.icarus/config.json` and configure a trusted OpenAI-compatible
`/embeddings` endpoint. The example configuration uses a loopback endpoint:

```json
{
  "embeddings": {
    "enabled": true,
    "base_url": "http://localhost:11434/v1",
    "model": "nomic-embed-text",
    "api_key_env": "ICARUS_API_KEY",
    "timeout_seconds": 30,
    "allow_remote": false,
    "cache_enabled": false
  }
}
```

The endpoint must provide an embeddings model separately from the chat model.
The harness sends the query and up to 48 redacted file documents per retrieval;
each document is capped at 8,000 characters. When the repository is larger,
candidate selection is bounded and may not include every file. Semantic failures
fall back to lexical retrieval.

Document-vector persistence is a separate opt-in: set `cache_enabled=true`.
The local cache under `.icarus/context-index.json` stores only workspace-relative
paths, hashes of redacted documents, a hash of endpoint/model identity, and
vectors; it does not store source text, queries, or credentials. It is bounded
to 512 entries and 8 MiB, uses atomic no-follow writes with mode 0600, and
re-embeds changed documents. Query embeddings are still computed on each call.
This is a candidate cache, not a full-repository vector database.

Remote endpoints are refused unless `allow_remote` is explicitly set to
`true`; remote HTTP is always refused, and remote HTTPS requires an API key
from the configured environment variable. Configure only an endpoint you trust:
source text, after heuristic secret redaction, is sent to that endpoint. The
redactor is not a complete secret scanner. No embedding endpoint is contacted
when semantic retrieval is disabled.

### Semantic cache source freshness

Semantic retrieval reports whether its current bounded candidate documents are
fresh, stale, partially cached, or not yet indexed. The comparison uses the same
redacted semantic-document digest as vector reuse and exposes counts only—never
paths, hashes, vectors, or source text. It is read-only and does not contact the
embedding endpoint. The 48-document candidate cap means this diagnostic does
not infer that cache entries outside the current query's candidate set are deleted.
The freshness result is captured before any cache write in that retrieval; stale candidates may be refreshed during the same call.

### Saving provider-doctor reports

Both `icarus-harness doctor --workspace .` and the four-route
`--providers-config` form accept `--output PATH`. The JSON report is still
printed to stdout and is also saved atomically to the requested path. The
parent directory must already exist. The destination file is created with
mode `0600` on POSIX systems; a failed serialization or write leaves an
existing report untouched. The command refuses to overwrite the input
provider or workspace configuration. A valid diagnostic report with
`status: "error"` is still saved before the command exits with code 2.


### Explicit local inference probe

For a four-route report only, `--probe-local-inference` opts in to one bounded, tool-free Chat Completions request for each enabled local route. The model must first appear in `GET /models`, and the Chat Completions host must be loopback (`localhost` or a loopback IP). API and disabled routes are never probed; redirects are not followed and response bodies are capped at 1 MiB. Combine the flag with `--output PATH` to atomically save the v2 report. Task Companion reads the report and exposes only probe status and freshness, never the response text or credentials. This is a diagnostic smoke test, not AgentRuntime activation or a task-run record.

## Semantic embedding diagnostics

The optional semantic embedding provider is configured in .icarus/config.json
and remains disabled by default. To explicitly test it:

    icarus-harness doctor --workspace . --probe-embeddings \
      --output ~/.local/share/icarus/embedding-health.json

If enabled, this sends one fixed synthetic input to the configured
OpenAI-compatible /embeddings endpoint. Remote HTTPS is permitted only when
allow_remote=true and the configured environment credential is present.
The report stores the probe outcome and vector dimension count only; it does
not store the input, vector, endpoint, model name, credentials, or response.
The semantic cache is not read or written by this diagnostic and is reported
as configured-but-not-checked when enabled.

This is a diagnostic, not an AgentRuntime task. It does not create a JSON file
under Local LLM/Train Data/tasks/ or an Action Journal event. The agent
runtime kill switch remains closed.


## Read-only semantic cache integrity probe

The semantic embedding doctor can inspect the local vector cache independently
of an embedding endpoint request:

```bash
# Cache-only: reads the existing local index and makes no network request.
icarus-harness doctor --workspace /path/to/ICARUS --probe-semantic-cache \
  --output ~/.local/share/icarus/embedding-health.json

# Optional combined check: also sends one synthetic embedding request.
icarus-harness doctor --workspace /path/to/ICARUS --probe-embeddings \
  --probe-semantic-cache --output ~/.local/share/icarus/embedding-health.json
```

`--probe-semantic-cache` is independently opt-in. By itself, it derives the
credential-free provider identity from local configuration and inspects only
the existing cache; it does not require an API-key environment variable or
send a network request. `--probe-embeddings` is a separate opt-in. Combining
both flags performs both checks. In cache-only mode `probe_status` is
`skipped`, so the aggregate report remains `warning` even when the cache is
structurally valid: embedding connectivity was not tested.

Cache inspection opens the existing `.icarus/context-index.json` through
no-follow directory/file descriptors, validates its bounded envelope and all
entries, and does not create the cache directory or lock file. Atomic cache
replacement means the reader sees one complete old or new index without
taking the writer lock.

Report v2 distinguishes `not_initialized`, `empty`, `valid`, `invalid`,
`unavailable`, and `provider_mismatch`. Only entry count, vector dimension
count, and index byte size are exposed. Paths, hashes, vectors, source text,
provider identity, endpoint, model name, credentials, and raw errors remain
private. `valid` confirms structural consistency only; it does not verify
semantic quality or compare cached digests with current workspace files.

The diagnostic never invokes AgentRuntime, TaskDatasetWriter, Action Journal,
or the Task Companion mutation paths. It is not a task-run record or training
example.

## Unified Task Companion v3 snapshot input

The `--task-store` input also accepts an exported read-only snapshot from the
unified ICARUS Task API (`icarus.task-api.v1` or `icarus.task-api.v2`). For
example, while the ICARUS server is running locally:

```bash
curl --fail --silent --show-error http://127.0.0.1:8000/api/v2/tasks \
  --output /tmp/icarus-task-api-v2.json
icarus-harness run --workspace /path/to/project \
  --task-store /tmp/icarus-task-api-v2.json --task-id T-0123456789ab
```

The snapshot is a point-in-time, read-only list of active tasks. It can supply
the task prompt and correlation ID to a Coding Harness run, but it is not a
live database connection. The legacy `icarus.tasks.v1` file remains supported.

File-based `.events` feedback is intentionally limited to the legacy store.
The unified v1/v2 API snapshot is not modified and does not receive an adjacent
event file. The native event endpoint stores pending suggestions in SQLite;
the CLI can submit to it only when explicitly requested and approved.
The Coding Harness runtime kill switch remains closed by default.


## Authenticated ingestion into the unified ICARUS Task Engine

The unified Agent OS accepts the existing
`icarus.execution-event.v1` envelope at
`POST /api/tasks/{task_id}/execution-events`. The request must include the
same `task_id` as the path, a stable `run_id`, a unique `event_id`, a
timezone-aware `created_at`, and a status pair consistent with the run.

Enable this passive endpoint on the ICARUS server by setting
`ICARUS_HARNESS_EVENT_TOKEN` to a random secret of at least 32 characters.
Send it as an `Authorization: Bearer ...` header. If the variable is missing
or too short, ingestion fails closed with HTTP 503; a missing or incorrect
token receives HTTP 401. The token is read from the environment for each
request and is never stored in the database or included in responses.

Accepted events are redacted and stored as pending suggestions in SQLite.
Retries with the same `run_id` and task are idempotent; reusing a run ID for
another task or result is rejected. The endpoint never changes task status,
runs an agent, or writes a task-run JSON file. Pending suggestions appear in
`GET /api/v2/tasks` and still require a separate explicit Task Companion
approval. Important quarantine limitation: the current code-level gate in
`icarus_harness/agent_gate.py` is `AGENTS_ENABLED = False`. Therefore
`icarus-harness run` currently stops before AgentRuntime, model requests,
tool execution, task-run capture, or feedback submission. The client and CLI
submission path are implemented and covered by deterministic tests, but the
end-to-end command below is not operational until a separately approved
architecture change re-enables the agent runtime. Do not treat this example
as permission to open that gate.

When the runtime is explicitly re-enabled in a future approved phase, the
opt-in CLI submission will use the ICARUS server URL and bearer secret:

```bash
export ICARUS_TASK_API_URL="https://icarus.example"
export ICARUS_HARNESS_EVENT_TOKEN="<at-least-32-character-random-secret>"
icarus-harness run --workspace /path/to/project \
  --task-store /tmp/icarus-task-api-v2.json --task-id T-0123456789ab \
  --submit-task-event
```

The CLI asks for explicit approval before sending. Remote URLs must use HTTPS;
plain HTTP is accepted only for localhost/loopback development. Redirects are
not followed, so the bearer token cannot be forwarded to another host. The
client sends a bounded, redacted summary and stable runtime `run_id`; the
server response is checked before the CLI reports acceptance. An idempotent
retry may return the original event ID for the same run. Submission creates
only a pending suggestion; a separate Task Companion decision is still
required to change task status. Without `--submit-task-event`, API snapshots
remain read-only and no network request is made.
