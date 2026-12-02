# Structured run journal

The Coding Harness can write a local, metadata-only JSONL event journal for a
run. It is disabled by default.

Enable it explicitly in the workspace configuration:

```json
{
  "agent": {
    "max_steps": 12,
    "max_context_chars": 24000,
    "structured_logs": true
  }
}
```

After an approved runtime is activated, records are written to:

`<workspace>/.icarus_data/harness-runs/<run_id>.jsonl`

The journal records a schema version, run ID, monotonic sequence number, UTC
timestamp, fixed event name, step number, and (for tool events) the registered
tool name and a bounded outcome value.

It does **not** record task text, model messages, tool arguments, tool outputs,
source snippets, file paths, environment variables, endpoint URLs, or
credentials. The event vocabulary is allowlisted; callers cannot attach
arbitrary metadata.

## Storage guarantees

- POSIX directory-descriptor access with `O_NOFOLLOW`; symlinked metadata,
  run directories, and log files are rejected.
- `.icarus_data/harness-runs` is created with mode `0700`; log files use `0600`.
- Existing directories/files with unsafe permissions, non-regular files, or
  multiple hard links are rejected.
- Each record is appended under an exclusive file lock and synced.
- Each run log is limited to 256 KiB and 1,000 events.
- The journal is local to the selected workspace; no network request is made.
- If secure storage is unavailable, the journal is disabled for that run. A
  journal failure is non-fatal and does not change tool approval or task status.

This is an observability journal, not a conversation transcript, audit-proof
tamper-resistant ledger, or resumable session. It does not store enough state
to replay or resume model/tool execution. The runtime kill switch remains
independent and is not changed by enabling logging.

The journal is opt-in because even event metadata can reveal that a tool or
project workflow was used. Treat the workspace's `.icarus_data` directory as
private local state.

In the ICARUS repository, the root `.gitignore` excludes `.icarus_data/`,
so journal files do not appear as untracked source changes. Other workspaces
should add `.icarus_data/` to their ignore rules if they use Git.
