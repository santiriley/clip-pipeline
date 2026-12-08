"""Authoring script for the Sequoia long-form sample: writes sequoia.json (scenes, pins, cameras)."""
import json
from pathlib import Path

def city(name, lat, lon):
    return {"name": name, "lat": lat, "lon": lon}

MP = city("Menlo Park", 37.4530, -122.1817)
SF = city("San Francisco", 37.7749, -122.4194)
pins = {
    "atari": {"name": "Atari", "city": city("Los Gatos", 37.2358, -121.9624)},
    "apple": {"name": "Apple", "city": city("Los Altos", 37.3852, -122.1141)},
    "cisco": {"name": "Cisco", "city": city("Atherton", 37.4613, -122.1977)},
    "oracle": {"name": "Oracle", "city": city("Redwood City", 37.4852, -122.2364)},
    "nvidia": {"name": "Nvidia", "city": city("Sunnyvale", 37.3688, -122.0363)},
    "google": {"name": "Google", "city": city("Mountain View", 37.3861, -122.0839)},
    "youtube": {"name": "YouTube", "city": city("San Mateo", 37.5630, -122.3255)},
    "dropbox": {"name": "Dropbox", "city": SF},
    "airbnb": {"name": "Airbnb", "city": SF},
    "whatsapp": {"name": "WhatsApp", "city": city("Mountain View", 37.3861, -122.0839)},
    "stripe": {"name": "Stripe", "city": SF},
    "openai": {"name": "OpenAI", "city": SF},
    "anthropic": {"name": "Anthropic", "city": SF},
    "xai": {"name": "xAI", "city": city("Palo Alto", 37.4419, -122.1430)},
    "israel": {"name": "Sequoia Israel", "city": city("Tel Aviv", 32.0853, 34.7818)},
    "china": {"name": "Sequoia China", "city": city("Beijing", 39.9042, 116.4074)},
    "india": {"name": "Sequoia India", "city": city("Bangalore", 12.9716, 77.5946)},
    "hongshan": {"name": "HongShan", "city": city("Beijing", 39.9042, 116.4074)},
    "peakxv": {"name": "Peak XV", "city": city("Bangalore", 12.9716, 77.5946)},
    "ftx": {"name": "FTX", "city": city("Nassau", 25.0443, -77.3504)},
    "london": {"name": "Sequoia Europe", "city": city("London", 51.5072, -0.1276)},
}
cams = {
    "bay": {"center": [-122.2, 37.5], "R": 45000},
    "bayw": {"center": [-122.2, 37.5], "R": 22000},
    "usa": {"center": [-100, 38], "R": 1300},
    "atl": {"center": [-60, 40], "R": 700},
    "israel": {"center": [-40, 40], "R": 440},
    "asia": {"center": [10, 35], "R": 420},
    "world": {"center": [-30, 30], "R": 420},
    "space": {"center": [-122.18, 37.47], "R": 420},
}

S = []
def sc(narration, **kw):
    S.append({"kind": "scene", "narration": " ".join(narration.split()), **kw})

BAY_ALL = ["atari", "apple", "cisco", "oracle", "nvidia", "google", "youtube", "airbnb", "whatsapp", "stripe", "openai"]

# 0. Prologue
sc("In 1978, a small firm on Sand Hill Road put one hundred fifty thousand dollars into a garage computer company called Apple.",
   chapter={"n": 0, "title": "The worst trade in venture history", "year": "1978"}, year=1978, cam="space", pins=[], dim=1,
   panel={"type": "counter", "from": 0, "to": 150000, "prefix": "$", "label": "Sequoia into Apple, 1978", "center": True})
sc("A year later, it sold the whole stake for about six million dollars. Forty times its money in a year. A great trade.",
   year=1979, dim=1, panel={"type": "counter", "from": 150000, "to": 6000000, "prefix": "$", "label": "Sold, 1979. About 40x.", "center": True})
sc("Except Apple went public the next year. And today it is one of the most valuable companies on Earth.",
   year=1980, dim=1, panel={"type": "card", "kicker": "1980", "big": "Apple goes public.", "small": "The stake Sequoia sold kept growing for four decades.", "center": True})
sc("Look at this map. That pin is Menlo Park, California. A short stretch of road here, Sand Hill Road, holds more venture capital than most countries. And for fifty years, one firm on it has been there at almost every turn: Sequoia Capital.",
   cam="bay", year=1972)
