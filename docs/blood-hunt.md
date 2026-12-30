# Blood Hunt

Start with `t` on the welcome screen, `Space t` from a buffer or `:Tutor`. Break the gold seals, defeat the guardian and reach `>`. The Red King guards floor eight. Descend again to begin an endless hunt with shuffled guardians, seals and exits.

**Press `Space` to start each floor.** The lesson shows the guardian, the next commands to learn, a move to try and OpenCode's special for this fight. You can read for as long as you like. Entering a floor, restarting after death or reviewing the lesson with `L` stops the clock. Press `Space` to resume without spending a turn. Use `q` to leave.

| Floor | Try this |
|---|---|
| 1 · Vesper Bat | `5l` runs five tiles right. Strike with `x`. |
| 2 · Fang Hound | `fW` reaches the seal. Use `w e b` to explore word boundaries. |
| 3 · Pale Maw | Find the gold A with `fA`. Reverse a find with `,`. |
| 4 · Grave Knight | `dd` cuts the row, including its seal. |
| 5 · Hollow Eye | `/hex` then Enter opens a portal. Use `n` and `N` to cycle. |
| 6 · Choir of Teeth | `Vjd` cuts your current row and the one below. |
| 7 · Mirror Wraith | `Ctrl-W v` raises a twin. `Ctrl-W w` swaps positions. |
| 8 · The Red King | `u` undoes one beat, once on this floor. |

The first three lessons practice motions available from the start. Defeating each guardian unlocks the next rank. After the Red King, the lesson switches to survival tips and defeating a guardian heals one life. Prowlers grant no healing.

**Press `P` to pause.** Enemies advance when you act and when you stand still. On normal difficulty you have 1.5 seconds between beats on floor one and 1.25 seconds after that. A warning targeting you adds half a second. Hit the attacker, dodge off the red tiles or type `a3` to raise a shield. Pressing Enter away from an object or open stairs takes the next beat immediately.

The map (`m`), guide (`?`), spellbook (`a`), unfinished commands and visual selections give you time to think. A hidden buffer, covered board or terminal reporting lost focus also pauses the clock. You get a fresh interval on return. Use `P` before switching away if your terminal lacks focus reporting.

[![Clock, commands, warnings and recovery](diagrams/hunt.braki.svg)](diagrams/hunt.braki)

## Read the floor

[![Word targets, highlights and carried flasks](hunt-motions.braki.svg)](hunt-motions.braki)

| Move | Result |
|---|---|
| `w`, then `e` | Jump to the start and then the end of INK. |
| `fx`, then `x` | Blink onto the little x. Strike the bat. |
| `f+` | Land on the flask and pack it, even at full life. |
| `4j`, then `f>` | Descend four tiles to WAKE and jump right to the stairs. |
| Enter | Take the next floor. Use `fW` for its first gold seal. |

The hunter keeps packed flasks across floors. Press `p` to drink one when wounded. Drinking costs a turn. A full life bar or empty pack costs nothing.

Press `m` for a route to the nearest seal, then to the guardian or stairs. Read the first movement command at the top of the map. A hint like `6l` means six steps right. The map highlights a walking route, using `:` in plain text. Check again after a turn because enemies move.

Mint underlines show where `w` (next word), `b` (previous word) and `e` (word end) will land. Press `f` for gold targets on the right or `F` for targets on the left, then type a character exactly as shown. Counts work too. For example, on the first inscription, `2fE` finds the second E. Plain terminals use brackets around the available letters.

Use `t` or `T` with a character to stop just short of it. Repeat your last find with `;`, or reverse it with `,`. Use `0` and `$` to reach the walkable edges of the visible row. In the gallery they span the whole inscription.

These jumps stay on the visible row. Even a 36 × 10 terminal shows all 15 columns. A failed find leaves the hunter in place and costs no turn. Walk vertically with `j` and `k` to change rows, and use the explicit `/hex` portal search once you earn it.

## Inscriptions across the dungeon

[![How an engraved line becomes a movement target](hunt-inscriptions.braki.svg)](hunt-inscriptions.braki)

The entrance, hallways and side chambers carry warnings, scraps of a ghost story and lines of code. A five-tile room might read `GHOST`, `RUN()`, `CLOSE`, `EYES!`. In passages one tile wide, read down the corridor with `j` and `k`. The seed and floor determine the writing. Stones, patrol lanes, pickups and stairs keep their own tiles.

After breaking the second floor's seal with `fW`, use `w` to reach the I in `IF()`, `e` to land on F, then `w` to jump to the opening parenthesis. Try `f)` and `F(` to move between the two marks. Runs of punctuation count as words. A wall or rift ends a jump, and a creature hides the character beneath it until it moves away.

## Camera and movement

[![Camera movement and rendering](hunt-camera.braki.svg)](hunt-camera.braki)

