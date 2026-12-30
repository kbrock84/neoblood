# Agent workspace built on Braki

**Proposal for [milestone 5](roadmap.md#5-braki-workflow-workspace) · [Planning ticket #26](https://github.com/kbrock84/neoblood/issues/26)**

Give a task to an agent, keep editing, then come back to a candidate with a diff, tests and independent reviews. A developer should be able to close Neoblood, reopen the project and discover exactly what ran, what it cost where known, and what still needs a decision.

![Neoblood controls the task and reviews results. Braki manages policy, scheduling and run history across local agents, provider clouds and user-operated workers.](agent-harness.svg)

[Open the diagram in Braki](agent-harness.braki) · [Delivery workflow](../workflows/deliver.braki) · [Implementation sequence](#implementation-sequence)

## Proposed developer experience

1. Open the workflow picker with **Space w w**. Choose a workflow or start a one-step task such as "Find where pane widths are calculated". A one-step task uses the same Braki lifecycle as a graph.
2. Pick a saved target. Show its provider, model, execution location, account label, repository, revision, available tools, expected output and limits. Start read-only. Preview the actual prompt and the files or repository access the target will receive.
3. Approve once for that exact scope. Keep typing while a compact row shows the current step, elapsed time, cost if reported and pending questions. **Space a t** opens the existing task dock. Use the existing pane navigation. Never take focus for background updates.
4. Close the editor during the run. Reopen it and reconnect by run ID. Show the last confirmed status and the time of the last update. A disconnected job may still be running and billing.
5. Inspect a linked answer first. For an edit-capable job, inspect the changed files, hunks, test evidence and four review results against the same candidate. Keep, reject or request revisions. Publishing a draft PR is a separate human action.

The first runnable slice uses a fake provider. The first cloud experiment uses a disposable repository, one approved task and a fixed spending allowance. A graph that requires a hard limit must reject targets that cannot enforce it.

## What exists and what changes

| Component | Current behavior | Planned responsibility |
| --- | --- | --- |
| Neoblood | [ACP sessions](../src/worker/acp.blood), [task state](../src/agents/desk.blood), revision-checked proposals | Explain scope, collect decisions, render events and own local edit transactions. Keep normal editing offline. |
| Braki | [Delivery graph](../workflows/deliver.braki), local CLI agents, worktrees, joins and budgets | Be the only workflow scheduler. Resolve each step to one executor, persist its identity and enforce workflow policy. |
| Provider adapter | Provider-specific CLI calls in [Braki's Blood runner](https://github.com/kbrock84/braki/blob/1e734a5d85a26e66a769085e662796e0058a6987/blood/cli/agent.blood) | Translate one step to the provider API or process. Normalize receipts, events, controls, usage and results. |
| Execution environment | Local checkout or temporary directory | Choose a local workspace, a provider-managed environment, or a user-operated worker in an isolated checkout. Keep model choice independent of execution location. |

Keep [#25's foreground quick runner](https://github.com/kbrock84/neoblood/pull/25) as a fallback. Its TUI approval covers the whole run. The [offline repair demo](../src/worker/viewport_run.blood) recognizes a fixed prompt sequence. Background jobs need structured messages. Never generalize that parser to arbitrary workflows or open the foreground runner for a job already submitted in the background.

Direct chat stays on [ACP](https://agentclientprotocol.com/protocol/v1/overview), with [OpenCode](https://opencode.ai/docs/cli/acp/) first-class. To promote a conversation to work, preview a task brief and explicitly selected context. Create a new Braki run only after consent. An ACP executor for a workflow uses its own session and credentials, separate from the editor conversation.

## Two small interfaces

### 1. Neoblood ↔ Braki

Start with a versioned JSON Lines mode over stdio. In Braki, adapt the existing [LiveBus](https://github.com/kbrock84/braki/blob/1e734a5d85a26e66a769085e662796e0058a6987/blood/cli/bus.blood) and [run engine](https://github.com/kbrock84/braki/blob/1e734a5d85a26e66a769085e662796e0058a6987/blood/cli/run_engine.blood). In Neoblood, bridge it through the existing out-of-process adapter and task dock. Keep network I/O and provider SDKs off the rendering thread. The stdio client is disposable. [Neoblood stops its adapter process group on exit](../channel.c), so a detachable run must belong to an independent Braki supervisor reachable through a user-private socket. Until that exists, label the connection as attached and require an explicit stop before leaving.

Proposed operations are `hello`, `targets`, `plan`, `start`, `list`, `attach(after_seq)`, `answer`, `cancel` and `artifact`. Negotiate version and features first. Planning must never submit an agent job. A start references the approved plan digest and a client-generated request ID. Before sending, persist that pair locally. Braki atomically binds the pair to a run before dispatch. If the acknowledgment is lost, look up the original run by request ID. Reject reuse with a different digest. Once start is sent, never fall back to foreground execution.

```jsonl
{"v":1,"run":"R7","seq":18,"node":"implement","visit":2,"attempt":1,"type":"question","question":"Q4","action":"push candidate C2","target":"github.com/example/demo refs/heads/review/R7","expires_at":"2027-01-01T10:30:00Z","choices":["deny","allow_once"]}
{"v":1,"op":"answer","run":"R7","node":"implement","visit":2,"attempt":1,"question":"Q4","choice":"deny"}
```

The current bus has one synchronous answer channel. Serialize pending decisions in the first version. Match the run, node, visit, attempt and question before reusing [Braki's answer validation](https://github.com/kbrock84/braki/blob/1e734a5d85a26e66a769085e662796e0058a6987/blood/cli/page.blood#L32-L52). Show the full action and target before enabling approval. The host rejects stale, repeated and expired answers. If no client is attached, wait or expire according to policy. Text output cannot grant permission. Stream bounded text updates, coalesce redraws and paginate large logs. Persist decisions and final states before acknowledging them. On attach, send pending decisions and a current snapshot with its sequence watermark before replaying older pages. Bound queued bytes and prioritize control traffic over logs.

### 2. Braki ↔ executor

Resolve targets before consent. [Braki's compiler](https://github.com/kbrock84/braki/blob/1e734a5d85a26e66a769085e662796e0058a6987/blood/braki/plan.blood#L77-L88) already substitutes the default agent in `RunStep.kind`. Use the original `node.kind == "prompt"` and `node.id` to look up a profile. Keep explicit provider requests pinned. In [workflow.blood](https://github.com/kbrock84/braki/blob/1e734a5d85a26e66a769085e662796e0058a6987/blood/cli/workflow.blood), skip local agent discovery and preflight probes for mapped hosted or fake targets. Preserve script checks. Prepare a local CLI environment only for a local CLI job. For the attached CLI, delegate the agent branch of `run_task` and retain local script execution. In durable mode, send **both scripts and agents** through the worker. Keep graph scheduling, structured answer validation, retry decisions and budget policy in Braki. No new graph syntax is needed for the pilot.

For example, route `plan` to local OpenCode, `implement` to a hosted Claude session and `ux1` to a read-only GPT target. Run checks in a disposable isolated checkout of the returned candidate. Treat its code as untrusted. Leave unbound steps on the user's explicit default. If the selected target cannot provide a required capability, stop at planning and explain the missing capability. Never send the prompt to another account automatically.

| Adapter operation | Contract |
| --- | --- |
| `describe` | Report provider, auth readiness, models, compatible workspaces, read/write enforcement, budgets, approval granularity, cancellation, follow-up and output types. Unknown means unsupported. |
| `submit` | Take an execution key, approved input manifest and limits. Return a durable receipt with provider, account alias, environment, job/session and attempt IDs. |
| `inspect` / `events` | Return current state and a resumable cursor where available. Poll with backoff and jitter when streams are unavailable. |
| `respond` / `cancel` | Optional controls scoped to a particular pending request or attempt. Surface a provider link for manual actions. |
| `collect` | Return typed answer, test report, patch, branch or PR reference, provenance and reported usage. Reject malformed structured decisions. |

Allow a trusted user-installed adapter executable with an argument array to implement this contract over stdio. It can wrap another CLI, SDK or hosted service. A raw model endpoint needs an agent runtime such as OpenCode or a managed worker to provide tools, workspace access and persistence. Repository configuration may request a profile name. Only user or organization configuration can bind that name to code, credentials and allowed destinations.

### Lifecycle hooks

`before_submit` checks policy and may narrow or veto the plan. Any scope change invalidates approval. `submitted`, `progress`, `needs_input`, `artifact_ready` and `finished` expose redacted, versioned events to Blood extensions. Use `run + seq` for deduplication. A slow or failed observer cannot block rendering, issue approvals or start another job. No arbitrary repository shell hooks. A provider callback is a wake-up signal to reconcile with its API. Polling works without a public listener.

## Provider rollout

[Interactive handoff](../README.md#cloud-agents) is available through `Space a d`. Each official CLI owns sign-in, execution and its receipts. A terminal exit code tells us about the client process. Only the provider can confirm the remote outcome. Neoblood never assumes the account behind ACP has cloud access.

For unattended runs, Braki will need distinct API credentials and a durable job handle. [ChatGPT plan OAuth for open-source apps](https://developers.openai.com/siwc/token-sharing-open-source) covers eligible Responses requests. [Claude account sign-in](https://code.claude.com/docs/en/legal-and-compliance) stays inside the official client. [Grok Build OAuth apps](https://docs.grok.com/build/agents-window/security/oauth-applications) currently exclude the Run Cloud Agents scope. Keep secrets in the executor's credential store. Pass a profile name through the graph.

The following workflow integrations are proposed. Validate API version, organization access, billing and repository permissions with each configured account. Never infer API entitlement from a chat subscription. Keep provider-specific versions and IDs in adapters.

| Target | Integration and first proof |
| --- | --- |
| OpenCode and local CLIs | Configure the model and edit permission on each OpenCode, Claude, Codex or Grok step. Neoblood confirms each request. [This example](../examples/opencode-edit.braki) gives OpenCode write access in a Git worktree, then requests a separate review. OpenCode chat uses ACP separately. Add a named ACP process with [negotiated capabilities](https://agentclientprotocol.com/protocol/v1/overview). Run one read-only fixture through OpenCode and a second ACP peer. |
| Grok Build Cloud | First hosted pilot. The [Cloud Agents API v1 beta](https://docs.grok.com/build/agents-window/cloud-agent/api/endpoints) accepts a starting commit and client-selected agent ID. Persist the agent and run IDs separately. Disable changes to the starting branch and automatic PRs. Demonstrate polling, ambiguous submission recovery and retrieval of the resulting branch. |
| Claude | Use [Claude Managed Agents sessions](https://platform.claude.com/docs/en/managed-agents/sessions) for API-managed work. Pin the agent version and environment. Record the session before sending the first event. Separately offer [Claude Code cloud handoff](https://code.claude.com/docs/en/claude-code-on-the-web) only when its repository transfer and branch behavior match the approved scope. |
| OpenAI / GPT | Use the [Agents API](https://developers.openai.com/api/docs/guides/agents-api/overview) with a [hosted sandbox](https://developers.openai.com/api/docs/guides/agents-api/environments/openai-hosted) for managed Codex sessions. Prove an approved snapshot can produce a downloadable patch. The interactive launcher checks `codex exec --help` for `--cloud` and `--env`. CLI 0.180.0 no longer exposes the old `codex cloud` subcommand. Never invoke automatic apply. Do not advertise cancellation through that CLI without capability evidence. |
| GitHub Copilot and Google Jules | Next candidates for repository-native workflows. [Copilot's preview task API](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-via-the-api) exposes a base branch and optional PR creation. [Jules](https://developers.google.com/jules/api) uses connected sources, sessions and activities. Validate returned head and base commits and disable automatic publication where possible. |
| Other providers | Pass the same offline conformance tests with an external adapter. A service that only returns a browser link gets a clearly labeled handoff. It cannot satisfy a step that requires a verified patch or a machine-readable review. |

## Jobs that outlive the editor

See the [durable worker proposal](durable-worker.md) for the restart protocol, VM profiles and failure tests.

- **Choose the owner before starting.** Attached stdio runs stop on disconnect. For durable runs, one worker service hosts the Braki supervisor and persists its checkpoint, event stream and decisions together. Braki, Neoblood and other clients attach to that same journal. A local graph pauses when the host is offline. Start on a remote service for unattended work. The owner stays fixed for the run.
- **Record intent before submission.** Store the execution key `run / node / visit / attempt`, approved manifest digest, target and input commit before the network call. A loop increments the visit. A deliberate retry increments the attempt. Changing the runner lease changes neither. Keep the same key across receipts, questions and artifacts. Track `queued → submitting → running → awaiting_input → running → completed`, plus failed, cancelled and unknown states. Run status is separate from review status.
- **Recover without double billing.** After a lost receipt, reconcile using the provider's client key or a known handle. Verify ownership and input identity. If neither can be established, show `unknown` and require a human decision. Never blindly retry a submission, silently switch providers or count an unknown result as failure. A deliberate retry creates a new attempt. Reconnect by replaying journal events after the last sequence and reconciling gaps against provider state.
- **Cancellation is a request.** Stop scheduling downstream work, request cancellation and wait for confirmation. If unsupported, show `detached / may still incur cost` with the provider link. Quarantine late results.
- **Reserve parallel budgets.** Braki's existing `--tokens` checks spend before starting more work. Track time, attempts, tokens and money separately. Before any parallel dispatch, reserve each attempt's maximum charge atomically against a hard cap. Hold reservations for unknown and detached work. Missing usage stays unknown. If funds cover two of four reviews, queue the rest and hold the review gate. Never skip a reviewer to meet a budget.
- **Keep the workspace explicit.** Bind consent to graph version, task, provider, account, model, destination, tools, limits and a manifest of selected files or repository access. Exclude dirty buffers by default. A connected repository can expose more than the selected file. Show that before submission. Require separate permission for any upload, push or PR. Use provider authentication outside buffers, graphs, journals and logs. Local processes still have OS privileges unless actually isolated.
- **Review the exact bytes.** Bind a result to repository identity, base commit, candidate head or patch digest, and relevant buffer revisions. Resolve mutable references once. Treat output as untrusted data. Inspect changes in a disposable checkout before authorizing tests. Never overwrite a dirty file. A matching single-buffer edit can use the existing undoable proposal path. Keep multi-file work in a separate checkout for diff review. A changed base, candidate or buffer invalidates prior acceptance.

## Implementation sequence

Each row is a gate. Split work by repository and provider into small PRs. Keep Neoblood intake in [milestone 5](https://github.com/kbrock84/neoblood/milestone/5). Land the upstream interface before depending on it in a released build.

| Order | Owner and slice | Exit evidence |
| --- | --- | --- |
| 1 | Braki · structured run channel and offline fixtures | Run a small graph without any installed agent or provider account. Show plan, progress, a question, refusal, cancellation and a typed result. A duplicate answer has no effect. Existing CLI and TUI still pass. |
| 2 | Neoblood · background dock and capability picker | Consume recorded events first, then a real offline Braki run. Continue typing during output, keep permission prompts visible after resize and return focus to the original buffer. Under sustained log replay, cap the queue and let an approval or cancellation preempt history. |
| 3 | Braki · executor interface, local targets and journal | Extract the CLI path. Add fake and ACP targets. Restart after acceptance but before receipt. Prove one provider job or an explicit unknown state. Kill the editor before the start acknowledgment and reattach from a fresh process. Exercise four reviewers with funds for two. |
| 4 | Braki and Neoblood · artifact review | Simulate a remote patch, an expired URL, a dirty buffer, a moved branch and a stale review. Demonstrate rejection, isolated tests and single-buffer undo. |
| 5 | Braki · hosted adapters | Run the same disposable fixture on Grok, Claude and OpenAI, one adapter PR at a time. Require explicit account selection and permission before each billable trial. Publish the supported operations and limitations for each. |
| 6 | Braki · unattended execution and extension path | Reopen after a laptop shutdown. Verify one remote owner, no duplicate submissions, an actionable pending question and a verifiable candidate. Add another provider without changing the editor. |

For the delivery graph, keep one milestone ticket active. Give the implementer one isolated writable checkout. Run adversarial, performance, architecture and UX reviews in parallel against one immutable candidate with read-only access. A missing review is a hold. Recheck fixes and cap feedback at three rounds. Hand the evidence and any unresolved findings to a person. Never merge automatically.

### Recovery acceptance test

Disconnect immediately after a fake cloud endpoint accepts a job. Restart Braki and Neoblood. Deliver duplicate progress, replay an old permission response and move the local base before returning a patch. The provider sees one job, the stale response has no effect, the user can see the recovered result and the working tree stays untouched. Repeat without a lookup capability and assert that the UI shows `unknown` without resubmitting.
