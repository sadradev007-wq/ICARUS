# Roadmap

## Phase 0 — reliable seed (included)
- Workspace-contained file tools and traversal protection
- OpenAI-compatible local/remote model adapter
- Bounded tool loop
- Approval-gated writes and allowlisted commands
- Git status/diff and project memory
- Standard-library tests

## Phase 1 — engineering safety
- [x] Unified diff proposal/apply with per-hunk approval and stale-source detection
- [x] Git checkpoints and path-scoped, per-path approved rollback
- [x] Read-only test and dependency-ecosystem discovery (Python, JS/TS with pnpm, Rust, Go, Java, .NET, PHP, Ruby, Dart, Swift, C/C++, Elixir, Haskell, R)
- [x] Separate read-only reviewer pass required after mutations
- [x] Privacy-bounded task-run JSON capture for local curation
- [x] Task Companion active-task launch bridge
- [x] Opt-in execution-result event handoff and explicit TaskStore apply gate
- [x] Opt-in privacy-bounded structured run event journal (metadata only; no prompts, arguments, outputs, paths, or credentials)
- [ ] Resumable sessions with crash-safe pending-tool recovery
- Secret redaction and binary/size guards

## Phase 2 — coding intelligence
- [x] Initial repository map and local dependency graph (static Python and relative JavaScript/TypeScript imports)
- [x] Lexical context retrieval with bounded snippets and approximate token budgeting
- [x] Static Go module-local import and Rust out-of-line module/use edges
- [x] Opt-in bounded semantic reranking through a configured OpenAI-compatible embedding endpoint (query embeddings per request)
- [x] Opt-in persistent incremental semantic vector cache (bounded local index; no source text persisted)
- [ ] Broader language-aware dependency analysis
- Explicit plans and acceptance criteria
- Bounded diagnosis/repair cycle

## Phase 3 — multi-agent
- Planner, implementer, tester, reviewer roles
- Shared artifact protocol and isolated worktrees
- Delegation budgets and conflict resolution

## Phase 4 — ICARUS integration
- [x] Task Companion UI: pending event inbox with approve/reject controls
- [ ] Task Companion execution-state callback in the main dashboard
- [ ] Harness UI and priority queue
- [ ] Local model profiles for constrained hardware
- [ ] Offline-first docs and model management

Early non-goals: claims of consciousness, unrestricted shell access, automatic remote pushes, or unsupervised self-modification.
