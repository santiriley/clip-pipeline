# Long-form (YouTube, 16:9)

One authored episode per video: `build_<topic>.py` writes `<topic>.json` (scenes, pins, cameras), and the
Longform composition in `video/src/Longform.tsx` renders it.

**Every long-form goes through the repo's skills before anything is narrated** (they live in `.claude/skills/`):

1. `capmap-youtube-packaging`: the topic gate, the title, and the thumbnail brief. Pick these before writing.
2. `capmap-longform-script`: the cold open, chapter beats, forward hooks between chapters, and the ending.
   Review the finished script against it.

Narration costs ElevenLabs credits (~18k for 20 minutes), so the script is final before a render.

Render: push a change here with `[render]` in the commit message, or run "Capital Map long-form" from the
Actions tab. The run summary lists the YouTube chapters and a Postiz preview link.

Options for a push render go in the commit message: `[render audio=<run id> publish]` reuses that run's narration (no credits) and posts the result on YouTube.




## Review notes

Every new long-form must apply [sequoia-v3-review.md](sequoia-v3-review.md) before render.