sc("Atari. Apple. Cisco. Oracle. Nvidia. Google. YouTube. Airbnb. WhatsApp. Stripe. OpenAI.",
   cam="bayw", pins=BAY_ALL, year=2026, labels=False,
   panel={"type": "list", "kicker": "BACKED BY SEQUOIA", "items": ["Atari", "Apple", "Cisco", "Oracle", "Nvidia", "Google", "YouTube", "Airbnb", "WhatsApp", "Stripe", "OpenAI"]})
sc("What most people miss: Sequoia's real skill was never picking one company. It was catching every platform shift, chips, then computers, then networks, then the internet, then phones, now AI, and surviving its own mistakes in between.",
   panel={"type": "list", "kicker": "EVERY PLATFORM SHIFT", "items": ["Chips", "Computers", "Networks", "The internet", "Phones", "AI"]})
sc("That's the loop. Spot the inflection point. Back the team. Nearly blow it. Do it again.",
   panel={"type": "list", "kicker": "THE LOOP", "items": ["Spot the inflection point", "Back the team", "Nearly blow it", "Do it again"]})
sc("So how did one salesman's three-million-dollar fund end up steering the last fifty years of technology? Let's go back to the beginning.",
   cam="space", pins=[], year=1972)

# 1. The salesman
sc("Don Valentine was born in New York in 1932. He wasn't an engineer. He was a salesman, and a very good one.",
   chapter={"n": 1, "title": "The salesman", "year": "1972"}, cam="usa", year=1972,
   panel={"type": "duo", "kicker": "THE FOUNDER", "items": [{"name": "Don Valentine", "role": "Born 1932, New York. A salesman, not an engineer."}]})
sc("He sold chips in the early semiconductor industry, first at Raytheon, then at Fairchild Semiconductor, where he ran worldwide sales, then at National Semiconductor, where he helped turn the company back to profit.",
   cam="bay", panel={"type": "list", "kicker": "BEFORE SEQUOIA", "items": ["Raytheon", "Fairchild Semiconductor", "National Semiconductor"]})
sc("Selling chips taught him something investors at the time didn't think about much. Products don't win on their own. Markets do. The best companies show up right when a technology changes what's possible. He called those moments inflection points.",
   panel={"type": "card", "kicker": "VALENTINE'S RULE", "big": "Markets win, not products.", "small": "Back companies that arrive at an inflection point."})
sc("In 1972 he started his own firm. The term Silicon Valley was less than two years old. He named the firm after the giant trees of California: Sequoia.",
   panel={"type": "card", "kicker": "1972", "big": "Sequoia Capital", "small": "\"Silicon Valley\" was a term less than two years old."})
sc("His first fund was three million dollars.",
   panel={"type": "counter", "from": 0, "to": 3, "prefix": "$", "suffix": "M", "label": "First fund"})
sc("The money mostly came from institutions that think in decades, not quarters. Even today, Sequoia says it invests mainly for nonprofits and schools, groups like the Ford Foundation and Boston Children's Hospital.",
   panel={"type": "card", "kicker": "WHOSE MONEY", "big": "Endowments and foundations.", "small": "Investors who think in decades, not quarters."})
sc("His first big bet, in 1975, was a video game company run by a young engineer named Nolan Bushnell. It was called Atari.",
   year=1975, pins=["atari"])
sc("Atari was chaotic and wildly creative, and the next year it sold to Warner Communications for twenty-eight million dollars. Valentine had his first win. And at Atari, he had met a young line engineer with big ideas. His name was Steve Jobs.",
   year=1976, panel={"type": "card", "kicker": "1976", "big": "Atari sold to Warner for $28M", "small": "Valentine's first win. And Atari is where he met Steve Jobs."})

# 2. The one that got away
sc("Jobs and Steve Wozniak were building personal computers in a garage. Valentine wasn't sure about them at first. But in 1978, Sequoia put in one hundred fifty thousand dollars.",
   chapter={"n": 2, "title": "The one that got away", "year": "1978"}, year=1978, pins=["atari", "apple"])
sc("In 1979, Sequoia sold the position for about six million dollars.",
   year=1979, panel={"type": "counter", "from": 0.15, "to": 6, "prefix": "$", "suffix": "M", "decimals": 2, "label": "Apple stake: bought 1978, sold 1979"})
