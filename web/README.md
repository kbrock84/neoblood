# neoblood.dev

Static Worker assets for the public teaser. The valley is generated locally from a deterministic seed. The lettering and drop use the editor's own outlines. Terminal previews are captured from the demo, including a real two-turn ACP session using only color prompts.

From this directory, preview with `python3 -m http.server 8175 --bind 127.0.0.1 --directory public`. Check mobile, keyboard navigation, the preview buttons and reduced motion. Run `wrangler deploy --dry-run` before publishing with `wrangler deploy`. Only `public/` is served.

At each milestone landing, check the tour against the merged build. Refresh affected captures and shortcuts, compare the required Blood version with package.blood and run the published quick start from main. After deployment verify the tour and setup on both custom domains. No analytics, backend or third-party scripts.

The second gallery covers review branches, including local test-agent sessions. Keep those captures separate from the tour on main. Each gallery has its own selected scene. Verify keyboard selection, links, reduced motion and the copy fallback at phone and desktop sizes.

[![Neoblood projects and planned worker connection](public/stack.svg)](public/stack.braki)

Rebuild the diagram from web/public with `braki stack.braki -o stack.svg`.

## Example gallery

The first gallery opens Blood Hunt at [#tutor](https://neoblood.dev/#tutor). The second shows the main build. Each preview has a specific PR, checkout command, launch target and first actions. The chat picker and transcript captures use local ACP test clients.

Before shipping, run the commands shown in each preview from a clean directory and try the captioned keys. Check that opening a second scene updates the copy button and source link together, then return through the tutor link. When a feature lands, move its example to the main gallery and retire the corresponding branch instructions.

[![Example builds and entry points](tour.braki.svg)](tour.braki)
