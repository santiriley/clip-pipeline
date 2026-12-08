# Capital Map

Two venture deals a day, each explained in a 60 to 75 second animated-globe video. SF, US and European rounds only.
Faceless: one AI narrator voice, original graphics, no borrowed footage. Posts as @capitalmapdaily to YouTube Shorts,
Instagram Reels, TikTok, X and Facebook.

Everything runs in the cloud (GitHub Actions + Postiz Cloud). Your only step is one comment on GitHub each morning.

```
feeds + news search  >  Claude picks and writes the best deal + the daily reel  >  GitHub issue  >  you comment "approve 1 2"
  >  ElevenLabs narration  >  Remotion render  >  Postiz schedules both slots on 5 channels
```

## Your day

| Time (Costa Rica) | What happens |
|---|---|
| ~5:47 AM | `capmap-daily` opens an issue titled **Capital Map drafts YYYY-MM-DD** with 2 numbered drafts (script, sources, review notes). |
| When you're up | Comment `approve 1 2` (the deal and the daily reel), any subset, or `skip`. Only the repo owner's comment counts. |
| ~10 min later | `capmap-approve` renders the videos, schedules them in Postiz, comments on the issue with a ▶️ preview link per video, and closes the issue. |
| 7:30 AM / 11:30 AM | Postiz publishes (08:30 and 12:30 ET). Approvals after a slot has passed roll to the next free slot. |

**Watching before it posts:** tap the ▶️ links in the bot's comment on the issue. They're the exact files Postiz will
post. To stop one, open Postiz (app or postiz.com, capitalmap.hq account) and delete that post before its slot.
The full run log and the MP4s (zip, 14 days) are also on the Actions run linked in the same comment.

Finding the issue on GitHub mobile: the "Created by me" filter hides it, because a bot opens it. Use the repo's Issues
tab or notifications.

## How deals are found

Sources live in `sources.yaml`. Every video shows its source on screen, so outlets are tiered and only tier 1 and 2
can be the on-screen source (`writer.max_tier: 2`).

**Deal discovery (RSS, daily):**
- Tier 1: TechCrunch Venture, Crunchbase News, Sifted (partly paywalled). Fortune Term Sheet is off (dead feed).
- Tier 2: StrictlyVC, AlleyWatch, Tech.eu, EU-Startups, UKTN.
- Tier 3 (facts only, never on screen): Silicon Canals, FinSMEs, Tech Funding News, PR Newswire venture capital wire.

**Fact backup (per picked deal):** up to 3 more open, full-text articles that name the company, from other feeds in
the inbox and two Bing News searches (`"Company" raises`, `"Company" funding`, English only). The primary outlet's
numbers win if sources disagree.

**Company and investor pages (per picked deal):** the company's own site is found from links in the articles, then
its /blog, /news, /newsroom and /press pages are checked for the funding post. The lead investor's news page is
checked when it's on the list in `fetch.py`.

**Fund portfolio pool (`funds.yaml`, daily):** public portfolio pages of top US, European and LatAm funds (a16z, YC,
Sequoia, Kaszek, Monashees...) are snapshotted to `data/portfolios/`. Each day ~20 of their companies (newly listed
first, then a rotation) get a news search; a 2025-26 funding story from a tier 1-2 outlet goes into a separate pool.
That pool is the fallback: it's only drafted when fresh news can't fill both slots, and the script says when the round
was announced. A picked company found in a snapshot gets a "portfolio check" note for the writer.
`python -m capmap check-funds` shows which pages work.

**Picking the best deal:** Claude ranks about 6 candidates from the last 30 hours for a mainstream audience and writes
them best first until `writer.target_drafts` (1) pass every check. If none pass, the window widens to 54, then 78 hours, then the portfolio pool. The checks never loosen; on a very slow
day you may get none.

## Formats

- **The last 24 hours in venture** (the main post, 1 a day, 17:30 ET, same cover every day): 8 to 10 US/European
  rounds from the last day on one globe, 70 to 90 seconds, a big red "24" on the cover, and a caption of flag bullets
  (one per deal) ending on a question, no hashtags. Sundays it becomes **The last 7 days in venture**; Wednesdays a
  **themed special** ("THE AI BUBBLE") built from the week's rounds, falling back to the 24-hour reel if no theme has
  5 real rounds. It draws on tier 1-3 outlets and press wires, but each amount must be quoted from that deal's own
  text or the deal is dropped; under 5 deals means no reel that day.
