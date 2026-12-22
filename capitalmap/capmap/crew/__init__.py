"""The Capital Map crew: fixed review and research steps around the writer, each with its own prompt, schema and model.

Effort map (Santi, Dec 13): heavy effort on review, not drafting. Nothing runs at max.
  screener          Haiku 5.5, low       drops roundups, repeats and non-deals before the writer runs
  researcher        Sonnet 5.6, medium   fact pack: every figure with its quote and source
  writer            Opus 5.6, high       (write.py)
  fact-checker      Opus 5.6, high       every sentence against the fact pack
  script editor     Opus 5.6, high       hook, pacing and lock-in
  shot planner      Sonnet 5.6, medium   the cinematographer
  visual check      Opus 5.6, high       frames from the render
  audio check       faster-whisper       no Claude
  packaging         Sonnet 5.6, low      titles and captions
  weekly analyst    Sonnet 5.6, high
  trend scout       code + Haiku 5.5 tags

The fact-checker and script editor run as one pass in crew/reviewer.py (config crew.reviewer); the visual and audio
checks are crew/gate.py (config gate.mode). Another channel (channels/<id>.yaml) gets the same crew; the gate hears it
in the channel's language.
"""
