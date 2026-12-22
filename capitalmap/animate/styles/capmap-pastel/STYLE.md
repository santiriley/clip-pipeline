# Capital Map pastel

The Short's page in the pastel look (episode `look: pastel`): a dark green field `#191F18` (`C.paper`), cream
lines and type `#F0F7EF` (`C.ink`), soft text `#B9C7B4` (`C.faded`). Cards are cream `C.card` (`#F9F4E8`, or
`C.cardHi` `#E4F3DC` for the one that matters) with navy text `C.cardInk` (`#192D49`, `C.cardFaded` for labels) and
a hard dark shadow `C.shade` offset about 10 by 12 px, no outline. Accents: clay `C.red` (`#D56242`) for a contract
or a date, green `C.green` (`#64C66A`) for money on the field and `C.cardGreen` (`#2E8B4E`) for money on a card,
gold `C.gold` and teal `C.teal` for a highlight. Flat shapes, light textures: it should read as vector art.

Same kit and helpers as capmap-beige (`capText`, `capW`, `stamp`, `inkCard`, `paperSheet`), so the beige rules
apply, with these changes:

1. Never fill a card with `#FFFFFF`; use `C.card` or `C.cardHi`, and `line: C.card` so it has no visible outline.
2. Text on a card is `C.cardInk` or `C.cardFaded`; text on the field is `C.ink` or `C.faded`.
3. A card's shadow is `C.shade`, never `C.ink` (cream on this page).
4. One accent per beat, as in beige.

Content inside x 60 to 940, y 250 to 1500; text 34 px or larger.

## Proven on

`capitalmap/animate/pieces/arondite-pastel` (the beige Arondite piece moved onto this palette).
