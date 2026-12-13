# Skills for working on this repo

- `animate/`: cth9191/animate (MIT), for the drawn beats in the Shorts. Capital Map's style and test pieces live in
  `capitalmap/animate/`. See `animate/UPSTREAM.md`.

## Remotion skills (not copied here)

Before changing the video templates in `capitalmap/video/src`, load Remotion's own agent skills, especially
`remotion-best-practices` and, for sound, `remotion-markup` (sfx.md, audio.md). They are not copied into this repo
because the skills repo carries no license file of its own; install them in your session instead:

    npx skills add remotion-dev/skills

They were read for crew 4 (sound cues, PR 72). One difference from them: the templates keep `Audio` from `remotion`,
which they already use for the voice and music, rather than `@remotion/media`, so no package is added.
