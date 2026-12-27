# Blood Hunt

## Camera and movement

[![Camera movement and rendering](hunt-camera.braki.svg)](hunt-camera.braki)

The world advances exactly one turn per completed command. Movement starts from the last visible position, so a repeated key can interrupt a jump without snapping to its destination. The hunter moves slightly ahead of the camera and settles near the centre of the room. The view stays inside the map.

The renderer caches one floor at the current raster size. Every frame copies the visible rows and draws actors relative to that same offset. Idle sprites still use the terminal's small overlay updates. Word jumps, portal travel and twin swaps leave a mint trail. With `NEOBLOOD_MOTION=0` you see the destination immediately.

Try `5l`, `x`, `w`, then `b` to go back. Press `m` to check your position. On a small screen the text view follows the same centred tiles.
