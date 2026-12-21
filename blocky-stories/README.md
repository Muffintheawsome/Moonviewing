# Blocky Stories

True historical events, rebuilt as blocky 3D scenes and rendered into short vertical videos.

Three stories ship here: **the Wright brothers at Kitty Hawk (1903)**, **Apollo 11 (1969)** and
**Apollo 13 (1970)**. Each is a scripted 3D scene set that gets rendered headlessly, voiced, scored
and cut into a ~50-second video.

**The deliverable is the video, not a web page.** `index.html` still exists, but only because the
renderer drives it — it loads the engine, and the pipeline steps the director frame by frame behind
it. It is not published anywhere and is not meant to be.

Finished videos are in `videos/`.

---

## Layout

```
index.html          loads the engine; used as the render surface
css/app.css         styling (captions, title cards, HUD — HUD is hidden when rendering)
js/
  core.js           helpers, story registry, localStorage
  textures.js       procedural canvas textures
  rig.js            the 13-joint blocky character rig, gaits, faces, outfits
  stage.js          renderer, lights, camera rig, sky, terrain, planets
  director.js       scene state machine, the `s` scripting context, Task/Routine
  sfx.js            WebAudio sound effects
  props.js          generic props
  props-space.js    rockets, capsules, Mission Control, the Apollo 13 "mailbox"
  stories/          wright.js, apollo11.js, apollo13.js
  ui.js             the player UI (also provides the overlay the renderer screenshots)
pipeline/           the video pipeline (see below)
videos/             the rendered shorts
```

`apollo13.js` depends on `B.spaceKit`, which `apollo11.js` exports, so apollo11 must load first.

---

## The video pipeline

Every step is driven by an **EDL** (edit decision list) in `pipeline/edl/edl_<story>.json`: a list of
beats, each naming a scene, a timestamp inside that scene, a line of narration and its speaker.

```
1. pipeline/render/dryrun.js      record every spoken line a story produces, in playback order
2. pipeline/render/scoutshot.js   render single frames at (scene, time) pairs to pick shots
   pipeline/render/beatsheet.js   preview one vertical frame per beat, to tune framing
3. pipeline/synth_edl.py          speak each beat with Piper, measure it, lay out the timeline
4. pipeline/render/rendershort.js render the frames, hard-cutting between beats
5. pipeline/render/captions.js    render caption + title PNGs in the browser (real typography)
6. pipeline/audio.py              build the score, place effects and ambience, mix and duck
   pipeline/loudnorm2.py          two-pass loudness normalisation to -14 LUFS
7. pipeline/compose.py            composite to 1080x1920 and encode
```

Shot length is driven by the audio: a beat lasts as long as its spoken line (with a floor of 3 s),
so the cut always matches the voice rather than the other way round.

Frames are rendered **natively at 1080x1920**, not letterboxed. Because three.js keeps the vertical
field of view fixed, a 16:9 composition loses most of its width in portrait, so every beat carries a
`fovK` (lower = tighter, subject bigger) tuned against `beatsheet.js`. Each beat also carries a
`push` (the camera dollies toward or away from its look target across the shot — a real 3D move, so
there is no resampling), an optional `shake` for impacts, a `flash`, and an `amb` naming its
ambience bed.

### Requirements

- `ffmpeg` / `ffprobe`
- Node with `playwright` (Chromium), run with software WebGL:
  `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader`
- Python with `numpy`
- `pip install piper-tts`, plus voice models from
  `https://huggingface.co/rhasspy/piper-voices` (`en_US-ryan-high`, `en_US-bryce-medium`,
  `en_US-joe-medium`, `en_US-lessac-medium`, `en_US-kusal-medium`)

The scripts use absolute scratch paths at the top of each file; point them at a working directory
before running. Voice models are ~60–120 MB each and are deliberately not committed.

### Voices

One voice per character, all generated offline. Narration is pushed to roughly 0.78–0.86 of normal
length (faster than default) to suit short-form pacing.

### Music and sound

The score is synthesised from scratch in `audio.py` — chords, arpeggio, light drums, riser — so it
is original.

Effects and ambience use **recorded library sounds** when they are on disk: the explosion, launch
rumble, radio static, alarm beeps, switch clicks, splashdown, Mission Control cheers, cut whooshes,
Kitty Hawk wind, ocean, cabin hum and room tone. They come from vidIQ's sound-effect library
(`vidiq_sound_effect_search`), are downloaded to the directory in `SFXLIB` (named by sound id), and
are **not committed** — they are third-party assets used under vidIQ's terms. The mapping lives in
`LIBSFX` / `LIBAMB` at the top of `audio.py`. Any sound that is missing falls back to the
synthesised version, so the pipeline still runs with no library at all.

Library beds are loudness-matched to the synthesised bed they replace, then trimmed (`AMB_TRIM`)
because recorded noise is broadband and masks speech more. Music and beds duck under the voice;
effects dip a little less so impacts still land. Cut whooshes are timed to finish before the next
line starts. `DUMP=1 python3 audio.py <story>` writes per-layer stems for level checks, and
`--stem-only` writes the narration on its own.

---

## Accuracy

Each story separates what is documented from what is staged.

- Speech in quotation marks is only ever a **documented quote** — air-to-ground transcripts, memoirs
  or the historical record. Apollo 13's "Okay, Houston, we've had a problem here" is the real line;
  the film's "Houston, we have a problem" is not used.
- Everything else is narration paraphrased from the record.
- Staging, camera, clothing, crowd detail and exact blocking are invented.
- Each story module carries `facts`, `imagined` and `sources` arrays listing all of this.

The narration is synthetic speech. If you publish these, say so.

---

## Credit

Roblox-style, but not made by or affiliated with Roblox Corporation. The character design is
original. Three.js r128 is loaded from a CDN at runtime and is not vendored here.
