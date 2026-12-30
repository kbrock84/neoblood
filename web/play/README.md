# The browser host

[![Browser host and native editor boundaries](session.braki.svg)](session.braki)

The WASM build uses the native editor's compiler, renderer and frozen package lock. The archived source supplies the editor code matched by `host.patch`. From the repository root on Ubuntu or WSL, install Node 22+, Git, patch, tar, Clang and LLD. Run the following commands.

```sh
git fetch origin c7d2919fa9b2760eb502b80ac0a0d8c2fc82b3e2
python3 web/play/build.py
python3 web/play/serve.py
```

The build uses [the native editor, dungeon and render.blood workflow graph from #106](https://github.com/kbrock84/neoblood/tree/c7d2919fa9b2760eb502b80ac0a0d8c2fc82b3e2). It extracts the pinned native package in a temporary directory and applies [the browser host changes](host.patch) without fuzz. The package lock and Linux sources in the checkout stay untouched. When updating the pin, check the file, finder and extension interfaces against the host patch and rerun the module and browser suites.

The only generated public files are `neoblood.wasm` and `notices.txt`. The build runs the actual module with a Node host before copying it into the site. Rerun `node web/play/test.mjs` to exercise the installed artifact. Tests navigate two floors, complete all eight practice levels, switch and save buffers, find a file, open a split, exercise the local agent adapter, apply a guard and undo it.

## Runtime

[Open the editor](http://127.0.0.1:8765/#editor). It starts in `viewport.blood` with the keyboard focused. Press Space to see the registered commands in the editor. **Keys** offers touch controls and browser-safe versions of shortcuts such as Ctrl-W. The [tutor](http://127.0.0.1:8765/#tutor) and [parallel checks](http://127.0.0.1:8765/#checks) open directly in the same workspace.

| From Normal mode | Try it |
| --- | --- |
| Edit and save | `i`, type, Esc, `:w` Enter. Press `u` to undo. |
| Explore files | `Space e` for files, `Space ff` to find, `Space fg` for text, `Space fb` for buffers. |
| Split panes | `:vsplit pulse.c`, `Space wh`, `Space wl`, then `Space wo`. |
| Learn | `Space t` for Blood Hunt, `Space pt` for drills. `Space ba` swaps back to the last buffer. |
| Chat | `Space aj` to choose a chat, `:chat` to try a local reply. |
| Review | `:extension` proposes a width guard in the starter file. `:accept` applies it. `u` undoes it. |
| Run | `:parallel` for a sample workflow. `Space af` opens the agent workspace. Use `g` and `t` to switch graph and timeline. |
| Return to the homepage | `:q` followed by Enter. Reopening resumes this tab, including unsaved edits. Reset or reload discards the session. |

In **Blood Hunt**, animation starts on. Use **Pause motion** and **Play motion** in the bottom bar to control it independently of the homepage. Leaving the editor or hiding the tab suspends motion. Returning wakes the same worker.

The Blood clock redraws the visible braziers, hunter and foes every 90 ms at rest and tracks movement or attacks every 30 ms. These frames never consume turns. A finished move releases the camera clock so a later command starts at the last settled position.

The worker runs the actual editor in a WebAssembly instance. It needs no guest OS image. Its five starter files are `viewport.blood`, `pulse.c`, `README.md`, `first-cut.txt` and `review.braki`. Use `:files` to browse them. Switching views shares the same buffers, undo history, in-memory saves and tutor progress.

One worker calls `nb_play` once. The entry point holds the workspace, buffers, renderer and Blood memory filesystem for the entire session. Linux process startup and recovery locks are unavailable. Use plain filenames only. Saved files remain in memory for the life of the worker. The browser has no native ACP transport, local language server or Braki executable. A local Blood adapter supplies sample replies to the editor's task queue. Chat, tool inspection, review and the workflow runner use the editor's own views. The sample run cannot execute arbitrary workflows. The in-memory file explorer and finder see saved content, and revisiting an open buffer keeps unsaved edits.

The worker waits on its input queue between frames. Normal inputs are Unicode scalars. Values above the Unicode range carry resize events, paste lengths, deep links and arrows. Blood interprets commands. Only an actual quit request calls `nb_leave`, so typing `:q` in Insert mode is ordinary text. The page hides the terminal and keeps the worker alive. The browser never runs a shell command, accepts executable code from a prompt or reads a visitor's disk.

A ResizeObserver sends bounded dimensions through the same queue as keystrokes. Blood changes the grid and page size without rebuilding the workspace. Each frame carries its own dimensions. The worker transfers compact cell lanes and optional RGB artwork to two reusable canvases. It waits for the page to acknowledge a frame before publishing another. The synchronous WASM loop cannot return to the worker event loop to retire full-size image bitmaps. The supported range is 60–210 columns and 23–80 rows.

The module exposes a terminal grid and the RGB artwork drawn by render.blood. Frames use separate cell and color lanes plus an optional sprite layer. Speech and keyboard navigation can use a text copy of the terminal. Screenshots remain available for browsers without the necessary worker features.

With the local preview running, use `node web/play/soak.test.mjs` to exercise a long tutor session. It verifies that a single worker stays on the second floor and, on Linux, bounds Chromium renderer memory growth.

Regenerate this diagram with `braki session.braki -o session.braki.svg`.
