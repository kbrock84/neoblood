# neoblood.dev

Static Worker assets for neoblood.dev. The full-window editor loads a single Blood WASM workspace on demand. The valley is generated locally from a deterministic seed. The lettering and drop use the editor's own outlines. The gallery shows desktop captures. Agent chat and tool call screenshots use local ACP test clients.

## Build and preview

Follow [the browser build](play/README.md) from the repository root. Run `python3 web/play/build.py` before every deployment, including changes to static files. The WASM module and notices are generated locally and excluded from Git. Run `python3 web/play/serve.py` and visit [the local editor](http://127.0.0.1:8765/#editor). A plain HTTP server omits the isolation headers required by the worker.

The local host uses the same cross-origin isolation and script policy as Cloudflare. The worker sleeps between inputs when off screen or motion is paused. With no worker support the desktop captures and commands are still available.

Use Node with Playwright and Chromium for the browser checks. With the preview server running, run `node web/play/browser.test.mjs`. Pass the deployed URL as its first argument to check production. This exercises keyboard editing, the finder, persistent game progress, chat focus, the review guard, local width checks, undo, reset, the main gallery and full screen at three widths.

From `web/` run `wrangler deploy --dry-run` before publishing with `wrangler deploy`. Only `public/` is served. Check that `neoblood.wasm` is served as `application/wasm` and that the landing page reports `crossOriginIsolated`.

At each milestone landing, check the tour against the merged build. Refresh affected captures and shortcuts, compare the required Blood version with package.blood and run the published quick start from main. After deployment verify the tour and setup on both custom domains. No analytics, backend or third-party scripts.

Run `node web/play/share.mjs` on Linux with Playwright Chromium and Liberation fonts to rebuild the 1200 × 630 share card and the two PNG icons from the site artwork. When replacing the card, update both image URLs together to refresh cached previews.

[![Neoblood projects and planned worker connection](public/stack.svg)](public/stack.braki)

Rebuild the diagram from web/public with `braki stack.braki -o stack.svg`.

## Agent orchestration and the gallery

[Explore agents](https://neoblood.dev/#agents) follows the [four-reviewer workflow](public/team-review.braki). Keep the roles and prompts aligned with the workflow. The website shows the prompts without dispatching them.

[![Scope, four concurrent reviewers and the final whitespace check](public/team-review.svg)](public/team-review.braki)

Preview with `braki run web/public/team-review.braki --plan` from a Neoblood checkout. To run it in Neoblood, use `:parallel web/public/team-review.braki`. Review every request. The four CLIs need their own sign-ins and can send code to paid providers. Braki runs OpenCode as a command with your local permissions. The command selects the Plan agent and uses its configured model. Add `--model provider/model` to that command to pin a model. Codex, Claude Code and Grok are native Braki steps. To regenerate the diagram, run `braki web/public/team-review.braki -o web/public/team-review.svg`.

[Open the editor](https://neoblood.dev/#editor), [try the local checks](https://neoblood.dev/#checks) or [play Blood Hunt](https://neoblood.dev/#tutor). The gallery switches screenshots without loading the editor. Its demo button opens the corresponding scene in the same tab. The browser simulation checks the two known expressions against four widths. Only the desktop runs external agents or Braki.

[![Neoblood web demo](tour.braki.svg)](tour.braki)
