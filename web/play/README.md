# The browser host

[![Browser host and native editor boundaries](session.braki.svg)](session.braki)

Blood 0.0.22 builds the editor as a WASM library. From the repository root on Ubuntu or WSL, install Node 22+, Git, patch, tar, Clang and LLD. Run the following commands.

```sh
git fetch origin d2ab1326e95d2c1efcfe03208b8b7bfbf74ef4cf
python3 web/play/build.py
python3 web/play/serve.py
```

The build uses [the same Blood editor and text-floor tutorial as #90](https://github.com/kbrock84/neoblood/tree/d2ab1326e95d2c1efcfe03208b8b7bfbf74ef4cf). It extracts the pinned native package in a temporary directory and applies [the browser host changes](host.patch) without fuzz. The package lock and Linux sources in the checkout stay untouched. When updating the pin, check the file, finder and extension interfaces against the host patch and rerun the module and browser suites.

The only generated public files are `neoblood.wasm` and `notices.txt`. The build runs the actual module with a Node host before copying it into the site. Rerun `node web/play/test.mjs` to exercise the installed artifact. Tests navigate two floors, complete all eight practice levels, switch and save buffers, find a file, open a split, reject a stale proposal, approve a current one and undo it.

## Runtime

Open the [splash menu](http://127.0.0.1:8765/#editor) and choose a command by letter or click. Use `j` and `k` with Enter to navigate. Press `F1` during play to pause and open the menu. Escape or **Resume** returns to the current view. The [tutor](http://127.0.0.1:8765/#tutor) and [parallel checks](http://127.0.0.1:8765/#checks) links still open those views directly. **Keys** shows the active shortcuts. **Back to site** parks the session until the tab reloads or the user resets it.

In **Blood Hunt**, animation starts on. Use **Pause motion** and **Play motion** in the bottom bar to control it independently of the homepage. The F1 menu and a hidden tab suspend motion. Returning wakes the same worker.

The Blood clock redraws the visible braziers, hunter and foes every 90 ms at rest and tracks movement or attacks every 30 ms. These frames never consume turns. A finished move releases the camera clock so a later command starts at the last settled position.

The worker runs the actual editor in a WebAssembly instance. It needs no guest OS image. Its five starter files are `viewport.blood`, `pulse.c`, `README.md`, `first-cut.txt` and `review.braki`. Use `p` in the splash menu to browse them. Switching views shares the same buffers, undo history, in-memory saves and tutor progress.

One worker calls `nb_play` once. The entry point holds the workspace, buffers, renderer and Blood memory filesystem for the entire session. Linux process startup and recovery locks are unavailable. Use plain filenames only. Saved files remain in memory for the life of the worker. The browser has no native ACP transport, local language server or Braki executable. The agent example runs a local width check. The in-memory file explorer and finder see saved content, and revisiting an open buffer keeps unsaved edits.

The worker waits on its input queue between frames. Normal inputs are Unicode scalars. Values above the Unicode range select scenes or translate arrows in their current mode. A high bit on the revision requests the width guard. The editor recomputes the proposal and checks its revision, filename and original text before applying a single undoable edit. The browser never runs a shell command, accepts executable code from a prompt or reads a visitor's disk.

A ResizeObserver sends bounded dimensions through the same queue as keystrokes. Blood changes the grid and page size without rebuilding the workspace. Each frame carries its own dimensions. The worker transfers compact cell lanes and optional RGB artwork to two reusable canvases. It waits for the page to acknowledge a frame before publishing another. The synchronous WASM loop cannot return to the worker event loop to retire full-size image bitmaps. The supported range is 60–210 columns and 23–80 rows.

The module exposes a terminal grid and the RGB artwork drawn by render.blood. Frames use separate cell and color lanes plus an optional sprite layer. Speech and keyboard navigation can use a text copy of the terminal. Screenshots remain available for browsers without the necessary worker features.

With the local preview running, use `node web/play/soak.test.mjs` to exercise a long tutor session. It verifies that a single worker stays on the second floor and, on Linux, bounds Chromium renderer memory growth.

Regenerate this diagram with `braki session.braki -o session.braki.svg`.