The game clock runs separately from the animation clock. Movement starts from the last visible position, so a repeated key can interrupt a jump without snapping to its destination. The hunter moves slightly ahead of the camera and settles near the centre of the room. The view stays inside the map.

The renderer caches one floor at the current raster size. Every frame copies the visible rows and draws actors relative to that same offset. Idle sprites still use the terminal's small overlay updates. Word jumps, portal travel and twin swaps leave a mint trail. With `NEOBLOOD_MOTION=0` you see the destination immediately.

Try `w`, `e`, then `b` to go back. Press `m` to check your position. On a small screen the text view follows the same centred tiles.

## Visual spells

Use `v` to pause the action and select a block from your position. Move the gold cursor with `h j k l`, including counts like `6l`. Reach up to two rows above or below and as far sideways as the camera shows. Press Esc to cancel. At level six, `V` selects entire rows instead.

| Keys | Result |
|---|---|
| `vly` at the entrance | Select the first letter of INK and yank two mana. Ink recharges on the next floor. |
| `v6ld` on the opening row | Cut the selected block for one mana. Check the bat is inside it first. Move the corner up with `k` if the bat is circling above. |
| `v3lc` | Spend one mana to blink three tiles right. Choose an open destination. Walls between you and the cursor are fine. |
| `Vjd` | Cut two complete rows for free. Catch both a seal and its guardian to break the seal before the hit. |

## Agent spells

Open the local spellbook with `a` and choose a number or use `j` and `k` followed by Enter. You can also use the same number after `Space a` or enter the listed command directly. These game actions run entirely inside Hunt, without accounts, providers or network calls. Each successful summon costs one mana except OpenCode. Each floor starts with one mana.

| Keys | Command | Effect |
|---|---|---|
| `a3` | `:summon gpt` | Block two hits, starting with any attack already marked. |
| `a4` | `:summon grok` | Sweep away the rat and wisp and deal two damage to an exposed guardian. |
| `a5` | `:summon claude` | Leave a decoy. The guardian pursues it and enemy attacks miss for four beats. |
| `a6` | `:summon opencode` | Use this guardian's free special once. Check the spellbook to see what's ready. |
| `a1` | `:summon rook` | Strike the closest unshielded enemy. |
| `a2` | `:summon moth` | Retrieve a seal, unlocked chest or needed flask, in that order. |

OpenCode's special follows the guardian, including on shuffled floors.

| Guardian | Special |
|---|---|
| Vesper Bat | Unlock and loot the HEX chest. Gain one mana if already looted. |
| Fang Hound | Break the seals and pack a flask. |
| Pale Maw | Heal fully and block a hit. |
| Grave Knight | Block a hit and strike if the knight is exposed. |
| Hollow Eye | Warp to a seal, or to the stairs if no seals remain. |
| Choir of Teeth | Banish the prowlers and create a decoy. |
| Mirror Wraith | Raise and swap with a twin. |
| The Red King | Break the seals and hit the king. |

## Wells, bells and relics

Stand on a landmark and press Enter to use it once. Try `j` and Enter at the entrance. The `%` well grants one mana and heals up to two life. The `^` bell banishes both prowlers and grants one guard. A `?` relic grants a charm plus a surprise gift of flasks, mana or guard. Charms travel downstairs with you. Three charms automatically restore three life when a blow would kill you.

## The curse above the crypt

[![Encounter and reward paths](hunt-encounters.braki.svg)](hunt-encounters.braki)

After the first kill, type `:1` and press Enter. You can also walk three tiles up from the starting position. Stone letters tell a short story. On alternate floors they spell out code. Mint underlines mark reachable word starts and ends. Punctuation forms its own word.

| Keys | Effect |
|---|---|
| `w` `b` `e` | Jump to the next word, previous word or word end. Counts work here too. |
| `0` `$` | Jump to the start or last reachable tile on the line. |
| `x` `dw` | At the red HEX wall, break one letter or delete the rest. |
| `:s/HEX/KEY/` | Unlock an intact HEX from anywhere on the line. |
| `l` after `dw` | Enter the chest tile. Get two mana and recover one missing life. |
| `:4` | Jump back to the entrance. |
| `:cast` | Send a cursor out and back once per floor. It clears the wall on the inscription line or hits the closest unshielded enemy. |

Rats (`r`) and wisps (`o`) patrol ordinary rooms. Strike with `x`, cut their row, or land on them. A red warning marks their attack on the next turn. They remain after the guardian dies, so keep watching your path to the stairs.

Choose the pace on the paused lesson card or during play. Use `:set difficulty=story` for harmless enemies and a slower clock, `:set difficulty=normal` for a prowler attack every fourth beat, or `:set difficulty=nightmare` for a 0.9 second clock and attacks every other beat. Difficulty lasts until the end of the run.
