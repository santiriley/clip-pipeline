# clip-pipeline

> Also here: [`capitalmap/`](capitalmap/README.md), Capital Map: two venture deals a day as narrated 9:16 globe videos, fully automated on GitHub Actions + Postiz Cloud, posted after a one-comment approval.

Long video in, vertical captioned clips out, scheduled to TikTok, YouTube Shorts and Instagram Reels.

```
yt-dlp (download)  >  AutoClip (pick moments, track speaker, 9:16 crop, captions)  >  Postiz (schedule/post)
```

This repo is the glue: one config file, one setup script, and a small Python CLI (`clipper`) that runs the three tools in order, keeps a ledger of what was posted, and refuses to clip anything you don't have the right to clip.

## Read this first: how this actually makes money

The video that pitched this stack skips the part that matters. Clipping random creators and posting to your own accounts does not pay:

- You don't own the content. Expect Content ID claims on YouTube, takedowns on TikTok/IG, and no monetization. Reused-content rules on all three platforms block payouts on unoriginal clips.
- A new account has no audience, so even clean clips earn ~nothing from platform creator funds.

What pays is **clipping campaigns**: a creator or brand pays you per 1,000 views on clips of *their* content, posted on *your* accounts. The biggest marketplace is Whop Content Rewards. Current numbers (Content Rewards data, Nov 2026):

| Metric | Value |
|---|---|
| Median top CPM across 722 live campaigns | $1.30 per 1k views |
| Typical range | $1.00 to $2.00 per 1k |
| Platform fee | 10% |
| 100k views at $1.30 | ~$117 net |
| Clip earning window | 30 days after submission |

So the business is a volume game: many accounts, many clips, fast posting, and good hooks. A realistic first target is 1M monthly views across 3 platforms, which is ~$1,000 to $1,300/month. Getting there takes weeks of posting and some accounts will flop.

**Recommended path**
1. Start on Whop Content Rewards. Pick 2 or 3 campaigns in one niche (podcasts, finance, fitness) with a CPM of $1.50+ and budget left. Read each campaign's rules (disclosure, length, platforms, no reposting).
2. Make fresh accounts per niche, not per campaign. Warm them up by hand for a week before automating.
3. Run this pipeline in `draft` mode. Review every clip in Postiz before it goes out. AutoClip is pre-1.0 and LLM-picked moments miss.
4. Submit each live post URL to the campaign within ~30 minutes of posting. Postiz doesn't do this; the `data/ledger.csv` file is your checklist.
5. Once you have one niche producing, pitch creators directly for a flat monthly retainer + CPM. That's higher margin and less dependent on Whop.

The pipeline enforces step 1 in code: every source needs `rights: campaign | permission | own`, and `rights: campaign` needs a campaign name.

## Tool check (verified Dec 4, 2026)

| Tool | Repo | Status | Notes |
|---|---|---|---|
| yt-dlp | [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp) | Active, release 2026.11.23 | YouTube now needs a JS runtime (Deno). Setup installs it. |
| AutoClip | [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip) | Real, MIT, ~200 stars, **pre-1.0** | Does what the video claims: LLM moment picking, speaker-following 9:16 reframe, 4 caption styles. README says reframe quality isn't validated yet. Not to be confused with zhouxiaoka/autoclip (a different, Chinese-market project). |
| Postiz | [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app) | Active, large project | Self-host is free (Docker, includes Temporal). Has a Public API this repo uses. Create-post is rate limited (docs say 30 or 90 per hour depending on page), so the CLI sends all platforms for a clip in one request. |

**Fallback for AutoClip:** [mutonby/openshorts](https://github.com/mutonby/openshorts) (~9.7k stars, MIT core) does the same job with more polish (face tracking, editor, virality scores) but defaults to Gemini. If AutoClip's crops are bad, run OpenShorts, export clips to a folder, and use `python -m clipper post --dir <folder>`. The posting half of this repo doesn't care which clipper made the files.

## What needs your hands

| Item | Why | Cost |
|---|---|---|
| LLM key for AutoClip (Anthropic, OpenAI or Gemini) or local Ollama | Picks the moments | ~$0.05 to $0.50 per long video with an API; free with Ollama but weaker picks |
| A machine to run clipping | Transcription + rendering | Your Mac is fine. Apple Silicon or an NVIDIA GPU is much faster. CPU-only is slow (expect real-time or slower). |
| Postiz host | Scheduler | Free on your machine for testing. For real posting: a ~$6 to $12/mo VPS with a domain and HTTPS, or Postiz Cloud. |
| Developer apps for TikTok, Google (YouTube), Meta (Instagram) | Postiz posts through official APIs; self-hosters register their own apps | Free. TikTok direct posting needs app review (audit) before posts can be public; until then they're private-only. Instagram needs a Business/Creator account linked to a Facebook Page. |
| Social accounts | Where views accrue | Free. Warm them up by hand first. |
| Whop account | Campaigns and payouts | Free; 10% fee on earnings |

## Setup

```bash
git clone <this repo> && cd clip-pipeline
./scripts/setup.sh                      # uv, ffmpeg-full (libass), deno, AutoClip, venv, config files
vendor/autoclip/.venv/bin/autoclip config set-secret anthropic   # or openai / gemini, or use Ollama
./scripts/postiz-up.sh                  # local Postiz at http://localhost:4007
```

In Postiz: create an account, connect TikTok/YouTube/Instagram (Settings > provider keys first if self-hosting, see [Postiz provider docs](https://docs.postiz.com)), then Settings > Public API, copy the key into `.env`.

```bash
.venv/bin/python -m clipper integrations   # copy each channel id into config.yaml > posting.platforms
```

Add a campaign video to `config.yaml > sources`, then:

```bash
.venv/bin/python -m clipper check          # tools, libass, sources, Postiz connection
.venv/bin/python -m clipper download
.venv/bin/python -m clipper clip
```

**First clip run only:** AutoClip doesn't document where it writes final MP4s. After the first `clip` (or if it says no clips found), run `python -m clipper find-exports --minutes 120`, see where the MP4s landed, and set `autoclip.export_glob` in `config.yaml`.

Then edit `data/clips/<video>/captions.csv`. The hook in the title/caption is the biggest lever on views; don't ship the defaults.

```bash
.venv/bin/python -m clipper post           # uploads to Postiz as drafts (or scheduled, see posting.mode)
```

Or all at once: `python -m clipper run`.

## Daily loop

1. Add new campaign videos to `sources`.
2. `clipper run` (download + clip + send drafts).
3. Open Postiz, watch each clip, fix or delete bad ones, approve.
4. When posts go live, copy the post URLs into the campaign on Whop. Use `data/ledger.csv` to track which ones you've submitted.

When you trust the output, set `posting.mode: schedule` and posts go out at your `slots` automatically.

## Files

```
config.example.yaml   sources, AutoClip, posting slots, per-platform settings
.env.example          POSTIZ_API_KEY, POSTIZ_API_URL
scripts/setup.sh      installs everything
scripts/postiz-up.sh  runs Postiz via the official docker compose repo
clipper/              the CLI: download.py, clip.py, post.py, ledger.py
data/                 raw downloads, clips, captions, ledger.csv (gitignored)
```

## Known gaps

- Tested end to end against a stub AutoClip and a stub Postiz API, not against live TikTok/YouTube/IG. The Postiz request shape follows their published OpenAPI spec; per-platform settings may need tweaks the first time (`postiz integrations:settings <id>` in the Postiz CLI shows the schema).
- Live streams: download the VOD after the stream ends. Clipping a stream while live is not wired up.
- No automatic submission to Whop. It has no public submit API for clippers that I could verify.
