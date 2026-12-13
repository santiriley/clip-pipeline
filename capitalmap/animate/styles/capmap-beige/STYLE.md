# Capital Map beige

The Short's paper page, drawn: off-white paper `#F2EFE7`, near-black ink `#121212`, faded text `#6E6A62`,
the stamp red `#C8102E` (a contract, a deadline) and the money green `#0E9F63`. White cards with a flat 7 px ink
shadow, like the page's company card. Bold sans headings, mono caps for labels and stamps.

Built on the crosshatch kit (ink that boils on 2s, hatch and cross inside shapes, light grain). No hero character.

## Use

One drawn beat of 3 to 6 seconds per Short, for the one sentence that is easier to see than to say (a timeline,
a stack, words becoming a picture). Simon narrates over it, so: no score, no captions of whole sentences, one
short card at most. Everything shown must be in the script; an example (like a prompt) is labelled as one in the
piece's header.

Helpers on top of crosshatch: `capText(str, x, y, size, color, { mono, weight, align, frac })`,
`capW(str, size, o)`, `stamp(str, x, y, size, color, t, { rot })`. Cards: `inkCard(str, x, y, size, { frac })`.

## Frame checklist

1. Content inside x 60 to 940, y 250 to 1500 (the phone UI covers the rest).
2. Every filled shape is outlined in ink; textures stay light (the page is clean, not sketchy).
3. One accent per beat: red for a contract or a date, green for money.
4. Text is readable at phone size: 34 px or larger.

## Proven on

Test pieces in `capitalmap/animate/pieces`: Arondite (a week from contract to cheque), Baseten (the plumbing
under AI products), Black Forest Labs (FLUX: words in, image out).
