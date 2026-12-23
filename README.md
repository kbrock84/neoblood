# Neoblood

A feasibility prototype for a modal editor written in [Blood](https://blood-lang.org/). The [engineering report](docs/feasibility.md) covers the Neovim compatibility boundary, terminal design, Blood extensions, ACP, Braki and measured risks.

![Neoblood at 148 by 25 with outline, code, a suggested edit, and activity](docs/wide.png)

[See the same session at 80 × 24](docs/compact.png)

## Architecture

Compare [Neovim and the proposed Neoblood design](docs/architecture.svg) side by side. Follow input down to the edit, then follow the document back up to the terminal. The lower rows show how extensions, ACP sessions and Braki workflows interact with the editor.

The dashed [Neovim compatibility layer](docs/feasibility.md#deferred-neovim-compatibility) is planned for a later release. It would run selected plugin commands in headless Neovim and return proposed edits for review. Native editing, layout and Blood extensions stay independent of Neovim.

[Editable Braki source](docs/architecture.braki) · [PNG preview](docs/architecture.png)

## Try the scratch buffer

Use Ubuntu under WSL or Linux x86-64 with [Blood 0.0.19](https://github.com/anomalyco/blood/releases/tag/v0.0.19), Clang 16+ and Python 3. The first build may need GitHub access for the locked Blood packages. From the repository root in Ubuntu run

```sh
python3 tools/build.py
./neoblood
```

The build helper stages the source and lockfile on the Linux filesystem, runs tests, checks, lint and a release build, then copies the executable back. This avoids a dependency verification failure observed on the Windows drive mount. From PowerShell in this checkout, use `wsl.exe -d Ubuntu -- bash -lc "python3 tools/build.py"` to build or `wsl.exe -d Ubuntu -- ./neoblood` to run the existing Linux binary.

Start around 148 × 25. The sample subtracts a six-cell gutter from a four-column viewport. A compiled-in Blood command suggests a fix. Press `y`, then `u`. Press `p` to propose it again, edit the line with `x`, then press `y`. The old suggestion is stale. Undo, refresh the suggestion, then resize the terminal.

| Keys | Action |
| --- | --- |
| `h j k l` or arrows | Move in normal mode |
| `i`, `a`, `Esc` | Insert before, append after, return to normal mode |
| `x`, `u`, `r` | Delete, undo, redo one edit at a time |
| `p`, `y`, `n` | Propose, accept, dismiss the example change |
| `Space` | Toggle focused editing |
| `q` in normal mode, or `Ctrl-C` | Quit and discard the scratch buffer |

**Scope.** Input is printable ASCII, Enter and Backspace. Everything stays in memory. The activity pane replays two local Agent Client Protocol messages and shows a static summary of [an example Braki workflow](examples/review.braki). It never starts an agent, executes a workflow, loads external plugins or saves a file.

## Reproduce the evidence

```sh
./neoblood --measure
python3 tools/smoke.py
nvim --clean -n -i NONE --headless +'luafile tools/columns.lua' +qa!
```

The smoke test requires tmux and Neovim. It compares an edit against clean Neovim and checks a real Neoblood terminal through two resizes. The column comparison uses normal editor startup before executing Lua.

With the Braki CLI on PATH, these commands check the diagram and print the plan without running its steps. Substitute `braki.exe` in WSL when using the Windows installation.

```sh
braki check - --safe < examples/review.braki
braki run examples/review.braki --plan --agent gpt --json
```

On Braki 0.1.0-beta.1 the second command prints the plan on stderr and emits no JSON on stdout. The workflow’s proposed `blood test` step assumes a Linux project environment with Blood on PATH. The example is here to test the planning boundary.