sc("On paper it was a forty-times return in roughly a year. In hindsight, it's one of the most expensive sales in the history of the business, because the Apple IPO came the very next year and the company kept growing for the next four decades.",
   year=1980, panel={"type": "card", "kicker": "IN HINDSIGHT", "big": "40x in a year. Then sold.", "small": "Apple went public in 1980 and kept growing for four decades."})
sc("It's worth sitting with that for a second. The firm that would become the most famous name in venture capital started its legend by selling too early.",
   dim=0.4)
sc("The lesson stuck. Sequoia's later history is a story of holding on longer, of staying with companies well past the point where a normal fund would have cashed out. Years later, it would rebuild its entire fund structure around that one idea.",
   panel={"type": "card", "kicker": "THE LESSON", "big": "Hold on longer.", "small": "Decades later, it would rebuild its funds around this."})
sc("But first, the internet needed pipes.", cam="bayw")

# 3. Packets at light speed
sc("In the mid-eighties, a husband and wife who ran computer systems at Stanford, Len Bosack and Sandy Lerner, figured out how to connect very different networks together. They started a company in their home in Atherton. It was called Cisco.",
   chapter={"n": 3, "title": "Packets at light speed", "year": "1987"}, year=1984, cam="bay", pins=["atari", "apple", "cisco"],
   panel={"type": "duo", "kicker": "CISCO FOUNDERS", "items": [{"name": "Len Bosack", "role": "Stanford computer systems"}, {"name": "Sandy Lerner", "role": "Stanford computer systems"}]})
sc("That's the shortest arc on this map. It's a few minutes from Sand Hill Road.")
sc("Sequoia partnered with Cisco in 1987, and Valentine joined the board. He later described the product in the simplest possible terms: it routed a packet of data, quote, at light speed to the right destination.",
   year=1987, panel={"type": "card", "kicker": "1987", "big": "\"At light speed to the right destination.\"", "small": "Don Valentine on what Cisco did"})
sc("Cisco went public around 1990. In 2000, it became the first company in the world to reach a five-hundred-billion-dollar market value. The plumbing of the internet had become the most valuable company on the planet.",
   year=2000, panel={"type": "counter", "from": 0, "to": 500, "prefix": "$", "suffix": "B", "label": "Cisco, 2000: first company worth $500B"})
sc("That same decade, Sequoia backed Oracle, the database company that would run the back offices of half the world's banks.",
   year=1990, pins=["atari", "apple", "cisco", "oracle"])
sc("And in 1993, three engineers, Jensen Huang, Chris Malachowsky and Curtis Priem, started a graphics chip company in Sunnyvale with forty thousand dollars in the bank. Sequoia, Sutter Hill Ventures and others put in twenty million dollars.",
   year=1993, pins=["atari", "apple", "cisco", "oracle", "nvidia"],
   panel={"type": "card", "kicker": "1993 · NVIDIA", "big": "$20M", "small": "From Sequoia, Sutter Hill Ventures and others. The founders had $40,000 in the bank."})
sc("It almost didn't make it. By 1997, Nvidia had enough cash for one month of payroll. The company's unofficial motto became: we are thirty days from going out of business.",
   year=1997, panel={"type": "counter", "from": 90, "to": 30, "suffix": " days", "label": "Nvidia in 1997: one month of payroll left"})
sc("Hold on to that one. We'll come back to it.")

# 4. The handoff
sc("Founders of venture firms usually struggle to let go. Valentine did let go.",
   chapter={"n": 4, "title": "The handoff", "year": "1996"}, year=1996)
sc("In 1996, leadership passed to two partners: Doug Leone, an engineer-turned-salesman, and Michael Moritz, a former journalist who had covered Apple for Time magazine.",
   panel={"type": "duo", "kicker": "1996 · NEW LEADERS", "items": [{"name": "Doug Leone", "role": "Engineer turned salesman"}, {"name": "Michael Moritz", "role": "Former Time journalist who covered Apple"}]})
sc("It was an unusual pair. One read people like a sales manager. The other read companies like a reporter. Together, they would run Sequoia through its biggest expansion.",
   panel={"type": "card", "big": "One read people. One read companies.", "small": "Together they ran Sequoia's biggest expansion."})
