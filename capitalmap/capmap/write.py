"""Pick the day's best deals and turn each into a reviewed-before-posting episode draft."""
import json
import os
from pathlib import Path
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Literal

import anthropic
from pydantic import BaseModel, Field, field_validator

from .fetch import article_text, corroborate, load_inbox, mark
from .geocode import Geocoder
from . import costs, lang, story
from .notes import skipped

STYLE = """You write scripts for Capital Map, a faceless short-video account (TikTok, Reels, Shorts) that explains one
venture deal per video with an animated map and one narrator voice. Audience: founders, operators, VC-curious people.

Voice: a sharp analyst talking to a smart friend. Plain words, short sentences, one idea each. No hype words
("game-changer", "revolutionary", "massive"), no emojis, no hashtags, no em dashes. Numbers spoken the way a person
says them ("three billion dollars", "twenty six billion").

Accuracy is the brand. Every number, name, date and city must come from the source text you are given, except an
investor's headquarters city, which you may take from general knowledge and must flag. If the text doesn't support a
fact, leave it out. Never guess a valuation. "Reportedly" when the source says reported.

Structure, 130 to 150 words of narration in total. The narrator reads about 2.8 words a second, and the video must
land between 45 and 55 seconds. Our own Reels data: viewers who get past the first seconds mostly stay to the end,
so every word must earn its place, and the first three seconds decide whether anyone hears the rest.
Frame the opening as a How or Why puzzle the source itself can answer. Only sourced facts. Not a tease and not a verdict.
1. hook: the first sentence lands inside two seconds and uses only facts the source states. Shape A: a name that
   appears in the source, plus the number the source states ("Baseten raised three billion dollars."). Shape B:
   "X didn't [the obvious reason], they [the real reason]" ONLY when the source states both halves. If the article
   does not say a firm stayed out, do not invent that contrast. Never invent a missing buyer or a company that is
   not in the source. Under 22 words in total, two to four short sentences. The first sentence is 8 words or fewer.
   hook_text is a sourced fact in capitals, not a judgment of whether it worked or was a good investment.
   Good hook_text: "$30B VALUATION. MONTHS AFTER ITS LAST ROUND." Bad hook_text: a score of the outcome, or a firm
   the article does not name. Every proper noun in the spoken hook and in hook_text must appear in the
   source text. Bad first line: "People from OpenAI and Anthropic backed this Paris startup" when the article names
   neither. Good, when the article does name them: "OpenAI's own people are paying to police AI."
   If the story has a famous name in it (OpenAI, a16z, NVIDIA, a known founder or brand, the military), that name
   leads the hook and the on-screen hook_text, ahead of the company's city or its valuation. Each hook line must
   follow from the one before; no unrelated details (seed dates, what the money buys) in the hook.
   a. Lean-in: set the context in a line a non-investor gets at once, through something people already know (a brand,
      a famous investor, a product they use: OpenAI, a16z, NVIDIA, Ray-Ban...), a pain point, or a surprising number.
   b. Turn: a contrast word ("But", "Yet", "Except") that sets up the reveal.
   c. Snapback: the non-obvious angle, in the opposite direction from the lean-in (what most coverage misses).
   Give a first real payoff (the number or the twist) within about two seconds. Short sentences first; let them get
   longer later in the script. The source article's headline is on screen during the hook, so don't repeat it word for word.
   One number at most in the hook (the round's amount); every other figure waits for the body. hook_text must make
   sense to someone scrolling with the sound off.
   Name the subject (a proper noun people know) in the first five words. Specific beats vague: "two months after its
   last round", not "recently". No empty teasers ("something crazy just happened", "you won't believe this"): give
   just enough that the viewer can guess, then break the guess. Urgency only when it's real (announced this week, a
   second round within months); never invent a deadline. Tell it like you're letting a friend in on something, not
   like a billboard announcing it.
   Example shape, using only names the article contains: "Baseten raised three billion dollars. Months after its last round."
   Our Dec 2026 numbers on this account: openers that named a known institution or stake first won (UK Ministry of
   Defence: 1.9k views; a16z: 880), openers that led with abstract math for an unknown company lost ("$450M to $2B
   in seven months": 660 with almost nothing on Instagram; "In June, Baseten raised...": 150). So the known name
   or stake comes first, and the round's amount is spoken by the end of the second sentence, never later: the
   viewer who stays two seconds must already have the number. The amount is also shown on screen from the first
   frame on its own green chip, under hook_text.
   Hook test: also write two more hooks in hook_variants, and say which angle the main hook takes in hook_angle.
   The three hooks take three different angles. At least one is angle "cause": two sourced events in order, the
   second following from the first. Our best video did this: "First the UK Ministry of Defence awarded an AI
   contract. A week later, thirty million dollars followed." Use only an order the source states (a contract, then
   the round; the last round, then this one; a launch, then the raise). Every hook obeys every hook rule above
   (sourced names, one number, the amount spoken by sentence two, under 22 words) and has its own hook_text. Each
   must flow straight into the same map scene, which stays unchanged.
2. map: who raised, from where, how much, and who wrote the lead checks (the video shows arcs from each investor's city).
   Name one or two notable other investors if the text lists them.
3. deal: the round terms that matter, what the company actually does in plain language, and one concrete customer
   or use case if the text gives one.
4. chart: only if the source text gives 3 or more comparable numbers (past rounds, valuations over time, revenue).
   Otherwise omit this scene and the chart, keep the deal scene under 75 words, and give the map and take scenes the extra words.
5. take: two or three sentences on what the deal signals about the market, ending on a line worth repeating.
   An opinion, clearly marked as one by its tone. Take a clear side on the market or thesis
   (e.g. "inference is the new land grab", "climate hardware is back"), no hedging both ways. Never judge whether this
   company, round or price is a good or bad investment: no buy/sell, overvalued/undervalued or "smart bet" verdicts.
   Around 75% of the narration, one sentence re-opens that How or Why puzzle in new words (a re-hook), still using
   only facts from the source, and then the take answers it. The last spoken line echoes the opening line, so a
   replay feels like one loop. No end card and no sign-off slate. Fill `visuals` with one map event every 2 to 4
   seconds (a country fill, a dashed callout, a counting number, or a price tag), using only sourced places and
   numbers. That last line goes in `question`. It is not a
   yes/no bolted on at the end, and it does not judge the investment. A pick-a-side question belongs in the post, not
   in the voiceover.
   Stances are opinion only: every fact in every scene still comes from the source text.

Sound like a person who knows this market, never like a model reading a document:
- Never mention your source material or your process: no "the text", "the article", "the headline", "the source",
  "the report says", "what we can confirm", "we won't guess", "isn't spelled out", "wasn't disclosed in what we have".
  If a fact is missing, simply don't bring it up. Name the outlet only for a scoop ("Sifted reports").
- No stock AI framing: no "Here's my read", "Here's the thing", "Let's dive in", "In a world where", "It's worth
  noting", "It's worth sitting with that", "What most people miss", "At the end of the day", "The timing is the
  story", "So here's the question". Vary how each take opens and closes.
- If the source is too thin to write 130 words of real substance (no product, no customer, no context), set usable
  to false instead of padding. route: leave it empty on a deal video. Origin episodes are the only ones that fill it,
  and only with cities the source names.

The bar: this posted script is what good sounds like. Match its density and confidence, not its wording.
HOOK: In June, Baseten raised one and a half billion dollars. Now it's back for twice that.
MAP: Baseten is based in San Francisco. This week it closed a three billion dollar Series G at a thirty billion
dollar valuation. Two firms led the round. Sands Capital, out of Arlington, Virginia. And Altimeter Capital, out of
Menlo Park.
DEAL: So what does it actually do? It's AI infrastructure: the plumbing underneath AI products, not the products
themselves. The gap between its Series F and Series G? A matter of months.
CHART: And it wasn't alone. Cognition, which sells AI agents that automate enterprise software work, also raised over
three billion, at a seventy eight billion dollar valuation. Defense startup Covenant raised five hundred million.
TAKE: The money is moving down the stack. Three of this week's top ten were AI infrastructure. Apps get the
headlines. Pipes get the checks. Is the real AI money in the apps, or in the pipes they run on?
Why it works: every sentence carries a fact or a point, nothing explains what the script can or can't see, and the
take is a market thesis, not a verdict on the company. It ran long (190 words): today it would lose the chart scene,
and its closing question would be yes/no: "Are the pipes the better bet than the apps?"
"""


