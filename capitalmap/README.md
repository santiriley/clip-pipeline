# Capital Map

One venture deal a day, explained on an animated map. SF, US and European rounds. Faceless: one AI narrator voice,
original graphics, no borrowed footage.

```
RSS feeds  >  Claude picks 3 deals and writes drafts  >  you approve  >  ElevenLabs narration  >  Remotion render  >  Postiz draft
```

Nothing posts without you. Every draft comes with a review file that quotes the source for each number, and flags
anything the writer took from general knowledge (usually an investor's HQ city).

## What a video looks like

60 to 75 seconds, 9:16, five beats:

| Beat | Screen | Narration |
|---|---|---|
| Hook | Kicker chip + headline, and a screenshot of the source article's headline as proof | The surprising number, under 18 words |
| Map | Camera flies to the company; arcs fly in from each investor's city (gold = lead) | Who raised, how much, who led |
| Deal | Amount counts up; round, valuation, leads | What the company actually does |
| Chart | Bars for past rounds or valuations (only when the article gives 3+ numbers) | The trend |
| Take | One-line take, pull back to the globe | What it signals |

The map is drawn from Natural Earth shapes (world-atlas, us-atlas) with d3-geo, so renders need no map API key.
Fonts (Inter, JetBrains Mono, OFL) ship in `video/public/fonts`.

## Setup (Mac, once)

```bash
cd ~/Projects/clip-pipeline/capitalmap
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium     # only if you don't have Google Chrome; it's used for source screenshots
cp config.example.yaml config.yaml
cp .env.example .env            # fill ELEVENLABS_API_KEY, POSTIZ_API_KEY, CONTACT_EMAIL
ant auth login                  # or put ANTHROPIC_API_KEY in .env
brew install node ffmpeg        # if you don't have them
cd video && npm install && cd ..
python -m capmap check-feeds    # see which sources answer from your network
```

Then in `config.yaml`: paste the narrator `voice.voice_id` from ElevenLabs, and the Postiz `integration_id` for each
platform (`python -m clipper integrations` from the repo root lists them).

## Daily use

```bash
python -m capmap daily          # fetch news, write 3 drafts into data/drafts/
open data/drafts/*.md           # read the review files
python -m capmap approve 2026-12-04-baseten
python -m capmap make 2026-12-04-baseten    # narration, render, Postiz draft at your evening slot
```

To change a script, edit `data/drafts/<id>.json` (the `episode.scenes[].narration` lines and on-screen text), run
`python -m capmap show <id>` to refresh the review file, then approve.

Preview without spending ElevenLabs credits: `python -m capmap render <id> --silent`.
Live-edit the look: `cd video && npx remotion studio` (opens the Baseten sample).

## Sources

Configured in `sources.yaml`. Scope is US (SF first) and Europe. Every video shows its source on screen, so outlets
are tiered and only tier 1 and 2 are drafted (`writer.max_tier: 2`):

- **Tier 1**, original reporting with named reporters and editors: TechCrunch, Crunchbase News, Sifted, Fortune Term Sheet (off until its feed checks out).
- **Tier 2**, specialist trade press, often written from the press release: StrictlyVC, AlleyWatch, Tech.eu, EU-Startups, UKTN.
- **Tier 3**, press-release aggregators, off: FinSMEs, Tech Funding News, Silicon Canals.

The picker prefers tier 1 when two outlets cover the same deal. As of Dec 4, 2026, TechCrunch and Sifted feeds were
confirmed live; Crunchbase News and EU-Startups block cloud networks, so run `check-feeds` on your own machine.

Email-only newsletters worth reading yourself: Axios Pro Rata, StrictlyVC, Term Sheet, Sifted Up Round, PitchBook
Daily Pitch: Europe. Found a deal there? `python -m capmap add <article url>` puts it in tomorrow's pool.

## Costs

| Item | Monthly |
|---|---|
| Claude (Opus 5.5, ~3 drafts a day) | ~$5 to $10 |
| ElevenLabs Starter (~30 min narration, ~25 videos) | $6; Creator $22 at daily posting |
| Remotion | $0 (free for individuals and teams up to 3) |
| Map data, fonts | $0 |

## Rules the pipeline keeps

- Only deals at US- or Europe-based companies. Fund closes, M&A and layoffs are skipped.
- Every number comes from the source text, quoted in the review file. The chart only appears when the article itself
  has 3+ comparable numbers.
- Coordinates never come from the model: a built-in table of hubs, then OpenStreetMap (cached).
- TikTok posts are marked `video_made_with_ai` (AI narration). Posting mode stays `draft`.
