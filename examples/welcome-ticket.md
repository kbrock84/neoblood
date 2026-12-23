## Outcome

On bare startup, show a keyboard-first welcome screen with a split droplet and distressed, angular NEOBLOOD lettering. Let the artwork carry the nod to Blood without a tagline. Give each action a visible key. Opening a file directly should stay instant.

## Acceptance

- With no path, offer an empty scratch buffer, the existing review demo, help and quit. No network requests, workflow starts, writes or agent launches.
- Keep `--demo` and direct file opening working. Preserve the current review and file tests by passing `--demo` explicitly in the demo test.
- Test 36 × 10, 80 × 24, a wide terminal, resize and no-color rendering. Keep text legible without color or special fonts. Restore the terminal on quit.

## Scope

Reuse the existing terminal host and grid. Include a compact oxblood, ivory and crimson welcome treatment. Leave the full theme system, file viewer, recent files, settings and session restore for separate issues.
