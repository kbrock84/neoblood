# neoblood.dev

Static Worker assets for the public teaser. The valley is generated locally from a deterministic seed. The lettering and drop use the editor's own outlines. Terminal previews are captured from the demo, including a real two-turn ACP session using only color prompts.

From this directory, preview with `python3 -m http.server 8175 --bind 127.0.0.1 --directory public`. Check mobile, keyboard navigation, the preview buttons and reduced motion. Run `wrangler deploy --dry-run` before publishing with `wrangler deploy`. Only `public/` is served.

The setup link and clone command currently point to the review branch. Update both when the stack lands on main. No analytics, backend or third-party scripts.
