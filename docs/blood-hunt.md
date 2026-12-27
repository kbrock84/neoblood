# Blood Hunt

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

Mint underlines show where `w` (next word), `b` (previous word) and `e` (word end) will land. Press `f` for gold targets on the right or `F` for targets on the left, then type a character exactly as shown. Counts work too. For example, on the first inscription, `2fE` finds the second E. Plain terminals use brackets around the available letters.

These jumps stay on the visible row. Even a 36 × 10 terminal shows all 15 columns. A failed find leaves the hunter in place and costs no turn. Walk vertically with `j` and `k` to change rows, and use the explicit `/hex` portal search once you earn it.

## Inscriptions across the dungeon

[![How an engraved line becomes a movement target](hunt-inscriptions.braki.svg)](hunt-inscriptions.braki)

The entrance, hallways and side chambers carry warnings, scraps of a ghost story and lines of code. A five-tile room might read `GHOST`, `RUN()`, `CLOSE`, `EYES!`. In passages one tile wide, read down the corridor with `j` and `k`. The seed and floor determine the writing. Stones, patrol lanes, pickups and stairs keep their own tiles.

After breaking the second floor's seal with `fW`, use `w` to reach the I in `IF()`, `e` to land on F, then `w` to jump to the opening parenthesis. Try `f)` and `F(` to move between the two marks. Runs of punctuation count as words. A wall or rift ends a jump, and a creature hides the character beneath it until it moves away.

## Camera and movement

[![Camera movement and rendering](hunt-camera.braki.svg)](hunt-camera.braki)

The world advances exactly one turn per completed command. Movement starts from the last visible position, so a repeated key can interrupt a jump without snapping to its destination. The hunter moves slightly ahead of the camera and settles near the centre of the room. The view stays inside the map.

The renderer caches one floor at the current raster size. Every frame copies the visible rows and draws actors relative to that same offset. Idle sprites still use the terminal's small overlay updates. Word jumps, portal travel and twin swaps leave a mint trail. With `NEOBLOOD_MOTION=0` you see the destination immediately.

Try `w`, `e`, then `b` to go back. Press `m` to check your position. On a small screen the text view follows the same centred tiles.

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
| `Space a1` | Summon Rook to strike the closest unshielded enemy. |
| `Space a2` | Summon Moth to retrieve a seal, unlocked chest or healing flask, in that order. |

Summons are local game actions. They spend one mana on success, never contact a provider, and appear only in the Hunt picker. Each floor grants one mana. Use `?` for the move list.

Rats (`r`) and wisps (`o`) patrol ordinary rooms. Strike with `x`, cut their row, or land on them. A red warning marks their attack on the next turn. They remain after the guardian dies, so keep watching your path to the stairs.

Use `:set difficulty=story` for harmless patrols and no guardian volleys, `:set difficulty=normal` for a prowler attack every fourth turn, or `:set difficulty=nightmare` for every other turn. Difficulty lasts until the end of the run.