- **Deal video** (1 a day, 08:30 ET): one round explained on the globe, 62 to 78 seconds, with a big on-screen hook.
  Picked for a mainstream audience (appeal score 1-10 on the issue).
- **Carousel** (10:30 and 15:30 ET): every approved deal also becomes 4 slides (cover, the news, the deal sheet, the
  take) for Instagram, Facebook and X. No narration, so no ElevenLabs cost. Turn off with `posting.carousels: false`.

## Guards

- **Full articles only.** Paywalled sites (Sifted, FT, WSJ, Bloomberg, The Information, Fortune, Business Insider,
  Axios Pro, Economist, NYT, Reuters, Forbes) and MSN are never fact sources. A deal needs at least one open article
  with 1,200+ characters, or it's skipped.
- **No meta or AI-sounding narration.** Lines about "the text", "the source", "we don't have", "here's my read" and
  similar are caught by a lint; the writer gets one rewrite, then the deal is dropped. `make` refuses to render a
  flagged script. The Baseten script is built into the prompt as the quality bar.
- **Takes argue the market, never a verdict** on the company, round or price. Each ends with a question.
- **No repeats.** `covered.txt` plus every approved or posted draft; covered companies are never picked again.
- **Scope.** Companies based in the US or Europe. Fund closes, M&A and layoffs are skipped. Never deals of the
  owner's fund.
- **Numbers and places.** Every figure comes from source text, quoted in the review notes. Map coordinates come from a
  built-in hub table, then OpenStreetMap, never from the model.
- TikTok posts are marked `video_made_with_ai`.

## Cloud setup (already done)

| What | Where |
|---|---|
| Workflows | `.github/workflows/capmap-daily.yml` (cron 11:47, 12:17, 12:43, 13:13 UTC; a guard skips the backups once the day's issue exists; also "Run workflow" by hand) and `capmap-approve.yml` |
| State (inbox, drafts, digests, ledger) | `capmap-data` branch, via `ci/data.sh restore/save` |
| Secrets | `ANTHROPIC_API_KEY`, `ELEVENLABS_API_KEY`, `POSTIZ_API_KEY`, `POSTIZ_API_URL`, `CONTACT_EMAIL` |
| Variables | `POSTIZ_YOUTUBE_ID`, `POSTIZ_INSTAGRAM_ID`, `POSTIZ_TIKTOK_ID`, `POSTIZ_X_ID`, `POSTIZ_FACEBOOK_ID`, `POSTING_MODE=schedule` |

GitHub's scheduler is best effort: it can run late or skip a day, which is why there are 4 crons. If no issue shows up
by ~7:15 AM, open Actions > Capital Map daily > Run workflow. A channel with an empty id is skipped. Rotate a key with
`gh secret set NAME` from the repo folder.

## Local use (optional, Mac)

The Mac is only needed to test feeds (some outlets block cloud networks) or to work on the look.

```bash
cd ~/Projects/clip-pipeline-capmap/capitalmap
source .venv/bin/activate          # Python 3.12 (uv); system Python is too old
python -m capmap check-feeds       # which sources answer
python -m capmap daily             # fetch + write drafts into data/drafts/
python -m capmap render <id> --silent   # preview without ElevenLabs credits
cd video && npx remotion studio    # live-edit the template
```

Without `POSTIZ_API_KEY`, `make` saves the MP4 and caption to `~/Desktop/Capital Map/posts/<date>/` for posting by hand.

## Costs

| Item | Monthly |
|---|---|
| Claude (Opus 5.5, ~6 candidates scored + 2 to 4 scripts a day) | ~$10 to $20 |
| ElevenLabs Starter $6 (runs out in ~2 weeks at 2/day); Creator $22 | $6 to $22 |
| Postiz Cloud | $29 |
| GitHub Actions (private repo: 2,000 free minutes a month, then billed per minute) | $0 so far |
| Remotion, map data, fonts | $0 |