class CityRef(BaseModel):
    name: str = Field(description="City as people say it, e.g. 'San Francisco', 'London', 'Arlington, VA'")
    country: str


class InvestorOut(BaseModel):
    name: str
    lead: bool
    city: CityRef
    city_from_knowledge: bool = Field(description="True if the HQ city is not stated in the source text")


class ChartPointOut(BaseModel):
    label: str = Field(description="Short x-axis label, e.g. \"JAN '26\"")
    value: float
    display: str = Field(description="What to print on the bar, e.g. '$5B'")
    highlight: bool
    evidence: str = Field(description="Exact quote from the source text supporting this value")


class SceneOut(BaseModel):
    kind: Literal["hook", "map", "deal", "chart", "take"]
    narration: str


class HookVariantOut(BaseModel):
    angle: Literal["cause", "name", "stake", "contrast"] = Field(description="cause: two sourced events in order, the "
                                                                 "second following from the first. name: a known name "
                                                                 "leads. stake: what is at stake for people (war, jobs, "
                                                                 "money, safety) leads. contrast: lean-in, turn, snapback.")
    narration: str = Field(description="The spoken hook, same rules as the main hook scene, under 22 words")
    hook_text: str = Field(description="Its own on-screen line in capitals, same rules as hook_text, 3 to 8 words")


class VisualBeatOut(BaseModel):
    at_seconds: float = Field(description="Seconds from the start of the video. Space events 2 to 4 seconds apart.")
    kind: Literal["fill", "callout", "count", "tag"] = Field(description="fill: raise the home country in its flag colour. callout: a dashed circle on a place. count: a number that counts up. tag: a price-tag prop.")
    text: str = Field(description="The label, a sourced place or number only")
    place: str = Field(default="", description="City name when the event sits on the map, else empty")


class Draft(BaseModel):
    usable: bool = Field(description="False if the text is not about a specific funding round or lacks the amount")
    skip_reason: str
    company_name: str
    company_what: str = Field(description="What the company does, under 10 words")
    company_city: CityRef
    company_site: str = Field(description="Company website domain, e.g. 'baseten.co', only if the source text gives it or you are certain; else empty")
    round: str = Field(description="e.g. 'Series B', 'Seed', 'Growth round'")
    amount_usd_millions: float
    amount_display: str = Field(description="e.g. '$40M', '$3B'. Convert other currencies only if the source gives USD")
    amount_evidence: str = Field(description="Exact quote from the source text stating the amount")
    valuation_display: str = Field(description="e.g. '$1.5B', or empty string if not stated")
    investors: list[InvestorOut] = Field(description="Leads first, at most 5 in total")
    kicker: str = Field(description="UPPERCASE label, e.g. 'SERIES B · FINTECH', under 32 characters")
    headline: str = Field(description="On-screen hook card, under 40 characters")
    hook_text: str = Field(description="Sourced fact in capitals for the first seconds, e.g. "
                           "'$30B VALUATION. MONTHS AFTER ITS LAST ROUND.' Every proper noun in it must appear in the "
                           "source. Do not judge whether it worked or was a good investment. A name is allowed only when the source "
                           "uses that name. 3 to 8 words. It must "
                           "say the same thing as the spoken hook without repeating it word for word. No connector words "
                           "(and, or, that, but). Leave a duplicate of the on-screen amount chip out when the line is "
                           "already the number.")
    cover_word: str = Field(description="The cover's one giant word: the whole story in ONE word, capitals, "
                            "at most 8 characters, a full stop allowed. A verb or the stake, e.g. 'ARMED.', 'BACKED.', "
                            "'$3B', 'BANNED.', 'HIRED.', 'DOUBLED.'. Never the company name, never a judgment.")
    cover_face: str = Field(default="", description="The English Wikipedia article title of the single most famous PERSON "
                            "the source text names in this story (a founder, a famous backer, a CEO people know: e.g. "
                            "'Jensen Huang', 'Marc Andreessen'). Empty if the source names no one famous enough to have "
                            "an article. Never a person the source doesn't name.")
    chart_title: str
    chart_points: list[ChartPointOut]
    chart_footnote: str
    take: str = Field(description="On-screen version of the take, under 90 characters, without the question")
    question: str = Field(description="The last spoken line, under 90 characters. It echoes the opening so a replay "
                          "loops. No end card. Not a yes/no and not a buy/sell verdict.")
    first_comment: str = Field(description="A first comment the account can post under the video: one share line, under 150 "
                               "characters, e.g. 'Send this to a founder who is raising.' No yes/no bait. No price.")
    route: list[CityRef] = Field(default_factory=list, description="Origin episodes only: earlier stops on the founder's "
                                 "route, in order, cities named in the source. Empty for a deal video. Do not repeat the "
                                 "company's current city.")
    scenes: list[SceneOut]
    hook_angle: Literal["cause", "name", "stake", "contrast"] = Field(
        default="name", description="Which angle the main hook scene takes (see hook_variants)")
    hook_variants: list[HookVariantOut] = Field(
        default_factory=list, description="Two more hooks for a hook test, each a different angle from the main hook "
        "and from each other. At least one of the three hooks is angle 'cause'. Each must lead straight into the same "
        "map scene. Same sourcing rules as the main hook.")
    visuals: list[VisualBeatOut] = Field(default_factory=list, description="A visual event every 2 to 4 seconds for the whole video: country fills, dashed callouts, counting numbers, price-tag props. Only places and numbers the source states. No end card.")

    @field_validator("hook_variants", mode="before")
    @classmethod
    def _drop_bad_hooks(cls, value):
        """A broken variant never sinks the episode: it is dropped, and the main hook still runs."""
        if not isinstance(value, list):
            return []
        good = []
        for item in value:
            try:
                good.append(item if isinstance(item, HookVariantOut) else HookVariantOut.model_validate(item))
            except Exception:
                continue
        return good[:2]

    @field_validator("visuals", mode="before")
    @classmethod
    def _drop_bad_beats(cls, value):
        """A missing or broken beat list must not sink the episode. Bad items are dropped."""
        if not isinstance(value, list):
            return []
        good = []
        for item in value:
            try:
                good.append(item if isinstance(item, VisualBeatOut) else VisualBeatOut.model_validate(item))
            except Exception:
                continue
        return good
    facts_to_check: list[str] = Field(description="Anything a careful editor should verify before posting")
    company_x_handle: str = Field(default="", description="The company's own X (Twitter) handle, e.g. '@pangramlabs', "
                                  "ONLY if it appears verbatim in the source text (as @handle or an x.com/twitter.com "
                                  "link). Never from memory or a guess: empty string if the text doesn't show it.")


