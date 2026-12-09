# Sequoia v3 review (Dec 9, 2026): apply to every future long-form

Source: live video Q4Zgx4nLhOM, watched with youtube-to-agent (216 frames + transcript), graded against capmap-longform-script and capmap-youtube-packaging. Santi's verdict: "still pretty sloppy", "the images move poorly, the video is flat".

Script passes the skills (hook, loop thread, chapter cliffhangers, ending). The problems are visual and in the mix.

## Top 10 fixes (template level)

1. **Hook visible from frame 0.** No dark or empty beats in the first 30 s.
2. **Loudness.** v3 sits at -23 LUFS. Add `loudnorm=I=-14:TP=-1.5:LRA=11` after the concat in the join job. Duck music to 0.25 under words, 0.6 under cards.
3. **Nothing held longer than 8 s.** Add a validator in build/prep that fails when a scene or beat holds one visual > 8 s. v3 offenders: 3:32-3:50, 8:21-8:44 (24 s empty map), 15:49-16:19, 20:20-20:38.
4. **No wrong faces, no black photos.** Morgridge's panel showed Valentine (4:37); the Fairchild photo is near-black (1:40). Reject images with low mean brightness or low variance; check the portrait id matches the spoken name.
5. **Readable quote cards.** White text, 64 px, unrevealed words at >= 55% opacity.
6. **Counters** run 0.8 s and use B formatting that matches the spoken number (no "$1,977M" mid-count frames).
7. **Label collisions** on the map: run a simple overlap pass on pins/labels.
8. **Illustrations.** The review called the illo beats clip-art next to real photos. Santi liked the vector garage, so: keep them but give them depth (see motion below) and use them only for places/moments with no photo, never right next to a photo of the same thing.
9. **Recap (scene 105):** drop the "And" card beat.
10. **One duotone treatment** everywhere, and 2-3 photos per recurring person so faces don't repeat.

## Motion (Santi: "images move poorly, the video is flat")

- 2.5D parallax on photos: split foreground/background (or fake it with scale + offset layers) and move them at different speeds.
- Eased camera moves (no linear Ken Burns), plus whip pans/push-ins between beats.
- Texture: film grain, subtle light leaks, drop shadows on cards so they sit above the map.
- Vary layouts: alternate full-bleed, split-screen, picture-in-picture, so consecutive beats never share a layout.
- Target: v3 was ~24% static cards, average hold 6.1 s, max 24 s. Aim for average hold <= 4 s, max 8 s.

### Root causes in Longform.tsx (measured)

- Photo panel: 80 px linear pan over the whole scene (`dx = 40 - 80*k`) or a 1.04 to 1.18 zoom, no easing: 5-8 px/s, reads as a still.
- Camera "breathe" is +-3.5% on a 23 s sine; drift periods 31-37 s. Imperceptible. The map only flies when `cam` changes (~25 of 110 scenes).
- Every panel enters with the same 40 px rise + fade; portraits are static rectangles.
- One depth plane; every photo forced to the navy duotone; no shadow, parallax, perspective, grain or light.

### Fixes to build

1. 2.5D photos: cut out the subject in prep (rembg on CPU), move fg/bg at different speeds, scale 1.0 to 1.2 eased, rotate +-2 deg, push toward the face or named object.
2. Word-timed punch-ins: 6-10% scale jump on numbers and names, with the existing hit SFX.
3. Map moves every beat: fly/tilt to the pin the beat names, glowing money-flow arcs with amount labels, pulsing pins, slight 3D pitch.
4. Kinetic type: word-by-word builds with spring overshoot (damping ~10), highlighter sweeps, numbers scale on landing.
5. Portraits: slide in from the edge with overshoot + drop shadow, slow push-in, rotateY 6-8 deg, parallax against the map.
6. Finish: vignette, grain, soft light sweep, green glow behind panels. Keep colour on modern hero photos; only archive shots go black and white.
7. Transitions: whip pans, zoom-through map to photo, pin to logo to photo match cuts instead of fade to dark.

## Also

- Subscribe beat (8:15) needs a visual.
- End card promised a "History of Y Combinator" that doesn't exist; only promise videos that are scripted.
- Make 2 more thumbnail concepts per video; put the contradiction in the title.
- Pronunciation: "Menlo" (was "Menllo"), "OpenAI" (was "Open AAI"). Keep a pronunciation dictionary for ElevenLabs.