sc("Three years later, in 1999, Sequoia did something few Silicon Valley firms were doing yet: it set up a dedicated fund for Israel. The map was starting to grow.",
   year=1999, cam="israel", pins=["israel"])

# 5. The search engine
sc("Also in 1999, two Stanford students were running a search engine that ranked web pages by how many other pages linked to them.",
   chapter={"n": 5, "title": "The search engine", "year": "1999"}, cam="bay", pins=["cisco", "oracle", "nvidia", "google"])
sc("Sequoia co-led its Series B, alongside Kleiner Perkins. Sequoia's check: twelve and a half million dollars.",
   panel={"type": "counter", "from": 0, "to": 12.5, "prefix": "$", "suffix": "M", "decimals": 1, "label": "Google, 1999, co-led with Kleiner Perkins"})
sc("When Google went public in 2004, that stake was worth about four point three billion dollars. Roughly three hundred times the money.",
   year=2004, panel={"type": "bars", "title": "GOOGLE: IN VS. OUT", "bars": [{"label": "Invested, 1999", "value": 12.5, "display": "$12.5M", "dim": True}, {"label": "Worth at IPO, 2004", "value": 4300, "display": "$4.3B"}], "note": "Bars on a square-root scale"})
sc("Twenty-five years after selling Apple too early, Sequoia had held on to Google all the way to the public market.",
   panel={"type": "bars", "title": "SELL EARLY VS. HOLD", "bars": [{"label": "Apple, sold 1979", "value": 6, "display": "~$6M", "dim": True}, {"label": "Google, held to 2004", "value": 4300, "display": "~$4.3B"}]})
sc("The loop had come back around: a new inflection point, the web, and this time Sequoia stayed in.")

# 6. Going global
sc("By the mid-2000s, the most exciting growth in the world wasn't only in California.",
   chapter={"n": 6, "title": "Going global", "year": "2005"}, year=2005, cam="world", pins=["israel"])
sc("In 2005, Sequoia launched Sequoia Capital China, led by Neil Shen.",
   cam="asia", pins=["israel", "china"])
sc("In 2006, India.", year=2006, pins=["israel", "china", "india"])
sc("For the next fifteen years, this was the model: one brand, several partnerships around the world, each run locally. Over time, Sequoia's China and India arms grew into some of the most active investors in their markets. By 2019, Sequoia was the most active venture fund in India.",
   year=2019, panel={"type": "card", "kicker": "THE MODEL", "big": "One brand, local partnerships.", "small": "By 2019 Sequoia was India's most active venture fund."})
sc("It looked like a global empire. Keep an eye on those arcs.", year=2019)

# 7. The internet's second act
sc("Back home, the web was turning into something new: video, sharing, phones.",
   chapter={"n": 7, "title": "The internet's second act", "year": "2005-2014"}, year=2005, cam="bay", pins=["google"])
sc("In 2005, Sequoia put three and a half million dollars into a tiny video site called YouTube, and later more, about eleven and a half million in total. A year later, Google bought YouTube for one point six five billion dollars in stock. Sequoia's share was estimated at around four hundred eighty million dollars. Roughly forty times its money, in about a year.",
   pins=["google", "youtube"], year=2006,
   panel={"type": "counter", "from": 11.5, "to": 480, "prefix": "$", "suffix": "M", "label": "YouTube: $11.5M in, ~$480M out, 2006"})
sc("It backed a cloud storage company called Dropbox with a one point two million dollar seed check. When Dropbox went public, that stake was worth about two billion dollars.",
   pins=["google", "youtube", "dropbox"], year=2008,
   panel={"type": "counter", "from": 1.2, "to": 2000, "prefix": "$", "suffix": "M", "label": "Dropbox: $1.2M seed, ~$2B at IPO"})
sc("In April 2009, in the middle of the financial crisis, it put about five hundred eighty-five thousand dollars into a company renting air mattresses on strangers' floors. That's about one cent a share. Airbnb.",
   pins=["google", "youtube", "dropbox", "airbnb"], year=2009,
   panel={"type": "card", "kicker": "APRIL 2009", "big": "~$585K at about 1¢ a share", "small": "Airbnb's seed, in the middle of the financial crisis."})