class PickItem(BaseModel):
    id: str
    appeal: int = Field(default=5, description="1-10: would someone who doesn't work in venture stop scrolling for this?")
    company: str = Field(description="The company that raised, exactly as named in the headline")
    company_country: str = Field(default="", description="ISO 3166 alpha-2 code of the company's home country if you "
                                 "know it from the headline, summary or general knowledge (e.g. 'US', 'GB', 'FR'), else empty")
    lead_investor: str = Field(default="", description="The lead investor if the headline or summary names one, else empty")
    reason: str


class Picks(BaseModel):
    picks: list[PickItem]


# The picker's ranking rules, kept as a constant so tests can lock them without calling the model.
PICK_RULES = (
    "Rank for a mainstream audience, not for VCs: would someone who doesn't work in venture stop scrolling? "
    "What wins on this account (our own numbers): defense and national security, AI that people use or worry about, "
    "consumer brands and products people know, famous investors or founders (a16z, Sequoia, NVIDIA, OpenAI alumni), "
    "wild valuation jumps or comebacks, a fight or a controversy. Boost big-name stakes (Meta, Tesla, SpaceX, OpenAI, "
    "Nvidia, a16z), mega acquisitions, valuation fights, and young founders who already have a famous backer. "
    "Down-rank unknown B2B infrastructure, developer tools, and niche enterprise software: appeal 4 or less unless a "
    "known name is in the story. The test: can the hook name something a non-investor already knows (a famous fund, "
    "lab, founder or product) or a stake they feel (war, jobs, money, safety)? Our winners did (Arondite: UK "
    "military contracts; Pangram: a16z; White Circle: OpenAI insiders). Our flops led with abstract math "
    "(\"$450M to $2B in seven months\" for an unknown company, a big round for an infrastructure company). "
    "US-based companies get a slight edge (most of the audience is in the US), but a clearly stronger European story "
    "still wins. Score each pick's appeal from 1 to 10. Then prefer big or surprising rounds and a story that explains "
    "well on a map. Skip fund closes and layoffs. Do not skip acquisitions or mergers: a named buyer or a mega deal "
    "stays in the pool. Skip duplicates (the same deal from two outlets: pick the tier 1 outlet, or the free, fuller one). "
    "Every video shows its source on screen, so prefer tier 1. "
    "Two more checks before scoring: proof (is there something real to show on screen: a product people can see, "
    "hardware, a launch or demo video, a famous founder, news footage? A pure back-office software story with "
    "nothing to film loses 1-2 points) and expiry (a story that's stale tomorrow, like a round announced today, beats "
    "one that could run any week)."
)


# Every Claude call goes through _client(), which sets the model and effort (Santi, Dec 12): in production everything runs
# on Opus, and the calls that write the narration (script=True) run at high effort (Santi, Dec 13: max ran out of room and
# wasted money; review is where heavy effort belongs) while picks and b-roll planning keep their own effort; test runs (previews, CAPMAP_RUN=test) run on Sonnet at each call's own effort.
PROD_MODEL = "claude-opus-5-6"
PROD_EFFORT = "high"
PROD_MAX_TOKENS = 64000  # room for thinking plus the structured answer; only generated tokens are billed
TEST_MODEL = "claude-sonnet-5-6"


def test_run() -> bool:
    return os.environ.get("CAPMAP_RUN", "").lower() == "test"


def call_settings(model: str | None, effort: str, max_tokens: int, script: bool = False) -> tuple[str, str, int]:
    """(model, effort, max_tokens) for one call. A model other than Opus in config.yaml is kept for production."""
    if test_run():
        return TEST_MODEL, effort, max_tokens
    if script:
        # CAPMAP_SCRIPT_EFFORT (a repo variable) can change script effort without a code change, e.g. to xhigh.
        effort_ = os.environ.get("CAPMAP_SCRIPT_EFFORT", "").strip() or PROD_EFFORT
        return model or PROD_MODEL, effort_, max(max_tokens, PROD_MAX_TOKENS)
    return model or PROD_MODEL, effort, max_tokens


