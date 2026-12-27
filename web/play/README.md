# The browser host

[![Browser host and native editor boundaries](session.braki.svg)](session.braki)

Blood 0.0.22 builds the editor as a WASM library. From the repository root on Ubuntu or WSL, install Node 22+, Git, patch, tar, Clang and LLD. Run the following commands.

```sh
git fetch origin 0ebeafe9ee9095ac83159c0a3b38792512df0370
python3 web/play/build.py
python3 web/play/serve.py
```

The source commit is [Blood Hunt #41](https://github.com/kbrock84/neoblood/pull/41). The tour is stacked separately from that change. The build extracts just the pinned package and source in a temporary directory, applies [the browser host changes](host.patch) there, fetches locked dependencies and links the library. When the tutor lands, switch the source to the local editor and move the host differences behind its platform interface. The patch must apply without fuzz.

The only generated public files are `neoblood.wasm` and `notices.txt`. The build runs the actual module with a Node host before copying it into the site. Rerun `node web/play/test.mjs` to exercise the installed artifact. Tests navigate two floors, complete all eight practice levels, switch and save buffers, find a file, open a split, reject a stale proposal, approve a current one and undo it.

## Runtime

One worker calls `nb_play` once. The entry point holds the workspace, buffers, renderer and Blood memory filesystem for the entire session. Linux process startup and recovery locks are unavailable. Use plain filenames only. Nothing is persisted. The in-memory file explorer and finder see saved content, and revisiting an open buffer keeps unsaved edits.

The worker waits on its input queue between frames. Normal inputs are Unicode scalars. Values above the Unicode range select scenes or translate arrows in their current mode. A high bit on the revision requests the width guard. The editor recomputes the proposal and checks its revision, filename and original text before applying a single undoable edit. The browser never runs a shell command, accepts executable code from a prompt or reads a visitor's disk.

The module exposes a terminal grid and the RGB artwork drawn by render.blood. Frames use separate cell and color lanes plus an optional sprite layer. Speech and keyboard navigation can use a text copy of the terminal. Screenshots remain available for browsers without the necessary worker features.

Regenerate this diagram with `braki session.braki -o session.braki.svg`.
