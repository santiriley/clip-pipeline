"""Language rules for the writers. English adds nothing, so Capital Map's prompts are unchanged."""
from . import config

SPANISH = """LANGUAGE: every word the viewer hears or reads (narration, on-screen text, hooks, captions, the closing question)
is neutral Latin American Spanish, written for the ear.
- Use "ustedes", never "vosotros". No slang tied to one country unless the story is about that country.
- Sound like a sharp Latin American news explainer: short sentences, concrete verbs, no anglicism where a common
  Spanish word exists ("startup" and "dólar" are fine; "trackear", "deal" and "mainstream" are not).
- 10^9 is "mil millones", never "billón" (in Spanish a billón is a million millions). Name the currency the first time:
  "300 millones de dólares", "2000 millones de euros".
- Never put a comma or a period inside a number ("1500 millones", "25 000 millones"): each means the opposite
  thing in different Latin American countries. Round figures in narration when that keeps the meaning ("casi 3 %").
- Place and country names as Spanish-language media write them: Estados Unidos, Reino Unido, Londres, Nueva York.
  People and companies keep their own names.
- Report effects on prices, currency, remittances, rates or jobs when the sources support them. Never tell the viewer
  what to buy, sell or do with their money."""

RULES = {"es": SPANISH}


def writer_rules(cfg: dict) -> str:
    """Extra system-prompt text for the channel's language; '' for English."""
    return RULES.get(config.language(cfg), "")
