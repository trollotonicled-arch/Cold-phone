# Cold Phone

An anomaly horror game seen entirely through a phone's camera. Your brother Eli's phone has been switched off for 331 days. It unlocks for your face, it is already recording, and someone is texting you from his number.

Learn the room. If nothing has changed, lie back down. If anything has changed, leave. Eight in a row. There are 37 things that can be wrong and two endings.

## Play

```
npm install
npm run build
npm run serve
```

| Version | How to play |
| --- | --- |
| PC | Open `http://localhost:8080/pc/`, or double-click `dist/Cold-Phone-PC.html`, a single file that works offline |
| Mobile | Open the address `npm run serve` prints on a phone on the same Wi-Fi, held upright |

Looking around by moving the phone needs an `https://` address. Over plain Wi-Fi the mobile version uses drag to look. Any static host works: upload `dist/mobile` or `dist/pc`.

| | PC | Mobile |
| --- | --- | --- |
| Look | Mouse | Move the phone, or drag |
| Walk | WASD, Shift to hurry | Left thumb |
| Act | E, Q | On-screen buttons |
| Photo, torch, zoom | Click, F, wheel | On-screen buttons, pinch |
| Messages, notes, photos | Tab, N, P | On-screen buttons |
| Stop recording | R | Red button |

Settings has a switch that reduces flashes and jump scares.

## How it is made

The room is modelled from four reference clips. Nothing in the game is video, and no frame of the clips is in the build.

- `tools/` builds everything in Blender and Python: textures, cloth simulations, the body and hand, then path-traced light for day, dusk and night, and again for each prop that can go missing. `tools/encode.py` compresses it into `assets/`.
- `src/phonecam.js` is the phone's camera: auto exposure and white balance, focus hunting, rolling shutter, motion blur, lens distortion, local tone mapping, sharpening and noise.
- `src/player.js` replays hand-shake measured from the clips. `src/audio.js` places door, blind, footstep and bedding sounds cut from the clips in 3D.
- `src/anomalies.js` lists every anomaly. `src/story.js` is the script. `src/game.js` runs the loop.

You only need the tools to change the room itself. They expect `CP_BUILD` (a work folder) and `MPFB` (the CC0 MakeHuman data), and run in this order: `textures.py`, `sims.py`, `scene.py` through `preview.py build`, `uv.py`, `islands.py`, `bake.py`, `yard.py`, `export.py`, `encode.py`.

## Test

`npm test` plays both builds in a headless browser: every anomaly in every lighting state, right and wrong answers, both endings and the controls. `npm test -- input:mobile` runs one part.

## Credits

Human mesh: MakeHuman (CC0). Engine: three.js (MIT). Typeface: Inter (OFL).