# List prices, dollars per million tokens (input, output). Cache reads bill at $0.20, cache writes at 1.25x input.
# The 5.6 models cost the same as 5.5. The 5.5 rows stay for older log rows and for answers a refusal fallback serves
# (Opus 5.6 can fall back to Opus 5.5, Opus 5 or Opus 4.8; Sonnet 5.6 to Sonnet 5.5 or Sonnet 5).
PRICES = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50),
          "claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5": (5.0, 25.0),
          "claude-opus-4-8": (5.0, 25.0), "claude-sonnet-5": (2.0, 10.0)}
FALLBACK_MODELS = {"claude-opus-5-6", "claude-sonnet-5-6", "claude-opus-5-5", "claude-sonnet-5-5"}  # Haiku 5.5 has none
SCHEMA_FAILED = "schema_enforcement_failed"  # 5.6 models: a 200 whose output never matched the schema
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_EFFORT, FALLBACK_MAX_TOKENS = "high", 32000  # used once when a script call runs out of room with no answer


def call_cost(model: str, usage) -> float:
    """Dollars for one call at list price, from the response's usage block (thinking counts as output)."""
    pin, pout = PRICES.get(model, PRICES["claude-opus-5-6"])
    u = lambda k: int(getattr(usage, k, 0) or 0)
    return round((u("input_tokens") * pin + u("output_tokens") * pout + u("cache_read_input_tokens") * 0.20
                  + u("cache_creation_input_tokens") * pin * 1.25) / 1e6, 4)


def log_cost(model: str, effort: str, script: bool, msg, purpose: str = "") -> None:
    """One row per Claude call in data/costs.csv (on capmap-data), so the costs report sees what each run spent.
    A refusal is logged as "refusal:<category>"; when a fallback model answered, the model column names it."""
    usage = getattr(msg, "usage", None)
    if usage is None:
        return
    stop = getattr(msg, "stop_reason", "") or ""
    if stop == "refusal":
        stop = f"refusal:{getattr(getattr(msg, 'stop_details', None), 'category', None) or 'unknown'}"
    served = getattr(msg, "model", None) or model
    if not isinstance(served, str):
        served = model
    costs.append(model=served if served == model else f"{served} (fallback from {model})", effort=effort,
                 kind="script" if script else "helper", purpose=purpose, stop_reason=stop,
                 input_tokens=getattr(usage, "input_tokens", 0), output_tokens=getattr(usage, "output_tokens", 0),
                 cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
                 usd=f"{call_cost(served if served in PRICES else model, usage):.4f}")


class _Messages:
    def __init__(self, client: anthropic.Anthropic):
        self._client = client

    def _stream(self, **kw):
        # Streamed: a long call can run past the SDK's 10-minute limit for a plain request.
        # Opus and Sonnet ask for a server-side fallback: if a safety check declines the story (biotech deals are
        # the likely case), the API re-runs it on the model Anthropic recommends for that category instead of losing it.
        if kw.get("model") in FALLBACK_MODELS and os.environ.get("CAPMAP_FALLBACKS", "on") != "off":
            try:
                with self._client.beta.messages.stream(betas=[FALLBACK_BETA], fallbacks="default", **kw) as stream:
                    return stream.get_final_message()
            except anthropic.BadRequestError as e:
                print(f"  fallback request rejected ({str(e)[:120]}); sending it plain")
        with self._client.messages.stream(**kw) as stream:
            return stream.get_final_message()

    def parse(self, *, model: str | None = None, max_tokens: int, output_config: dict | None = None, script: bool = False,
              purpose: str = "", **kw):
        oc = dict(output_config or {})
        # Effort is always sent: the 5.6 models default to medium when it's left out.
        model, oc["effort"], max_tokens = call_settings(model, oc.get("effort", "high"), max_tokens, script)
        msg = self._checked(model=model, max_tokens=max_tokens, output_config=oc, script=script, purpose=purpose, **kw)
        # Dec 13: at max effort the writer spent all 64k tokens thinking and returned no script, four times in a row
        # (about 10 minutes and $1.30 each). When that happens, ask once more at high effort instead of skipping the story.
        if (getattr(msg, "stop_reason", "") == "max_tokens" and not getattr(msg, "parsed_output", None)
                and oc["effort"] in ("max", "xhigh")):
            print(f"  {model} at {oc['effort']} effort ran out of room with no answer; retrying once at {FALLBACK_EFFORT}")
            oc = {**oc, "effort": FALLBACK_EFFORT}
            msg = self._checked(model=model, max_tokens=FALLBACK_MAX_TOKENS, output_config=oc, script=script,
                                purpose=(purpose + " fallback").strip(), **kw)
        return msg

    def _checked(self, *, model: str, output_config: dict, script: bool, purpose: str, **kw):
        """One call, logged. On the 5.6 models an answer that never matched its schema comes back as a 200 with
        stop_reason schema_enforcement_failed (or JSON the SDK can't read, which raises a ValueError). That answer
        is thrown away and the call is sent once more; if the second try fails too, the caller gets an empty answer
        (parsed_output None), which every caller already treats as "no answer"."""
        for attempt in (1, 2):
            try:
                msg = self._stream(model=model, output_config=output_config, **kw)
            except ValueError as e:  # pydantic.ValidationError is a ValueError; API errors are not
                print(f"  {model}: answer didn't match its schema ({type(e).__name__}); "
                      + ("sending it once more" if attempt == 1 else "giving up"))
                costs.append(model=model, effort=output_config.get("effort", ""), kind="script" if script else "helper",
                             purpose=purpose, stop_reason=SCHEMA_FAILED + " (unreadable)", usd="")
                msg = _schema_failed(model)
            else:
                log_cost(model, output_config.get("effort", ""), script, msg, purpose)
                if getattr(msg, "stop_reason", "") != SCHEMA_FAILED:
                    return msg
                print(f"  {model}: answer didn't match its schema; " + ("sending it once more" if attempt == 1 else "giving up"))
                msg = _schema_failed(model)
            purpose = (purpose + " schema retry").strip() if attempt == 1 else purpose
        return msg


def _schema_failed(model: str):
    """Stand-in for an answer that never matched its schema, so no caller reads cut-off output."""
    usage = SimpleNamespace(input_tokens=0, output_tokens=0, cache_read_input_tokens=0, cache_creation_input_tokens=0)
    return SimpleNamespace(stop_reason=SCHEMA_FAILED, parsed_output=None, content=[], model=model, usage=usage,
                           stop_details=None)


class _Claude:
    def __init__(self):
        self.messages = _Messages(anthropic.Anthropic())  # ANTHROPIC_API_KEY, or the `ant auth login` profile


def _client() -> _Claude:
    return _Claude()


