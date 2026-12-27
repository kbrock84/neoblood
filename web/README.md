# neoblood.dev

Static Worker assets for neoblood.dev. The playground loads one Blood WASM workspace on demand. The valley is generated locally from a deterministic seed. The lettering and drop use the editor's own outlines. Terminal previews are captured from the demo, including a real two-turn ACP session using only color prompts.

## Build and preview

Follow [the browser build](play/README.md) from the repository root. Run `python3 web/play/build.py` before every deployment, including changes to static files. The WASM module and notices are generated locally and excluded from Git. Run `python3 web/play/serve.py` and visit [the local playground](http://127.0.0.1:8765/#tutor). A plain HTTP server omits the isolation headers required by the worker.

The local host uses the same cross-origin isolation and script policy as Cloudflare. The worker sleeps between inputs when off screen or motion is paused. With no worker support the desktop captures and commands are still available.

Use Node with Playwright and Chromium for the browser checks. With the preview server running, run `node web/play/browser.test.mjs`. Pass the deployed URL as its first argument to check production. This exercises keyboard editing, the finder, persistent game progress, chat focus, the review guard, local width checks, undo, reset, the main gallery and full screen at three widths.

From `web/` run `wrangler deploy --dry-run` before publishing with `wrangler deploy`. Only `public/` is served. Check that `neoblood.wasm` is served as `application/wasm` and that the landing page reports `crossOriginIsolated`.

At each milestone landing, check the tour against the merged build. Refresh affected captures and shortcuts, compare the required Blood version with package.blood and run the published quick start from main. After deployment verify the tour and setup on both custom domains. No analytics, backend or third-party scripts.

The first gallery combines the playground with desktop previews from review branches. The second covers main and links to the matching activity in that same session. Each gallery has its own selected scene. Verify keyboard selection, links, reduced motion and the copy fallback at phone and desktop sizes.

[![Neoblood projects and planned worker connection](public/stack.svg)](public/stack.braki)

Rebuild the diagram from web/public with `braki stack.braki -o stack.svg`.

## Example gallery

The first gallery opens Blood Hunt at [#tutor](https://neoblood.dev/#tutor). The second shows the main build. Use Screenshot to switch to the matching desktop preview. Each desktop preview has a PR, checkout command, launch target and first actions. The chat picker and transcript captures use local ACP test clients. In the browser, Guard answers a small set of prompts using local rules. It can show the live file, display the native width-guard proposal and apply it after approval. The four sample widths illustrate the two known expressions. Neither an ACP provider nor the Braki CLI runs in the browser.

Before shipping, run the commands shown in each preview from a clean directory and try the captioned keys. Check that opening a second scene updates the copy button and source link together, then return through the tutor link. When a feature lands, move its example to the main gallery and retire the corresponding branch instructions.

[![Example builds and entry points](tour.braki.svg)](tour.braki)