sc("Sequoia kept investing round after round, about two hundred eighty million dollars in total. When Airbnb went public in December 2020, Sequoia's stake was worth close to twelve billion dollars.",
   panel={"type": "bars", "title": "AIRBNB", "bars": [{"label": "Invested over the years", "value": 280, "display": "~$280M", "dim": True}, {"label": "Worth at IPO, Dec 2020", "value": 12000, "display": "~$12B"}]})
sc("And then there was WhatsApp. Sequoia led its Series A, and over the years invested about sixty million dollars. In 2014, Facebook bought WhatsApp for nineteen billion dollars. Sequoia's stake was worth about three billion, roughly fifty times its money, from a single company.",
   pins=["google", "youtube", "dropbox", "airbnb", "whatsapp"], year=2014,
   panel={"type": "counter", "from": 60, "to": 3000, "prefix": "$", "suffix": "M", "label": "WhatsApp: ~$60M in, ~$3B out, 2014"})
sc("Look at the pattern. Small checks, early. Then a lot of patience. The lesson from Apple, applied again and again.",
   panel={"type": "bars", "title": "WHAT THE STAKE WAS WORTH", "bars": [{"label": "YouTube (2006)", "value": 480, "display": "~$480M"}, {"label": "Dropbox (IPO)", "value": 2000, "display": "~$2B"}, {"label": "WhatsApp (2014)", "value": 3000, "display": "~$3B"}, {"label": "Airbnb (IPO)", "value": 12000, "display": "~$12B"}]})

# 8. Rewriting the rules
sc("Venture funds are built on a clock. Investors give a fund money, and roughly ten years later the fund is supposed to return it. That clock forces firms to sell. Sometimes at exactly the wrong moment. Like Apple in 1979.",
   chapter={"n": 8, "title": "Rewriting the rules", "year": "2021"}, year=2021, cam="usa", pins=[],
   panel={"type": "card", "kicker": "THE OLD CLOCK", "big": "10 years, then sell.", "small": "A normal venture fund has to return its money on a timer."})
sc("In October 2021, Sequoia announced it was breaking the clock in the US and Europe. A new structure, the Sequoia Capital Fund, would be evergreen: no ten-year cycle, and returns get recycled back in. The idea was to hold great companies for decades, even after they go public.",
   panel={"type": "card", "kicker": "OCTOBER 2021", "big": "Evergreen.", "small": "The Sequoia Capital Fund: no ten-year cycle, returns recycled back in."})
sc("By early 2023, that fund held thirteen point six billion dollars.",
   panel={"type": "counter", "from": 0, "to": 13.6, "prefix": "$", "suffix": "B", "decimals": 1, "label": "Sequoia Capital Fund, early 2023"})
sc("Around the same time, Sequoia leaned into the hottest market of the moment. In February 2022 it raised a six-hundred-million-dollar crypto fund.",
   year=2022, panel={"type": "card", "kicker": "FEBRUARY 2022", "big": "$600M crypto fund"})
sc("You can probably guess where this goes.")

# 9. The bad year
sc("Sequoia had invested in FTX, the crypto exchange run by Sam Bankman-Fried. The firm had even published a glowing profile of him on its own website.",
   chapter={"n": 9, "title": "The bad year", "year": "2022-2023"}, year=2022, cam="atl", pins=["ftx"])
sc("In November 2022, FTX collapsed. Sequoia wrote its investment, about two hundred fourteen million dollars, down to zero, and took the profile down.",
   dim=0.3, panel={"type": "counter", "from": 214, "to": 0, "prefix": "$", "suffix": "M", "label": "FTX, written down in November 2022"})
sc("Then came the map.", cam="world", pins=["london", "israel", "china", "india"], year=2023)
sc("In June 2023, Sequoia announced it would split into three separate firms. The China business became HongShan, still led by Neil Shen. India and Southeast Asia became Peak XV Partners. Only the US and Europe business kept the name Sequoia.",
   cut=["china", "india"],
   panel={"type": "list", "kicker": "JUNE 2023 · ONE FIRM BECOMES THREE", "items": ["HongShan (China)", "Peak XV (India + SE Asia)", "Sequoia (US + Europe)"]})
sc("The global empire from chapter six was now three companies. In October 2023, a US House committee opened a probe into its China investments.",
   pins=["london", "israel"])
sc("The firm that had survived the dot-com crash had now lost a crypto bet in public and given up most of its map.",
   cam="atl", dim=0.3)