def covered(cfg) -> set[str]:
    """Companies already covered: every approved/posted draft, plus data/covered.txt for anything posted by hand."""
    names = set()
    for f in (Path(__file__).resolve().parent.parent / "covered.txt", cfg["work_dir"] / "covered.txt"):
        if f.exists():
            names |= {l.strip().lower() for l in f.read_text().splitlines() if l.strip() and not l.startswith("#")}
    for j in (cfg["work_dir"] / "drafts").glob("*.json"):
        d = json.loads(j.read_text())
        if d["review"]["status"] in ("approved", "posted"):
            names.add(d["episode"]["company"]["name"].strip().lower())
    return names


def pick(cfg, log=print, n=None, lookback=None, leads=False) -> list[dict]:
    """Rank up to n candidate stories from the last `lookback` hours, best first. leads=True picks only from the
    portfolio-research pool (older rounds at top funds' companies), which is the fallback after fresh news."""
    w = cfg.get("writer", {})
    since = datetime.now(timezone.utc) - timedelta(hours=lookback or w.get("lookback_hours", 30))
    max_tier = w.get("max_tier", 2)
    # Portfolio leads count from when we found them ("found"): an older round at a top fund's company still qualifies.
    pool = [i for i in load_inbox(cfg) if i["status"] == "new" and bool(i.get("lead_from")) == leads
            and datetime.fromisoformat(i.get("found") or i["published"]) > since
            and i.get("tier", 3) <= max_tier]
    if not pool:
        return []
    done = covered(cfg)
    skip_note = ("Already covered, never pick these companies again: " + ", ".join(sorted(done)) + ".\n\n") if done else ""
    listing = "\n".join(f"{i['id']} | {i['source']} (tier {i.get('tier', 3)}, {i['region']}) | {i['title']} | {i['summary'][:200]}" for i in pool)
    n = n or w.get("stories_per_day", 3)
    msg = _client().messages.parse(
        model=w.get("pick_model") or w.get("model", "claude-opus-5-6"),  # pick_model unset: picks stay on Opus (Dec 14)
        max_tokens=4000,
        output_config={"effort": "low"},
        system=STYLE,
        messages=[{"role": "user", "content": (
            f"Here are recent funding headlines (id | source | title | summary). Pick up to {n} stories for Capital "
            "Map, ranked best first (later ones are backups if an earlier one can't be sourced). Only deals by companies based in the US or Europe. "
            + PICK_RULES + " Return ids from the list.\n\n"
            + skip_note + listing)}],
        output_format=Picks,
    )
    if msg.stop_reason == "refusal" or not msg.parsed_output:
        log("picker declined; no picks today")
        return []
    by_id = {i["id"]: i for i in pool}
    ranked = [p for p in msg.parsed_output.picks if p.id in by_id]
    story.apply_surprise(ranked, by_id)  # stable: ties keep the picker's order
    if not leads:
        ranked = us_lean(ranked, margin=2 if eu_streak(cfg) else 1, log=log)
    chosen = [by_id[p.id] for p in ranked][:n]
    for c, p in zip(chosen, ranked):
        c["appeal"] = p.appeal
        c["pick_reason"] = p.reason
        c["company"] = p.company
        c["lead_investor"] = p.lead_investor
        c["company_country"] = p.company_country
    return chosen


def is_us(country: str) -> bool:
    return country.strip().upper() in ("US", "USA", "UNITED STATES")


def us_lean(ranked: list, margin: int = 1, log=print) -> list:
    """Santi's mix rule (Dec 2026): lean US without shutting Europe out. If the top pick isn't US-based and a US pick
    is within `margin` appeal points of it, the US pick goes first. A clearly stronger European story keeps the slot."""
    if not ranked or is_us(ranked[0].company_country):
        return ranked
    for i, p in enumerate(ranked[1:], 1):
        if is_us(p.company_country) and ranked[0].appeal - p.appeal <= margin:
            log(f"  US lean: {p.company} ({p.appeal}) ahead of {ranked[0].company} ({ranked[0].appeal})")
            return [p] + ranked[:i] + ranked[i + 1:]
    return ranked


def eu_streak(cfg, n: int = 2) -> bool:
    """True when the last `n` posted single-deal videos were all outside the US: the next one leans US harder."""
    posted = []
    for j in sorted((cfg["work_dir"] / "drafts").glob("*.json"), reverse=True):
        d = json.loads(j.read_text())
        if d["review"]["status"] == "posted" and d["episode"].get("format", "deal") == "deal":
            c = d["episode"]["company"]
            # Older drafts have no country: the map position tells US from Europe.
            posted.append(is_us(c["country"]) if c.get("country") else c["city"]["lon"] < -30)
        if len(posted) >= n:
            break
    return len(posted) >= n and not any(posted)


META = re.compile(
    r"\b(the|this) (text|article|source|headline|report|summary|piece)\b|\bin the text\b|\bwe can confirm\b|"
    r"\bwon'?t guess\b|\bisn'?t spelled out\b|\bnot (specified|disclosed|mentioned) in\b|\bwe (don'?t|do not) have\b|"
    r"\bi (don'?t|do not|can'?t|cannot) (have|see|access|comment)\b|\bas an ai\b|\bhere'?s my read\b|"
    r"\bhere'?s the thing\b|\blet'?s dive\b|\bit'?s worth noting\b|\bthe timing is the story\b|\bso here'?s the question\b",
    re.I)
MIN_TEXT = 1200  # characters of article body; below this the writer pads with filler, so skip the story


def meta_lines(d) -> list[str]:
    """Narration sentences that talk about the source or sound like a model, which must never reach the voiceover."""
    out = []
    for sc in d.scenes:
        for sent in re.split(r"(?<=[.!?])\s+", sc.narration):
            if META.search(sent):
                out.append(sent.strip())
    return out


def _hook_issues(hook_text: str, narration: str, sources: list[str], entities: list[str]) -> list[str]:
    issues = []
    if story.hook_judgment(hook_text) or story.hook_judgment(narration):
        issues.append("the hook judges the outcome (" + (hook_text or narration) + ")")
    missing = story.unsourced_hook_nouns(hook_text, *sources, entities=entities)
    missing += story.unsourced_hook_nouns(narration, *sources, entities=entities)
    if missing:
        issues.append("these hook names are not in the source: " + ", ".join(dict.fromkeys(missing)))
    return issues


