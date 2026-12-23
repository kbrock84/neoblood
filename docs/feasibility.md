# Should Neoblood port Neovim to Blood?

**Proceed with a Blood-native editor that targets a published subset of Vim behavior.** The most useful first release would let someone edit a Blood project, ask an agent to investigate a failing test, review a proposed change alongside the code, and undo it without losing their place. Promising support for arbitrary Neovim plugins would make that release depend on reproducing much of Neovim’s runtime.

The [runnable probe](../README.md) establishes that the installed compiler can build an interactive terminal editor with syntax coloring, adaptive layout, guarded changes, undo and a small ACP decoder. The largest unanswered questions are reliable file handling, latency while external tools are busy, and the boundary between agent permissions and actual changes to the workspace.

## Architecture comparison

[![Neovim’s client and server alongside Neoblood’s proposed Blood editor loop, adaptive compositor and deferred Neovim compatibility layer](architecture.png)](architecture.svg)

[Open the full-size diagram](architecture.svg) · [Edit the Braki source](architecture.braki)

The left panel follows Neovim’s [default terminal startup](https://neovim.io/doc/user/tui/), [event loop](https://neovim.io/doc/user/dev_arch/), [UI protocol](https://neovim.io/doc/user/api-ui-events/) and [remote plugins](https://neovim.io/doc/user/remote_plugin/). The right panel shows the target design. An extension proposes a patch through the typed API. An agent or workflow can also bring a diff to review. Accepted edits enter the same transaction path as keyboard edits. The arrows summarize interactions, and each panel stands alone.

The dashed branch under Neoblood is the [deferred compatibility layer](#deferred-neovim-compatibility). Its headless process is separate from the Neovim installation illustrated on the left.

## Pick the compatibility boundary first

| Approach | What it buys | Cost and decision |
| --- | --- | --- |
| Translate Neovim source | Potentially preserves its internal model | Its C core, Lua and Vimscript runtime, generated APIs, callbacks, window semantics and plugin expectations travel together. Decline as the starting point. |
| Blood UI hosting `nvim --embed` | Real motions, history, options and existing plugins early | Viable fallback if compatibility becomes the priority. Neovim still owns editing, windows and grid sizing. Supporting plugin floats, message routing, input and resize coordination is a substantial project. |
| Native Blood core with an optional plugin adapter | Own the edit transaction, layout, extension API and agent review model | Recommended. Use Neovim as a test reference now. Only the deferred adapter would require Neovim at runtime. |

Neovim already supports [per-window grids, external UI elements and coherent redraw batches](https://neovim.io/doc/user/api-ui-events/). A fallback frontend should negotiate `ext_linegrid` and `ext_multigrid`, process ordered redraws through `flush` and use [MessagePack-RPC](https://neovim.io/doc/user/api/). That is a viable UI experiment. It leaves a second editor core to replace later. The [development guide](https://neovim.io/doc/user/dev_arch/) shows how widely the current runtime and public API reach. Review the [Apache and Vim license terms](https://github.com/neovim/neovim/blob/v0.12.7/LICENSE.txt) before reusing source or runtime assets. This probe uses original code and tests observable behavior.

**Preserve first** normal, insert and visual modes, counts, operator plus motion, text objects, registers, search, repeat, grouped undo, jumps, buffers and a short Ex command list. Specify behavior with examples such as `3dw`, `ciw` followed by `.`, visual paste and undo across two views. Start with `:e`, `:w`, `:q`, `:wq`, `:split`, `:vsplit` and substitution with a documented pattern dialect. Publish deviations.

**Defer** running existing Neovim plugins until the native extension contract is stable. Keep full Ex and regex semantics, arbitrary autocommand reentrancy, remote UI compatibility and a graphical host outside the initial scope. Document how to migrate mappings, themes and commands to Blood.

## Original feasibility measurements

These measurements predate file editing. See the [current build instructions](../README.md) and [file tests](../tools/files.py) for the working editor.

The Linux release build used [Blood 0.0.19](https://github.com/anomalyco/blood/releases/tag/v0.0.19), Clang 21.1.8, Ubuntu under WSL2 on a Ryzen 9 7945HX, tmux 3.6 and Neovim 0.12.7. [The lockfile](../package.lock) pins the packages to the release commit. Blood calls this release pre-alpha. The Windows build was excluded from this release, so native Windows remains a separate validation target.

- Eight Blood tests covered layout invariants, resize and frame deltas, Unicode clipping, ACP session filtering, editing, stale proposals, undo and redo. The layout loop covers 11,480 width and height pairs in both review and focus modes.
- [The terminal test](../tools/smoke.py) drives `llxiQ<Esc>` starting on the first letter of `cols`. Neovim and Neoblood produced `coQs - gutter` after indentation and landed on column 7. It also verifies rejection after a local edit, undo, refresh, accept, resize, focus and quit. One matched trace is a starting point for differential testing.
- The terminal displayed syntax-highlighted Blood using [syntax](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/syntax). The original scratch editor handled ASCII. A separate grid test verifies a wide glyph and a combining sequence at a clipping edge. The file editor now supports UTF-8 and bracketed paste. Input methods still need testing.
- [The sample command](../src/extensions/width_guard.blood) runs inside the binary. Its proposal names a base revision and expected bytes. Acceptance verifies revision, bounds, grapheme edges and old text. Undo restores text under a new revision. A proposal stays stale even if undo makes the text look identical.
- [The ACP decoder](../src/agents/acp.blood) accepts two local JSON-RPC text notifications for one session, ignores a different session and a permission request, and rejects a malformed envelope. It has no live transport or authority to edit.

### A measured layout difference

Start with a 22-column outline, code in the middle, and a 49-column activity pane. Resize from 148 × 25 to 80 × 24. [The clean Neovim comparison](../tools/columns.lua) was also checked interactively in tmux.

| Screen | Clean Neovim, three vertical splits | Neoblood review layout |
| --- | --- | --- |
| 148 × 25 | 22 / 75 / 49 plus two separators | 22 / 77 / 49 with backgrounds separating panes |
| 80 × 24 | 22 / 55 / 1 plus two separators | 80-column code pane, outline hidden, activity below |
| 80 × 24, focus | Window arrangement depends on commands or configuration | 80 columns and 21 code rows, same buffer and caret |

Those are pane widths including gutters. Neovim can be customized to reflow. The advantage here is a default policy that understands the purpose of each pane. At 80 × 24 review uses 12 code rows, four proposal rows, five activity rows and three rows for navigation and status. Focus recovers nine rows. The captures below render actual tmux cells. They omit the hardware cursor.

![Wide session with a review below code and activity on the right](wide.png)

![Same buffer after shrinking to 80 columns](compact.png)

[The layout function](../src/terminal/layout.blood) hides the outline below 144 columns, docks activity below the editor under 104 when there is room, and hides it on short screens. The next version should compute these thresholds from pane minima and user priorities. Preserve split ratios, active view, scroll anchors and keyboard focus when panes collapse. A hidden run keeps running and shows a count in the status line. An approval gets an explicit focusable surface and can never take a normal-mode keystroke by surprise.

### Rendering and editing costs

[The release probe](../src/demo/probe.blood) measured **3,563 bytes** to encode the initial 120 × 30 truecolor frame, **0** for a fresh repaint of the same content and **131** for one downward move. These are encoder bytes. They exclude terminal startup, input latency, emulator drawing and transport. The probe repaints the grid in memory and diffs output. A larger editor should also skip unchanged layout and painting work.

| Document size | Median replacement | p95 replacement |
| --- | ---: | ---: |
| 64 KiB | 0.94 µs | 1.15 µs |
| 1 MiB | 17.1 µs | 18.3 µs |
| 8 MiB | 193 µs | 265 µs |
| 32 MiB | 2.52 ms | 3.58 ms |

One local run used 10 warmup edits and 100 timed alternating one-byte replacements in the middle of an ASCII buffer with 16-byte lines. Only `Document.apply` is timed. [Blood’s document implementation](https://github.com/anomalyco/blood/blob/v0.0.19/pkg/ui/doc/doc.blood) constructs a new string per splice. The scratch view additionally clones and splits the document. Full keystroke latency and comparison with other editors require separate measurements.

Use [ui.doc](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/ui/doc) behind a small interface for the first editing tests. Before opening large workspaces, compare a chunked piece tree or rope with cached byte and newline counts. Support cheap snapshots, range reads, line lookup and grouped edits. Feed the highlighter and viewport only the ranges they need. Compare repeated edits at the beginning and middle, a megabyte-long line, multiline pastes, undo and background readers. Memory retained by history matters as much as throughput.

### Two compiler and environment findings

1. Blood rejected a dependency tree mounted on `/mnt/c` as differing from its lock. The same lock resolved on Linux storage. [The build helper](../tools/build.py) stages files in a temporary Linux directory. Use a Linux checkout for sustained development.
2. Providing `terminal.HostSys` from this external package failed with a reserved `.Unsafe` capability diagnostic on 0.0.19. [The Linux host](../src/terminal/host.blood) instead uses `std.sys.Tty`, polling and structured restoration with [terminal.Screen](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/terminal) for decoding and encoding. Idle resize can take about 100 ms to be noticed. Test a supported wake-driven host, signal handling, suspend, crashes, paste and terminal restoration before daily use. Check the higher-level [tui](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/tui) host separately. Pin the working compiler and rerun these tests on every upgrade.

## Architecture for the first usable release

A single editor loop owns document revisions, selections, views and undo. Input, extensions, language servers, ACP agents and Braki deliver typed events. Slow work runs outside that loop. Give input and permission decisions priority over progress messages. Coalesce obsolete diagnostics and token deltas while retaining final states, edits and errors.

| Boundary | Contract |
| --- | --- |
| Editor core | Commands produce an edit transaction against a snapshot. Validate every range, reject overlaps, remap selections and publish one revision and undo group per committed document. |
| Workspace | Track canonical roots, document identity, disk fingerprints and dirty state. Preserve encoding, BOM, final newline, CRLF and permissions. Refuse lossy loads. Recheck external changes before saving and test recovery after interruption. |
| Views | Separate buffer identity from view identity. Two views can share text and keep independent cursors, folds and scroll anchors. Map byte offsets to grapheme boundaries, display cells and negotiated LSP positions explicitly. |
| Compositor | Allocate cells to a split tree, tabs, docks and overlays. Paint syntax, selections, diagnostics, inline changes and the cursor in a deterministic order. Use the same rectangles for clipping and hit testing. |
| Protocols | Separate transports, request IDs and capability negotiation per child. Share a [JSON-RPC codec](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/jsonrpc). [LSP](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/#baseProtocol) uses a byte length header. ACP stdio uses newline framing. Braki has its own event format. |

**CLI quality.** Ship named Edit, Review and Run layouts. Keep the selected hunk in view when switching between side-by-side and unified diffs. Reserve a stable command surface for search, completion, errors and prompts. Keep agent transcripts virtualized and never scroll a reader away from older output. Restore the prior layout on closing a task. Offer truecolor, 256-color, monochrome and no-icon modes. Treat agent output and paths as untrusted text, strip control sequences and reserve raw terminal handling for a dedicated emulator. Pair [pty](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/pty) with [vt](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/vt) for interactive shells after verifying process cleanup and resizing. A PTY alone cannot render a child terminal.

**Modern development.** Start with project search, a fuzzy file and symbol picker, Git hunks, test output linked to locations, and LSP diagnostics, completion, rename and formatting. Use Blood itself as the first language with `blood lsp` and project tasks. Validate [tree_sitter](https://github.com/anomalyco/blood/tree/v0.0.19/pkg/tree_sitter) separately for each target grammar. Version 0.0.19 uses converted tables and bundles only the JavaScript external scanner. Defer debugger integration, notebooks and GUI rendering until navigation, editing and recovery work reliably.

### Blood extensions

Ship a small Blood SDK with a versioned manifest and typed messages. Start with trusted, statically linked commands like the width guard. Compile configuration and default extensions against the pinned toolchain. Keep activation, command names, scopes, keybindings and requested permissions in data so the host can inspect them before starting any code.

For separately installed extensions, prefer long-lived executables over an unstable shared-library ABI. Use a version handshake, lazy activation, request deadlines, bounded payloads, cancellation and restart. Cache declarations for the command palette. Offer reads of requested snapshot ranges, subscriptions to batched change deltas, diagnostics, decorations, commands and declarative panel content. Keep layout and raw escape sequences under editor control. Do not let a plugin block a keystroke.

A proposed change carries `documentId`, `baseRevision`, ranges in UTF-8 bytes, expected contents and replacement text. A newer revision requires refresh or explicit conflict resolution. For a multi-file operation, preflight all files, display conflicts and commit an undoable workspace transaction. Disk persistence needs a journal for partial failures. A successful in-memory undo cannot undo a shell command.

Blood effects are useful for testing and reviewing dependencies. Native extensions and agents may still access OS resources directly. Require trusted code initially. For untrusted distribution, evaluate a constrained WebAssembly host or OS sandbox with explicit imports and resource limits. A separate native process can isolate crashes while retaining the user’s full OS permissions.

### Deferred Neovim compatibility

**Decision.** Reserve an optional Blood extension for existing Lua and Vimscript commands. Keep it off by default. Native Vim motions, mappings, rendering, focus, undo, ACP and Braki work without it. With the adapter disabled, Neoblood never probes for or launches Neovim.

**Design now.** Give all extensions the same typed operations for command registration, cancellation, reading a versioned snapshot and submitting a patch. Keep Neovim buffer handles, API versions and MessagePack inside the adapter. The core owns the live document and every view. No continuous buffer synchronization is needed.

**First supported workflow.** Start with an explicitly invoked, synchronous command that transforms a single unsaved buffer, such as sorting imports. Publish tested plugin, command and Neovim versions together. Exclude whole user configurations, plugin managers, interactive pickers, floating windows, background callbacks, multi-file edits and commands that write files or run external tools.

1. The user enables a trusted plugin and selects a registered command. Capture the document ID, revision, text, filetype and selection. Keep the editor responsive throughout.
2. The adapter starts a disposable [headless worker](https://neovim.io/doc/user/starting/#--embed) with `nvim --embed --headless -u NONE -i NONE -n --noplugin`. Check `nvim_get_api_info` over [MessagePack-RPC](https://neovim.io/doc/user/api/), load only the approved plugin and populate an unnamed scratch buffer. No UI attaches.
3. Invoke the command, read the resulting lines, preserve the original line endings and compute a diff against the snapshot. Return a normal extension proposal. Discard an unchanged result. Quit the worker explicitly and enforce a shutdown deadline.
4. Show the diff in Neoblood. On acceptance, recheck document identity, revision and expected bytes. Commit one undo group. If the user edited meanwhile, discard the stale proposal and offer a fresh run. Cancellation, a missing executable, a crash or a timeout must leave the live buffer untouched and discard late replies.

**Trust boundary.** Review controls changes imported into Neoblood. A plugin still has the worker’s OS permissions and can cause side effects outside that review. Limit the pilot to trusted, explicitly approved plugins. Never auto-load a project’s configuration.

**Feasibility check.** A temporary RPC client running in Neovim 0.12.7 exercised separate Lua and Vimscript sort commands against scratch buffers. Both returned sorted lines without a UI. Closing the channel alone yielded exit status 1 in the first trial. Explicit `qa!` after reading the result yielded status 0 in both follow-up trials. This tested the worker protocol only. The Blood adapter and third-party plugin support remain future work.

### ACP as an editor service

Treat ACP as [Agent Client Protocol v1](https://agentclientprotocol.com/protocol/v1/overview), with Neoblood as the client. Model each session independently of the pane displaying it.

1. Launch an explicitly configured executable with an argument vector and a workspace directory. Read [newline-delimited JSON-RPC](https://agentclientprotocol.com/protocol/v1/transports) from stdout and drain stderr separately. Bound messages, queues and retained logs. Support concurrent requests in both directions.
2. [Initialize](https://agentclientprotocol.com/protocol/v1/initialization), negotiate a mutually supported version, authenticate if required, then [create a session](https://agentclientprotocol.com/protocol/v1/session-setup) with the chosen root. Load a previous session only when supported. Attach the explicit selection, file references or diff the user chose.
3. Send `session/prompt`, route `session/update` by session and tool-call ID, and handle [permission requests](https://agentclientprotocol.com/protocol/v1/tool-calls) even while a prompt is pending. Show the actual target and action. A tool progress notification or displayed diff is never authorization to replay an edit.
4. On [cancellation](https://agentclientprotocol.com/protocol/v1/prompt-turn), send `session/cancel`, resolve pending permissions as cancelled, accept final updates and wait for the prompt result. Time out a hung process and mark the session disconnected. Never replay a side-effecting request automatically.
5. Initially advertise no [file write](https://agentclientprotocol.com/protocol/v1/file-system) or [terminal](https://agentclientprotocol.com/protocol/v1/terminals) capability. Add scoped reads from the current buffer, including unsaved text only with permission. A later write handler must validate the path, compare the snapshot, obtain confirmation and report success only after actually applying the requested change. ACP has no editor revision field to enforce that check for us.

An agent with its own tools may write independently of ACP. Prefer a disposable working copy for such agents. Reconcile the resulting diff against both disk and dirty buffers. Record whether a change is proposed, already applied outside the editor, or committed locally.

### Braki as the workflow runner

Keep the current CLI usable through the Blood port. The [Braki project](https://braki.dev/) has separate concepts for diagrams, run planning, approvals and execution. The local Glass experiment demonstrates shared navigation and terminal rendering with simulated playback. It is a useful design reference. The installed runner remains the execution authority.

| Operation | Integration |
| --- | --- |
| Edit a diagram | Debounce `braki check - --safe` on the current text. Preview standalone SVG via `braki - --safe -o -` with time and output limits. Show source or a text summary in terminals without graphics. [Safe preview restrictions](https://github.com/kbrock84/braki#use-it) include imports. |
| Preview a saved workflow | Show the saved path, root, chosen agent, commands and limits. The installed 0.1.0-beta.1 printed 0 bytes on stdout and a human plan on stderr for [this example](../examples/review.braki) with `--plan --json`. [The runner](https://github.com/kbrock84/braki/blob/HEAD/src/running/mod.rs) returns before execution checks. Keep the plan as display text. |
| Run with a person | Start in an interactive terminal and leave approval prompts with Braki. The installed CLI also advertises `--tui`. Probe this per version. Do not synthesize keystrokes or force `--yes`, `--allow` or `--here` to make pipes work. |
| Observe a run | [Run events](https://github.com/kbrock84/braki/blob/HEAD/src/running/desk.rs) use JSON lines with `--json`. The inspected runner checks whether stdin is a terminal. Validate separate TTY input and piped stdout before depending on interactive event streaming. Fall back to the runner-owned terminal. |
| Review changes | Preserve Braki’s separate copy for edit-capable agents. Associate the run with its source revision, logs and result branch. Open a hunk review against the correct base, warn about dirty files and import selected changes through the same transaction path. |

For the Blood port, the highest-value addition would be a versioned machine interface for plans, ordered events, questions with stable IDs, approval responses, cancellation and final artifacts. Keep a shared contract test corpus for both implementations. The editor should expose a common run list and review surface. Braki owns graph traversal, branching, retries, budgets and step permissions. ACP owns interactive conversations. A workflow invoking an agent should never be launched a second time through ACP.

## Suggested sequence and stop conditions

| Milestone | Evidence needed to proceed |
| --- | --- |
| 1. Reliable editor | Open, edit, recover, save and reopen real files without silent data loss. Pass a published modal trace suite against clean Neovim. Exercise read-only files, CRLF, conflicting external changes, combining marks, emoji and tabs. |
| 2. Responsive workspace | Two views on one document, stable focus over resize, saved layouts and headless replay. Compare with clean Neovim and a configured setup on the same tasks. Test Windows Terminal through WSL, tmux, SSH and a native Linux terminal. |
| 3. Extensible core | Ship a Blood formatter or diagnostic extension out of process and one LSP server. Kill or stall each during typing. Reject stale edits and leave the editor usable. |
| 4. Agent-assisted editing | Drive a fake ACP peer through authentication, fragmented messages, an interleaved permission request, cancellation and disconnect. Then test one real agent on a disposable repository and demonstrate preview, accept and undo. |
| 5. Workflow review | Validate Braki questions, refusal, cancellation, failure and completion on a disposable project. Run the same fixtures against the Blood port when available. Keep the current CLI until both agree. |
| 6. Optional Neovim compatibility pilot | Start only after the native SDK and review path are stable and a specific plugin justifies the dependency. Match its output in standalone Neovim, verify one-step undo, reject stale results, kill a hung worker and pass native startup and editing tests with Neovim absent. |

**Proposed performance gates** are p95 input-to-frame-write under 16 ms for a 1 MiB file while streaming agent output, no redraw bytes while idle, and no lost focus or overlapping hit targets during resize. Measure p99 stalls, bytes emitted, peak memory and dropped events too. These are targets for the next build. If document copies dominate, change the buffer implementation before broadening features. Keep the optional compatibility pilot independent of the native release.

Start with a two-week engineering timebox for file safety, a differential motion suite and a terminal host test under load. Budget in months for a focused daily-use alpha, with a fresh estimate after that timebox. This recommendation assumes an experienced systems developer, Linux and WSL first, and no plugin parity commitment.
