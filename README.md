# Neoblood

A modal terminal editor written in [Blood](https://blood-lang.org/). Browse a project, keep edits in tabs and review changes in a split. It also has an in-memory demo for trying responsive layouts and reviewing a change from a Blood extension.

## Install

For a full build, install Git, curl, tar, shasum and Node.js 22.12+.

- **[Apple Silicon macOS 15+](#apple-silicon-macos)** — Run `xcode-select --install` for the Xcode Command Line Tools. Use Apple's built-in Make.
- **[Linux x86-64, Linux ARM64 or Ubuntu in WSL](#start-on-linux-or-ubuntu-in-wsl)** — Install Make, Clang 16+ and LLD. In WSL, clone under your Linux home directory.

```sh
git clone https://github.com/kbrock84/neoblood.git
cd neoblood
make
./neoblood
```

`make` sets up [Blood](#build-neoblood) and builds Neoblood, Braki and Drip. For the editor alone, use `make build` without Node.js. Python is only needed for optional development tools and test suites.

To launch `neoblood` from any project, press `q` on the welcome screen to quit, then run `make install-user`. This links `~/.local/bin/neoblood` to the checkout. It leaves any other launcher at that path untouched. Add `export PATH="$HOME/.local/bin:$PATH"` to your shell profile if needed. Rerun `make` after switching branches.

**Updates**  Press `Space x u` or run `:update`. Choose All and approve with `:yes` to build the latest GitHub `main` and update your installed library extensions. Reopen with `~/.local/bin/neoblood`. The original checkout stays untouched. [How updates work](docs/extensions.md#update-neoblood).

[Product roadmap](docs/roadmap.md) · [Deliver a GitHub ticket with Braki](docs/delivery.md) · [Runnable graph](workflows/deliver.braki)

![Neoblood welcome screen with the split drop and hand-cut lettering](docs/welcome.png)

[Architecture and flow diagrams](docs/diagrams/README.md)

<details>
<summary>View the architecture in Braki</summary>

[![Architecture and data flow](docs/diagrams/architecture.braki.svg)](docs/diagrams/architecture.braki)

</details>

## Start with the keys

The launcher keeps your project's working directory and discovers the optional private ACP clients. Without the launcher, use `./neoblood` from the checkout.

```sh
neoblood             # press t to play Blood Hunt
neoblood .           # browse this project
neoblood README.md   # open a file directly
neoblood --demo      # agent and workflow demo
```

Press Esc to return to normal mode. **Space shows the shortcut menu**. Use `Space t` to practice, `Space ?` to search the guide, `Ctrl-P` to find a file and `Space w` to reveal pane controls. These are sequences. Release each key before pressing the next.

![The built-in shortcuts](docs/keys.png)

## Worktrees

Launch from your projects folder. Press **Space pw** for a flat list of nested checkouts, **Space pg** for all known worktrees and **Space pp** to jump back. **Space po** lists open workspaces with their pending work. Press **x** in the list to review removal of a linked checkout. [Browse, pin, create and remove worktrees](docs/worktrees.md).

Use **Space ag** to follow a chat across workspaces or **Space aw** to move it and choose whether the provider can work in the checkout. [Agent access and local history](docs/worktrees.md#agent-sessions).

## Blood Hunt

Press `t` on the welcome screen, `Space t` from a buffer or run `:Tutor`. Each floor opens on a paused lesson. Read the moves and press `Space` to begin. Use `L` to revisit the lesson. Monsters move on a clock. Press `P` to pause or `?` for a guide you can page through with `h` and `l`. Follow the mint glow with `w` and `e` across INK. Type `fx` to jump to the little x, then `x` to kill the bat. Pack a flask with `f+`, move down with `4j`, then use `f>` and Enter to descend. Press `p` to drink when wounded.

![The first floor of a Blood Hunt run with a full map](docs/dungeon.png)

The [camera](docs/blood-hunt.md) follows you across a generated 33 × 17 floor. Press `m` to see a route to your next objective and the first movement command. Find the gold seals, defeat the guardian and take the stairs (`>`). Each kill raises your level. Word and character jumps stay on your visible row. Press `f` to light targets to the right or `F` for the left. Later skills include `dd` to cut across a row, `/hex` and `n` to travel by portal, `Vjd` to sweep two rows, `Ctrl-W v` to summon a twin and `Ctrl-W w` to trade places. At level eight, `u` rewinds one living turn per floor. Later kills heal one life. The Red King returns every eighth floor.

- Each action advances the enemies one beat. Idle enemies keep moving, even with `NEOBLOOD_MOTION=0`. Dodge red tiles or interrupt an attack with `x` from an adjacent tile. Diagonals count. Try `:set difficulty=story` to learn without taking damage.
- Press `a` for [local agent spells](docs/blood-hunt.md#agent-spells). GPT shields you, Grok blasts exposed enemies, Claude leaves a decoy and OpenCode has a free special on every floor. These spells never contact real agents.
- Press `v` to aim with `hjkl`. Use `y` to turn an inscription into mana, `d` to cut targets or `c` to blink to your cursor. Try `j` from the entrance and press Enter at the well (`%`). Explore for bells (`^`) and relics (`?`).
- `?` lists your skills. `Esc` cancels a combo. `Enter` waits or descends from unlocked stairs. In plain text, `@` marks you, `M` the monster, uppercase `W A H` and `*` the seals, and `+` a healing flask.
- Wounds persist. Death ends your run. Press `Enter` for a fresh map and starting skills. Switch buffers to keep a live run in memory. `Space t` resumes it and `q` discards it.
- Try 100 × 24 or larger for the side map. At 60 × 23 and up, render.blood draws the terrain, monsters and attacks. Direct Kitty, Ghostty and SIXEL-capable Windows Terminal sessions show full pixel art. Color terminals without image support use miniature sprites. Use `NEOBLOOD_MOTION=0` for still frames.

The dungeon gives Vim commands game effects. For hands-on editing with the real commands, open `:Practice` or `Space pt` for eight scratch-buffer drills.

## Five-minute tour

Run `make demo` from the repository root. A 120 × 28 terminal gives the editing and review panes room to sit together. In a small window, the dock moves below the code. To start the demo directly, run `./neoblood --demo`.

1. Press `W` to run [repair.braki](examples/repair.braki) in a temporary Blood project. The standard build includes Braki. The initial sample runs entirely offline.
2. Read each request and type `:yes` or `:no`. Braki runs the approved steps, inspects the sample, asks about the change and tests the fix. Try `:log`, `:tasks` and `:cancel`. Typing still edits the buffer while work proceeds.
3. Review the red and green lines. Use `:accept` to apply, `u` to undo or `:reject` to discard. Any intervening edit invalidates the proposal.
4. Press `Space e` to explore the project, `v` to open a split and `\` for commands. Try `:extension`, `:lsp` on a Blood package and `:git` inside a repository.
5. Try `:opencode`, `:acp codex`, `:acp claude` or `:acp cursor` to check a provider connection. A prompt is a separate, explicit action. See the [provider setup](#opencode-and-acp).

![Braki run after two passing tests with inline review](docs/workbench.png)

Use `:plan` to inspect [the milestone delivery graph](workflows/deliver.braki) without dispatching agents. `:plan path/to/file.braki` previews another trusted graph. `:flow` (or `W`) only runs the bundled repair graph on the original demo. The adapter recognizes its exact prompts and verifies the expected two-test result. Braki may retain logs in its own state directory. The [stack guide](docs/demo-stack.md) covers scope, limitations, review order, updating dependent PRs and a proposed upstream permission API.

## Run from Bloodgraph Studio

[Studio](https://bloodgraph.dev/studio/) edits and validates Braki workflows in
the browser. From a trusted project, run `bloodgraph edit --neoblood` with
this Neoblood build, Bloodgraph and its `braki` alias on PATH. The private
link connects Studio to your local .braki files. Keep it private. Save a
project copy and select a terminal review mode.

| Review | Equivalent local command | Approval |
| --- | --- | --- |
| Agent workspace | `neoblood --workflow check.braki` | Review each request with `y` then Enter or decline with `d` |
| Full Braki review | `neoblood --workflow-tui check.braki` | Approve the entire plan or decline with `n` |

Both modes require a saved, regular, project-relative workflow. Use full review
for questions, conditions, loops or editing agents. The terminal shows the
actual run outcome. Return to editing with `e` in the agent workspace or `q`
after the full review. Quit Neoblood with `:q` before sending another review.
Press Ctrl+C in the waiting bridge terminal to end the connection.

[Studio diagram](docs/diagrams/studio.braki.svg) · [Editable source](docs/diagrams/studio.braki)

## Custom Braki commands

[Add a workflow to the command palette](examples/braki-commands/README.md) and run it with `:braki summary` or your own Space shortcut. Use the Blood step SDK to turn earlier results into structured data for the next step.

## Build a workflow with an agent

**From any ACP chat**, press Esc then **Space wf** (`:workflow`) to turn on [workflow-first chat](docs/builder.md#workflow-first-chat). Send a task with Enter in Normal mode. Watch the graph form, review approvals, then press **i** after the run to continue in the same conversation. Follow-ups can get a direct answer or a new plan. **Space wf** again returns to ordinary chat.

**To design a draft separately**, press **Space wb** or type `:builder`. From the full agent workspace (`Space af`), press `b`. Choose an installed ACP provider. Ask a question or describe a workflow. Tab inserts an example. Press **Esc** then **Enter** to send, just as in the side pane.

> Check the diff, run tests and a Codex review in parallel, then summarize.

The workflow is on the left and the designer chat is on the right. Press **Ctrl-H** for the graph, **Ctrl-L** for chat or **Ctrl-G** to zoom the conversation. Below 106 columns the graph stacks above the input. You can write a follow-up while steps arrive. In Insert mode, Enter adds a line. Sending during generation keeps your draft until the designer finishes.

If the designer produces an invalid step or graph, Neoblood shows the error in chat and can ask the same designer for one correction. This extra turn can be billable. A rejected preview disappears. Press **Ctrl-H** then **p** to reopen the previous checked plan.

| Key | In the [workflow builder](docs/diagrams/builder.braki.svg) |
| --- | --- |
| Enter | Add a line in Insert mode or send in Normal mode |
| Esc / Ctrl-H | Switch to Vim Normal mode / focus graph review |
| Up / `i` | Read chat history from the first input line / resume typing |
| `/` / `@` | Insert an advertised skill / a file path without its contents |
| Space aj | Switch conversations. Type `builder` to find workflow chats |
| `:designer`, Space am, Space ae | Change the next designer, model or effort |
| `:designer`, `:model`, `:effort`, `:harnesses` | Open settings from the prompt in Normal mode |
| `m`, `f`, `v` | From graph review, choose the designer model, designer effort or a workflow agent setting |
| Ctrl-X in `v` | Refresh Cursor Unified models from `grok models`. The first lookup is automatic |
| Ctrl-G in `v` | Refresh Antigravity models and efforts with `agy models` |
| Ctrl-R in `v` | Refresh GPT models and efforts from the installed Codex CLI |
| Enter / Ctrl-A in `v` | Insert a requirement for one step / every step using that provider |
| `c` / PgUp, PgDn | Toggle the conversation from review / scroll it |
| `h j k l` / Enter | Move through the graph / read the full checked step, model settings and prompt |
| `i` / `p` / `P` | Reply or retry / view an older plan / return to a newer plan |
| `r` / `x` | Request a run of this checked draft / cancel generation or an attached run |
| `e` / `w` | Open an unsaved copy / run the saved workflow open in the editor |
| `n` / Esc | From review, cycle through workspace tasks, with one entry per builder chat / return to the editor |

The designer can ask for clarification without replacing your plan. Each turn sends the request, up to eight recent exchanges, the last checked graph and installed workflow model choices to a fresh private ACP session. Your current buffer stays private. Use `:chats builder` to find a conversation by its first prompt. Worktree history keeps the conversation and plan context across restarts. Use `e` then `:w` to keep a runnable file.

The designer and the agents that carry out each step can use different tools and models. See [model setup, local verification and the ACP response format](docs/builder.md). Braki checks the plan without running it, including the five-stage, four-branch graph limits and the selected harnesses. Agent calls can be billable. Review the run and each step before approving with `y` then Enter, or press `d` to deny. After the run finishes or stops, press **i** to refine the original draft. To run manual changes instead, save the file, press `Space af` and then `w`.

## Quick-run a Braki workflow

Press **Space w w** or type `:braki` and press Enter. The picker searches saved `.braki` files from the launch directory, listing `workflows/` first. Type part of a name and use Ctrl-N / Ctrl-P to move. At 88 columns or wider the picker previews the source.

| Key | Action |
| --- | --- |
| Enter | Open Braki's full-screen review of the selected workflow |
| Ctrl-O | Show a plan in the task dock without running steps |
| Ctrl-V | Open the graph for editing in a split |
| Esc | Close the picker |

Try it from this checkout. Type `quick` in the picker and press Enter. [Quick check](workflows/quick-check.braki) only runs `braki --version`. Review the command, press y, then Enter to approve or n to decline. Press q on the result screen to return to the same buffers. Braki handles questions and cancellation.

Use trusted projects only. Braki's TUI approval covers the entire run, including branches, retries and substituted arguments. Save the selected workflow and finish active tasks first. Other unsaved edits stay in memory. The editor pauses while Braki owns the terminal. It runs `braki run ./PATH --tui --agent gpt` from the project root. Workflows can change files on disk. Neoblood checks for external changes on save.

Use `make with-braki` or put a Braki build with `run --tui` on PATH. To test the real terminal handoff, run `python3 tools/quick_runner.py --live`.

## Build Neoblood

Make handles Blood for you. It reads the editor version from [package.blood](package.blood), reuses a matching toolchain or downloads the [official release](https://github.com/anomalyco/blood/releases) into `.blood/toolchains` and checks its SHA-256 before extraction. Subsequent builds reuse the cached compiler. Your global Blood installation stays unchanged.

Use `./.blood/bin/blood` for direct commands in this checkout, for example `./.blood/bin/blood test`. If a newer global launcher rejects the project's pin, pull the latest `main` and run `make` again. An explicit `make BLOOD=/absolute/path/to/blood` skips compiler setup.

### Apple Silicon macOS

Use a native arm64 terminal. Check that `clang --version` reports Clang 16 or newer, then follow the [install steps](#install).

Run `./neoblood --demo`. Press `Space af` then `r` for a local parallel run. Use `make demo-languages` to configure the language servers and `make demo-clients` for the private ACP tools. Each provider needs its own login to send prompts.

### Start on Linux or Ubuntu in WSL

Use a recent glibc distribution with procfs, such as Ubuntu 24.04, on x86-64 (Intel Haswell, AMD Zen or newer) or ARM64 with dot product instructions. Follow the [install steps](#install) on the Linux filesystem, for example in `~/repos`. The first build may need GitHub access to fetch the dependencies in [package.lock](package.lock).

On **Omalauncher**, open the Arch Linux terminal. Check that `uname -sm` reports
`Linux aarch64` or `Linux arm64`. Install the dependencies in Arch and keep the
checkout under your Linux home directory. Run the package command as root
or prefix it with `sudo` if needed.

```sh
pacman -S --needed base-devel git curl perl clang lld nodejs
```

Then follow the [install steps](#install). If you already cloned the repository,
run `git pull --ff-only` and `make` there. On a memory-constrained device use
`BLOOD_JOBS=1 make`. The ARM64 target is Linux inside Omalauncher. A native
Android shell with Bionic needs a different toolchain.

[Build targets and bundled CLI paths](#workflow-tools).

### Edit your first file

Open `./neoblood notes.txt` from the checkout. Press `i`, type a line, press `Esc`, then type `:wq` and press Enter. A missing file is created only on save. Use `./neoblood -- -notes` for a filename starting with a dash.

| Keys | Action |
| --- | --- |
| `h j k l` or arrows | Move in normal mode |
| `0`, `$`, `G` | Go to the start of the line, end of the line or last line |
| `i`, `a`, `Esc` | Insert before the cursor, append after it or return to normal mode |
| `x`, `r`, `u`, `Ctrl-R` | Delete or replace a grapheme, undo a group, redo |
| `f F t T`, `; ,` | Find or stop before a character, repeat or reverse |
| `W B E`, `^` | Whitespace-delimited words and first nonblank |
| `Ctrl-D/U`, `Ctrl-F/B` | Half-page and full-page movement |
| `yy`, `yiw`, visual `y` | Yank a line, word or selection across tabs, splits and worktrees |
| `p` / `P` | Put after or before the cursor. Over a selection, `p` saves the replaced text and `P` keeps the original yank. |
| `Space y` | Copy the current line or visual selection to the system clipboard and the editor register |
| `Ctrl-V`, `hjkl`, `Ctrl-G` | Select a rectangle, extend it and show the block key guide |
| `gv`, `o`, `O` | Reselect the last visual range, swap ends or flip block corners |
| `V`, `D C Y`, `s S` | Visual lines, delete or change to end, yank line, substitute |
| `ysiw)`, `ysiw(`, `yss"` | Surround a word tightly, pad it with spaces, or quote a line |
| `cs"'`, `csi]`, `ds)` | Change quotes, change the innermost pair, or remove parentheses |
| Visual `S` then a delimiter | Surround the selection |
| `gcc` / visual `gc` | Toggle line comments |
| `gd` | Show definition results in the task dock |
| `K`, `Space ch` | Float documentation by the cursor. Scroll with `j` and `k`, close with Esc |
| `Shift+H`, `Shift+L` | Previous and next tab in Normal mode. Also `gT` and `gt`. |
| `w b e`, `gg G`, `3j`, `2dw`, `diw`, `ciw` | Word and line motions, counts and objects |
| `v`, `d c y`, `p P`, `"ayy`, `"ap` | Select, delete, change, copy and paste with an optional named register |
| `/text`, `?text`, `n N`, `ma`, `'a`, `Ctrl-O` | Search by pattern, mark and return |
| `:s/old/new/g`, `:%s/old/new/gc` | Replace on one line or confirm changes across the file |
| `V`, select lines, then `:s/old/new/g` | Replace within the selection's lines |
| `.`, `:42`, `:map H 0` | Repeat a simple edit, jump to a line or remap a key |
| `Space` | Show the shortcut menu, then type a listed sequence |
| `Space ?` / `:help` | Search keys and commands |
| `Space z` | Toggle focus mode and the side panels |
| `Space e` | Browse files |
| `Space cc` / `Space ct` | Toggle comments or trim whitespace on a selection |
| `Space s` | Save the active file |
| `:w` or `Ctrl-S` | Save the current file |
| `:w NEW` | Name an unsaved scratch buffer or write a new copy of a named buffer |
| `:wa`, `:wqa`, `:xa` | Save all modified buffers. The last two also quit |
| `:qa`, `:qa!` | Quit all, or discard edits and unsent chat drafts and quit |
| `:q`, normal-mode `q` or `Ctrl-C` | Quit if there are no unsaved file changes |
| `:wq`, `:q!` | Save and quit, or discard changes and quit |

Plain `y` keeps the yank inside Neoblood. For the system clipboard, `Space y` (`:clipboard`) asks the terminal to write via OSC 52. Enable clipboard writes in your terminal if needed. You can still paste with `p` inside Neoblood if the terminal declines.

Insert mode accepts UTF-8 text, Enter, Backspace, Tab and bracketed paste. A paste is one undo step. The editor displays tabs at eight-column stops, matching motion and block selection. This is native modal editing with selected Vim bindings. It does not provide full Vim compatibility. In documents `f` finds a character. Use `Space e` for the explorer. The demo reserves `W` for Braki and `p` for its patch.

### Edit a column on several lines

To comment four lines at the same column, place the cursor on the first line, press `Ctrl-V`, `3j`, `I`, type `// ` and press `Esc`. The editor previews every affected row as you type. `Ctrl-C` cancels the preview. `u` undoes the edit as a unit. Use `.` at a new position to repeat the shape and edit.

The footer shows the size of the selection. `Ctrl-G` expands the guide. With a block selected, try these commands.

| Key | Effect |
| --- | --- |
| `I` / `A` | Insert at the left edge or append after the right edge. Insert skips rows that end before the block. Append pads shorter rows. |
| `$` then `A` | Append at the actual end of each line, even when lengths differ. |
| `c` / `C` | Replace the selected columns or change through the end of each line. Type once or paste one value per selected row. |
| `r` then a character | Fill the selected cells. |
| `d` / `D` | Cut the rectangle or cut through each line ending. |
| `y`, then `p` / `P` | Paste the full rectangle across rows, even over a shorter selection or in another buffer. With a linewise register, `p` puts the lines below the block and `P` above. |
| `S` then `)` | Wrap each row in parentheses. Other surround delimiters work too. |
| `<` / `>`, `u` / `U`, `~` | Shift from the left edge, lowercase, uppercase or toggle case. |

As in Vim, `:s` from a selection targets its lines. Use `:'<,'>s/\%Vx/y/g` to match `x` only inside the rectangle. The visual range is inserted when you type `:`.

### Workflow tools

Choose a build target from the repository root.

```sh
make                 # editor, Braki and Drip (same as make full)
make with-braki      # editor, workflow runner and Braki language server
make build           # editor only
./neoblood --demo    # Space a f, then r for the offline workflow
```

[Build diagram](docs/diagrams/build.braki.svg) · [Pinned sources and compilers](tools/bundled.lock)

The workflow targets fetch exact Git commits and reuse matching binaries in `.blood/bin`.
Neoblood, Braki and Drip each use the Blood version pinned for their source. The [toolchain setup](tools/toolchain.sh) verifies downloads and caches each compiler separately.
Node generates Braki's embedded assets during the build. The bundled Braki
recognizes `opencode()` steps. Running them requires a separate OpenCode v2 installation.

The editor finds these tools beside its executable, even from another project.
Set `NEOBLOOD_SYSTEM_TOOLS=1` to use your normal PATH instead. `make build` leaves
any previously built tools in place. To run the CLIs directly, use
`.blood/bin/braki --version` and `.blood/bin/drip --help`.
[Drip](https://github.com/kbrock84/drip.blood#run-directly) is a separate local
worker prototype. Building it starts no service. Editor workflows still run through Braki.

### File handling

Use regular UTF-8 files up to 1 MiB. The editor preserves a UTF-8 BOM, LF or CRLF style, and whether the text ends in a newline. It rejects mixed line endings, unsupported control characters and symlinks in the file path.

Saving an existing file checks its contents against the last load or save before replacing it atomically. A failed `:wq` leaves the editor open. A new file uses a private staging file and a hard link so a concurrent creator keeps the name. Use a filesystem with hard-link support.

File edits checkpoint into private `~/.neoblood-recovery` snapshots. After interruption use `:recover` or explicitly discard with `:forget!`. For a disk conflict, write a new copy with `:w NEW` and reload with `:e!`. For files with extended attributes, Neoblood uses a native clone on macOS and copies `user.*` attributes on Linux. If the filesystem cannot preserve the metadata, the original stays in place. Hard links, ownership changes, special permissions and ACLs still block replacement. A concurrent writer can still race the final rename. Recovery is unavailable if another session holds the slot or the state directory is inaccessible.

[Save and quit](docs/diagrams/save.braki.svg) works across splits and hidden buffers. `:wa` (`:wall`) and `:wqa` (`:wqall`, `:xa`, `:xall`) save modified files one at a time. The first error stops the command and keeps all buffers open. Earlier successful writes stay on disk. Use `Space fb` to reach the failing buffer. `:qa` (`:qall`) and `:wqa` work from the editor and chat Normal mode and protect unsent chat drafts. `:wqa` also saves modified buffers in other open worktrees using their original directories. `:wa` stays within the current workspace.

### Code navigation

| Keys | Destination |
|---|---|
| `{` `}`, `(` `)` | Previous or next paragraph and sentence. Empty lines separate paragraphs. |
| `%`, `50%` | Matching delimiter or percentage of the buffer |
| `[{` `]}`, `[(` `])` | Enclosing brace or parenthesis |
| `[[` `]]`, `[]` `][` | Previous or next opening or closing brace in column one |
| `[m` `]m`, `[M` `]M` | Previous or next method start or end in brace-based classes |
| `gf` `gF` | Open the filename under the cursor, optionally at a `:line` suffix |
| `+` `-` `_` `g_`, `ge` `gE`, `12\|` | Nonblank lines, previous word ends and columns |
| `1H` `M` `1L`, `zt` `zz` `zb`, `Ctrl-E/Y` | Move within the visible window, reposition the current line or scroll |
| `*` `#`, `g*` `g#`, `n` `N` | Search the identifier under the cursor, allow partial matches or repeat |
| `ma` `'a`, `Ctrl-O` `Ctrl-I`, `g;` `g,` | Set a mark, visit its line, traverse jumps or visit previous and next changes |
| `dip` `yap` `ci(` `di"` `va{` | Delete a paragraph, yank it with whitespace, edit pairs or select a block |

[![Code motions, selections and edits](docs/diagrams/motions.braki.svg)](docs/diagrams/motions.braki)

Named marks and the last 100 jumps are local to the buffer. The demo keeps one named register and one session mapping. Repeat covers simple edits. Macros and persistent histories are outside this slice.

### Surround

The built-in extension works in files and chat drafts. Use `ys` followed by a motion or text object and a delimiter. Try `ysiw)` for `(word)`, `ysiw(` for `( word )`, `ysiW]` for a whitespace-delimited word, `ys2w"` for two words, `2ysiw)` for two pairs, or `ys$}` to wrap the rest of the line. In Visual mode, type `S` then a delimiter. Normal `S` still substitutes a line.

Use `cs` with the old and new delimiters, or `ds` with just the old one. `csi]` replaces the innermost surrounding pair with brackets. `dsi` removes it. `csiw)` wraps a word. Use `b B r a` for parentheses, braces, brackets and angle brackets. Opening brackets add or remove inner padding. `Esc` cancels the pending operation. Normal-mode surround edits support `.`, `u` and `Ctrl-R` without changing the yank register.

Search for "surround" in the command palette or bind `:surround`, `:change-surround` and `:delete-surround` with `:bind`.

## Try the welcome screen

Run `./neoblood` for the welcome screen. Press `a` for the agent workspace (`Space af` from the editor), `n` for a memory-only scratch buffer, `?` for the key guide or `q` to quit. Press Esc to leave the guide. A modified scratch buffer requires `:q!` to discard it. Start with a filename when you want to save your work.

[render.blood](https://github.com/kbrock84/render.blood) draws the pixel logo and the sample workflow diagram. On text terminals the same scratch and drips animate in ASCII. Neoblood keeps the keyboard, caret, menus and messages in the terminal grid. [Watch the startup animation](docs/neoblood-drip.png). A scratch cuts across the underside of the wordmark. Blood drips from the cut and settles after 4.4 seconds. You can press a key at any time.

- Open Neoblood directly in Windows Terminal over WSL. It checks for SIXEL and measures the raster cell size. If a bridge drops the replies, try `NEOBLOOD_GRAPHICS=sixel RENDER_CELL=10x20 ./neoblood` with Windows Terminal. The size refers to virtual SIXEL pixels.
- Direct Kitty and Ghostty sessions use Kitty graphics. In Noctty, try `NEOBLOOD_GRAPHICS=1 ./neoblood` to select that protocol explicitly.
- Run `python3 tools/graph_probe.py` in that window to compare the terminal size with the actual preview image and label mode. The probe opens an isolated demo without starting a workflow.
- `NEOBLOOD_GRAPHICS=0 ./neoblood` selects the ASCII intro. Multiplexers, `NO_COLOR=1` and small windows also use ASCII. Razor underlines the word in 240 ms, cuts back from the upper right to the lower left in 300 ms, then drips slowly. It fills a 110×18 terminal, with a smaller stencil from 72×15. The logo adapts down to 36×10 and leaves all the shortcuts visible.
- `NEOBLOOD_MOTION=0 ./neoblood` displays the final mark immediately.

## Extensions and shortcuts

Press **Space x i** or type `:library`. Mark packages with **Space** or **Tab**, press **Enter** to review and **y** to install in the background. With no marks, Enter opens actions for the selected package. The command line also accepts `:install go yaml typescript`. For Go use `:install go` with Go on PATH. With Node.js 22+ and npm, install `typescript` for TS, TSX, JS and JSX, `yaml`, `vue`, `svelte` or `css` (shared with HTML and JSON). Use `:install ruby` for Ruby LSP, `:install elixir` for Expert or `:install kotlin` for JetBrains Kotlin LSP. Run `:symbols` or `:lsp` in a source file. See the [language pack requirements](docs/extensions.md#install-from-the-library).

Try `:install stats` and then `:extension stats` on a buffer. [Install, update and write extensions](docs/extensions.md).

Press `Space` once to see the next keys in a menu floating over your panes. Press `Space ?` to search the key guide or `\` for commands. Type to filter, move with the arrows or Ctrl-N / Ctrl-P, then press Enter. Esc backs out. `:extensions` shows contributions and `:reload` loads your [personal keymap](docs/extensions.md). Try `vj` then `Space cc` to comment two lines. Undo the whole change with `u`.

Use `:inspect-tools` to see which programs a workspace uses or `:profile NAME` to switch tools for new jobs. Open `:capabilities` to assign extensions to built-in actions. The [extension guide](docs/extensions.md#build-extension-ui) includes a runnable Blood outline with a picker, side pane, full-screen view and buffer components.

## Find and replace

Select lines with `V` and `j` or `k`, then press `:`. Neoblood fills in `:'<,'>`. Type `s/old/new/g` and press Enter. Press `u` once to undo the whole change.

For a file-wide rename, try `:%s/\<old\>/new/gc`. Answer `y` to replace, `n` to skip, `a` for all remaining matches, `l` to replace and stop, or `q` to stop. Use `gn` in place of `gc` to count matches first. See [find and replace](docs/substitute.md) for patterns, captures, ranges and the supported expression subset.

## Find anything

From normal mode use `Ctrl-P` or `Space ff` for fuzzy file search, `Space fg` for live literal grep, and `Space fb` for open buffers including unsaved work. The Ex commands are `:find`, `:grep` and `:buffers`. In a picker, type to filter, Ctrl-N/P to move, Ctrl-U to clear, Enter to open, Ctrl-V to split and Esc to return. A wide terminal shows a read-only preview.

![Project file picker](docs/finder.png)

Project search runs in a Blood worker using [bgrep](https://github.com/anomalyco/blood/tree/v0.0.28/apps/bgrep). The build downloads the pinned binary and verifies its checksum. To supply an existing compatible executable at build time use `make BGREP=/absolute/path/to/rg`. The root is the directory where you launch Neoblood. Searches include dotfiles and hidden directories on disk, honor ignore rules and skip symlinks, `.git`, `.blood`, `.neoblood-recovery`, `.cache`, `.venv` and `node_modules`. Grep uses smart case and a 1 MiB file limit. Results are capped at 120 and file discovery examines at most 50,000 paths. Buffer switching works offline without either tool.

### Change tools at runtime

Add a `commands` object to `~/.config/neoblood/tools.json`. Each command is an executable and arguments, passed directly. Changes apply on the next invocation.

```json
{
  "commands": {
    "search": ["rg"],
    "diff": ["diff"],
    "git": ["git"],
    "braki": ["/opt/tools/braki"],
    "cloud.codex": ["codex"]
  }
}
```

Use `search` for a ripgrep-compatible executable. For a different search engine set `commands.finder` to an argv array instead. The worker appends the operation (`:find`, `:braki` or `:grep`) and literal query, runs in the active workspace, and reads one JSON object per line. Return `{"path":"src/main.blood"}` for files or `{"path":"src/main.blood","line":42,"text":"match"}` for grep. Paths are relative and lines start at one. Typing a new query cancels the previous process group.

| Setting inside `commands` | Used for |
| --- | --- |
| `braki` | Planning, builder verification, attached runs, foreground review and PR maps |
| `diff` | Compare HEAD with an unsaved buffer. [bdiff](https://github.com/anomalyco/blood/tree/v0.0.28/apps/bdiff) is bundled by default. Replacements receive `-u old new` in a temporary directory and emit unified patches. Use `make BDIFF=/absolute/path/to/diff` to override the download. |
| `git`, `gh` | Git operations, GitHub review and Git in the editor updater |
| `cloud.codex`, `cloud.claude`, `cloud.grok` | Provider CLI sign-in and cloud handoffs |
| `go`, `npm`, `gem`, `curl`, `tar`, `make` | Extension setup or editor builds |

The command must speak the expected protocol. Use an absolute executable path to select a particular installation, even when a bundled tool has the same name. Arguments after the executable are fixed, including spaces. Use the top-level `agents`, `servers` and `extensions` sections for individual chat providers, language servers and extension commands. For example, `servers.braki` controls the language server independently from `commands.braki`. Reopen an active session to start its replacement. Only your user configuration supplies these commands.

## Move between panes

Use `:bind rr :wincmd l` to move focus right with `Space r r` for this session. `:unbind rr` removes the shortcut. `:reload` restores the [saved keymap and extension commands](docs/extensions.md).

![Focus on the right after opening a C file on the left](docs/windows.png)

Try `:vs examples/pulse.c` from the demo. The new file is on the left. Press `Space w l` to go right and `Space w h` to go left. The active pane is marked EDIT. The other pane shows VIEW until you enter it.

| Keys | Action |
| --- | --- |
| `Space w v`, `Space v` or `:vs [file]` | Open two panes side by side |
| `Space w s`, `Space h` or `:sp [file]` | Stack two panes |
| `Space w` then `h`, `j`, `k` or `l` | Focus left, down, up or right |
| `Space w >` or `Space w <` | Widen or narrow the focused pane by one column |
| `Space w +` or `Space w -` | Grow or shrink the focused pane by one row |
| `Space w =` | Return to equal sizes |
| `Space w n` | Cycle focus, including a visible task dock |
| `Space w c` or `:close` | Close the focused view |
| `Space w o` or `:only` | Keep just the current editor visible |
| `:e FILE` | Open a file in the focused pane |
| `:bn`, `:bp`, `:b#` | Next, previous or alternate buffer |

Use `8 Space w >` to add eight columns. Press `Space w` to see your active shortcuts, including when the task dock has focus. `Space w d` now toggles run details (`:log`). The original Ctrl-W shortcuts still work, including `Ctrl-W w` to cycle panes. The divider keeps its proportion as the terminal changes size.

The layout supports two editor views. A split without a filename shares the document and undo history and keeps separate cursor positions. A narrow terminal temporarily shows the active buffer only. While split, `:q` and `:q!` close a view and keep buffers in `Space fb`. When you focus the task dock, use j/k to scroll, n for the next task, and Esc to resume editing. Hiding the dock leaves tasks running.

## Use a terminal buffer

Press `Space bt` in Normal mode to open a [terminal](docs/diagrams/terminal.braki.svg) below the file. It starts your `$SHELL` (or `/bin/sh`) in the current Neoblood directory. Each terminal has its own process, working directory and history. Switching worktrees leaves the terminal running in its original workspace. No tmux session is required.

| Action | Keys or command |
| --- | --- |
| Start a new shell below or on the right | `:term` or `:vert term` |
| Run a command and keep its output and exit status | `:term make test` |
| Interrupt the foreground job | `Ctrl-C` in Terminal mode |
| Switch to Normal mode | `Ctrl-\` then `Ctrl-N` |
| Browse the captured output | `gg`, `G`, `/pattern`, `n`, `v`, `y` |
| Copy a line into the file alongside the terminal | `yy`, switch to the file, then `p` |
| Resume shell input | `i` or `:startinsert` |
| Move to the file above or on the left | `Space wk` or `Space wh` in Normal mode |
| Hide a running terminal and return later | `Space bt` in Normal mode, then `Space bt` from the file |
| Choose among shells and files | `Space fb` |
| Hide a running shell or close a finished one | `:q` in Normal mode |
| Stop and remove the current terminal | `:bd!` |

Terminal mode sends keys directly to the program, including Esc and Ctrl-W. Normal mode freezes a read-only snapshot of the screen and up to 1,024 earlier rows. Output continues while you browse, edit another buffer or hide the terminal. `:qa` warns about running terminals. `:qa!` stops them and discards unsaved changes.

The native editor supports text, ANSI colors, cursor movement, alternate screens and bracketed paste. Nested terminal graphics and mouse reporting are unsupported. The browser playground cannot launch local shells.

## Explore a project

![Native browser with Blood syntax preview](docs/project.png)

Press `Space e` to browse the current directory or use `:files ~` to browse your home folder. Dotfiles are visible by default. Press `.` to toggle them and `S` to save that preference for this workspace.

Open `:e ~/.zshrc` or `:vsplit ~/.bashrc` directly. Neoblood recognizes shell startup files including `.zprofile`, `.profile`, `.basic` and `.envrc` by name. Shell highlighting and `gcc` comments work without installing a language server. Common config files such as `.gitconfig`, `.editorconfig` and `.npmrc` also get highlighting.

When you open a second buffer, a tab bar appears above the editor. Tabs stay in opening order. The red tab with `▸` is active and `+` marks unsaved edits. Each buffer keeps its own cursor, changes and undo history.

In Normal mode, press `Shift+H` to move left or `Shift+L` to move right. Both wrap around. Use `Space fb` to pick a buffer by name or `:other` to return to the last one. With one buffer, `H` and `L` keep their Vim screen motions. Use `1H` and `1L` for those motions with multiple tabs.

Press `\` for commands. Use `:split` to open an editable second view. Narrow windows collapse the split automatically. `:q` closes the focused split first. With one pane it closes the current buffer and selects the tab to its right, or the previous tab at the end.

| In Files | Action |
| --- | --- |
| `j k`, `Enter`, `h`, `v` | Move, open, go up or open beside the current buffer |
| `/`, `.`, `s`, `-` | Fuzzy filter, toggle hidden entries, reverse sort or set an ignore substring |
| `Space`, `o`, `b`, `B` | Mark entries, open marked files, bookmark a directory or return |
| `J K`, `R`, `Esc` | Scroll the read-only preview, refresh disk state or cancel |
| `P` | Toggle rendered preview and source or hex |
| `a m c D` | Create, move or rename, copy, or trash a regular file. Confirm the target with `y`. |
| `L i t S` | Cycle layouts, toggle icons, switch accent or save workspace preferences |

Trash moves a file to a `.trash-` sibling. Move it back to restore it. Close a file before moving it. Destinations are relative to the displayed directory. Operations refuse existing targets and symlink parents. The source preview reads up to 8 KiB. Hex view shows the first 512 bytes. Copies are limited to 8 MiB. The workspace holds up to 25 editors.

### Preview images and Markdown

Select an SVG, PNG, JPEG or Markdown file in `Space e` to see it in the preview pane. Press `P` to switch views. In `Space ff`, use `Ctrl-R` to toggle the preview. Files shows a preview at 76 columns and the finder at 88.

Open `docs/diagrams/previews.braki.svg` to try the [image renderer](docs/diagrams/previews.braki.svg), or open `README.md` and press `Space fp`. The same shortcut or `:preview` toggles the current buffer. SVG opens rendered and Markdown opens in source mode. Files and the finder also preview unsaved Markdown and SVG changes. In a split, moving to a source pane keeps the preview visible. When both panes request a preview, the focused pane gets it. In the rendered view, `j` and `k` scroll, `Ctrl-D` and `Ctrl-U` move by half a page, `g` and `G` jump to the ends, `Enter` or `Esc` returns to source, and `i` resumes editing.

PNG and JPEG open read-only. Chat attachments are text-only, so the editor never sends the hex preview as file contents. Press `Enter` to switch between the image and hex. The decoder accepts up to 16 MiB and 24 million pixels. SVG and Markdown follow the 1 MiB editor limit. Images use Kitty or SIXEL when available, with a colored half-block fallback. SVG supports common shapes and horizontal labels such as Braki diagrams. Rotated text, external stylesheets and embedded media are unsupported. Markdown uses local GFM rendering with formatted tables, task lists and highlighted code fences. Links and images in documents do not trigger network requests.

## Try the language servers

On Linux x86-64, Linux ARM64 or Apple Silicon with Node.js 22+, npm, curl and unzip, run `make demo-languages` once. It installs clangd, Marksman, Pyright, TypeScript, Bash, YAML, JSON, HTML and CSS servers under `~/.local/share/neoblood/languages-v1`, then checks real symbols and diagnostics. Blood uses its own `blood lsp`. On Linux ARM64, install your distribution's `clangd` first. No shell edits are required. Marksman runs with .NET invariant globalization so it works on minimal WSL installations.

Open `./neoblood examples/repair.braki`. Braki files have built-in highlighting in buffers, the file viewer and picker previews. Use `gcc` to toggle a line comment. These work offline with no Braki installation.

For diagnostics (`Space c d`) and document symbols (`Space c s`), run `make with-braki` or install a [Braki](https://github.com/kbrock84/braki) build with `braki lsp` support. Neoblood checks the unsaved text on request. The server uses standalone validation, so external templates are unavailable and no workflow runs. Neoblood looks for `~/.local/share/neoblood/languages-v1/bin/braki` first, then the bundled CLI or the one on PATH. To keep a different workflow CLI, put the server build in that private location or set `"servers": {"braki": ["/path/to/braki", "lsp"]}` in tools.json.

C sources (`.c`) and headers (`.h`) use the built-in syntax highlighter in the editor, file viewer and picker. Highlighting works offline without clangd.

Markdown (`.md`, `.markdown`, `.mdown` and `.mdx`) uses the same [native highlighting](docs/diagrams/workspace.braki.svg) in buffers and previews. Headings, lists, tasks, emphasis, links, inline code and fenced code stay editable as source. A fence tagged `c` or `braki` uses that language's highlighter. Marksman is optional.

Run `make demo`, press `Space e` and open `examples/pulse.c` or `examples/pulse.md`. Try `:symbols`, `:lsp` and `:hover` where supported. In C, change a variable name without saving and try `:lsp` again. You can also open either file directly with `./neoblood examples/pulse.c`. File type selects the tool. Settings under `servers` in your tools.json override the presets. Use language servers on trusted projects, as servers can load project settings and dependencies.

## Work with snapshots

Open a Blood package, position the cursor, then use `:lsp` for diagnostics, `:hover`, `:definition`, `:symbols` or `:folds`. Hover opens over the current panes. The dock shows other results with their source. Each request starts a fresh server with the in-memory snapshot. Editing or changing tabs marks old results stale. Use `:git` for project status. Press `[` and `]` to scroll, `:tasks` to fold the dock, `:next` to switch tasks, `:cancel` to stop one and `:restart` to stop the worker before reconnecting. Up to eight tasks can be pending.

Try `:extension` in `--demo` to run the [Blood width guard](examples/guard.blood) in a temporary working directory. Review the patch and use `:accept` or `:reject`. Acceptance requires the entire diff to fit on screen, the original buffer and an unchanged revision. Press `u` to undo. The ordinary demo keys work with the dock hidden.

Neoblood runs its [workers](src/worker/) in Blood. Each request has a job ID and its own process. Chat sessions keep the same worker for follow-ups. The editor owns focus, buffers and approvals. [See the worker diagram](docs/diagrams/workers.braki.svg).

Search, Git and GitHub review, worktree indexing, history, the extension library, updates, language servers, ACP, Braki and cloud handoffs share the installed editor binary. The native workers call the selected tools directly. Keep `.blood/bin`, `extensions`, `examples` and `workflows` beside it. Existing worktree and review databases stay in place.

In `~/.config/neoblood/tools.json`, configure trusted tools with argument arrays. A process has the user's filesystem privileges. The protocol limits editor operations, not OS access. The bundled guard uses the snapshot and response types in its source. External extensions have 12 seconds to return a UTF-8 JSON line. Their messages remain text and edits require approval.

```json
{
  "servers": {"typescript": ["typescript-language-server", "--stdio"]},
  "extensions": {"audit": ["/absolute/path/to/my-blood-extension"]}
}
```

Run `:extension audit` to choose a configured command. Language tools start on request. They never automatically load project-supplied commands.

## Cloud agents

Press **Space a d** or use `:cloud` to choose a new task, provider sign-in or recent Grok Build agents. These actions open terminal buffers. Install the official CLI on your PATH. Sign in once through that client if needed. Keep credentials out of the task and project files.

| New task | Sign in | What the provider uses |
| --- | --- | --- |
| `:cloud codex` | `:cloud codex login` | [ChatGPT sign-in](https://developers.openai.com/codex/auth) and a [published Codex Cloud environment](https://help.openai.com/en/articles/20001545-using-codex-cloud). Enter its ID. Its repositories can differ from the current worktree. |
| `:cloud claude` | `:cloud claude login` | [Claude Code cloud access](https://code.claude.com/docs/en/claude-code-on-the-web) and the current GitHub branch. Claude may upload a copy of the fresh clone. |
| `:cloud grok` | `:cloud grok login` | [Grok Build 2.x](https://docs.grok.com/build/features/cloud-send) with source control connected. Grok can push a temporary branch. `:cloud grok list` reads recent jobs. |

For Claude and Grok, push the named branch to a github.com `origin` first. After approval Neoblood makes a temporary shallow clone and checks the branch and commit against your preview. A mismatch stops the handoff. Unsaved buffers, untracked files, local edits and chat history are excluded. The provider may still access its connected repositories and follow a moving remote branch. Use a trusted project and review account permissions.

Enter a single line, check the destination and task, then type the displayed four digits to send. An empty confirmation cancels. Claude and Grok receive prompts as command arguments visible to local process tools. The provider may charge for work, change code, push or open a PR. Closing a terminal does **not** guarantee cancellation. Check the provider before retrying. Use `Ctrl-\` then `Ctrl-N` for scrollback, `Space b t` to hide or reopen a running terminal, and `:q` after exit.

[Cloud handoff diagram](docs/diagrams/cloud.braki.svg) · [Braki orchestration plan](docs/agent-harness.md#provider-rollout)

## OpenCode and ACP

Press the keys in sequence from normal mode. Each shortcut opens a separate conversation without sending a prompt. Starting Neoblood never starts an agent.

| Provider | Connect | Chat command | Check connection and list models |
| --- | --- | --- | --- |
| OpenCode | `Space a a` | `:chat opencode` | `:opencode` |
| Codex | `Space a c` | `:chat codex` | `:acp codex` |
| Claude Code | `Space a l` (lowercase L) | `:chat claude` | `:acp claude` |
| [Gemini via agy](#gemini-via-agy) | `Space a G` (uppercase G) | `:chat agy` | `:acp agy` |
| [Cursor Agent](#cursor-agent) | `Space a u` | `:chat cursor` | `:acp cursor` |

Press **`Ctrl+L`** to focus the visible chat. The cursor lands on a pending tool request or, if none is waiting, in your draft. `Shift+L` keeps the Vim motion to the bottom of the window. If there is no selected conversation or live chat, choose an ACP provider. Type to filter, use the arrow keys or `Ctrl+N` / `Ctrl+P` to move and press `Enter` to start a draft. The provider starts when you send.

The picker lists installed clients and runnable `agents` entries from `~/.config/neoblood/tools.json`. Set an entry to `false` to disable it. The picker checks for an executable without starting it or checking sign-in.

- **Expand the chat** with `Ctrl-G` while typing or `Space az` in Normal mode. Press again to restore the split. `:chatzoom` opens the selected chat full screen from the editor. Use `PageUp` and `PageDown` to scroll the transcript.
- **Insert** — `Enter` adds a line. `Esc` switches to Normal mode. The composer starts at five rows when space permits and grows to 40% of the pane. Long prompts wrap on screen without inserting line breaks.
- **Normal** — edit with motions and operators, `u` to undo, `Ctrl-R` to redo, or `i` to type again. **`Enter` sends** the draft. If the agent is busy, the draft stays in place.
- **Return to the editor** with `Ctrl+H` from either mode or `Esc` from chat Normal mode. Each chat keeps its unsent draft in memory. The last window warns before closing with unsent drafts. `:q!` discards them. Press `Space a j` in editor or chat Normal mode to switch open chats. The picker shows session IDs, state and unsent drafts. `:next` still cycles through all tasks.

[![Chat focus, Vim editing and message submission](docs/diagrams/chat.braki.svg)](docs/diagrams/chat.braki)

### Follow an agent turn

**Answer in chat.** Press `Ctrl-L` to focus a pending request, then `y` to allow it once or `n` to deny it. Entering a chat from `Space aj` or moving into its pane also focuses the request. `Esc` returns to the draft and `Ctrl-H` returns to the editor without answering. If a request arrives while you type, keep typing or press `Ctrl-L` to review it.

For long requests, press `Space` to read the next page, `k` to go back and `y` on the last page to approve. `Ctrl-G` toggles full width. You can decline from any page.

**Auto-approve tools for one chat** with `Space ay` in Normal mode, or set `:autoapprove on` and `:autoapprove off` in the chat or editor. The default is off. You can enable it before sending the first message or while a tool request is pending. **AUTO ON** means the agent can run commands and edit files with its existing access, including the pending request. The toggle applies to the selected connection only. Ending it, reconnecting or moving the chat to another worktree resets the toggle.

Neoblood selects the provider's [one-time ACP approval](https://agentclientprotocol.com/protocol/v1/tool-calls) for each request and logs the result. Ambiguous options or requests offering only permanent access are declined. Claude Code keeps its [own permission rules](https://code.claude.com/docs/en/permissions). The switch leaves workflow runs, patch acceptance, extensions and worktree access prompts unchanged.

**Read chat like a buffer.** From the first draft line press `Up` or Normal `k`, or use `Ctrl-K` anywhere in the draft. `PageUp` also enters history. The mouse wheel scrolls over chat without moving focus. Use `hjkl`, `gg`, `G`, `/`, `?`, `n`, `N` and page keys. New replies wait behind a `G latest` hint while you read.

- Press `i` in history to type in the same draft. `j` or `Down` past the last row, `Ctrl-J` or `Esc` returns to the draft. `Ctrl-H` returns to the file.
- Use `[` and `]` to jump between tool calls. `Enter` opens or closes a group or an individual output.
- Press `y` for the line or a tool's retained output. Use `v` or `V` then `y` for a selection. Paste with `p` in Normal mode in the draft or file. `Y` also asks the terminal to copy via OSC 52, where supported.

**Inspect tools.** A red heartbeat runs while the agent works and pauses for decisions. Each turn starts with its tools collapsed. The summary shows how many calls are running, pending, done, stopped or failed. Approval requests and your decisions stay visible.

- `Space av` or `:toolgroup` toggles the latest group. A single call expands straight to its output. If your extensions already use `av` or a longer sequence starting with it, your binding wins. Use `:toolgroup` or bind another key.
- `Space ao` or `:tools` lists groups and calls, newest first. Filter by title and press `Enter` to open an individual output, even inside a collapsed group. The same shortcuts work in chat Normal mode. Folding never answers a request.

**Read the response.** Streamed Markdown supports headings, emphasis, lists, quotes, inline code and highlighted code blocks. Tables align by terminal cell width, wrap long values and switch to labeled records in narrow panes. Press `Ctrl-G` in chat to see the table full width.

Direct chats use the Blood Markdown renderer and the editor's own syntax highlighting for fenced code blocks. The terminal never executes embedded links, HTML or control codes.

[![Agent transcript](docs/diagrams/transcript.braki.svg)](docs/diagrams/transcript.braki)

### Find an earlier conversation

Press **Space ah** in Normal mode or run `:history`. Search local conversations by title, provider or path, including chats started outside Neoblood. `Ctrl-G` switches between all folders and the current directory. `:history here` opens the directory view directly. `Ctrl-R` refreshes the list.

Press `Enter` to read a conversation. Scroll with `j` and `k` or jump with `g` and `G`. Browsing and previewing run locally without starting an agent.

- **Start a new chat** with `Enter`. Choose a provider, type your follow-up, then press `Esc` and `Enter` to send. The preview is attached to that first message only. Use `Space ax` in Normal mode to remove it before sending. Review it for private information, especially when switching providers.
- **Resume the original** with `Ctrl-R` when offered. Check the folder and provider, then press `y`. Neoblood switches to that folder, which can be outside Git. The original provider can read and edit the confirmed folder. Opening a draft sends nothing. On connection, the provider must accept [ACP session loading](https://agentclientprotocol.com/protocol/session-setup). If it refuses the ID, the draft stays local. A resume does not send the transcript as a prompt.

Neoblood reads recent local Claude Code, Grok Build and Codex sessions, Cursor desktop databases and agent transcripts, and saved Neoblood conversations. Cursor desktop messages are available as context only. Cloud-only conversations, deleted text and empty records may be unavailable. Put a trusted Markdown or text export in `~/.local/share/neoblood/imports/` to include it. Exports are included as plain text, so review the entire preview.

The browser considers up to 256 recent files per source pattern, shows up to 512 results and attaches up to 64 KiB of text. Long logs use the most recent 4 MiB of records. Native readers select user and assistant text, excluding tool events and hidden reasoning. Use `NEOBLOOD_HISTORY=0` to disable history. In WSL, optionally set `NEOBLOOD_WINDOWS_HOME=/mnt/c/Users/YOUR_NAME` to include Windows transcripts as context.

[![Find and continue earlier conversations](docs/diagrams/history.braki.svg)](docs/diagrams/history.braki)

### Send code to a chat

`Space aj` lists live chats, workflow builders, drafts, and stopped conversations marked **reopen**. Select a stopped chat to edit its draft beside the original transcript. Just opening it does not start a provider. Type `new` and press `Enter` to choose a provider for a separate draft.

On the next send or request for provider controls, Neoblood tries to [load the previous session](https://agentclientprotocol.com/protocol/session-setup) if the client advertised `loadSession`. If loading fails, the draft stays local and you can retry in a new session. A client without session loading starts fresh. Earlier messages stay visible locally and are never resent as a prompt.

| Keys | Command | Stage in the active draft |
|---|---|---|
| `Space as` | `:attach` | Exact Visual selection, or the current line in Normal mode |
| `Space ai` | `:attach-line` | Current line with a line reference |
| `Space ab` | `:attach-file` | Entire active buffer, including unsaved edits |
| `@` in chat Insert mode | | Search project files and attach one with `Enter` |
| `Space ax` | `:attachments` | Inspect staged names and sizes. `Enter` removes one. |

When there is no active conversation, choose a provider first. The composer shows the count and latest reference. Use `Esc` in the file picker to keep literal text. Attached source is a snapshot taken when you select it. Files open in other tabs include unsaved changes. Check the staged files before sharing.

Write a message and press `Esc` then `Enter`. Up to eight snapshots totaling 64 KiB accompany only that message. Neoblood sends named [embedded ACP resources](https://agentclientprotocol.com/protocol/v1/content) when supported and labeled text otherwise. Attachments grant no filesystem permissions. The provider can retain conversation history. For a one-shot editable copy, use the separate `:chat PROVIDER @buffer PROMPT` command.

[![Staging source context](docs/diagrams/context.braki.svg)](docs/diagrams/context.braki)

### Model, effort and skills

| Keys | Command | Action |
|---|---|---|
| `Space am` | `:model` | Filter the provider's models. The star marks its current choice. |
| `Space ae` | `:effort` | Choose the active model's reasoning effort, if offered. |
| `Space ak` | `:skills` | Insert a slash command supported by this session. |

Use these shortcuts in editor or chat Normal mode. In chat Insert mode, type `/` at the start of a word for skills. Type to filter, move with the arrows or `Ctrl-N/P` and choose with `Enter`. Add arguments to the inserted command before sending. Press `Esc` in a typed slash picker to keep the literal path. Pasted text and URLs stay literal.

Opening a provider picker from a local draft connects the selected client to read its options. The draft stays local until you send it. Changes apply to the current session. Neoblood reads [ACP configuration](https://agentclientprotocol.com/protocol/v1/session-config-options), legacy model lists and [slash commands](https://agentclientprotocol.com/protocol/v1/slash-commands) from the client. No effort setting appears for models that omit it.

[![Session options and skills](docs/diagrams/options.braki.svg)](docs/diagrams/options.braki)

`Ctrl-G` still opens the one-line prompt for a ready chat or a new OpenCode conversation. Scroll the focused task dock with `j` and `k`. Chats stay connected between turns while you edit. Each connection occupies one of the eight task slots. Use `:cancel` to stop the selected provider and release its slot. On a local draft, `:cancel` discards the draft. Single-turn commands and `@buffer` snapshot grants never reopen as chats.

To send your first question directly, try `:chat claude What is a Vim motion?`. Use `:chat NAME@MODEL` to choose an advertised model.

Prompts only include the text you type by default. For a single edit turn type `:chat opencode @buffer Suggest a fix`. This stages a copy, ends the session after the turn and lets you review a change with `:accept` or `:reject`. Follow-ups cannot add a buffer. Use trusted providers. Local agent tools run with your system privileges.


![Live two-turn ACP conversation in Neoblood](docs/agent.png)

On Linux x86-64, Linux ARM64 or Apple Silicon, run `make demo-clients` once with Node.js 22+ and npm, then `make demo`. This installs optional clients in `~/.local/share/neoblood/clients-v1`. It leaves shell startup files untouched. ACP checks your PATH first, then the private clients, even when you launch `./neoblood` directly.

Sign in through each provider CLI in the same user account. Check `codex login status` and `claude auth status`. After building Neoblood, run `python3 tools/live_acp.py codex claude` to test both connections without sending a prompt. Omit the names to include OpenCode. A connection check does not verify model access.

To connect an existing ChatGPT subscription with OpenCode v2 in WSL, run `opencode auth login openai --method chatgpt-token-sharing` and complete the browser approval. Check `opencode auth list`, then use `:opencode` to inspect model IDs and `:chat opencode@MODEL` to choose one. In `tools.json`, optional `"agents": {"local": ["/path/to/client", "acp"]}` entries add named providers. Use trusted executables only. Each one runs as you, in a fresh temporary directory. This isolates session state and staged edits, but is not an OS sandbox.

- `:opencode Explain incremental parsing` starts a new turn with just that text. Select a model with `:acp opencode@MODEL prompt`.
- `:acp local @buffer Review this code` includes up to 64 KiB of the active buffer. Omit `@buffer` to send no file. Check for sensitive data first.
- Answer a visible tool request with `:yes` for one use or `:no` to decline. If it exceeds the dock, `:yes` opens the full request. Open it directly with `Space ap` or `:permission`. Press `Space` for the next page, `k` to go back, `y` on the last page to allow once, `n` to decline or `Esc` to leave it pending.
- Neoblood records each decision in chat. Each request gets its own decision, manually or via `AUTO ON`. Interactive turns and approvals have no countdown. Use `:cancel` to stop a turn and disconnect.
- A completed turn can offer a change to the staged file. Review it with `:tasks`, then `:accept` or `:reject`. The provider cannot commit edits through this interface. The original document must still match and the entire diff must fit.
- Start another task to work concurrently, switch with `:next`, or `:cancel`. Run the command again for a fresh connection. These commands end after one turn.

### Gemini via agy

Install [Antigravity CLI](https://antigravity.google/docs/ide/extensions/acp/) and run `agy login` in the same environment as Neoblood. In WSL, use the Linux CLI. Check `agy acp --help`, then run `:acp agy` in Neoblood. If the binary is outside PATH, set `agents.agy` to `["/absolute/path/to/agy", "acp"]` in `~/.config/neoblood/tools.json`.

Start a draft with `Space a G` or `:chat agy`. After connecting, use `Space a m` to choose a Gemini model and `Space a e` to set its reasoning effort. The options come from the current session. Antigravity can default to another model family. Choose a Gemini model explicitly when it matters. Lowercase `Space a g` still lists chats across workspaces.

For workflow steps, see [Gemini in the builder](docs/builder.md#gemini-in-the-builder).

### Cursor Agent

Install the [Cursor CLI with ACP](https://github.com/agentclientprotocol/registry/blob/main/cursor/agent.json) separately. `make demo-clients` installs OpenCode, Codex and Claude Code only. Run `cursor-agent --version` and `cursor-agent help acp`. Look for `Usage: agent acp`. Sign in with `cursor-agent login`, then run `python3 tools/live_acp.py cursor` or `:acp cursor` to check the connection without sending a prompt. The script checks Cursor only when named. Start a chat with `Space a u`, or send a question with `:chat cursor How does undo work?`.

If Cursor reports a connection error, check `cursor-agent status` first. When signed out, run `cursor-agent login` and reconnect with `:acp cursor`. Cursor also uses RPC `-32600` for workspace trust failures. The built-in preset passes `--trust` only for Neoblood's fresh temporary directory. It leaves existing checkout trust decisions to Cursor. For a real checkout, run the Cursor CLI interactively there and review the folder before approving it. A custom command runs exactly as configured.

[Grok Build can install a command named `cursor-agent`](https://grok.com/product/build/changelog?date=2026-12-03). The Cursor preset skips a shared Grok executable in the picker and checks for the ACP subcommand before running `cursor-agent acp`. If your organization supplies a specific Cursor build, pin the approved executable in `~/.config/neoblood/tools.json`. This also works for a legacy executable named `agent`.

```json
{"agents": {"cursor": ["/opt/cursor/bin/cursor-agent", "acp"]}}
```

Neoblood never switches a Cursor chat to Grok. When `grok` is on PATH, the [Grok Build](https://docs.grok.com/build/features/sessions) preset runs `grok agent stdio`. Check it with `:acp grok`. Override `agents.grok` in `tools.json` or set it to `false` to hide it. Confirm your organization's [team restrictions](https://docs.grok.com/build/agents-window/enterprise/tenancy-restriction) for each CLI. Braki's `grok()` workflow steps use their own launcher.

[![Choose a Cursor or Grok Build ACP client.](docs/diagrams/providers.braki.svg)](docs/diagrams/providers.braki)

## Review a pull request

Sign in to the GitHub CLI with `gh auth login`. In a GitHub checkout, press `Space pr` or run `:pr` to choose an open PR. Try `:pr 42` or `:pr owner/repo#42` to go straight to a review. A full GitHub PR URL works too. The [review workspace](docs/diagrams/pulls.braki.svg) reads GitHub without switching branches, changing files or posting comments.

| Keys | What happens |
| --- | --- |
| `b` / `m` | Browse the affected directories or the file map. The bars show additions and deletions. |
| `j` `k` / `h` `l` / `o` | Select a change, cycle through its links and follow one into the patch. |
| `i` / `Space` | Read discussion, reviews, inline comments and replies. Expand a long comment and scroll with `j` and `k`. |
| `d` / `x` | Dismiss a comment locally. Open Hidden and press `d` to restore it. Edited comments reappear. |
| `Enter` / `Tab` / `[` `]` | Open a patch at the old or new line, switch between unified and split views, and jump between hunks. |
| `a` / `t` | Choose an agent, confirm with `y` to generate a walkthrough, then revisit it with `t`. |
| `n` / `v` | Save a private note with Enter and review your drafts for this revision. |
| `c` | Stage the selected item and, in a patch, nearby lines in a new chat. Type your question, press Esc and then Enter to send. |
| `q` / `Space pr` / `r` / `p` | Go back, reopen your review, refresh from GitHub or list open PRs. |

Braki infers possible links from names in the changed hunks. The agent can suggest other relationships and discussion points. A tour shares the PR title, patches, inferred links and comments (including hidden ones) with the selected provider. Private drafts stay local unless you attach one to a chat and send it. Tours last until refresh or exit. Dismissals and drafts live in `~/.local/share/neoblood/reviews/notes.db`.

The first host is github.com. Only patches GitHub supplies are available. An outdated comment shows its original hunk when available. For a review over the 128 KiB tour limit, press `c` on one change at a time. Run `make with-braki` for the graph. The inbox and patch views work without Braki.

## Review the current buffer

| Keys | Command | Action |
|---|---|---|
| `Space rv` | `:review` | Choose an ACP provider. Enter sends the current buffer, including unsaved text, for review. |
| `Space rn` / `Space rp` | `:note-next` / `:note-prev` | Visit individual notes, including several on one line. |
| `Space ro` | `:note-open` | Read a note in full. Use `j` / `k` to scroll, `n` / `p` to switch and `Esc` to return. |
| `Space rt` | `:notes` | Hide or show line notes. |
| `Space gd` | `:diff` | Toggle the local Git comparison without contacting an agent. |
| `Space gu` / `Space gv` | `:diff unified` / `:diff split` | Choose unified or side-by-side display. |

In the diff, press `Tab` to switch layouts, `j` / `k` to move, `[` / `]` to jump between hunks, `h` / `l` to scroll sideways and `Enter` to return to the selected buffer line. `Esc` closes the view. Git compares the file at `HEAD` with the current buffer, including staged, unstaged and unsaved changes. An untracked file compares against an empty baseline. Reopen the view to refresh it. It needs a Git repository with a commit. Large comparisons report a size limit.

Requesting a review starts a separate ACP session. For a direct review use `:review codex Focus on error handling`. This sends up to 64 KiB of numbered source text to the chosen provider. Neoblood grants no ACP file or tool permissions for review. Use trusted providers because the client process runs under your account.

The provider returns up to 32 notes with one-based line numbers, optional inclusive end lines and plain text. Neoblood draws these notes in the terminal. They never enter the document, undo history, index or saved file. Editing the buffer hides the outdated notes. Run `Space rv` to refresh them.

[![Local Git comparison and explicit ACP line review](docs/diagrams/line-review.braki.svg)](docs/diagrams/line-review.braki)

## Try the review layout

Run `./neoblood --demo` to skip the welcome screen. The demo edits an in-memory scratch buffer. The guided Braki run uses a temporary project. Start with a wide terminal, then resize it to see the outline collapse and the activity pane move below the code.

On large Kitty and Ghostty displays, the workflow graph drops unused margins before lowering raster resolution. The cards keep their spacing and the canvas stays within four megapixels. Run `python3 tools/graph_probe.py` to check the display scale. At `1.000x` each graph pixel maps to one display pixel.

Neoblood rechecks cell dimensions when the terminal resizes. For Kitty or Noctty bridges that omit the size, `RENDER_CELL=13x29 ./neoblood --demo` supplies a 13 by 29 cell.

[Windows Terminal reports virtual SIXEL pixels](https://github.com/microsoft/terminal/blob/main/src/terminal/adapter/adaptDispatch.cpp#L3291-L3300). Neoblood draws the sidebar, live pulse and workflow graph using the physical cell aspect when the PTY supplies it. The packet keeps its original dimensions. If WSL supplies no physical measurement, use `RENDER_DISPLAY_CELL=14x32 ./neoblood --demo` for 14 by 32 screen cells. To save a fallback for 10 by 20 SIXEL sessions, put `14x32` on one line in `~/.config/neoblood/sixel-display-cell`. An explicit `RENDER_DISPLAY_CELL` wins over live measurements and the saved value. Recheck the ratio after changing fonts or line spacing.

![Demo showing the outline, code, suggested edit and activity at 148 × 25](docs/wide.png)

[See the same session at 80 × 24](docs/compact.png)

The sample code subtracts a six-cell gutter from a four-column viewport. Press `y` to accept the suggested fix, then `u` to undo. Press `p` to propose it again, `x` to change the line and `y` to try the old suggestion. The editor rejects the stale change. Use `n` to dismiss a proposal.

The sample extension is compiled in. The ACP pane starts offline. Use `Ctrl+L` to type a message, then `Esc` and `Enter` to send. Use W for the local Braki run.

## Architecture

[Compare Neovim and Neoblood](docs/architecture.svg) · [Editable Braki diagram](docs/architecture.braki) · [PNG preview](docs/architecture.png) · [Feasibility report](docs/feasibility.md)

[The CLI](src/main.blood) selects the welcome screen, a file or the demo. The rest of the code is organized by responsibility within the `neoblood` namespace.

| Source | Responsibility |
| --- | --- |
| [Core](src/core/) | Cursor, modal edits, history and revision checks for proposals |
| [Workspace](src/workspace/) | File snapshots, save safeguards and command handling |
| [Terminal](src/terminal/) | Input decoding, responsive layout, syntax highlighting and frame rendering |
| [Extensions](src/extensions/) | Example Blood command that proposes a guarded edit |
| [Agents](src/agents/) | Task queue, revision checks, visible decisions and live ACP sessions |
| [Blood workers](src/worker/) | Search, chat, workflow relay, local history, Git, review, extensions and updates |
| [Demo](src/demo/) | Scratch buffer and measurement probe |

The [deferred Neovim compatibility layer](docs/feasibility.md#deferred-neovim-compatibility) would run selected plugin commands in headless Neovim and return proposed edits for review. The editor runs independently of Neovim.

## Development releases

The [release workflow](.github/workflows/ci.yml) tests the next development version on pull requests and pushes to `main`. Only a successful Linux build of the current `main` tip can commit the version and push its annotated tag. The two updates land together. Reruns skip a superseded commit.

`package.blood` supplies the SemVer base. For example, `0.1.1-dev` becomes `0.1.2-dev` with tag `v0.1.2-dev`. Major and minor changes require an explicit change to the base. The welcome screen, `neoblood --version` and the ACP handshake use the same version as the manifest.

Each day the workflow checks Blood, render.blood, Braki and Drip for patches within the current major, minor and release channel. It also checks bgrep, bdiff, demo clients and the npm, Ruby and Go extension pins. You can also run **Linux** manually on `main`. A read-only job resolves exact versions and checksums. The Linux and Apple Silicon builds must pass before the same changes and the next development tag land together. An empty check leaves the version alone.

The [browser host](web/play/build.py) stages the current editor source with the same compiler and frozen package lock as the native editor. CI exercises the WASM demo before publication. Changes to GitHub Actions, standalone server archives and date-based releases need separate review.

[Release diagram](docs/diagrams/dev-release.braki.svg) · Run `bash tools/test-dev-release.sh` to rehearse with a temporary local Git remote.

## Development

| Command | Purpose |
| --- | --- |
| `make` | Fetch locked dependencies and build the release binary |
| `make dev` or `make run` | Build a development binary or build and open the welcome screen |
| `make test` | Run Blood tests |
| `make check` | Run tests, type checks and lint |
| `make full-test` | Build both tools, exercise the offline workflows and terminal handoff, and check the Drip CLI |
| `make workflow-test` | Run the offline repair fixture with the bundled or installed Braki CLI |
| `make smoke` | Exercise files, the review demo and welcome screen in isolated terminals |
| `make ci` | Run all editor checks and three terminal suites |
| `make measure` | Measure terminal frame sizes and document edit costs |
| `make diagrams` | Validate the architecture, example and delivery workflow |
| `make delivery-plan` | Inspect the Braki workflow without contacting agents |
| `make delivery-test` | Exercise the graph offline with real Braki and fake GitHub and agent commands |

The terminal tests need Python 3, tmux and Neovim. [The file suite](tools/files.py) uses temporary files. [The demo suite](tools/smoke.py) compares an edit with clean Neovim and tests resizing. [The welcome suite](tools/welcome.py) decodes Kitty packets from a pseudo-terminal, checks idle behavior and exercises fallbacks. For an optional column comparison run `nvim --clean -n -i NONE --headless +'luafile tools/columns.lua' +qa!`.

If the sources are on `/mnt/c`, run `python3 tools/build.py` from Ubuntu. The helper stages a fresh Linux build to avoid a package verification failure on the Windows mount. It runs `make check build` and copies the Linux executable back. A native Linux checkout keeps the incremental cache between builds.

Braki is optional. Use `make diagrams BRAKI=braki.exe` with the Windows CLI in WSL. To inspect the example plan without executing steps, run `braki run examples/review.braki --plan --agent gpt --json`. Braki 0.1.0-beta.1 printed the plan on stderr and left stdout empty in the original test.

## License

Neoblood is licensed under [Apache 2.0](LICENSE). See the [Blood license](third_party/blood/LICENSE) and [third-party notices](third_party/blood/THIRD-PARTY-NOTICES.md) for the toolchain and libraries.

## Full-screen agent workspace

![Four concurrent checks in Neoblood, captured in Kitty](docs/run-graph.png)

Press **Space a f** in a direct Kitty, Ghostty or SIXEL-capable Windows
Terminal session at 108 columns by 28 rows or larger. Before a run starts,
the demo cards show commands and test widths. During a run, they show the
tool or provider and the current state or elapsed time. A gold diamond marks
a decision. Read the request below the graph before approving.

[render.blood](https://github.com/kbrock84/render.blood) draws the cards and
connectors. On Windows Terminal the labels use your terminal font so they
stay sharp at different zoom levels. Kitty graphics animate running steps.
Set `NEOBLOOD_MOTION=0` for still graphics or `NEOBLOOD_GRAPHICS=0` for text.
Multiplexers use the text graph. Small terminals switch to the timeline.

Build the Blood CLI with [attached run support](https://github.com/kbrock84/braki/pull/76)
using `make with-braki`, or put a compatible `braki` on PATH.
Older versions can still run the original repair
demo. They cannot supply agent workspace events.

Run `./neoblood --demo` at 108 columns by 28 rows or larger. Press **Space a f**
and then **r**. Review the request and press **y**, then **Enter**. Three inspections run
in parallel. Braki applies the guard in a temporary project and checks four
terminal sizes concurrently. Approve `blood test` separately. Press **e** to
inspect the proposed edit in the dock. Use `:accept` or `:reject`, then `u` to
undo an accepted change. The demo needs Blood, grep, wc and sed.
It uses no model account.

| Key | In the workspace |
| --- | --- |
| `g` / `t` | Graph / timeline. Small terminals use the timeline automatically. |
| `h` / `l` | Previous / next stage |
| `j` / `k` | Next / previous step |
| `n` | Next editor task |
| `y` then Enter / `d` | Allow the visible request once / deny |
| `x` | Cancel the selected task |
| `e` or Esc | Return to the editor while the run continues |
| `w` | Start review of the saved .braki file in this buffer |

**Space a t** toggles the same task dock. `:log` switches between steps and
the output log. **Space a a** still opens OpenCode. The timeline uses elapsed
time since dispatch, including waits between batches. Each bar shows Braki's
reported duration. Braki checks permissions before dispatching a batch and
reports its results together. A pending permission can hold the whole batch.

**Run the same workflow on different PRs.** Try
`:parallel examples/pr-review.braki` with GitHub CLI and Codex signed in.
Approve the start with **y** then **Enter**. Paste a PR link into the highlighted
input and press **Enter**. Or type a hint, press **Tab** and choose an ACP
agent. Edit its suggestion before submitting. **Esc** cancels the run.
Review the GitHub command and the expanded Codex prompt separately.
[See the graph](examples/pr-review.svg) or [build a reusable workflow](docs/builder.md#workflow-inputs).

For a trusted project, `:parallel path.braki` runs from the working directory.
Save the workflow first, even if it is open in another buffer. Alternate names
for the same active workflow cannot start a second attached run.
With a Braki build that supports `opencode()`, run
`:parallel examples/team-review.braki` to add an OpenCode v2 performance
review alongside Codex, Claude and Grok. [Preview the graph](examples/team-review.svg)
or run `braki run examples/team-review.braki --plan` before sending anything.
OpenCode uses its configured model. Append `(model provider/model)` to the
`opencode(...)` step to choose a specific ID from `opencode models`.

Set the model and edit permission independently on each `opencode()`, `gpt()`,
`claude()` or `grok()` step. A step without `can edit` reads files. Add
`(can edit)` to request writes, or `(can edit, model provider/model)` to
choose both. Neoblood shows you the provider, model, access and prompt
before dispatch.

Try `:parallel examples/opencode-edit.braki` to [edit and review a
README](examples/opencode-edit.svg) using OpenCode. When any step requests
edits, Braki runs the entire workflow in a separate Git worktree at HEAD.
Uncommitted changes stay in the original checkout. Review the diff and use
`:log` to find the retained branch and worktree. Nothing merges automatically.

The [three-provider example](examples/parallel-review.braki) needs installed,
signed-in Codex, Claude and Grok CLIs. Braki checks executable versions before
asking to start. Commands have your local permissions. Agents can
send project contents to their provider and incur charges. Check each prompt.
The runner accepts unconditional command and agent graphs with
up to five stages, including an optional first stage of up to four inputs.
Use up to four sibling steps per fork and a single join. Keep labels and
prompts to one line. Each approval has a 90-second limit. The 15-minute
inactivity timer pauses while the runner waits for your input. Exiting ends the connection. There is no detached cloud job or
automatic merge.

`make agent-test` drives the built CLI and editor in tmux with local provider
fixtures. `make ci` also checks the adapter contract without a Braki installation.
