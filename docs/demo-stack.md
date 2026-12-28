# Reviewing the demo stack

Review each branch against the preceding branch. The last branch contains all five slices plus the language and live chat follow-ups. The original stack has landed on main. The editor works without running the optional tools.

| Branch | Try it |
| --- | --- |
| `feat/blood-styling` | Open the editor, then press `d` during the animation. |
| `demo/01-editor` | Edit a disposable file. Try `2dw`, `u`, Ctrl-R, `/word` and `:wq`. |
| `demo/02-workspace` | Enter `f`, filter with `/`, split with `v`, shrink the window and return with `:other`. |
| `demo/03-intelligence` | Run `:extension` in the demo. Modify the buffer and try accepting the old proposal. Run `:lsp` on a real Blood file. |
| `demo/04-acp` | Use `:opencode` or `:acp codex` to test setup without sending a prompt. |
| `demo/05-braki` | Press `W` in a fresh demo, use `:yes` or `:no` at each question, inspect `:log`, then review and undo. |
| `demo/06-languages` | Try `:symbols` on examples/pulse.md and `:lsp` on examples/pulse.c. |
| `demo/07-live-acp` | Connect with `:chat codex`, then press Ctrl-G to reply. |
| `demo/08-extensions` | Press Space for commands or Space ? for the guide. |
| `demo/09-finder` | Open the file picker with Ctrl-P and split with Ctrl-V. |
| `demo/10-windows` | Press Ctrl-W v, move with Ctrl-W l and close with Ctrl-W c. |
| `demo/11-vim-keys` | Run `make install-user`. Launch `neoblood` and press t for the tutor. |

## Carry a fix forward

Start from a clean checkout. Commit and push a change on the lowest affected branch. The following Bash example carries a change to the editor through the four branches above it. Skip branches below the changed branch. A conflict stops the sequence at the affected layer. Resolve, retest and continue from there. No force pushes are needed.

```bash
(
  set -e
  test -z "$(git status --porcelain)"
  git fetch origin
  base=demo/01-editor
  for next in demo/02-workspace demo/03-intelligence demo/04-acp demo/05-braki demo/06-languages demo/07-live-acp demo/08-extensions demo/09-finder demo/10-windows demo/11-vim-keys
  do
    git switch "$next"
    git merge --ff-only "origin/$next"
    git merge --no-edit "$base"
    make ci
    git push origin "$next"
    base=$next
  done
)
```

Merge bottom up, using merge commits to preserve ancestry. Retarget the child PR to main once its base is merged. If a parent is squash-merged, rebuild the child from its own commits on the new base before proceeding.

## Scope

This stack demonstrates the roadmap paths. It does not aim at complete Vim semantics. The editor limits text to 1 MiB. Two editable panes can share a document or display separate buffers. Directory listings and recovery checkpoints are synchronous. The Git view is a status command. Servers restart per request and results appear in the dock. Extensions are trusted executables and cannot draw directly into the terminal. Individual agent turns have a 120-second deadline, idle chats stay connected until cancelled or disconnected, a question expires in 90 seconds, and edits exceeding the review area cannot be applied. The app uses a Linux C boundary for filesystem checks and nonblocking sockets. Optional Python adapters host external protocols. The editor core, decisions, UI and sample extension are Blood.

## Braki integration proposal

The Rust CLI and Blood port provide JSON step events. Both still emit permission questions and numbered choices as unterminated text on stderr. To reproduce in a disposable copy, run `braki run examples/repair.braki --json` interactively and stop at the first permission request. The question is absent from stdout. Redirect stdin from /dev/null and the same request is refused. Neither invocation requires an agent. Do not approve commands from the project root.

For a focused upstream PR, add an opt-in bidirectional mode with a stable question ID, step ID, structured argv, one-shot options, explicit response IDs and cancellation on EOF. Keep permission ownership in Braki. Add cross-CLI fixtures for refusal, duplicate and out-of-order responses and malformed input. The background adapter runs only the known local repair graph. The project workflow picker hands the terminal to Braki for full-screen review and execution of other graphs. Braki owns all approval and input in that mode. The adapter pins the example bytes and checks the exact prompt sequence. When intentionally changing that graph, update both the fixture digest and the expected command prompts, then run both CLI suites.
