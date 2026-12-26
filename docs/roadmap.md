# Neoblood product roadmap

Build a fast modal editor in Blood. Preserve familiar Neovim muscle memory where it helps. Use the freedom of a new terminal UI for file exploration, parallel development tasks and review. A user should always be able to open, edit and save a file offline with no agent, Braki or Neovim running.

The [demo stack](demo-stack.md) exercises the first five milestones. The [tour](../README.md) includes a live local Braki run. The milestones below describe the full product targets. Use the exact milestone title for GitHub intake. Each bullet can take several small tickets. [The delivery workflow](delivery.md) runs one ticket at a time.

## 1. Reliable editor

- **Welcome screen.** The [split drop and hand-cut wordmark](welcome.png) use [render.blood](https://github.com/kbrock84/render.blood). Keep the mark free of slogans. Preserve direct file opens, visible keyboard actions, reduced motion, small layouts and a text-only fallback. No agents launch at startup.
- **Trust the buffer.** Add recovery after an interrupted session, conflict resolution, grouped undo, large-file safeguards and accurate grapheme navigation. Preserve file metadata or ask before changing it. Publish edit and save regression cases.
- **Learn once.** Prioritize counts, operators and motions, text objects, visual selections, search, repeat, registers, marks, jumps and everyday Ex commands. Replay representative traces against clean Neovim. Document deliberate differences and configurable mappings. In particular, migrate the prototype’s `r` redo toward Vim’s replace and `Ctrl-R` redo.

Exit when a user can open, recover, edit, save and reopen real code without silent loss, and the documented modal traces pass.

## 2. Native file viewer and responsive workspace

- **Browse and preview.** Ship a first-party Blood file viewer that can occupy a sidebar, split or full screen. Start with directory navigation, hidden files, open in place or split, and a cancellable read-only preview. Keep the editing cursor and unsaved buffer intact. Surface permissions, symlinks and external changes. Add safe binary and large-file previews without forcing them through the text editor.
- **Manage a project.** Add incremental filtering, fuzzy find, sorting, Git status, diagnostics, bookmarks, multi-select, create, rename, move, copy and recoverable delete. Preview destructive operations, confirm target paths, handle collisions and preserve open-buffer identity. Test symlink cycles and interrupted operations.
- **Customize it.** Expose keymaps, commands, columns, sort and filter rules, ignore files, icons or plain text, preview providers, theme tokens and per-workspace layout. Keep sane defaults. Support Blood extensions through the same command and preview contracts as the native viewer.
- **Compose the terminal.** Add multiple views per document, tabs, splits, dockable panels, per-pane minimum sizes, saved layouts, focus history and a keyboard command palette. Under pressure collapse lower-priority panes, retain scroll anchors and show background task counts. A running task must never steal input focus.
- **Blood visual identity.** Carry the welcome screen’s deep oxblood, warm ivory and crimson through status, selection and review. Make the palette replaceable. Keep diff, error, focus and approval states distinct with labels and shapes in monochrome. Test truecolor, limited color, ASCII fallback, tmux, SSH and WSL. Measure changed cells, frame bytes, idle output and input latency.

Exit when keyboard-only browsing, preview, file operations and editing survive a narrow-to-wide resize, a large directory and an external rename without losing work.

## 3. Blood extensions and language intelligence

- Stabilize typed commands, snapshots, view contributions, capabilities and revision-checked edit transactions. Keep one undo path for keyboard, extensions and accepted agent edits. Isolate third-party work, time out stalled calls and reject stale edits.
- Build a general LSP client. Start with `blood lsp`, negotiate capabilities and test UTF-16 positions. Add diagnostics, hover, definition, symbols and folds as supported. Validate a second language server. Keep RPC traffic off the input loop.

Exit when a Blood extension and a language server can both restart mid-edit without corrupting state or blocking typing.

## 4. OpenCode and multi-provider ACP

- Make [OpenCode](https://opencode.ai/docs/cli/acp/) a first-class preset using `opencode acp` over stdio. Provide explicit setup, connection status, model selection when advertised, cancellation and reconnect. Authentication belongs to the provider. Do not collect secrets in buffers or logs.
- Support named [ACP](https://agentclientprotocol.com/) providers with executable and argument arrays, capability negotiation, session isolation, concurrent runs, streaming, tool permissions and clear disconnect errors. Test OpenCode and at least one independent ACP agent against the same contract. No hard-coded provider assumptions in the editor core.
- Present context selection, tool activity, approval prompts and proposed file changes alongside the source. Queue decisions for explicit review. Preview before applying, revalidate the revision and support undo. Keep free-form agent output separate from executable commands.

Exit with a fake peer covering fragmented input, denials, cancellation and disconnect, then demonstrate two real providers on disposable projects.

## 5. Braki workflow workspace

Next focus is the [agent workspace](agent-harness.md). The [durable worker plan](durable-worker.md) covers unattended execution on local and cloud machines. Start with a structured Braki run and an offline recovery test. Add provider adapters one at a time, keeping the same consent, cancellation and review controls across local and cloud work.

- Braki owns workflow steps, permissions, parallelism, retries and budgets. Neoblood displays plans, status, logs, pending questions, patch previews and a review queue. ACP owns conversation sessions. Do not dispatch the same job twice.
- Start with the existing CLI and [delivery graph](../workflows/deliver.braki). Test refusal, failure, cancellation and ordered events. Exercise the same fixtures against the Blood port when available. If stable machine-readable questions, events or artifacts need new upstream support, propose a small focused PR to [Braki](https://github.com/kbrock84/braki) with a reproducer.

Exit when one workflow runs start to finish without blocking normal editing or hiding a permission request.

## 6. Deferred Neovim compatibility

Pilot one named plugin only after the native extension contract is stable. A separate optional headless Neovim process may return proposed changes through the same guarded API. Keep startup, rendering, native extensions and workflow execution independent. See the [compatibility design](feasibility.md#deferred-neovim-compatibility).

## Review standard across milestones

Prefer one small, reversible behavior change with regression evidence. Use the [architecture](architecture.svg) and [performance targets](feasibility.md#suggested-sequence-and-stop-conditions) as design guides. Bring ambiguous scope, a required change outside the active milestone, or a large inseparable diff to the maintainer with a reason. Never quietly expand the ticket.
