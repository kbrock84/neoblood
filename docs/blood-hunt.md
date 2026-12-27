# Blood Hunt

## Camera and movement

[![Camera movement and rendering](hunt-camera.braki.svg)](hunt-camera.braki)

The world advances exactly one turn per completed command. Movement starts from the last visible position, so a repeated key can interrupt a jump without snapping to its destination. The hunter moves slightly ahead of the camera and settles near the centre of the room. The view stays inside the map.

The renderer caches one floor at the current raster size. Every frame copies the visible rows and draws actors relative to that same offset. Idle sprites still use the terminal's small overlay updates. Word jumps, portal travel and twin swaps leave a mint trail. With `NEOBLOOD_MOTION=0` you see the destination immediately.

Try `5l`, `x`, `w`, then `b` to go back. Press `m` to check your position. On a small screen the text view follows the same centred tiles.

## The curse above the crypt

[![Encounter and reward paths](hunt-encounters.braki.svg)](hunt-encounters.braki)

After the first kill, type `:1` and press Enter. You can also walk three tiles up from the starting position. Stone letters tell a short story. On alternate floors they spell out code. Mint underlines mark word starts, and punctuation forms its own word.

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