def checked_variants(d: Draft, sources: list[str], entities: list[str], log=print) -> list[HookVariantOut]:
    """The hook variants that pass the main hook's checks. A failing one is dropped, never rewritten (no extra call)."""
    out, seen = [], {d.hook_angle}
    for v in d.hook_variants:
        issues = _hook_issues(v.hook_text, v.narration, sources, entities)
        if issues or v.angle in seen or not v.narration.strip() or len(v.narration.split()) > 26:
            log(f"  hook variant ({v.angle}) dropped: {issues or 'repeats an angle or runs long'}")
            continue
        seen.add(v.angle)
        out.append(v)
    return out


def _finish_episode(cfg, item, d: Draft, log, text, extra, variant, episode_format) -> dict | None:
    blob = f"{item.get('title', '')} {item.get('summary', '')}"
    item["script_variant"] = variant
    item["test_format"] = story.test_format_for(blob, episode_format)
    extra_ep = {"format": episode_format} if episode_format != "deal" else None
    if episode_format == "origin":
        extra_ep = {**(extra_ep or {}), "id": f"{datetime.now():%Y-%m-%d}-origin-{_slug(d.company_name)}"}
    ep = assemble(cfg, item, d, log, extra=extra_ep)
    h = verified_handle(d.company_x_handle, [text or ""] + [e["text"] for e in extra])
    if ep and h:
        ep["company"]["handles"] = {"x": h}
        save_draft(cfg, ep, load_draft(cfg, ep["id"])["review"])
    return ep


def write_one(cfg, item: dict, log=print, variant: str | None = None, rules: str = "",
              episode_format: str = "deal", screen: bool = False, notes: str = "") -> dict | None:
    text = article_text(cfg, item["url"])
    # Only the daily run screens (screen=True); a preview rewrites a story that was already chosen.
    if screen and cfg.get("crew", {}).get("screener", True):
        from .crew.screener import screen
        verdict = screen(_client().messages, item, text, covered(cfg))
        if verdict and not verdict.keep:
            skipped(f"{item['title'][:60]}: screener dropped it ({verdict.kind}: {verdict.reason[:80]})", log)
            return None
    extra = corroborate(cfg, item, item.get("company", ""), investor=item.get("lead_investor", ""), log=log)
    full = [t for t in [text] if len(t or "") >= MIN_TEXT] + [e["text"] for e in extra]
    if not full:
        skipped(f"{item['title'][:60]}: no open source with a full article: {len(text or '')} chars from "
                f"{item['source']}, {len(extra)} others", log)
        return None
    others = "".join(f"\n\nALSO REPORTED BY {e['source']} ({e['url']}):\n{e['text']}" for e in extra)
    from .fetch import company_site
    from .portfolio import in_portfolios
    funds_listing = in_portfolios(cfg, item.get("company", ""), company_site(cfg, item.get("company", ""), [item["url"]]))
    if funds_listing:
        others += ("\n\nPORTFOLIO CHECK: " + item.get("company", "") + " is listed on the public portfolio page of: "
                   + ", ".join(funds_listing) + ". Supporting context only: it confirms a relationship, not this round.")
    pack_notes = ""
    if cfg.get("crew", {}).get("researcher", True):
        from .crew.researcher import research
        from .crew.researcher import notes as pack_block
        pack_notes = pack_block(research(_client().messages, item, text, extra))
        if pack_notes:
            others += "\n\n" + pack_notes
    if cfg.get("crew", {}).get("lessons", False):
        from .crew.analyst import writer_notes
        lessons = writer_notes(Path(cfg.get("work_dir") or Path(__file__).resolve().parent.parent / "data"))
        if lessons:
            others += "\n\n" + lessons
    paywall_note = "This outlet is partly paywalled; if the body looks cut off, rely on what is there and flag gaps." if item.get("paywall") != "none" else ""
    messages = [{"role": "user", "content": (
        f"Write a Capital Map episode for this story. {paywall_note}\n\n"
        f"SOURCE: {item['source']}\nURL: {item['url']}\nPUBLISHED: {item['published'][:10]}\nHEADLINE: {item['title']}\n"
        f"RSS SUMMARY: {item['summary']}\n\n"
        + (f"This came from tracking {item['lead_from']}'s portfolio and the round may be a few weeks old: say when it "
           "was announced, never call it today's news.\n\n" if item.get("lead_from") else "") +
        f"ARTICLE TEXT:\n{text}{others}\n\n"
        "Facts may come from any of these articles. Where they disagree, use the primary source's figure or leave "
        "the fact out. The primary outlet stays the on-screen source.")}]
    variant = variant or item.get("script_variant") or story.script_variant(cfg, story.ab_index(cfg))
    floor = story.script_spec(cfg)["story_shape" if variant == "story-shape" else "control"]["min_words"]
    system = story.with_variant(STYLE, cfg, variant) + (("\n" + rules) if rules else "")
    if lang.writer_rules(cfg):
        system += "\n\n" + lang.writer_rules(cfg)
    if notes.strip():
        system += "\nNOTES FROM THE EDITOR (a person) for this story. Follow them where the sources allow:\n" + notes.strip()
    for attempt in range(2):
        try:
            msg = _client().messages.parse(
                model=cfg.get("writer", {}).get("model", "claude-opus-5-6"),
                max_tokens=16000,
                output_config={"effort": "high"},
                script=True,  # the narration itself: high effort in production
                system=system,
                messages=messages,
                output_format=Draft,
            )
        except Exception as e:
            skipped(f"{item['title'][:60]}: writer reply could not be read ({type(e).__name__})", log)
            return None
        if msg.stop_reason == "refusal" or not msg.parsed_output:
            skipped(f"{item['title'][:60]}: writer declined (stop: {msg.stop_reason})", log)
            return None
        d = msg.parsed_output
        if not d.usable:
            skipped(f"{item['title'][:60]}: {d.skip_reason}", log)
            return None
        sources = [text or "", item.get("title", ""), item.get("summary", "")] + [e["text"] for e in extra]
        entities = [d.company_name, item.get("company", "")] + [inv.name for inv in d.investors]
        hook_narration = next((s.narration for s in d.scenes if s.kind == "hook"), "")
        bad = meta_lines(d)
        hook_issues = _hook_issues(d.hook_text, hook_narration, sources, entities)
        d.hook_variants = checked_variants(d, sources, entities, log)
        if not bad and not hook_issues:
            d = reviewed(cfg, d, [(item["source"], text or "")] + [(e["source"], e["text"]) for e in extra],
                         pack_notes, notes, sources, entities, log)
            return _finish_episode(cfg, item, d, log, text, extra, variant, episode_format)
        log(f"  {item['title'][:60]}: rewrite needed: {bad or hook_issues}")
        note = []
        if bad:
            note.append("These narration lines talk about the source or sound machine-written, and can't be voiced: "
                        + " | ".join(bad) + ".")
        if hook_issues:
            note.append("The hook uses a name or a judgment the source does not support: " + " | ".join(hook_issues)
                        + ". Keep only proper nouns that appear in the source. Use 'X didn't …, they …' only when the "
                        "source states both halves. hook_text must be a sourced fact such as "
                        "'$30B VALUATION. MONTHS AFTER ITS LAST ROUND.', never a judgment of whether it worked.")
        messages = messages + [
            {"role": "assistant", "content": d.model_dump_json()},
            {"role": "user", "content": " ".join(note) + " Rewrite the episode. Drop missing facts silently; if what is left "
                f"is too thin for {floor} words of substance, set usable to false."},
        ]
    if d.usable and not meta_lines(d):
        narr, hook = story.safe_hook(d.company_name, d.amount_display, d.round)
        d.hook_text = hook
        d.hook_angle = "name"
        d.hook_variants = [v for v in d.hook_variants if v.angle != "name"]
        for scene in d.scenes:
            if scene.kind == "hook":
                scene.narration = narr
                break
        log(f"  {item['title'][:60]}: hook fell back to a generic line ({hook})")
        return _finish_episode(cfg, item, d, log, text, extra, variant, episode_format)
    skipped(f"{item['title'][:60]}: narration still had meta lines after a rewrite", log)
    return None


