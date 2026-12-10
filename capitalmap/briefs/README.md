# Customer briefs

Customer deal mode: a founder who paid for a video sends a brief, and it replaces the daily news pick. The same
writer (Claude, same style and accuracy rules), the same `assemble` layout and the same CapitalMap template make the
video. It is **not posted** anywhere unless you ask for it: the MP4 is for delivery to the customer.

## 1. Make the brief

Copy `example.yaml` to `briefs/<company>-<round>.yaml` (the file name becomes the draft id,
`customer-<company>-<round>`) and fill it from what the founder sent. JSON works too, same fields.

| Field | Required | Notes |
|---|---|---|
| `company.name` | yes | As it should be spoken and shown |
| `company.hq.city`, `company.hq.country` | yes | Where the globe lands. Add `lat`/`lon` if the city is ambiguous |
| `company.what` | no | Under 10 words; the writer drafts one if empty |
| `company.website` | no | Used for the logo (site icon) and b-roll from the company's pages |
| `company.logo` | no | `https://` URL, or a file path next to the brief or under `capitalmap/` (png, jpg, webp, svg). Wins over the site icon |
| `round.stage`, `round.amount` | yes | `Series A`, `$25M` (`$1.2B`, `$750K`, `25 million`). Non-USD: also `amount_usd_millions` |
| `round.valuation` | no | Only if the founder wants it public |
| `investors` | yes, 1 to 5 | `name`, `lead: true` for leads, optional `city`/`country`. No lead marked = the first one leads. A missing city is filled from the writer's knowledge and flagged |
| `key_facts` | yes, 1 to 12 | Plain sentences. The script uses only these, so give traction, customers, what the money is for, founders |
| `date` | no | `YYYY-MM-DD`, shown on the video (default: render day) |
| `announcement_url` | no | Press release or article: shown as the on-screen source card (default: the website) |
| `order_id` | no | Internal (Stripe id etc.), never shown |

## 2. Run it

From `capitalmap/`:

```bash
python -m capmap customer validate briefs/acme-series-a.yaml   # free, no keys: lists every problem
python -m capmap customer script   briefs/acme-series-a.yaml   # Claude writes it -> data/drafts/customer-acme-series-a.md
# send the script to the founder; edit data/drafts/customer-acme-series-a.json if they want changes
python -m capmap customer render   briefs/acme-series-a.yaml   # ElevenLabs + render -> data/videos/customer-acme-series-a.mp4
python -m capmap customer render   briefs/acme-series-a.yaml --silent   # test render, no ElevenLabs credits
```

`render` reuses the saved script (`--rewrite` writes a new one). `--post` also schedules it on the public Capital Map
channels with a "Paid partnership with ..." line in the caption; only do that with the customer's agreement.

In the cloud: Actions > **Capital Map customer video** > Run workflow, with the brief path (committed under
`capitalmap/briefs/`, or on the `capmap-data` branch as `data/briefs/<file>.yaml`) and a stage: `validate`,
`script`, `render` or `both`. The script and MP4 are the run's `capital-map-customer` artifact (30 days), and the
script is in the run summary. The Postiz key is only passed to the job when `post` is ticked.

## Guards

- Customer drafts are named `customer-*`, so they never appear in the daily issue, never count as covered, and
  `python -m capmap make` refuses them.
- The brief's name, HQ, round, amount, valuation and investors are pinned after the writer runs, whatever it returns.
- Same narration lint as the daily videos: no meta or machine-sounding lines.

## Historic deal briefs (Money Map)

A Money Map topic is the same idea as a customer brief: the file is the only fact source, and the script may not
add numbers or sentences that are not in it. The daily run reads `money_map_topics.yaml` (30 topics). A single
topic can also live under `briefs/` with `type: historic` and the same fields (`id`, `title`, `category`, `hook`,
`stake`, `card`, `payoff`, `amount_display`, `places` with `lat`/`lon`, `facts` with a `source_url` each).

```bash
python -m capmap customer validate briefs/example-historic.yaml   # no API keys
python -m capmap money-map --brief briefs/example-historic.yaml   # one draft, still not posted
```

`example-historic.yaml` is a schema sample (id `alaska-sample`). It is not one of the 30 catalog topics, so drafting
it does not consume Alaska's turn in the rotation.
