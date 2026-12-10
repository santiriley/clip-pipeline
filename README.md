# Capital Map

Two venture deals a day, each explained in a 60 to 75 second animated-globe video, posted as **@capitalmapdaily** to
YouTube Shorts, Instagram Reels, TikTok, X and Facebook. SF, US and European rounds. Faceless: one AI narrator voice,
original graphics, no borrowed footage.

```
feeds + news search + fund portfolios  >  Claude picks and writes the best deal + the daily 24h reel  >  GitHub issue
  >  you comment "approve 1 2"  >  ElevenLabs narration  >  Remotion render  >  Postiz schedules both
```

Everything runs on GitHub Actions and Postiz Cloud. The only manual step is the approve comment on the daily issue.

**Start here: [`capitalmap/README.md`](capitalmap/README.md)** (daily timeline, sources, guards, setup, costs).

| Path | What it is |
|---|---|
| `capitalmap/capmap/` | Python CLI: fetch, portfolio tracking, write, narrate, render, post (`python -m capmap --help`) |
| `capitalmap/video/` | Remotion template (globe, deal arcs, captions) |
| `capitalmap/sources.yaml`, `capitalmap/funds.yaml` | News feeds and tracked fund portfolios |
| `.github/workflows/capmap-daily.yml` | Morning run: drafts issue |
| `.github/workflows/capmap-approve.yml` | "approve N" comment: render and schedule |
| `.github/workflows/capmap-preview.yml` | Manual test renders (`workflow_dispatch` only) |
| `.github/workflows/capmap-customer.yml` | Customer video from a founder's brief |
| `.github/workflows/capmap-longform.yml` | Long-form YouTube episode |
| `.github/workflows/capmap-stats.yml` | Nightly stats issue |
| `capmap-data` branch | Pipeline state (inbox, drafts, digests, ledger, portfolio snapshots, TTS cache) |
