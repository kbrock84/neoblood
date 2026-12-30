# Should we build the worker in Blood?

[Issue #50](https://github.com/kbrock84/neoblood/issues/50) · [Architecture and deployment](durable-worker.md) · [Runnable experiment](../experiments/worker/)

**Yes for the local worker and Braki driver.** Start with a single Blood process that owns one local journal. Let it drive a fake runner through a private socket. Keep the worker independent of the editor and use a separate Braki executable for graph transitions. Keep production transport, cloud identity and VM management behind established implementations. There is no reason to port Braki or write a second scheduler.

**The first useful demo is a restart.** Submit a change, close Neoblood, stop the service after two of four reviewers finish, and come back through the CLI. Show the two saved reports, reconcile the other two, open one decision and apply it once. No cloud account or model spend is necessary to get this right.

## What we have today

| Existing code | Keep | Change for durability |
| --- | --- | --- |
| [Braki run loop](https://github.com/kbrock84/braki/blob/a8fe4dbfa8256b23525fc2e7662cc4a6583072c6/blood/cli/run_engine.blood#L84-L169) | Readiness, reachability, visit limits, answer validation and plan-order application | Move `waiting`, `counts`, applied results and the in-flight batch into a versioned checkpoint. Save individual completions before waiting for siblings. |
| [Job preparation](https://github.com/kbrock84/braki/blob/a8fe4dbfa8256b23525fc2e7662cc4a6583072c6/blood/cli/run_engine.blood#L37-L64) | Argument expansion, prompt filling and typed results | Split preparation into pure resolution and authorized execution. Today script permission precedes building stdin from earlier results. Require the actual data manifest before consent. Keep credentials out of checkpoints. |
| [Attached relay](https://github.com/kbrock84/neoblood/blob/15d81847c6662de597f9463c4de56334da3a4f6b/adapters/parallel.py#L59-L186) | The short interactive path, including cancellation on EOF | Its 20-step limit, one start per node and sequential prompts make it unsuitable for reconnect. Add a separate durable client. |
| [Workspace](https://github.com/kbrock84/neoblood/pull/44) and [ACP](https://github.com/kbrock84/neoblood/pull/45) | Graph, timeline, dock, direct chats | Render a snapshot plus events after a cursor. Key attempts by run, node, visit and attempt. Closing a view detaches. Show unresolved costs and expired decisions explicitly. |

### The smallest seam in Braki

Extract `advance` in Braki. Run it in a pinned driver process without access to the network, credentials or workspace. Bound the request and response sizes. The service supplies the plan, checkpoint, newly recorded facts and clock value. The driver returns the next checkpoint plus work, questions and deadlines. A timeout or unsupported driver version pauses the run. The worker never interprets Braki edges. An unrelated product can use `task/v1` without Braki installed.

For reviewers A–D, suppose D and B finish first. Store their receipts and report references immediately, keyed by attempt. After restart, inspect outstanding A and C by execution key. Launch only work known never to have been dispatched. Once all four results are present, Braki applies A–D in plan order. In one transaction compare the run revision and owner epoch, consume the four facts and record the next question. A concurrent cancellation invalidates that computation. A repeated completion cannot advance the join again.

A different review round is a new visit. A replacement runner inspecting an existing job only increments its lease generation. Neither a restart nor a timeout grants permission to start another paid job.

## Evidence from the experiment

Run from the root of the Linux checkout with the [pinned Blood compiler](../experiments/worker/package.blood) and Python 3. The experiment has its own package and lockfile. It does not change the editor build.

```sh
cd experiments/worker
blood pkg fetch
mkdir -p .blood
blood check && blood lint && blood build --release -o .blood/worker
python3 verify.py
# Repeat the two-process claim test with a fresh database each time
for trial in $(seq 1 50); do python3 verify.py Recovery.test_competing_claims || break; done
# Optional, as a non-root user when built on Ubuntu 26.04 with Docker available
docker pull ubuntu:26.04
bash containers.sh
```

[Blood](../experiments/worker/src/main.blood) owns the task and ordered event rows, committing both in one immediate write transaction. [Python](../experiments/worker/verify.py) controls the clock, kills the process at two explicit barriers, models a provider with a separate database, performs the lookup and supplies the result. Python's SQLite library independently checks integrity and final rows after Blood exits. There is no daemon, automatic recovery loop or provider SDK in this test.

| Test on Ubuntu WSL x86-64 | Observed |
| --- | --- |
| Toolchains | All six tests passed on 0.0.23 and in temporary copies using the Braki 0.0.20 and Neoblood 0.0.22 pins, each with its own first-party packages. |
| Kill inside the transaction | The claim and event both disappeared. Retrying the original start found the task. A different plan under the same key was refused. |
| Kill after external acceptance, before recording a receipt | Re-dispatch was denied before and after expiry. Generation 2 could inspect. The old owner could not finish. Replaying the same receipt yielded one finish event. Unavailable lookup held the task as unknown. |
| Cancellation | An unclaimed task refused dispatch. A pending task rejected a late result. Terminating the external job is separate work. |
| Competing claims | One winner in each of 50 local two-process trials. This does not measure throughput or prove multi-host locking. |
| [Container restart](../experiments/worker/containers.sh) | Five fresh offline, non-root containers shared a temporary data directory. They started, dispatched, acquired inspection rights, finished and rejected a second dispatch. The WSL binary failed on Debian Bookworm and Ubuntu 24.04 due to glibc versions. Ubuntu 26.04 worked. Build and run on matching pinned bases per architecture. |

## Where Blood fits

- **Graph and worker state.** Use Blood. The project already has the graph semantics and child-process tooling. Reuse [Braki's cancellation regression](https://github.com/kbrock84/braki/pull/76) when testing a blocked runner. Pin driver and checkpoint versions independently of the editor. A process boundary lets them upgrade separately.
- **Storage.** The [first-party adapter](https://github.com/anomalyco/blood/blob/v0.0.23/pkg/sql/sqlite/README.md) uses [bsqlite](https://github.com/anomalyco/blood/blob/v0.0.23/pkg/bsqlite/README.md), a distinct implementation. It defaults to WAL and NORMAL. The probe requires FULL and checks the reported value. [Upstream SQLite describes why sync matters](https://www.sqlite.org/pragma.html#pragma_synchronous). A process kill cannot establish power-loss durability or identical filesystem behavior. Use this adapter for offline development. Before storing paid work, default to upstream SQLite through a small reviewed binding unless bsqlite passes the same fault suite. Keep one writer on a local volume.
- **Long-running service.** Prove bounded output, socket peer authorization, slow subscribers, graceful shutdown and restart under load. Blood exposes Unix sockets, poll and process I/O. Those APIs alone do not establish that a stalled client cannot block lease renewal. If this fails, keep the driver in Blood and use a small Go service with maintained database and transport libraries. Keep exactly one journal owner.
- **Remote infrastructure.** [Blood 0.0.23 is pre-alpha and warns against production use of its unaudited crypto and TLS packages](https://github.com/anomalyco/blood/releases/tag/v0.0.23). Delegate authenticated transport to a maintained gateway and cloud calls to a launcher using the provider SDK. No public listener, infrastructure credentials or privileged container socket in the local prototype.
- **Isolation.** Use OCI to install the worker. Use disposable Linux VMs for autonomous agents with Git, compilers, browser tools and agent CLIs. A trusted container suffices for our offline fixtures. This WSL host had no `/dev/kvm`. Use a separate VM-capable runner for that test. A Wasm reactor can eventually validate a result with narrow imports. Giving it a general host shell defeats that boundary. See [target tradeoffs](durable-worker.md#container-vm-or-wasm).

## Start here

1. **Independent worker, offline.** Implement `task/v1` and a simulated provider runner in one installable service. Replace fixture ticks with service time. Require explicit initialization and fail closed on a missing volume. Persist dispatch intent before the runner sends anything. Kill the service after simulated billing and require automatic reconciliation or an explicit hold. Test disk full, checkpoint rotation, interrupted writes, restore from an older backup, slow clients and shutdown. Count attempted submissions at the fake provider.
2. **Braki, without a VM.** Extract the transition behind the existing attached runner and compare traces. Pass the out-of-order A–D restart case, repeated visits, fresh consent for changed inputs and a cancellation racing with a decision. Reject unsupported graphs up front.
3. **Neoblood, then infrastructure.** Reconnect by endpoint, run and event cursor from another client. Preserve chat and attached cancellation. Only then add the VM launcher and one provider. Verify teardown independently of the worker and budget enforcement independently of agent output. Follow the [rollout gates](durable-worker.md#small-implementation-prs).

The fixture accepts synthetic times, keys and receipts and initializes its own database. Keep it out of production. It demonstrates transactional state changes. Exactly-once billing remains outside the worker's control.
