# Neoblood diagrams

Select a diagram to open its editable Braki source. Each full-size SVG is also available separately.

## Build options

[![The default build includes the editor, Braki and Drip on Linux x86-64, Linux ARM64 and Apple Silicon.](build.braki.svg)](build.braki)

[Full-size SVG](build.braki.svg)

[![Browse, approve and activate a library extension.](library.braki.svg)](library.braki)

[![Choose and activate editor and extension updates.](updates.braki.svg)](updates.braki)

## Document previews

[![Preview SVG, PNG, JPEG and Markdown from Files, the finder or a buffer.](previews.braki.svg)](previews.braki)

## Native workers

[![Choose an action provider.](capabilities.braki.svg)](capabilities.braki)

[![Blood workers resolve user tools and return typed events to the editor.](workers.braki.svg)](workers.braki)

[Full-size SVG](workers.braki.svg)

## From a keypress to the next frame

[![Project search routes the active query to bgrep or a user-selected finder.](search.braki.svg)](search.braki)

Neoblood owns editing, window focus and drawing. External tools propose changes against a specific buffer revision. The [original Neovim comparison](../feasibility.md#architecture-comparison) includes deferred compatibility work.

[![The terminal host routes input to the active window. Edits and accepted proposals update versioned text before the next frame.](architecture.braki.svg)](architecture.braki)

[Full-size SVG](architecture.braki.svg)

[![Write the current file or all modified buffers. Preserve extended attributes and keep the editor open on failure.](save.braki.svg)](save.braki)

## Worktrees

[![Browse local and global worktrees, switch workspaces or remove a linked checkout.](worktrees.braki.svg)](worktrees.braki)

[![Move a chat or assign checkout access.](worktree-agents.braki.svg)](worktree-agents.braki)

## Bloodgraph Studio

[![A local pairing opens the saved workflow in Neoblood. Terminal review gates execution.](studio.braki.svg)](studio.braki)

[Full-size SVG](studio.braki.svg)

## Navigation and language tools

[Resize panes](https://github.com/kbrock84/neoblood/pull/23) and [Space shortcuts](https://github.com/kbrock84/neoblood/pull/47) share window actions. [Braki syntax](https://github.com/kbrock84/neoblood/pull/29) and [C highlighting](https://github.com/kbrock84/neoblood/pull/39) feed the editor. [Floating menus](https://github.com/kbrock84/neoblood/pull/40) preserve the underlying panes. The [public tour](https://github.com/kbrock84/neoblood/pull/21) covers the earlier merged demos.

[![Pane shortcuts move focus or resize windows. Language services supply information for highlighting and floating views.](workspace.braki.svg)](workspace.braki)

[Full-size SVG](workspace.braki.svg)

## Terminal buffers

[![A local shell writes into a Blood cell grid. Visible panes follow live output, hidden buffers continue running and Normal mode provides searchable scrollback.](terminal.braki.svg)](terminal.braki)

[Full-size SVG](terminal.braki.svg)

## Code navigation and review

[![Search, preview and apply a substitution as one undoable edit.](substitute.braki.svg)](substitute.braki)

[![Counts and operators follow a motion through a buffer, a search or a file jump.](motions.braki.svg)](motions.braki)

[![Follow a PR from GitHub through Braki, agent comments and the local diff.](pulls.braki.svg)](pulls.braki)

[![Line notes and the unified or split diff use a buffer snapshot without writing annotations to the file.](line-review.braki.svg)](line-review.braki)

## Cloud agents

[![Sign in, hand off a task or browse recent Grok Build agents.](cloud.braki.svg)](cloud.braki)

## Agent conversations

[![Find old conversations, resume a session or bring its transcript into a new chat.](history.braki.svg)](history.braki)

[![Choose separate Cursor or Grok Build clients for ACP.](providers.braki.svg)](providers.braki)

[![Focus a chat, edit its draft with Vim commands, and send it to a provider.](chat.braki.svg)](chat.braki)

[![The session advertises available model and effort choices to the picker.](options.braki.svg)](options.braki)

[![Attach a file, selection or line to a draft before sending it.](context.braki.svg)](context.braki)

[![Format Markdown tables and code, fold each turn and inspect individual tool results.](transcript.braki.svg)](transcript.braki)

## Blood Hunt

[Practice fights](https://github.com/kbrock84/neoblood/pull/31) grew into [navigable rooms](https://github.com/kbrock84/neoblood/pull/33), [animated sprites](https://github.com/kbrock84/neoblood/pull/35) and [generated runs](https://github.com/kbrock84/neoblood/pull/41).

[![The tutorial interprets Vim motions as movement, resolves a turn and redraws the dungeon. Defeat resets the run.](hunt.braki.svg)](hunt.braki)

[Full-size SVG](hunt.braki.svg)

### Reading the stone

The floor stores each line once. A shadow along the upper edge of each letter and a lighter lower edge make the grooves visible against the stone. Mint marks the next word motions. Gold marks the available characters while you aim with `f` or `F`.

[![Cached inscriptions share their letters with the motion resolver. The room highlights reachable tiles while the map distinguishes creatures from letters.](engraving.braki.svg)](engraving.braki)

## Building a workflow

[![Neoblood turns streamed ACP steps into a graph, checks the plan with Braki and waits for the user to revise, edit or run it.](builder.braki.svg)](builder.braki)

[Full-size SVG](builder.braki.svg)

## Workflow-first chat

[![The same ACP conversation can answer directly, design a plan or ask a second agent to design it. A checked plan opens in Braki for approval.](workflow-chat.braki.svg)](workflow-chat.braki)

[Full-size SVG](workflow-chat.braki.svg)

## Who owns a run?

[Quick runs](https://github.com/kbrock84/neoblood/pull/25), [attached events](https://github.com/kbrock84/neoblood/pull/43), [the workspace](https://github.com/kbrock84/neoblood/pull/44) and [ACP clients](https://github.com/kbrock84/neoblood/pull/45) are in review. See the [harness design](https://github.com/kbrock84/neoblood/pull/27), [durable architecture](https://github.com/kbrock84/neoblood/pull/49) and [recovery experiment](https://github.com/kbrock84/neoblood/pull/51).

[![Direct ACP chat, attached workflows and a proposed durable worker have different owners and disconnect behavior.](agents.braki.svg)](agents.braki)

[Full-size SVG](agents.braki.svg)

## Sprite updates

Noctty and other terminals that scale Kitty graphics can blend an old pose through holes in a transparent patch. Blood Hunt covers the changed rectangle with current pixels, including the floor around the sprite. Other scenes still use sparse patches.

[![Compare the latest board to the retained base and send an opaque crop or a new base.](sprites.braki.svg)](sprites.braki)

## Windows Terminal over WSL

The editor keeps ownership of input and the text grid. A positive SIXEL response and valid dimensions enable pixels. The sidebar, pulse and workflow graph use the physical cell aspect for drawing and the reported SIXEL size for output. A saved aspect can cover missing PTY measurements. The workflow graph uses render.blood to place native text over the SIXEL card backgrounds. The tutor and splash keep their pixel artwork on supported terminals. Without a usable pixel placement the intro draws its scratch and drips in ASCII, while the tutor can use half blocks. When a menu covers an image, repaint the text cells it occupied.

[![Terminal replies select SIXEL on Windows Terminal. The grid restores the previous rectangle when artwork moves.](sixel.braki.svg)](sixel.braki)

## Updating diagrams

For each change, review the affected diagram. Update the source when ownership, data flow, behavior or recovery changes. Cover new paths here and link the relevant diagram in the pull request. Describe a proposed integration separately from a working one.

The **Braki diagrams** check publishes a downloadable SVG and its source for each push and pull request. This map counts changed files by directory. Renames count as a removal and an addition. It complements the manually maintained behavior diagrams above.

Regenerate from the repository root with the Blood build of [Braki](https://github.com/kbrock84/braki/blob/main/blood/README.md).

```sh
for f in docs/diagrams/*.braki; do
  braki - --safe -o - < "$f" > "$f.svg" || exit 1
done
```

## Development releases

[![Candidate builds test the next patch. Only a successful build of the current main commit can update the version and tag.](dev-release.braki.svg)](dev-release.braki)

[Full-size SVG](dev-release.braki.svg)

## Custom Braki commands

[![Register a workflow, review its plan and run a custom step.](commands.braki.svg)](commands.braki)

[Full-size SVG](commands.braki.svg)
