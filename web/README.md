# neoblood.dev

Static Worker assets for neoblood.dev. [Open editor](https://neoblood.dev/#editor) loads one Blood WASM workspace directly into a file. Press Space for the editor's commands, `Space t` for Blood Hunt or `Space af` for agents. `:q` returns to the homepage without dropping the session. Choose **Preview a fix** to try a patch on the open buffer, **Plan it in chat** for the simulated workflow or **Watch checks run** to skip to its graph. Typing dismisses the introduction. The valley is generated locally from a deterministic seed. The lettering and drop use the editor's own outlines. The gallery shows desktop captures. Agent chat and tool call screenshots use local ACP test clients.

## Build and preview

Follow [the browser build](play/README.md) from the repository root. Run `python3 web/play/build.py` before every deployment, including changes to static files. The WASM module and notices are generated locally and excluded from Git. Run `python3 web/play/serve.py` and visit [the local editor](http://127.0.0.1:8765/#editor). A plain HTTP server omits the isolation headers required by the worker.

The local host uses the same cross-origin isolation and script policy as Cloudflare. The worker sleeps between inputs when off screen or motion is paused. With no worker support the desktop captures and commands are still available.

Use Node with Playwright and Chromium for the browser checks. With the preview server running, run `node web/play/browser.test.mjs`. Pass the deployed URL as its first argument to check production. This exercises keyboard editing, the finder, persistent game progress, the local chat, the review guard, the graph and timeline, undo, reset, the main gallery and full screen at three widths.

From `web/` run `wrangler deploy --dry-run` before publishing with `wrangler deploy`. Only `public/` is served. Check that `neoblood.wasm` is served as `application/wasm` and that the landing page reports `crossOriginIsolated`.

At each milestone landing, check the tour against the merged build. Refresh affected captures and shortcuts, compare the required Blood version with package.blood and run the published quick start from main. After deployment verify the tour and setup on both custom domains. No analytics, backend or third-party scripts.

Run `node web/play/share.mjs` on Linux with Playwright Chromium and Liberation fonts to rebuild the 1200 × 630 share card and the two PNG icons from the site artwork. When replacing the card, update both image URLs together to refresh cached previews.

[![Neoblood projects and planned worker connection](public/stack.svg)](public/stack.braki)

[Open the architecture in Braki](https://braki.dev/#example=neoblood).
The site also offers [the diagram source](public/stack.braki) as a download.
After changes, regenerate `stack.svg` with `braki stack.braki -o stack.svg`
from `web/public` and sync the same source to Braki's
`web/diagrams/neoblood-stack.braki` example and its SVG.

## Agent orchestration and the gallery

[Explore agents](https://neoblood.dev/#agents) replays a [redraw investigation](public/redraw.braki). The browser replays sample results and timings without starting providers. Like the [desktop graph](https://github.com/kbrock84/neoblood/blob/main/src/terminal/run_art.blood), it shows queued steps, moving lights on the incoming paths of running steps, and elapsed times for completed steps. Local steps stay on screen longer than their sample durations so the progress is readable. Motion starts on by default. **Pause motion** stops decorative animations and workflow pulses while status updates continue. Blood Hunt has its own pause button. Selecting a step displays its prompt with the previous results filled in. Keep the step labels and prompts in sync with the download.

[![Two parallel phases joined by OpenCode selecting a target](public/redraw.svg)](public/redraw.braki)

From a clean, trusted Neoblood checkout, preview with `braki run web/public/redraw.braki --plan`. Start it in the desktop runner with `:parallel web/public/redraw.braki`. Use Git, Python 3, Braki with native OpenCode support, OpenCode v2, Codex, Claude Code and Grok. Each agent needs its own sign-in and can send project data to paid providers. Review the expanded prompts. The editor rejects long or multiline handoffs. The final local step formats the run results as JSON. Regenerate the diagram with `braki web/public/redraw.braki -o web/public/redraw.svg`.

The desktop captures use a 1920 × 960 Kitty session with render.blood graphics. The runner uses the downloaded workflow with simulated provider responses and real Git and Python commands. The chat and inline note examples use disposable ACP peers. The graph and timeline link directly to those views in the browser runner.

[Open the editor](https://neoblood.dev/#editor), [try the local checks](https://neoblood.dev/#checks) or [play Blood Hunt](https://neoblood.dev/#tutor). The gallery switches screenshots without loading the editor. Open in editor goes to the selected feature in the same tab. A local adapter supplies sample replies and workflow events. Only the desktop runs external agents or Braki.

[![Neoblood web demo](tour.braki.svg)](tour.braki)
