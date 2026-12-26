# Durable workflow worker

**Design proposal · [#48](https://github.com/kbrock84/neoblood/issues/48) · [Agent workspace](agent-harness.md)**

A developer starts a change in Neoblood, shuts the laptop, then opens the same run from a CLI. Four reviewers have inspected the same candidate. One wants a decision. Answering it advances that run once. This requires the run owner and its artifacts to be on an always-on machine. A local install survives restarts and resumes when the machine returns.

**Recommendation.** Ship one installable service as an OCI image. Keep run state on a persistent volume. Give each code-writing attempt a disposable Linux VM with the selected agent and toolchain. Allow an explicit trusted-container profile for local fixtures. Defer Wasm until there is a bounded plugin to run.

![Clients connect to a persistent worker. Runners claim attempts and select a full VM, trusted container or managed provider.](durable-worker.svg)

[Edit the diagram in Braki](durable-worker.braki). The worker commands, APIs and profiles below are proposals. The existing attached demo remains available.

## Who owns a run?

| Owner | Does | Can disappear safely? |
| --- | --- | --- |
| Neoblood, CLI or another client | Preview the resolved plan, start, watch, answer, cancel, inspect evidence and accept edits | Yes, once it has saved its request key. |
| Braki driver | Compile the graph, choose ready steps, interpret typed answers, enforce joins, retries, review rounds and budget policy | Yes, between transitions. Persist its version and continuation with each transition. |
| Worker service | Authorize clients, store plans and decisions, commit transitions, reserve capacity and spend, lease ready attempts, wake timers, retain results | Restart from the database and artifact volume. One writer per run. |
| Runner | Poll for compatible work, provision a target, renew the lease, inspect, cancel, collect and destroy | Recover using an execution key and external receipt. Never assume a lost runner stopped its job. |
| Guest or hosted agent | Execute one approved attempt against immutable input and return bounded output | Treat local memory and scratch disk as disposable. A surviving session may be reattached by receipt. |

**Packaging.** Put the service, runner, protocol fixtures and guest bootstrap in a small independent worker project. Use one release with `serve` and `runner` modes. In local mode start both together for fake work and remote VM APIs. Keep privileged machine management in a separate trusted launcher. Other systems can use a single-task request without packaging Braki. Ship the Braki driver from Braki and its client integration from Neoblood. Keep provider knowledge out of the editor.

For durable Braki runs the service hosts the supervisor described in the [agent workspace plan](agent-harness.md#jobs-that-outlive-the-editor). Braki owns the contents of the graph checkpoint. The worker owns its storage. Use one journal per run. The CLI and Neoblood are interchangeable clients. A second workflow system can start with `task/v1` and keep its own graph, or implement the same transition contract for unattended execution.

Use Blood for the Braki driver and first offline service. The [feasibility study and crash tests](worker-feasibility.md) cover local transactions and lease handoff. Prove automatic reconciliation, storage faults, bounded streaming and graceful shutdown before handling paid work. Keep the driver process separate so the service can use another implementation if needed.

### Checkpoint the workflow

Use the useful subset of a durable workflow engine. Save **which step comes next**, its inputs, decisions, timers and results. Resume at a recorded boundary. A power loss during a model tool call cannot reconstruct the process from its event log. No arbitrary user-code replay, live migration, general scheduler DSL, broker, or cluster manager in the first release.

Braki stays the sole graph scheduler. Extract a small, versioned transition in the Blood runner, shared by attached and durable modes.

```text
advance(plan, checkpoint, accepted facts, recorded time)
  -> updated checkpoint, ready attempts, questions, wake time, final result
```

Run this transition outside the database transaction, without shell, provider or network calls. Commit its output only if the run revision and owner epoch still match. A cancellation, new accepted fact, revoked scope or changed decision increments that revision. Check question and plan expiries against service time at commit. Discard a stale transition and reload. In one transaction save the checkpoint, consume facts, append ordered events, reserve limits and insert ready work. A row in the ready table is the dispatch intent. The next poll can recover it even if the service dies before notifying a runner.

Store the plan digest, engine version, waiting nodes, chosen edges, per-node visit counts, pending batch and join membership, result references, open questions, timers, reservations and last applied fact. Pin plan and engine for the run. If the version is unavailable, pause for operator action. Require a tested migration before changing checkpoint versions.

**Existing code to reuse.** [Braki's Blood run loop](https://github.com/kbrock84/braki/blob/1beeee3f53e047a2c40b66fac234645d7a647813/blood/cli/run_engine.blood) currently holds waiting nodes and counts in memory, prepares a batch and then applies results. Separate readiness and preparation from side effects. Persist each completion as it arrives, then apply the batch in stable plan order. Preserve the same answer validation and branch limits. Both scripts and agent steps need the executor boundary. Shell scripts can change the world too.

[Braki #76](https://github.com/kbrock84/braki/pull/76) and [Neoblood #43](https://github.com/kbrock84/neoblood/pull/43) implement an attached session. [The stdio loop](https://github.com/kbrock84/braki/blob/1beeee3f53e047a2c40b66fac234645d7a647813/blood/cli/stdio.blood) treats EOF as a stop. Keep that contract for `run --stdio`. A service wrapping that process can survive an editor exit, but still loses the graph if the service dies. Prove checkpoint recovery before advertising durable workflows.

## Container, VM or Wasm?

| Target | Best fit | Decision |
| --- | --- | --- |
| OCI service container | Installation, upgrades and connecting to managed infrastructure | Default packaging. Run unprivileged with a dedicated data volume. |
| Sibling job container | Trusted offline fixtures and explicitly trusted build commands | Opt-in. Containers [share the host kernel](https://docs.docker.com/learn/content/what-is-a-container/). A Docker Desktop VM does not give each job a private kernel. |
| Linux guest VM | Agent CLIs, shell, package managers, compilers, browsers, test services and unfamiliar code | Default for autonomous development. Allocate one guest per attempt, including separate reviewer guests. Require a full VM if the profile asks for it. |
| Provider-managed execution | A provider already supplies the workspace and a resumable job handle | Separate target. Require evidence for isolation, tools, input pinning and cancellation before offering those capabilities. |
| Wasm component or reactor | Small policy checks, result parsers, redaction or deterministic transforms | Later. Port the component and provide explicit imports. Native Linux CLIs and their subprocesses still need a Linux environment. |

[Wasmtime limits WASI filesystem access](https://docs.wasmtime.dev/security.html) and supports [execution fuel](https://docs.wasmtime.dev/api/wasmtime/struct.Config.html#method.consume_fuel). If added, cap memory, wall time and output as well. Grant no network, inherited environment or workspace by default. A reactor with a general host shell import would move the sensitive execution back to the host.

### Where guests run

- **Current WSL test machine.** Docker Desktop answered in Ubuntu. This distro had no `/dev/kvm` device at inspection. Start with a local service, an offline fake runner and trusted fixture containers. Connect it to a VM-capable runner for actual agent work. A Windows-native Hyper-V launcher is a later local option to validate. Check capabilities on the actual runner, independently of the client.
- **Linux with hardware virtualization.** A trusted host launcher can use [Firecracker with KVM](https://github.com/firecracker-microvm/firecracker) for small Linux guests. Validate guest kernel, devices and tooling first. Keep virtualization devices out of the API container. No silent fallback to ordinary containers or [software emulation](https://www.qemu.org/docs/master/system/security.html).
- **Cloud.** Boot an ordinary disposable VM via the cloud API. No nested virtualization required. Start with one EC2 driver. Persist region, placement and client token together because [EC2 request scope varies by placement](https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html). Later use [Compute Engine request IDs](https://docs.cloud.google.com/compute/docs/reference/rest/v1/instances/insert) or [Azure named VM resources](https://learn.microsoft.com/en-us/rest/api/compute/virtual-machines/create-or-update). Check ownership and manifest before adopting an existing resource. Require a provider-specific create, inspect, stop, delete and orphan-cleanup test for each driver.

Build one versioned guest recipe, producing separate VM images and container images with independent digests. Include the bootstrap, Git, CA trust, a pinned toolchain and only the requested agent tools. Cache immutable base images. Start with cold guests. Measure boot time before considering pools. Never reuse a guest that processed another attempt.

## Deployment and storage

1. **Laptop.** A Compose install runs one service with a private local endpoint, dedicated Linux data volume, SQLite and a content-addressed artifact directory. The service owns database access. Use transactional commits and durable sync, schema migrations and tested backups. Keep [SQLite WAL on one host](https://sqlite.org/wal.html). Require explicit initialization of a fresh store. Refuse startup if an existing store goes missing. No required external queue, public port or cloud account for the offline proof.
2. **Always-on.** Use the same image on a small persistent cloud host. Run the service there from the outset if jobs must progress while the laptop sleeps. Runners connect outbound over authenticated TLS and long-poll by pool and capability. A disconnected editor cannot move ownership. Keep the local service separate and show which endpoint owns each run.
3. **Scale when needed.** Move metadata to PostgreSQL and artifacts to object storage before adding service replicas. Claim ready rows in short transactions using [row locks and SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html). Run the same recovery suite against both stores. Keep runner credentials scoped to a pool. Start with a single organization per installation.

Keep the current run snapshot, append-only ordered events, attempts, questions, reservations and timers in the database. Write large outputs to staging first, verify size and digest, then commit an immutable reference. Make incomplete uploads invisible. Sweep unreferenced uploads after a grace period. Keep logs bounded and separate from the decision stream. Back up metadata and the blobs referenced by the same snapshot.

**Restoring an older backup.** Start in recovery mode with dispatch, client starts and approvals paused. Isolate the old owner, revoke old runner grants and issue a fresh deployment epoch that cannot be reused by restoring the database. Scope every lease and callback to that epoch. Inventory guests, disks, provider jobs, receipts and spend against the restore point, including resources with no surviving intent row. Fence out old writes and import verified receipts through reconciliation. Hold unresolved jobs and affected budgets. A missing request key after a restore is insufficient evidence to start again. Require operator clearance before resuming affected scopes.

## Small public contract

Offer versioned HTTP with JSON over a private Unix socket locally and authenticated HTTPS remotely. A CLI can translate the same operations to JSON Lines for editor adapters. Scope every lookup, stream and artifact to its authorized principal and tenant. Separate submit, observe, decide and administer permissions.

| Client request | Response or effect |
| --- | --- |
| `GET /v1/targets` | Effective profiles, capabilities, tool versions, locations, account aliases and missing prerequisites. |
| `POST /v1/plans` | Resolve `braki/v1` or `task/v1` into immutable inputs, limits, destinations and required decisions. Return a digest and expiry. No guest boot, model call or script. |
| `POST /v1/runs` | Submit the approved digest with a client request ID. In one transaction bind tenant, caller and request ID to the digest and run. Repeat returns the same run. Different digest returns conflict. |
| `GET /v1/runs?request_id=…` and `GET /v1/runs/{id}` | Recover a lost acknowledgement or obtain a snapshot with pending questions and sequence watermark. Allow authorized listing by repository. |
| `GET /v1/runs/{id}/events?after=42` | Stream or page committed events in sequence. Deduplicate on run and sequence. On a gap or expired cursor, fetch a fresh snapshot and resume at its watermark. |
| `POST /v1/runs/{id}/answers` or `…/cancel` | Record a scoped decision or cancellation intent with a unique request ID. Duplicate delivery returns the recorded outcome. |
| `GET /v1/runs/{id}/artifacts/{artifact}` | Fetch a result by immutable reference, with type, size, digest and provenance. |

Example single-task plan request from CI. The snapshot and profile must already exist.

```json
{
  "kind": "task/v1",
  "profile": "linux-blood-vm",
  "input": {"snapshot": "src_481", "access": "read-only"},
  "task": {"kind": "process", "argv": ["blood", "test"]},
  "limits": {"seconds": 300, "output_bytes": 1048576},
  "retry": "manual"
}
```

A workflow request adds a pinned graph and inputs under `braki/v1`. Planning resolves graph imports against an approved snapshot with code execution disabled. A local preview lists bytes and destinations before any remote upload. A remote plan must bind exactly those bytes. The service rejects mismatches and has no authority to expand repository scope.

### Approve resolved input

A static graph can only pin a template for a step that consumes previous results. [Braki expands arguments and serializes upstream values for script stdin](https://github.com/kbrock84/braki/blob/1beeee3f53e047a2c40b66fac234645d7a647813/blood/cli/run_values.blood). An approved script name alone cannot authorize sending those values to a different account.

1. At readiness, resolve the actual argument vector, prompt, input tree, stdin and tool scope from committed predecessor results. Require access to every input at the chosen destination. If a profile cannot receive the full required input, hold the step and show why. Do not silently remove fields or expand access.
2. Freeze the exact bytes in the private artifact store. Bind their digests, target, limits and `run / node / visit / attempt` to one manifest. Present the resolved scope to the user unless a recorded policy already covers it. Store decisions against that manifest. Any change requires reevaluation. Resume using the same bytes.
3. Before each external operation, atomically recheck run status, current epoch and lease, consent, expiry, quota and manifest digest while recording the intent. Cancel wins if committed first. If the intent won, the call may already be in flight. Reconcile or cancel it and block descendants. Never turn an ambiguous result into a fresh dispatch.

### Runner contract

Keep the runner API private. A runner advertises its pool and installed capabilities. The service intersects those claims with administrator policy before matching an attempt.

| Operation | Contract |
| --- | --- |
| `claim` | Long-poll for one compatible assignment. Return the manifest digest, input handles, execution key, generation, server deadline and lease expiry. No arbitrary host command from the client. |
| `renew` | Present the active generation. Return updated expiry and pending stop or decision. Stop initiating side effects if renewal fails. |
| `record` | Save an operation intent before submitting. Report an external receipt as soon as available. Use a unique operation ID so retransmission is safe. |
| `complete` | Present the lease, typed result, usage and artifact digests. Only the active generation can commit. An identical retransmission returns its prior acknowledgement. |
| `reconcile` | Inspect the recorded resource or key without starting work. Report running, terminal, provably absent or unknown. |

A local runner calls the same handlers in process. The guest has no claim or decision credentials. It exchanges a one-use bootstrap identity for access limited to its assignment and reports back to its runner. Separate runner health, guest health and provider status in diagnostics.

### From Neoblood to a result

Keep direct OpenCode, Claude Code and Codex chats on ACP. Offering **Run as workflow** creates a new plan with an explicit task brief and selected input. Show the endpoint, location, actual access, model, account, image, cost policy and requested tools. Preserve the existing foreground workflow picker. Use [the agent workspace](https://github.com/kbrock84/neoblood/pull/44) for durable runs and add a separate client alongside [the attached relay](https://github.com/kbrock84/neoblood/blob/15d81847c6662de597f9463c4de56334da3a4f6b/adapters/parallel.py). Keep polling and artifact downloads off the render thread.

Persist the endpoint identity, client request ID and plan digest before submission. Store the run ID and last applied sequence when known. On reconnect, show **last confirmed** state until synchronized. Closing the dock or editor detaches. Cancel is explicit. Never retry via the foreground path. Render a list for graphs too large for the current board. Never truncate an approval scope to fit the terminal.

For a change, one guest writes a candidate against a base commit. Export its diff and new snapshot before destroying it. Run checks and parallel reviewers against that same immutable candidate in separate guests, with scratch space for build output. Require adversarial, performance, architecture and UX reports, up to three feedback rounds, then human review. Apply a single-buffer proposal only if the base and buffer revision still match. Review multi-file edits in a separate checkout. Publishing a PR requires a distinct decision.

## Failure rules

**Example.** A runner records `implementation/visit-2/attempt-1` and sends a request. The provider starts billing. The runner dies before writing the receipt. A replacement inspects the original execution key. It adopts the existing session if identity matches. If the provider cannot resolve the request, the run shows **unknown · may still be billing** and holds the reservation. A person can reconcile or explicitly authorize another attempt. A new lease alone never authorizes another submission.

| Boundary | Rule |
| --- | --- |
| Claim | Atomically claim a ready attempt with a monotonically increasing generation and server-side expiry. Persist intent before provisioning and before starting each externally observable operation. Reuse the execution key across lease changes. Use separate operation keys for VM creation and model submission. |
| Heartbeat lost | Stop issuing work on the expired lease. A new generation may reconcile. Reject stale writes and quarantine late artifacts. Fencing database writes cannot stop an old process from spending. Enforce guest deadlines independently. |
| Finish or retry | Commit a result once per run, node, visit and attempt. A retried upload or acknowledgement cannot release a join twice. Retry only explicitly repeatable work with bounded attempts, backoff and a persisted wake time. A new attempt gets a new identity. External effects need [downstream idempotency](https://docs.temporal.io/activity-definition#idempotency). |
| Human input | Store a question with run, attempt, exact action, target, manifest digest and expiry. Compare and consume the open question atomically. Reject stale or mismatched decisions. For planned gates release compute while waiting. For an in-session prompt use a bounded wait and terminate or suspend according to proven capabilities. |
| Cancel | Block further claims and descendants in the same transaction. Request stop, inspect the target and confirm cleanup. Track unsupported or unconfirmed stops explicitly. Never report success from a late result after cancellation. |
| Cleanup | Label guests, disks and uploads with owner, execution key and expiry. Reconcile on startup and periodically. Use an independent infrastructure TTL or cleanup job for cloud resources even if the worker host is down. Alert on orphans and outstanding charges. |

### Provider and guest boundaries

**Define what can be recovered.** An opaque agent CLI inside a VM may make many paid calls. Track the whole CLI session as one operation. Persist intent before launch and capture the guest and session IDs separately. Losing the session receipt or final output without authoritative lookup leaves the attempt unknown. A VM receipt alone cannot prove how many requests were made. Track individual model calls only when a provider or mandatory gateway can record and reconcile them. Reject a hard per-call limit unless that layer can enforce it and the guest cannot bypass it.

Keep machine provisioning and agent execution independent. A runner matches a trusted installation profile against the request. The profile selects a guest driver, immutable image, network policy, identity and resource limits. The provider adapter implements `describe / submit / inspect / events / respond / cancel / collect` from the [harness contract](agent-harness.md#2-braki--executor). A VM can run OpenCode over ACP, Codex, Claude Code or Grok with approved tooling. A hosted adapter uses a provider receipt instead. No automatic model or account substitution.

- Use a private checkout, disposable disk, resource limits, deny-by-default egress and an explicit list of destinations. Never mount a home directory, main checkout, service volume or [Docker daemon socket](https://docs.docker.com/engine/security/) in a job. Keep host credentials, cloud instance credentials and permission decisions outside the guest. Allow only scoped input reads, result uploads and approved model calls.
- Prefer a broker for short-lived, attempt-scoped access. If a CLI needs credentials incompatible with the requested isolation, reject the profile. Do not copy editor sign-ins into images or infer cloud rights from a local subscription. Treat guest events as data. Only the trusted service can advance workflow state or authorize actions.
- Bind approval to the actual capability. A guest with shell access may execute arbitrary commands within its scope. Offer per-tool approval only when enforced at the tool boundary. Record bounded, redacted logs and usage. Reserve worst-case spend atomically before parallel launches. Queue excess reviewers. Fail planning when a requested hard cap cannot be enforced. Unknown spend stays reserved.

## Small implementation PRs

| Order | Owner and scope | Proof required |
| --- | --- | --- |
| 1 | Worker project · offline `task/v1`, SQLite volume, fake runner, CLI and recorded fixtures | Start via Compose, lose the start reply, recreate the service with its volume, reconnect from a second client and see one receipt. Inject an ambiguous acceptance and see one job or an explicit hold. Restore a backup taken before submission. Reject the old lease and reconcile the simulated charge without resubmission. |
| 2 | Braki · extract the transition and checkpoint for a bounded fork/join, questions and timers | Compare with attached execution. Kill after two of four completions, restart and run only remaining work. Join once. Advance a fake clock through retry and expiry. Reject unsupported graph features at planning. Repeat a node on a new visit, race cancellation against dispatch, expire an approval, and block an undeclared data transfer across profiles. |
| 3 | Neoblood · durable endpoint and reconnect | Quit mid-run, reopen, replay duplicate events, answer once and reject a stale patch. Confirm existing attached cancellation and chat still work. |
| 4 | Worker · trusted fixture container and first full VM runner | Run the same offline Blood tests on both. Prove isolation requirements cannot downgrade. Force a lost lease and host restart, verify stale completion rejection and zero leftover guests or disks. |
| 5 | Worker and Braki · first approved cloud VM, then one agent adapter per PR | Exercise EC2 creation and deletion with fixed placement and a time limit. Then prove one approved model call, one candidate and four independent reviews. Simulate an opaque CLI making several calls and losing its receipt. Reject unenforceable caps. Repeat the driver suite on another cloud before claiming portability. |

**First end-to-end demo after steps 1–3.** One local install, no provider credentials. Submit a fixture from a terminal, disconnect, restart the service, attach from a different client, answer a waiting question and retrieve a verified artifact. Report cold start, queue delay, recovery time, repeated dispatches and resources left behind. Duplicate paid dispatches and leaked machines must both be zero. Defer HA, arbitrary plugins, warm pools and Wasm until the failure tests pass.