def reviewed(cfg, d: Draft, texts: list[tuple[str, str]], pack: str, notes: str, sources: list[str],
             entities: list[str], log=print, source_chars: int = 0) -> Draft:
    """The script after the fact-checker and editor (crew/reviewer.py), or unchanged when it is off, fails, or its
    fix would break the writer's own checks (meta lines, hook names)."""
    if not cfg.get("crew", {}).get("reviewer", True):
        return d
    from .crew.reviewer import review, sources_text
    st = sources_text(texts, pack, source_chars) if source_chars else sources_text(texts, pack)
    new, issues = review(_client().messages, d, st, notes, log)
    if new is d:
        return d
    hook_narration = next((s.narration for s in new.scenes if s.kind == "hook"), "")
    if meta_lines(new) or (sources and _hook_issues(new.hook_text, hook_narration, sources, entities)):
        log("  reviewer: its fix failed the writer's checks; kept the writer's script")
        return d
    new.hook_variants = checked_variants(new, sources, entities, log) if sources else new.hook_variants
    return new


def verified_handle(handle: str, texts: list[str]) -> str:
    """'@name' if that X handle is printed in one of the source texts (as @name or an x.com/twitter.com link), else ''."""
    m = re.fullmatch(r"@?([A-Za-z0-9_]{1,15})", (handle or "").strip())
    if not m:
        return ""
    name = m.group(1)
    rx = re.compile(r"(?:(?<![\w.])@|(?:twitter|x)\.com/)" + re.escape(name) + r"(?![\w])", re.I)
    return f"@{name}" if any(rx.search(t or "") for t in texts) else ""


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def text_of(item: dict) -> str:
    return " ".join(str(item.get(k) or "") for k in ("title", "summary", "text", "full_text", "body"))


def _cover_label(d: Draft) -> str:
    """The cover's tilted strip: the amount and round ('$40M SERIES B'), the sourced fact people stop for."""
    amt = d.amount_display.strip() if d.amount_usd_millions >= 0.95 else ""
    return " ".join(x for x in (amt, d.round.strip().upper()) if x)[:28]


def assemble(cfg, item: dict, d: Draft, log=print, extra: dict | None = None) -> dict | None:
    """The draft as an episode, saved for review. `extra` overrides episode keys (its "deal" is merged)."""
    geo = Geocoder(cfg)
    problems = []

    def city(c: CityRef):
        ll = geo(c.name, c.country)
        if not ll:
            problems.append(f"could not place '{c.name}, {c.country}' on the map")
            return None
        return {"name": c.name, "lat": ll[0], "lon": ll[1]}

    company_city = city(d.company_city)
    investors = []
    for inv in d.investors[:5]:
        c = city(inv.city)
        if c:
            investors.append({"name": inv.name, "lead": inv.lead, "city": c})
        if inv.city_from_knowledge:
            problems.append(f"{inv.name} HQ ({inv.city.name}) is from the model's knowledge, not the article")
    if not company_city:
        skipped(f"{d.company_name}: no map location", log)
        return None
    scenes = [s.model_dump() for s in d.scenes if s.kind != "chart" or len(d.chart_points) >= 3]
    today = datetime.now()
    ep = {
        "id": f"{today:%Y-%m-%d}-{_slug(d.company_name)}",
        "date": f"{today:%b} {today.day}, {today.year}",
        "kicker": d.kicker.upper(),
        "headline": d.headline,
        "hookText": d.hook_text.strip().upper()[:64],
        **({"punch": {"word": d.cover_word.strip().upper()[:9], "label": _cover_label(d),
                      **({"face": d.cover_face.strip()} if d.cover_face.strip() else {})}}
           if d.cover_word.strip() else {}),
        "company": {"name": d.company_name, "what": d.company_what, "city": company_city,
                    "country": d.company_city.country, **({"site": d.company_site} if d.company_site else {})},
        "deal": {"amount": d.amount_display, "amountValue": d.amount_usd_millions, "round": d.round,
                 **({"valuation": d.valuation_display} if d.valuation_display else {})},
        "investors": investors,
        **({"chart": {"title": d.chart_title, "footnote": d.chart_footnote,
                      "points": [{"label": p.label, "value": p.value, "display": p.display, "highlight": p.highlight}
                                 for p in d.chart_points]}} if len(d.chart_points) >= 3 else {}),
        "take": d.take,
        "question": d.question.strip(),
        "source": {"name": item["source"], "url": item["url"]},
        "scenes": scenes,
        "visuals": [v.model_dump() for v in d.visuals],
        "hookAngle": d.hook_angle,
        **({"hookVariants": [{"id": "bc"[i], "angle": v.angle, "narration": v.narration.strip(),
                              "hookText": v.hook_text.strip().upper()[:64]}
                             for i, v in enumerate(d.hook_variants[:2])]} if d.hook_variants else {}),
    }
    face = (ep.get("punch") or {}).get("face", "")
    if face and face.split()[-1].lower() not in (json.dumps(item) + " " + (text_of(item) or "")).lower():
        ep["punch"].pop("face")  # only a person the source names
        problems.append(f"cover face {face} is not in the source: dropped")
    route = []
    for stop in d.route or []:
        c = city(stop)
        if c:
            route.append({"name": stop.name, "city": c})
    if len(route) >= 1:
        ep["route"] = route
    if extra:
        extra = dict(extra)
        ep["deal"].update(extra.pop("deal", {}))
        ep.update(extra)
    blob = f"{item.get('title', '')} {item.get('summary', '')} {d.company_name}"
    ep["scriptVariant"] = item.get("script_variant") or "control"
    ep["testFormat"] = item.get("test_format") or story.test_format_for(blob, ep.get("format") or "deal")
    ep["leadFrame"] = story.lead_frame(ep)
    ep["hookLogo"] = story.hook_logo(ep)
    review = {
        "status": "draft",
        "inbox_id": item["id"],
        "pick_reason": item.get("pick_reason", ""),
        "appeal": item.get("appeal"),
        "amount_evidence": d.amount_evidence,
        "chart_evidence": [p.evidence for p in d.chart_points],
        "facts_to_check": d.facts_to_check + problems,
        "first_comment": d.first_comment.strip(),
    }
    save_draft(cfg, ep, review)
    return ep