# 10. The AI bet
sc("In November 2025, Roelof Botha, the partner who had led Sequoia's US business since 2017 and backed YouTube two decades earlier, stepped aside. Two longtime partners, Alfred Lin and Pat Grady, took over as the firm's new stewards.",
   chapter={"n": 10, "title": "The AI bet", "year": "2025-2026"}, year=2025, cam="usa", pins=[],
   panel={"type": "duo", "kicker": "NOVEMBER 2025 · NEW STEWARDS", "items": [{"name": "Alfred Lin", "role": "Longtime partner"}, {"name": "Pat Grady", "role": "Longtime partner"}]})
sc("Sequoia had already backed OpenAI. It had backed Elon Musk's xAI. And in January 2026, it was reported to be joining a round in Anthropic, the company behind Claude, at a three-hundred-fifty-billion-dollar valuation. Backing three rival AI labs at once is not how venture capital usually works.",
   year=2026, cam="bay", pins=["openai", "xai", "anthropic"])
sc("In April 2026, Sequoia raised about seven billion dollars for its late-stage expansion fund, nearly double its previous one, aimed squarely at AI.",
   panel={"type": "counter", "from": 0, "to": 7, "prefix": "$", "suffix": "B", "label": "Expansion fund, April 2026, aimed at AI"})
sc("And remember that graphics chip company from 1993? The one thirty days from going out of business?",
   pins=["openai", "xai", "anthropic", "nvidia"], year=1997)
sc("On October 29, 2025, Nvidia became the first company in history worth five trillion dollars. The chips Sequoia backed with twenty million dollars between several investors now power almost every AI model on Earth.",
   year=2025, panel={"type": "bars", "title": "NVIDIA", "bars": [{"label": "Raised from Sequoia and others, 1993", "value": 0.02, "display": "$20M", "dim": True}, {"label": "Market value, Oct 29, 2025", "value": 5000, "display": "$5 trillion"}], "note": "Square-root scale; at true scale the first bar is invisible"})

# 11. The loop
sc("So here's the loop, one more time.",
   chapter={"n": 11, "title": "The loop", "year": "1972-2026"}, cam="world", pins=["london", "israel", "ftx", "nvidia"], year=2026)
sc("A salesman spots an inflection point: chips. He sells Apple too early. His firm learns to hold on: Cisco, Google, Airbnb, WhatsApp. It goes global, then gets burned and shrinks back. And now, fifty years in, it's making the biggest bet in its history on the next inflection point: artificial intelligence.",
   cam="bayw", pins=BAY_ALL + ["dropbox", "xai", "anthropic"], labels=False,
   panel={"type": "list", "kicker": "THE LOOP", "items": ["Chips", "Apple, sold early", "Cisco", "Google", "Airbnb", "WhatsApp", "Going global", "Burned", "AI"]})
sc("From a three-million-dollar fund in 1972 to about fifty-six billion dollars in assets by 2025.",
   panel={"type": "bars", "title": "SEQUOIA, THEN AND NOW", "bars": [{"label": "First fund, 1972", "value": 3, "display": "$3M", "dim": True}, {"label": "Assets, 2025", "value": 56000, "display": "~$56B"}]})
sc("Sequoia's history says two things at once. The best firms don't just pick winners. They catch every wave. And every wave they catch nearly breaks them first.",
   cam="space")
sc("So is the AI bet Sequoia's next Google, or its next FTX?",
   dim=0.5, panel={"type": "card", "big": "The next Google, or the next FTX?", "center": True})
sc("Tell me in the comments. And if you want the deals that are shaping the next fifty years, mapped every day, that's what this channel is for.",
   dim=0.85, panel={"type": "brand", "next": "The entire history of Y Combinator", "center": True})

ep = {
    "id": "longform-sequoia",
    "format": "longform",
    "title": "The Entire History of Sequoia Capital",
    "home": {"name": "Sequoia", "city": MP},
    "pins": pins,
    "cams": cams,
    "years": [1972, 2026],
    "scenes": S,
}
out = Path(__file__).with_name("sequoia.json")
out.write_text(json.dumps(ep, indent=1, ensure_ascii=False))
words = sum(len(s["narration"].split()) for s in S)
print(f"{len(S)} scenes, {words} words, ~{words/150:.1f} min at 150 wpm -> {out}")
