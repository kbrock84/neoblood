# Neoblood diagrams

Select a diagram to open its editable Braki source. Each full-size SVG is also available separately.

## From a keypress to the next frame

Neoblood owns editing, window focus and drawing. External tools propose changes against a specific buffer revision. The [original Neovim comparison](../feasibility.md#architecture-comparison) includes deferred compatibility work.

[![The terminal host routes input to the active window. Edits and accepted proposals update versioned text before the next frame.](architecture.braki.svg)](architecture.braki)

[Full-size SVG](architecture.braki.svg)

## Navigation and language tools

[Resize panes](https://github.com/kbrock84/neoblood/pull/23) and [Space shortcuts](https://github.com/kbrock84/neoblood/pull/47) share window actions. [Braki syntax](https://github.com/kbrock84/neoblood/pull/29) and [C highlighting](https://github.com/kbrock84/neoblood/pull/39) feed the editor. [Floating menus](https://github.com/kbrock84/neoblood/pull/40) preserve the underlying panes. The [public tour](https://github.com/kbrock84/neoblood/pull/21) covers the earlier merged demos.

[![Pane shortcuts move focus or resize windows. Language services supply information for highlighting and floating views.](workspace.braki.svg)](workspace.braki)

[Full-size SVG](workspace.braki.svg)

## Blood Hunt

[Practice fights](https://github.com/kbrock84/neoblood/pull/31) grew into [navigable rooms](https://github.com/kbrock84/neoblood/pull/33), [animated sprites](https://github.com/kbrock84/neoblood/pull/35) and [generated runs](https://github.com/kbrock84/neoblood/pull/41).

[![The tutorial interprets Vim motions as movement, resolves a turn and redraws the dungeon. Defeat resets the run.](hunt.braki.svg)](hunt.braki)

[Full-size SVG](hunt.braki.svg)

## Who owns a run?

[Quick runs](https://github.com/kbrock84/neoblood/pull/25), [attached events](https://github.com/kbrock84/neoblood/pull/43), [the workspace](https://github.com/kbrock84/neoblood/pull/44) and [ACP clients](https://github.com/kbrock84/neoblood/pull/45) are in review. See the [harness design](https://github.com/kbrock84/neoblood/pull/27), [durable architecture](https://github.com/kbrock84/neoblood/pull/49) and [recovery experiment](https://github.com/kbrock84/neoblood/pull/51).

[![Direct ACP chat, attached workflows and a proposed durable worker have different owners and disconnect behavior.](agents.braki.svg)](agents.braki)

[Full-size SVG](agents.braki.svg)

## Sprite updates

Noctty and other terminals that scale Kitty graphics can blend an old pose through holes in a transparent patch. Blood Hunt covers the changed rectangle with current pixels, including the floor around the sprite. Other scenes still use sparse patches.

[![Compare the latest board to the retained base and send an opaque crop or a new base.](sprites.braki.svg)](sprites.braki)

## Windows Terminal over WSL

The editor keeps ownership of input and the text grid. A positive SIXEL response and valid dimensions enable pixels. When a menu covers an image, repaint the text cells it occupied. If an image cannot be encoded, fall back to the cell layout.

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