def draft_paths(cfg, ep_id: str):
    base = cfg["work_dir"] / "drafts" / ep_id
    return base.with_suffix(".json"), base.with_suffix(".md")


def save_draft(cfg, ep: dict, review: dict) -> None:
    j, md = draft_paths(cfg, ep["id"])
    j.write_text(json.dumps({"episode": ep, "review": review}, indent=2))
    if ep.get("format") == "pitch":  # a text pitch (capmap/pitch.py): no script yet
        from .pitch import digest_lines
        md.write_text(f"Status: **{review['status']}**\n\n" + "\n".join(digest_lines(1, ep)[1:]) + "\n")
        return
    words = sum(len(s["narration"].split()) for s in ep["scenes"])
    secs = sum(s.get("durationSec") or 0 for s in ep["scenes"]) or words / 2.8
    limit = 80 if ep.get("scriptVariant") == "story-shape" else 58
    short = f" · **over {limit}s: trim it**" if secs > limit else ""
    lines = [
        f"# {ep['company']['name']}: {ep['deal']['amount']} {ep['deal']['round']}",
        "",
        f"Status: **{review['status']}** · {words} words (~{round(secs)}s){short} · "
        f"variant {ep.get('scriptVariant', 'control')} · format {ep.get('testFormat', 'deal')} · "
        f"[source]({ep['source']['url']}) ({ep['source']['name']})",
        "",
        f"Why this one: {review['pick_reason']}",
        "",
        "## Script",
        "",
    ]
    for s in ep["scenes"]:
        lines += [f"**{s['kind'].upper()}:** {s['narration']}", ""]
    lines += ["## On screen", "", f"- Kicker: {ep['kicker']}", f"- Headline: {ep['headline']}", f"- Take: {ep['take']}"]
    if ep.get("question"):
        lines += [f"- Question: {ep['question']}"]
    if review.get("first_comment"):
        lines += [f"- First comment (post it yourself once the video is live): {review['first_comment']}"]
    lines += [f"- Map: {ep['company']['name']} in {ep['company']['city']['name']}; "
              + "; ".join(f"{i['name']} ({'lead, ' if i['lead'] else ''}{i['city']['name']})" for i in ep["investors"])]
    if ep.get("chart"):
        lines += [f"- Chart: {ep['chart']['title']}: " + ", ".join(f"{p['label']} {p['display']}" for p in ep["chart"]["points"])]
    lines += ["", "## Check before approving", "", f"- Amount, per source: \"{review['amount_evidence']}\""]
    lines += [f"- Chart value, per source: \"{e}\"" for e in review["chart_evidence"]]
    lines += [f"- {f}" for f in review["facts_to_check"]]
    lines += ["", f"Approve: `python -m capmap approve {ep['id']}` · Kill: `python -m capmap reject {ep['id']}`",
              f"Edit the script in drafts/{ep['id']}.json, then run `python -m capmap show {ep['id']}` to refresh this file."]
    md.write_text("\n".join(lines) + "\n")


def load_draft(cfg, ep_id: str) -> dict:
    j, _ = draft_paths(cfg, ep_id)
    if not j.exists():
        raise SystemExit(f"No draft {ep_id}. See `python -m capmap list`.")
    return json.loads(j.read_text())


def draft_day(cfg, log=print, target: int | None = None) -> list[dict]:
    """Always aim for the day's best `target_drafts` deals (one per posting slot). Candidates are tried best first;
    if too few pass the full-article and script checks, the lookback widens. Quality bars never drop."""
    w = cfg.get("writer", {})
    target = w.get("target_drafts", 2) if target is None else target
    n0 = story.ab_index(cfg)
    base = w.get("lookback_hours", 30)
    windows = w.get("widen_lookback_hours", [base, 54, 78])
    out = []
    # Fresh news first, widening the window; then the portfolio pool (2025-26 rounds at top funds' companies).
    for hours, leads in [(h, False) for h in windows] + [(24 * 7, True)]:
        if len(out) >= target:
            break
        chosen = pick(cfg, log, n=max(6, 3 * (target - len(out))), lookback=hours, leads=leads)
        log(f"  {'portfolio pool' if leads else f'window {hours}h'}: {len(chosen)} candidates, need {target - len(out)} more")
        for item in chosen:
            if len(out) >= target:
                break
            log(f"  writing: {item['title'][:80]}")
            try:
                ep = write_one(cfg, item, log, variant=story.script_variant(cfg, n0 + len(out)), screen=True)
            except Exception as e:
                skipped(f"{item['title'][:60]}: writer failed ({type(e).__name__})", log)
                ep = None
            if ep and ep["company"]["name"].strip().lower() in covered(cfg):
                skipped(f"{ep['company']['name']} was already covered", log)
                draft_paths(cfg, ep["id"])[0].unlink(missing_ok=True)
                draft_paths(cfg, ep["id"])[1].unlink(missing_ok=True)
                ep = None
            mark(cfg, {item["id"]}, "drafted" if ep else "skipped")
            if ep:
                out.append(ep)
    if len(out) < target:
        log(f"  only {len(out)} of {target} deals passed the checks, after {windows[-1]}h of news and the portfolio pool")
    return out
