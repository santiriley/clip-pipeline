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
    "paypal": {"name": "X.com / PayPal", "city": city("Palo Alto", 37.4419, -122.1430)},
    "webvan": {"name": "Webvan", "city": city("Foster City", 37.5585, -122.2711)},
    "instagram": {"name": "Instagram", "city": SF},
    "zoom": {"name": "Zoom", "city": city("San Jose", 37.3382, -121.8863)},
    "uber": {"name": "Uber", "city": SF},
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
sc("Sequoia's real skill was never picking one company. It was catching every platform shift, chips, then computers, then networks, then the internet, then phones, now AI, and surviving its own mistakes in between.",
   labels=False, panel={"type": "list", "kicker": "EVERY PLATFORM SHIFT", "items": ["Chips", "Computers", "Networks", "The internet", "Phones", "AI"]})
sc("That's the loop. Spot the inflection point. Back the team. Nearly blow it. Do it again.",
   labels=False, panel={"type": "list", "kicker": "THE LOOP", "items": ["Spot the inflection point", "Back the team", "Nearly blow it", "Do it again"]})
sc("So how did one salesman's three-million-dollar fund end up steering the last fifty years of technology? And why, in November 2026, did it start tearing down half of what it had built? Let's go back to the beginning.",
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
sc("The firm that would become the most famous name in venture capital started its legend by selling too early.",
   dim=0.4)
sc("The lesson stuck. Sequoia's later history is a story of holding on longer, of staying with companies well past the point where a normal fund would have cashed out. Decades later, it would rebuild its entire fund structure around that one idea.",
   panel={"type": "card", "kicker": "THE LESSON", "big": "Hold on longer.", "small": "Decades later, it would rebuild its funds around this."})
sc("But first, the internet needed pipes.", cam="bayw")

# 3. Packets at light speed
sc("In the mid-eighties, a husband and wife who ran computer systems at Stanford, Len Bosack and Sandy Lerner, figured out how to connect very different networks together. They started a company in their home in Atherton. It was called Cisco.",
   chapter={"n": 3, "title": "Packets at light speed", "year": "1987"}, year=1984, cam="bay", pins=["atari", "apple", "cisco"],
   panel={"type": "duo", "kicker": "CISCO FOUNDERS", "items": [{"name": "Len Bosack", "role": "Stanford computer systems"}, {"name": "Sandy Lerner", "role": "Stanford computer systems"}]})
sc("That's the shortest arc on this map. It's a few minutes from Sand Hill Road.")
sc("Cisco had been turned down by dozens of investors. Valentine said yes. In 1987, Sequoia put in about two million dollars, and Valentine joined the board. He described the product in the simplest possible terms: it routed a packet of data, quote, at light speed to the right destination.",
   year=1987, panel={"type": "card", "kicker": "1987 · ~$2M FROM SEQUOIA", "big": "\"At light speed to the right destination.\"", "small": "Don Valentine on what Cisco did"})
sc("But Valentine's money came with Valentine's rules. Almost right away, he brought in a professional chief executive, John Morgridge, who had run a laptop company called GRiD.",
   panel={"type": "duo", "kicker": "NEW CEO", "items": [{"name": "John Morgridge", "role": "Brought in by Valentine. Formerly ran GRiD."}]})
sc("The founders and the new boss did not get along. When Lerner first met Morgridge, she reportedly told him: I hear that you're everything that's wrong with Cisco.",
   panel={"type": "card", "big": "\"I hear that you're everything that's wrong with Cisco.\"", "small": "Sandy Lerner to John Morgridge, as reported"})
sc("On February 16, 1990, Cisco went public, valued at about two hundred twenty-four million dollars. That same year, the board sided with Morgridge. Lerner was pushed out, and Bosack quit with her. The couple sold their stake for about one hundred seventy million dollars and walked away.",
   year=1990, panel={"type": "card", "kicker": "FEB 16, 1990 · IPO AT ~$224M", "big": "The founders are out.", "small": "Lerner pushed out, Bosack quits. They sell their stake for about $170M."})
sc("Ten years later, in 2000, Cisco became the first company in the world worth five hundred billion dollars. The plumbing of the internet had become the most valuable company on the planet, and the people who invented it were long gone.",
   year=2000, panel={"type": "bars", "title": "CISCO MARKET VALUE", "bars": [{"label": "IPO, 1990", "value": 0.224, "display": "~$224M", "dim": True}, {"label": "2000", "value": 500, "display": "$500B"}], "note": "Square-root scale"})
sc("This is the uncomfortable side of the loop. Back the team, yes. But at Sequoia, backing the team never meant backing it forever.",
   dim=0.4)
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
sc("Moritz soon found himself in the middle of one of the strangest fights in Silicon Valley. Sequoia had made the first investment in X.com, an online bank started by a young Elon Musk, and Moritz sat on its board. Down the street, a rival called Confinity had a payments product called PayPal.",
   year=1999, pins=["cisco", "oracle", "nvidia", "paypal"],
   panel={"type": "card", "kicker": "1999", "big": "X.com vs. Confinity", "small": "Sequoia made the first investment in X.com. Moritz took the board seat."})
sc("The two companies were burning cash fighting each other. In early 2000, they merged, fifty-fifty. A few months later, in August, while Musk was away on his honeymoon, the board removed him as CEO.",
   year=2000, panel={"type": "card", "kicker": "2000", "big": "X.com + Confinity = PayPal", "small": "A 50-50 merger. By August, the board had removed Musk as CEO."})
sc("In 2002, eBay bought PayPal for one and a half billion dollars. And the people who left PayPal went on to start or fund Tesla, YouTube, LinkedIn and Yelp. Keep the YouTube one in mind.",
   year=2002, panel={"type": "counter", "from": 0, "to": 1.5, "prefix": "$", "suffix": "B", "decimals": 1, "label": "eBay buys PayPal, 2002"})
sc("Back in 1999, Sequoia had also done something few Silicon Valley firms were doing yet: it set up a dedicated fund for Israel. The map was starting to grow. And the next pin would change the firm for good.",
   year=1999, cam="israel", pins=["israel"])

# 5. The search engine
sc("Also in 1999, two Stanford students were running a search engine that ranked web pages by how many other pages linked to them.",
   chapter={"n": 5, "title": "The search engine", "year": "1999"}, cam="bay", pins=["cisco", "oracle", "nvidia", "paypal", "google"])
sc("Sequoia co-led its Series B, alongside Kleiner Perkins. Sequoia's check: twelve and a half million dollars.",
   panel={"type": "counter", "from": 0, "to": 12.5, "prefix": "$", "suffix": "M", "decimals": 1, "label": "Google, 1999, co-led with Kleiner Perkins"})
sc("When Google went public in 2004, that stake was worth about four point three billion dollars. Roughly three hundred times the money.",
   year=2004, panel={"type": "bars", "title": "GOOGLE: IN VS. OUT", "bars": [{"label": "Invested, 1999", "value": 12.5, "display": "$12.5M", "dim": True}, {"label": "Worth at IPO, 2004", "value": 4300, "display": "$4.3B"}], "note": "Square-root scale"})
sc("Twenty-five years after selling Apple too early, Sequoia had held on to Google all the way to the public market.",
   panel={"type": "bars", "title": "SELL EARLY VS. HOLD", "bars": [{"label": "Apple, sold 1979", "value": 6, "display": "~$6M", "dim": True}, {"label": "Google, held to 2004", "value": 4300, "display": "~$4.3B"}]})
sc("The loop had come back around: a new inflection point, the web, and this time Sequoia stayed in.")
sc("But between that check and that IPO, the whole industry nearly went off a cliff.", year=2000, dim=0.5)
sc("Quick one: if this story is keeping you here, subscribing is how the next one gets made. Now, the crash.", dim=0.6)

# 6. The crash
sc("In the late nineties, every startup with a website looked like the next Google. One of the boldest was Webvan, an online grocery store founded in 1996 by Louis Borders, who had co-founded the Borders bookstore chain.",
   chapter={"n": 6, "title": "The crash", "year": "2000-2001"}, year=1996, pins=["google", "webvan"], dim=0.2)
sc("In 1997, Sequoia and Benchmark each put in three and a half million dollars. Sequoia later added fifty million more. In total, venture investors put in over three hundred ninety-six million dollars.",
   year=1997, dim=0.2, panel={"type": "bars", "title": "WEBVAN FUNDING", "bars": [{"label": "Sequoia, Series A 1997", "value": 3.5, "display": "$3.5M", "dim": True}, {"label": "Sequoia, later", "value": 50, "display": "$50M", "dim": True}, {"label": "All venture investors", "value": 396, "display": "$396M+"}]})
sc("In November 1999, Webvan went public. The market valued a grocery delivery company that had barely started delivering at more than four point eight billion dollars.",
   year=1999, dim=0.2, panel={"type": "counter", "from": 0, "to": 4.8, "prefix": "$", "suffix": "B", "decimals": 1, "label": "Webvan at its IPO, November 1999"})
sc("Then the bubble popped. Webvan was building giant warehouses faster than customers showed up. In 2001, it shut down. About two thousand people lost their jobs.",
   year=2001, dim=0.4, panel={"type": "counter", "from": 4.8, "to": 0, "prefix": "$", "suffix": "B", "decimals": 1, "label": "Shut down, 2001. About 2,000 jobs gone."})
sc("Webvan became the textbook case of the dot-com crash. Too much money, too early, building too big before the customers were there.",
   dim=0.4, cut=["webvan"])
sc("And this is the part of the loop most histories skip. Sequoia didn't only catch waves. Sometimes the wave caught it. It survived the crash because its winners, Google and PayPal and Cisco, were bigger than its losers. That's how venture math works: one Google pays for a lot of Webvans.",
   pins=["cisco", "paypal", "google"],
   panel={"type": "card", "kicker": "VENTURE MATH", "big": "One Google pays for a lot of Webvans.", "small": "Winners bigger than the losers: Google, PayPal, Cisco."})
sc("Years later, when grocery delivery came back as Instacart, Sequoia invested again. Moritz had to answer the obvious question in public. Instacart, he said, was not Webvan two point oh. But by then, Sequoia had stopped thinking about one road. It was thinking about the whole map.",
   year=2013, panel={"type": "card", "kicker": "2013", "big": "\"Instacart is not Webvan 2.0\"", "small": "Michael Moritz"})

# 7. Going global
sc("By the mid-2000s, the most exciting growth in the world wasn't only in California.",
   chapter={"n": 7, "title": "Going global", "year": "2005"}, year=2005, cam="world", pins=["israel"])
sc("In 2005, Sequoia launched Sequoia Capital China, led by Neil Shen.",
   cam="asia", pins=["israel", "china"])
sc("In 2006, India.", year=2006, pins=["israel", "china", "india"])
sc("For the next fifteen years, this was the model: one brand, several partnerships around the world, each run locally. Over time, Sequoia's China and India arms grew into some of the most active investors in their markets. By 2019, Sequoia was the most active venture fund in India.",
   year=2019, panel={"type": "card", "kicker": "THE MODEL", "big": "One brand, local partnerships.", "small": "By 2019 Sequoia was India's most active venture fund."})
sc("It looked like a global empire. Keep an eye on those arcs.", year=2019)

# 8. The internet's second act
sc("Back home, the web was turning into something new: video, sharing, phones.",
   chapter={"n": 8, "title": "The internet's second act", "year": "2005-2007"}, year=2005, cam="bay", pins=["google"])
sc("Remember the PayPal alumni? Three of them started a tiny video site called YouTube. In 2005, Sequoia put in three and a half million dollars, and later more, about eleven and a half million in total. The partner on the deal was another PayPal veteran, Roelof Botha. A year later, Google bought YouTube for one point six five billion dollars in stock. Sequoia's share was estimated at around four hundred eighty million dollars. Roughly forty times its money, in about a year.",
   pins=["google", "youtube"], year=2006,
   panel={"type": "counter", "from": 11.5, "to": 480, "prefix": "$", "suffix": "M", "label": "YouTube: $11.5M in, ~$480M out, 2006"})
sc("It backed a cloud storage company called Dropbox with a one point two million dollar seed check. When Dropbox went public, that stake was worth about two billion dollars.",
   pins=["google", "youtube", "dropbox"], year=2007,
   panel={"type": "counter", "from": 1.2, "to": 2000, "prefix": "$", "suffix": "M", "label": "Dropbox: $1.2M seed, ~$2B at IPO"})
sc("Then, in the fall of 2008, the floor fell out of the economy.", year=2008, dim=0.5)

# 9. R.I.P. Good Times
sc("On October 9, 2008, Sequoia called the founders and CEOs of its companies to Menlo Park. Not their deputies. The CEOs themselves. About sixty people showed up.",
   chapter={"n": 9, "title": "R.I.P. Good Times", "year": "2008"}, year=2008, pins=[], dim=0.3,
   panel={"type": "card", "kicker": "OCTOBER 9, 2008 · MENLO PARK", "big": "CEOs only. About 60 in the room."})
sc("The partners walked them through a presentation that would become famous. Its title slide said R.I.P. Good Times. The message was blunt: the downturn would be long, money would dry up, and companies should cut costs and get to profit before they ran out of cash.",
   dim=0.85, panel={"type": "card", "kicker": "THE DECK", "big": "R.I.P. GOOD TIMES", "small": "Cut costs. Get to profit. Don't run out of cash.", "center": True})
sc("The deck leaked within days. Some people called it alarmist. Roelof Botha said later it was no mistake: many companies cut early, and some that could have died from bad timing survived.",
   dim=0.3, panel={"type": "card", "kicker": "ROELOF BOTHA, LATER", "big": "\"No mistake.\"", "small": "Companies that cut early survived the bad timing."})
sc("And here's the twist. Six months after telling everyone to brace for the worst, in April 2009, in the middle of the financial crisis, Sequoia put about five hundred eighty-five thousand dollars into a company renting air mattresses on strangers' floors. That's about one cent a share. Airbnb.",
   year=2009, pins=["airbnb"],
   panel={"type": "card", "kicker": "APRIL 2009", "big": "~$585K at about 1¢ a share", "small": "Airbnb's seed, six months after R.I.P. Good Times."})
sc("Sequoia kept investing round after round, about two hundred eighty million dollars in total. When Airbnb went public in December 2020, Sequoia's stake was worth close to twelve billion dollars.",
   panel={"type": "bars", "title": "AIRBNB", "bars": [{"label": "Invested over the years", "value": 280, "display": "~$280M", "dim": True}, {"label": "Worth at IPO, Dec 2020", "value": 12000, "display": "~$12B"}]})
sc("Warn everyone to be careful. Then make the boldest bet of the downturn. That's the loop in one year.")
sc("Around the same time, Sequoia started a quiet experiment called Scouts. It gave founders and operators small checks to invest in startups on its behalf, and a share of the profits. The scouts could see deals before the partners did.",
   panel={"type": "card", "kicker": "~2009", "big": "Sequoia Scouts", "small": "Founders and operators with small checks to invest on Sequoia's behalf."})
sc("One early scout was a young founder named Sam Altman. His scout check went into two Irish brothers building a payments company in San Francisco. It was called Stripe. That check alone was later reported to be worth about twenty-five million dollars. Another scout, Jason Calacanis, brought in Uber with a two-word memo: cabs suck.",
   pins=["airbnb", "stripe", "uber"],
   panel={"type": "duo", "kicker": "WHAT THE SCOUTS FOUND", "items": [{"name": "Stripe", "role": "Sam Altman's scout check, later ~$25M"}, {"name": "Uber", "role": "Jason Calacanis: \"Cabs suck.\""}]})

# 10. The phone in your pocket
sc("By 2010, the next inflection point was obvious. Everyone had a computer in their pocket.",
   chapter={"n": 10, "title": "The phone in your pocket", "year": "2012-2014"}, year=2010, pins=["airbnb", "stripe"])
sc("In April 2012, Sequoia led a fifty-million-dollar round in a photo app called Instagram, at a five-hundred-million-dollar valuation. The money was wired on a Thursday. Days later, Facebook announced it was buying Instagram for one billion dollars. Sequoia doubled its money before the ink was dry.",
   year=2012, pins=["airbnb", "stripe", "instagram"],
   panel={"type": "bars", "title": "INSTAGRAM, APRIL 2012", "bars": [{"label": "Sequoia-led round valuation", "value": 500, "display": "$500M", "dim": True}, {"label": "Facebook's price, days later", "value": 1000, "display": "$1B"}]})
sc("And then there was WhatsApp. Sequoia led its Series A, and over the years invested about sixty million dollars. In 2014, Facebook bought WhatsApp for nineteen billion dollars. Sequoia's stake was worth about three billion, roughly fifty times its money, from a single company.",
   year=2014, pins=["airbnb", "stripe", "instagram", "whatsapp"],
   panel={"type": "counter", "from": 60, "to": 3000, "prefix": "$", "suffix": "M", "label": "WhatsApp: ~$60M in, ~$3B out, 2014"})
sc("Look at the pattern. Small checks, early. Then a lot of patience. The lesson from Apple, applied again and again.",
   panel={"type": "bars", "title": "WHAT THE STAKE WAS WORTH", "bars": [{"label": "YouTube (2006)", "value": 480, "display": "~$480M"}, {"label": "Dropbox (IPO)", "value": 2000, "display": "~$2B"}, {"label": "WhatsApp (2014)", "value": 3000, "display": "~$3B"}, {"label": "Airbnb (IPO)", "value": 12000, "display": "~$12B"}]})
sc("In the middle of that run, in May 2012, Michael Moritz stepped back from running the firm, citing an illness. He stayed involved for another decade, and Leone carried on as the senior steward. And the next decade would test the oldest rule in venture: the clock.",
   year=2012, panel={"type": "card", "kicker": "MAY 2012", "big": "Moritz steps back.", "small": "Doug Leone carries on as senior steward."})

# 11. Breaking the clock
sc("On March 5, 2020, Sequoia sent another warning, this one titled \"Coronavirus: The Black Swan of 2020.\" Question every assumption, it told founders. Check your cash. It might take several quarters before the virus was contained.",
   chapter={"n": 11, "title": "Breaking the clock", "year": "2020-2022"}, year=2020, pins=[], dim=0.3,
   panel={"type": "card", "kicker": "MARCH 5, 2020", "big": "\"The Black Swan of 2020\"", "small": "Question every assumption. Check your cash."})
sc("The irony came fast. In 2017, Sequoia had put about one hundred million dollars into a video calling company called Zoom. Within weeks of the Black Swan memo, the whole world was on Zoom. By March 2020, Sequoia had taken home about two point three billion dollars from it, roughly twenty-two times its money.",
   pins=["zoom"], panel={"type": "bars", "title": "ZOOM", "bars": [{"label": "Invested, mostly 2017", "value": 100, "display": "~$100M", "dim": True}, {"label": "Taken home by March 2020", "value": 2300, "display": "~$2.3B"}]})
sc("The memo was right that it would take a long time. It was wrong about what would happen to startups. Instead of drying up, money flooded in.")
sc("Which brings us back to Apple in 1979. Venture funds are built on a clock. Investors give a fund money, and roughly ten years later the fund is supposed to return it. That clock forces firms to sell. Sometimes at exactly the wrong moment.",
   cam="usa", pins=[], panel={"type": "card", "kicker": "THE OLD CLOCK", "big": "10 years, then sell.", "small": "A normal venture fund has to return its money on a timer."})
sc("In October 2021, Sequoia announced it was breaking the clock in the US and Europe. A new structure, the Sequoia Capital Fund, would be evergreen: no ten-year cycle, and returns get recycled back in. The idea was to hold great companies for decades, even after they go public.",
   year=2021, panel={"type": "card", "kicker": "OCTOBER 2021", "big": "Evergreen.", "small": "The Sequoia Capital Fund: no ten-year cycle, returns recycled back in."})
sc("By early 2023, that fund held thirteen point six billion dollars.",
   panel={"type": "counter", "from": 0, "to": 13.6, "prefix": "$", "suffix": "B", "decimals": 1, "label": "Sequoia Capital Fund, early 2023"})
sc("In April 2022, Doug Leone stepped aside as senior steward. Roelof Botha, the partner who had backed YouTube, became the head of the whole firm.",
   year=2022, panel={"type": "duo", "kicker": "APRIL 2022", "items": [{"name": "Doug Leone", "role": "Steps aside as senior steward"}, {"name": "Roelof Botha", "role": "Becomes head of the firm"}]})
sc("Around the same time, Sequoia leaned into the hottest market of the moment. In February 2022 it raised a six-hundred-million-dollar crypto fund.",
   panel={"type": "card", "kicker": "FEBRUARY 2022", "big": "$600M crypto fund"})
sc("You can probably guess where this goes.")

# 12. The bad year
sc("Sequoia had invested in FTX, the crypto exchange run by Sam Bankman-Fried. The firm had even published a glowing profile of him on its own website.",
   chapter={"n": 12, "title": "The bad year", "year": "2022-2023"}, year=2022, cam="atl", pins=["ftx"])
sc("In November 2022, FTX collapsed. Sequoia wrote its investment, about two hundred fourteen million dollars, down to zero, and took the profile down.",
   dim=0.3, panel={"type": "counter", "from": 214, "to": 0, "prefix": "$", "suffix": "M", "label": "FTX, written down in November 2022"})
sc("Then came the map.", cam="world", pins=["london", "israel", "china", "india"], year=2023)
sc("In June 2023, Sequoia announced it would split into three separate firms. The China business became HongShan, still led by Neil Shen. India and Southeast Asia became Peak XV Partners. Only the US and Europe business kept the name Sequoia.",
   cut=["china", "india"],
   panel={"type": "list", "kicker": "JUNE 2023 · ONE FIRM BECOMES THREE", "items": ["HongShan (China)", "Peak XV (India + SE Asia)", "Sequoia (US + Europe)"]})
sc("The global empire from chapter seven was now three companies. In October 2023, a US House committee opened a probe into its China investments.",
   pins=["london", "israel"])
sc("The firm that had survived the dot-com crash had now lost a crypto bet in public and given up most of its map. But the next wave was already starting.",
   cam="atl", dim=0.3)

# 13. The AI bet
sc("In November 2025, Roelof Botha stepped aside. Two longtime partners, Alfred Lin and Pat Grady, took over as the firm's new stewards.",
   chapter={"n": 13, "title": "The AI bet", "year": "2025-2026"}, year=2025, cam="usa", pins=[],
   panel={"type": "duo", "kicker": "NOVEMBER 2025 · NEW STEWARDS", "items": [{"name": "Alfred Lin", "role": "Longtime partner"}, {"name": "Pat Grady", "role": "Longtime partner"}]})
sc("Sequoia had already backed OpenAI. It had backed Elon Musk's xAI, a quarter century after its partner had sat on the board that removed Musk at PayPal. And in January 2026, it was reported to be joining a round in Anthropic, the company behind Claude, at a three-hundred-fifty-billion-dollar valuation. Backing three rival AI labs at once is not how venture capital usually works.",
   year=2026, cam="bay", pins=["openai", "xai", "anthropic"])
sc("In April 2026, Sequoia raised about seven billion dollars for its late-stage expansion fund, nearly double its previous one, aimed squarely at AI.",
   panel={"type": "counter", "from": 0, "to": 7, "prefix": "$", "suffix": "B", "label": "Expansion fund, April 2026, aimed at AI"})
sc("And remember that graphics chip company from 1993? The one thirty days from going out of business?",
   pins=["openai", "xai", "anthropic", "nvidia"], year=1997)
sc("On October 29, 2025, Nvidia became the first company in history worth five trillion dollars. The chips Sequoia backed with twenty million dollars between several investors now power almost every AI model on Earth.",
   year=2025, panel={"type": "bars", "title": "NVIDIA", "bars": [{"label": "Raised from Sequoia and others, 1993", "value": 0.02, "display": "$20M", "dim": True}, {"label": "Market value, Oct 29, 2025", "value": 5000, "display": "$5 trillion"}], "note": "Square-root scale; at true scale the first bar is invisible"})

# 14. The rewind
sc("Which brings us to last month.",
   chapter={"n": 14, "title": "The rewind", "year": "November 2026"}, year=2026, cam="atl", pins=["london"])
sc("On November 4, 2026, Sequoia posted a memo on X. It said the firm had raised about ten billion dollars in new funds. And then it started taking things apart.",
   panel={"type": "counter", "from": 0, "to": 10, "prefix": "~$", "suffix": "B", "label": "New funds, announced Nov 4, 2026"})
sc("It closed its London office, which had opened only in 2020. \"We simply don't see the need for a local presence,\" the memo said.",
   cut=["london"], panel={"type": "card", "kicker": "LONDON · OPENED 2020", "big": "Closed.", "small": "\"We simply don't see the need for a local presence.\""})
sc("It shut down Arc, its accelerator for first-time founders. It shut down Scouts, the program that had found Stripe and Uber.",
   pins=[], panel={"type": "list", "kicker": "SHUT DOWN", "items": ["Arc", "Scouts", "The London office"]})
sc("It merged its early-stage and growth teams into one. And it scrapped its Monday partner meeting.",
   panel={"type": "list", "kicker": "MERGED AND SCRAPPED", "items": ["Early + Growth: one team", "No Monday partner meeting"]})
sc("The firm is now run by seven general partners, betting on fewer companies with more conviction. In its own words: it is scary to break something that's already working just fine.",
   panel={"type": "card", "kicker": "SEVEN GENERAL PARTNERS", "big": "Fewer, bigger bets.", "small": "\"It is scary to break something that's already working just fine.\""})
sc("Look at the map now. Fifty years after one salesman started a fund on Sand Hill Road, Sequoia is back to one office, on one road, making a small number of very big bets. Just like Valentine did.",
   cam="bay")

# 15. The loop
sc("Fifty years ago, Sequoia sold Apple for six million dollars and called it a great trade. So here's the loop, one more time.",
   chapter={"n": 15, "title": "The loop", "year": "1972-2026"}, cam="bayw", pins=BAY_ALL + ["dropbox", "xai", "anthropic"], labels=False,
   panel={"type": "counter", "from": 0, "to": 150000, "prefix": "$", "label": "Apple, 1978. Sold for ~$6M in 1979."})
sc("A salesman spots an inflection point: chips. He sells Apple too early. He backs Cisco, and pushes out its founders. His successors bet on the web, get crushed in the crash, and come back with Google. They write the most famous doom deck in tech history, then seed Airbnb six months later. They go global, get burned, and shrink back. And now, fifty years in, they're making the biggest bet in the firm's history on the next inflection point: artificial intelligence.",
   labels=False, panel={"type": "list", "kicker": "THE LOOP", "items": ["Chips", "Apple, sold early", "Cisco", "Founders out", "The crash", "Google", "R.I.P. Good Times", "Airbnb", "Going global", "Burned", "AI"]})
sc("From a three-million-dollar fund in 1972 to about fifty-six billion dollars in assets by 2025.",
   labels=False, panel={"type": "bars", "title": "SEQUOIA, THEN AND NOW", "bars": [{"label": "First fund, 1972", "value": 3, "display": "$3M", "dim": True}, {"label": "Assets, 2025", "value": 56000, "display": "~$56B"}]})
sc("Sequoia's history says two things at once. The best firms don't just pick winners. They catch every wave. And every wave they catch nearly breaks them first.",
   cam="space", labels=False)
sc("So is the AI bet Sequoia's next Google, or its next Webvan?",
   dim=0.5, panel={"type": "card", "big": "The next Google, or the next Webvan?", "center": True})
sc("Tell me in the comments. And for the deals shaping the next fifty years, mapped every day, subscribe.",
   dim=0.85, panel={"type": "brand", "next": "The entire history of Y Combinator", "center": True})


# ---- Motion pass (Santi, Dec 8): something new on screen every 4-8 s. Beats start when the voice says `at`.
def photo(wiki, caption=None, pan="in"):
    return {"type": "photo", "wiki": wiki, "caption": caption, "pan": pan}

def headline(date, text, mark=None, deck=None):
    return {"type": "headline", "outlet": "THE HEADLINES", "date": date, "headline": text, "mark": mark, "deck": deck}

def illo(scene, caption=None, **props):
    return {"type": "illo", "scene": scene, "caption": caption, "props": props}

def quote(text, who, person=None):
    return {"type": "quote", "text": text, "who": who, "person": person}

BEATS = {
    "Look at this map. That pin is Menlo Park": [
        {"at": "Sand", "panel": photo("Sand Hill Road", "Sand Hill Road, Menlo Park", "right")},
        {"at": "Sequoia", "panel": {"type": "card", "kicker": "FOR FIFTY YEARS", "big": "Sequoia Capital"}}],
    "Sequoia's real skill was never picking": [
        {"at": "chips,", "panel": photo("Integrated circuit", "Chips", "in")}],
    "He sold chips in the early semiconductor": [
        {"at": "Fairchild", "panel": photo("Fairchild Semiconductor", "Fairchild Semiconductor", "left")}],
    "Selling chips taught him something": [
        {"at": "He", "people": ["valentine"]}],
    "In 1972 he started his own firm": [
        {"at": "In", "panel": illo("office1972", "Sand Hill Road, 1972")},
        {"at": "giant", "panel": photo("Sequoiadendron giganteum", "The giant sequoia", "in")},
        {"at": "Sequoia.", "panel": {"type": "card", "kicker": "1972", "big": "Sequoia Capital", "small": "Named for California's giant trees."}}],
    "The money mostly came from institutions": [
        {"at": "Even", "panel": {"type": "list", "kicker": "WHO SEQUOIA INVESTS FOR", "items": ["Nonprofits", "Schools", "Ford Foundation", "Boston Children's Hospital"]}}],
    "His first big bet, in 1975": [
        {"at": "Atari.", "panel": photo("Atari 2600", "Atari", "in")}],
    "Atari was chaotic and wildly creative": [
        {"at": "Steve", "people": ["jobs"]}],
    "Jobs and Steve Wozniak were building": [
        {"at": "garage.", "panel": illo("garage", "A garage in Los Altos, 1976")},
        {"at": "But", "panel": {"type": "counter", "from": 0, "to": 150000, "prefix": "$", "label": "Sequoia into Apple, 1978"}}],
    "On paper it was a forty-times return": [
        {"at": "Apple", "panel": photo("Apple I", "The Apple I, 1976", "in")},
        {"at": "kept", "panel": photo("Apple II", "The Apple II", "left")}],
    "In the mid-eighties, a husband and wife": [
        {"at": "Stanford,", "panel": photo("Stanford University", "Stanford University", "right")},
        {"at": "Cisco.", "panel": photo("Router (computing)", "A network router", "in")}],
    "Cisco had been turned down by dozens": [
        {"at": "Valentine", "people": ["valentine"]},
        {"at": "at", "panel": quote("It routed a packet of data at light speed to the right destination.", "Don Valentine on Cisco", "valentine")}],
    "The founders and the new boss did not get along": [
        {"at": "I", "panel": quote("I hear that you're everything that's wrong with Cisco.", "Sandy Lerner, as reported", "lerner")}],
    "On February 16, 1990, Cisco went public": [
        {"at": "Cisco", "panel": illo("ipo", "Cisco goes public, 1990", ticker="CSCO   ·   IPO DAY   ·   FEB 16, 1990   ·   ")},
        {"at": "That", "panel": {"type": "card", "kicker": "FEB 16, 1990 · IPO AT ~$224M", "big": "The founders are out.", "small": "Lerner pushed out, Bosack quits. They sell their stake for about $170M."}},
        {"at": "Lerner", "people": ["lerner", "bosack"]}],
    "That same decade, Sequoia backed Oracle": [
        {"at": "database", "panel": photo("Oracle Corporation", "Oracle, Redwood Shores", "right")}],
    "And in 1993, three engineers": [
        {"at": "Jensen", "people": ["huang"]},
        {"at": "Sequoia,", "panel": {"type": "card", "kicker": "1993 · NVIDIA", "big": "$20M", "small": "From Sequoia, Sutter Hill Ventures and others. The founders had $40,000 in the bank."}}],
    "It almost didn't make it. By 1997": [
        {"at": "we", "panel": quote("We are thirty days from going out of business.", "Nvidia's unofficial motto")}],
    "In 1996, leadership passed to two partners": [
        {"at": "Doug", "people": ["leone"]},
        {"at": "Michael", "people": ["moritz"]}],
    "Moritz soon found himself": [
        {"at": "Elon", "people": ["musk", "moritz"]},
        {"at": "Down", "panel": {"type": "duo", "kicker": "1999 · RIVALS", "items": [{"name": "X.com", "role": "Elon Musk's online bank. Sequoia's first check."}, {"name": "Confinity", "role": "Made a payments product called PayPal."}]}}],
    "The two companies were burning cash": [
        {"at": "while", "panel": headline("AUGUST 2000", "Board replaces Elon Musk as CEO while he is on his honeymoon", "on his honeymoon")}],
    "In 2002, eBay bought PayPal": [
        {"at": "And", "panel": {"type": "list", "kicker": "THE PAYPAL MAFIA STARTED OR FUNDED", "items": ["Tesla", "YouTube", "LinkedIn", "Yelp"]}}],
    "Back in 1999, Sequoia had also done": [
        {"at": "Israel.", "panel": photo("Tel Aviv", "Tel Aviv", "right")}],
    "Also in 1999, two Stanford students": [
        {"at": "ranked", "panel": illo("serverRoom", "1999")}],
    "When Google went public in 2004": [
        {"at": "Roughly", "panel": {"type": "card", "big": "~300x", "small": "Sequoia's Google stake at the 2004 IPO", "center": True}}],
    "In the late nineties, every startup": [
        {"at": "Webvan,", "panel": photo("Webvan", "Webvan", "in")},
        {"at": "Louis", "people": ["borders"]}],
    "Then the bubble popped. Webvan": [
        {"at": "In", "panel": headline("JULY 2001", "Webvan shuts down; about 2,000 jobs lost", "shuts down")}],
    "Webvan became the textbook case": [
        {"at": "Webvan", "panel": illo("crash", "Webvan, 2001")},
        {"at": "Too", "panel": photo("Dot-com bubble", "The Nasdaq, 1995-2002", "right")}],
    "Years later, when grocery delivery came back": [
        {"at": "Instacart,", "people": ["moritz"]},
        {"at": "was", "panel": quote("Instacart is not Webvan 2.0.", "Michael Moritz, 2013", "moritz")}],
    "By the mid-2000s, the most exciting growth": [
        {"at": "wasn't", "panel": photo("Shanghai", "Shanghai", "right")}],
    "In 2005, Sequoia launched Sequoia Capital China": [
        {"at": "Neil", "people": ["shen"]}],
    "In 2006, India.": [
        {"at": "India.", "panel": photo("Bangalore", "Bangalore", "left")}],
    "Back home, the web was turning into something new": [
        {"at": "phones.", "panel": photo("iPhone (1st generation)", "2007", "in")}],
    "Remember the PayPal alumni?": [
        {"at": "Roelof", "people": ["botha"]},
        {"at": "A", "panel": headline("OCTOBER 2006", "Google buys YouTube for $1.65 billion in stock", "$1.65 billion")}],
    "Then, in the fall of 2008, the floor": [
        {"at": "floor", "panel": photo("Financial crisis of 2007–2008", "Fall 2008", "in")}],
    "On October 9, 2008, Sequoia called the founders": [
        {"at": "About", "panel": illo("boardroom", "Menlo Park, October 9, 2008")}],
    "And this is the part of the loop most histories skip": [
        {"at": "That's", "panel": illo("money", "One Google pays for a lot of Webvans")}],
    "The partners walked them through a presentation": [
        {"at": "The", "panel": {"type": "memo", "from": "Sequoia Capital · October 9, 2008", "title": "R.I.P. Good Times", "lines": ["The downturn will be long", "Money will dry up", "Cut costs now", "Get to profit before the cash runs out"], "mark": 3}}],
    "The deck leaked within days": [
        {"at": "Roelof", "people": ["botha"]}],
    "And here's the twist. Six months after": [
        {"at": "air", "panel": photo("Air mattress", "Air mattresses on strangers' floors", "in")}],
    "One early scout was a young founder named Sam Altman": [
        {"at": "Sam", "people": ["altman"]},
        {"at": "Another", "people": ["calacanis"]},
        {"at": "cabs", "panel": quote("Cabs suck.", "Jason Calacanis's memo on Uber", "calacanis")}],
    "By 2010, the next inflection point was obvious": [
        {"at": "Everyone", "panel": photo("Smartphone", "A computer in every pocket", "in")}],
    "In April 2012, Sequoia led a fifty-million-dollar round": [
        {"at": "Days", "panel": headline("APRIL 9, 2012", "Facebook to buy Instagram for $1 billion", "$1 billion")}],
    "And then there was WhatsApp": [
        {"at": "In", "panel": headline("FEBRUARY 19, 2014", "Facebook to buy WhatsApp for $19 billion", "$19 billion")}],
    "In the middle of that run, in May 2012": [
        {"at": "Michael", "people": ["moritz"]},
        {"at": "Leone", "people": ["leone"]}],
    "On March 5, 2020, Sequoia sent another warning": [
        {"at": "Question", "panel": {"type": "memo", "from": "Sequoia Capital · March 5, 2020", "title": "Coronavirus: The Black Swan of 2020", "lines": ["Question every assumption", "Check your cash", "Containing the virus may take several quarters"], "mark": 1}}],
    "The irony came fast. In 2017": [
        {"at": "Within", "panel": photo("COVID-19 pandemic", "Spring 2020", "in")}],
    "In October 2021, Sequoia announced it was breaking the clock": [
        {"at": "The", "panel": {"type": "card", "kicker": "THE NEW CLOCK", "big": "No clock.", "small": "Hold great companies for decades, even after they go public."}}],
    "In April 2022, Doug Leone stepped aside": [
        {"at": "Doug", "people": ["leone"]},
        {"at": "Roelof", "people": ["botha"]}],
    "Sequoia had invested in FTX": [
        {"at": "Sam", "people": ["sbf"]},
        {"at": "The", "panel": photo("Nassau, Bahamas", "Nassau, Bahamas: FTX's base", "right")}],
    "In June 2023, Sequoia announced it would split": [
        {"at": "split", "panel": illo("split", "June 2023")},
        {"at": "Only", "panel": {"type": "list", "kicker": "JUNE 2023 · ONE FIRM BECOMES THREE", "items": ["HongShan (China)", "Peak XV (India + SE Asia)", "Sequoia (US + Europe)"]}}],
    "The global empire from chapter seven": [
        {"at": "In", "panel": photo("United States Capitol", "A US House committee opens a probe", "in")}],
    "In November 2025, Roelof Botha stepped aside": [
        {"at": "Two", "people": ["lin", "grady"]}],
    "Sequoia had already backed OpenAI": [
        {"at": "Elon", "people": ["musk"]},
        {"at": "And", "panel": headline("JANUARY 2026", "Sequoia to join Anthropic round at a $350 billion valuation", "$350 billion")},
        {"at": "Backing", "panel": {"type": "list", "kicker": "THREE RIVAL LABS", "items": ["OpenAI", "xAI", "Anthropic"]}}],
    "On October 29, 2025, Nvidia became": [
        {"at": "The", "panel": photo("Nvidia", "Nvidia, Santa Clara", "right")}],
    "On November 4, 2026, Sequoia posted a memo": [
        {"at": "And", "panel": {"type": "memo", "from": "Sequoia Capital, on X · November 4, 2026", "title": "The rewind", "lines": ["~$10B in new funds", "London office: closed", "Arc and Scouts: shut down", "Early and growth: one team"], "mark": 0}}],
    "It closed its London office": [
        {"at": "We", "panel": quote("We simply don't see the need for a local presence.", "Sequoia memo, November 2026")}],
    "The firm is now run by seven general partners": [
        {"at": "it", "panel": quote("It is scary to break something that's already working just fine.", "Sequoia, November 2026")}],
    "Look at the map now. Fifty years after": [
        {"at": "Just", "people": ["valentine"]}],
    "A salesman spots an inflection point": [
        {"at": "And", "panel": {"type": "card", "kicker": "THE NEXT INFLECTION POINT", "big": "Artificial intelligence.", "center": True}}],
}
for key, bl in BEATS.items():
    hits = [scn for scn in S if scn["narration"].startswith(key)]
    assert len(hits) == 1, f"beat key matches {len(hits)} scenes: {key}"
    for b in bl:
        assert b["at"].lower().strip(".,") in hits[0]["narration"].lower(), f"'{b['at']}' not in: {key}"
    hits[0]["beats"] = bl

# Logos: each pin's own site (fetched at render time by capmap.longform; pins without one show no logo).
SITES = {"atari": "atari.com", "apple": "apple.com", "cisco": "cisco.com", "oracle": "oracle.com", "nvidia": "nvidia.com",
         "google": "google.com", "youtube": "youtube.com", "dropbox": "dropbox.com", "airbnb": "airbnb.com",
         "whatsapp": "whatsapp.com", "stripe": "stripe.com", "openai": "openai.com", "anthropic": "anthropic.com",
         "xai": "x.ai", "paypal": "paypal.com", "instagram": "instagram.com", "zoom": "zoom.us", "uber": "uber.com"}
for k, site in SITES.items():
    pins[k]["site"] = site

# People: portraits from Wikipedia's lead image, used only when the file is free-licensed on Wikimedia Commons.
PEOPLE = {
    "valentine": ("Don Valentine", "Don_Valentine", r"\bValentine\b"),
    "jobs": ("Steve Jobs", "Steve_Jobs", r"\bJobs\b"),
    "wozniak": ("Steve Wozniak", "Steve_Wozniak", r"\bWozniak\b"),
    "bushnell": ("Nolan Bushnell", "Nolan_Bushnell", r"\bBushnell\b"),
    "bosack": ("Len Bosack", "Leonard_Bosack", r"\bBosack\b"),
    "lerner": ("Sandy Lerner", "Sandy_Lerner", r"\bLerner\b"),
    "morgridge": ("John Morgridge", "John_Morgridge", r"\bMorgridge\b"),
    "huang": ("Jensen Huang", "Jensen_Huang", r"\bJensen Huang\b"),
    "leone": ("Doug Leone", "Doug_Leone", r"\bLeone\b"),
    "moritz": ("Michael Moritz", "Michael_Moritz", r"\bMoritz\b"),
    "musk": ("Elon Musk", "Elon_Musk", r"\bMusk\b"),
    "borders": ("Louis Borders", "Louis_Borders", r"\bLouis Borders\b"),
    "shen": ("Neil Shen", "Neil_Shen", r"\bNeil Shen\b"),
    "botha": ("Roelof Botha", "Roelof_Botha", r"\bBotha\b"),
    "altman": ("Sam Altman", "Sam_Altman", r"\bAltman\b"),
    "calacanis": ("Jason Calacanis", "Jason_Calacanis", r"\bCalacanis\b"),
    "sbf": ("Sam Bankman-Fried", "Sam_Bankman-Fried", r"\bBankman-Fried\b"),
    "lin": ("Alfred Lin", "Alfred_Lin", r"\bAlfred Lin\b"),
    "grady": ("Pat Grady", "Pat_Grady", r"\bPat Grady\b"),
}
import re as _re
ROLES = {"valentine": "Founder, Sequoia Capital", "jobs": "Co-founder, Apple", "wozniak": "Co-founder, Apple",
         "bushnell": "Founder, Atari", "bosack": "Co-founder, Cisco", "lerner": "Co-founder, Cisco",
         "morgridge": "CEO, Cisco", "huang": "Co-founder and CEO, Nvidia", "leone": "Sequoia, senior steward 1996-2022",
         "moritz": "Sequoia partner, ex-Time reporter", "musk": "Founder, X.com", "borders": "Founder, Webvan",
         "shen": "Founder, Sequoia China / HongShan", "botha": "Sequoia partner, steward 2022-2025",
         "altman": "Sequoia scout, later OpenAI CEO", "calacanis": "Sequoia scout", "sbf": "Founder, FTX",
         "lin": "Sequoia steward, 2025-", "grady": "Sequoia steward, 2025-"}
people = {k: {"name": n, "wiki": w, "role": ROLES.get(k)} for k, (n, w, _) in PEOPLE.items()}
for scn in S:
    if (scn.get("panel") or {}).get("center"):
        continue
    hits = [(m.start(), k) for k, (_, _, rx) in PEOPLE.items() if (m := _re.search(rx, scn["narration"]))]
    if hits:
        scn["people"] = [k for _, k in sorted(hits)][:2]

# Music mood per chapter (capmap/score.py): neutral, up, tense.
MOODS = {0: "neutral", 1: "neutral", 2: "neutral", 3: "neutral", 4: "neutral", 5: "up", 6: "tense", 7: "up", 8: "up",
         9: "tense", 10: "up", 11: "neutral", 12: "tense", 13: "up", 14: "tense", 15: "neutral"}
for scn in S:
    if scn.get("chapter"):
        scn["chapter"]["mood"] = MOODS.get(scn["chapter"]["n"], "neutral")

SOURCES = [
 "https://sequoiacap.com/our-history",
 "https://en.wikipedia.org/wiki/Sequoia_Capital",
 "https://en.wikipedia.org/wiki/Don_Valentine",
 "https://thehustle.co/11252020-sequoia",
 "https://articles.sequoiacap.com/cisco-story",
 "https://www.businessinsider.in/cisco-just-turned-30-this-is-the-dramatic-story-of-how-the-founders-were-ousted/articleshow/45499648.cms",
 "https://heritage.cisco.com/1990_ipo/",
 "https://en.wikipedia.org/wiki/Nvidia",
 "https://sequoiacap.com/podcast/crucible-moments-paypal",
 "https://en.wikipedia.org/wiki/Webvan",
 "https://fortune.com/2013/07/22/sequoias-moritz-instacart-is-not-webvan-2-0/",
 "https://techcrunch.com/2006/10/09/sequoia-could-take-480-million-from-googleyoutube-deal",
 "https://blog.youtube/news-and-events/youtube-receives-35m-in-funding-from",
 "https://daltoncaldwell.com/rip-good-times-a-perspective",
 "https://techcrunch.com/2011/05/24/sequoias-roelof-botha-r-i-p-good-times-was-no-mistake-and-yes-they-do-read-their-email",
 "https://www.businessinsider.in/stock-market/news/a-legendary-venture-capital-firm-bought-airbnb-shares-for-1-cent-each-in-2009/articleshow/79683204.cms",
 "https://dealroom.co/news/170262-why-sequoia-ended-scouts-the-2009-programme-that-found-uber-and-stripe/",
 "https://techcrunch.com/2012/04/09/right-before-acquisition-instagram-closed-50m-at-a-500m-valuation-from-sequoia-thrive-greylock-and-benchmark",
 "https://techcrunch.com/?p=960334",
 "https://techcrunch.com/2012/05/21/venture-capitalist-michael-moritz-says-hes-stepping-back-from-sequoia-capital-because-of-illness/",
 "https://sequoiacap.com/article/coronavirus-the-black-swan-of-2020/",
 "https://www.axios.com/2020/12/16/sequoia-capital-letter-coronavirus",
 "https://www.businessinsider.in/stock-market/news/as-zooms-usage-and-stock-have-soared-amid-the-coronavirus-pandemic-two-of-its-biggest-venture-backers-have-locked-in-billion-dollar-gains/articleshow/74837475.cms",
 "https://techcrunch.com/2022/04/04/sequoia-capital-doug-leone-roelof-botha/",
 "https://fortune.com/2022/11/10/ftx-sam-bankman-fried-sequoia-writes-down-214-million-investment-to-zero-venture-capital-crypto",
 "https://www.axios.com/2025/11/04/sequoia-capital-roelof-botha-pat-grady-alfred-lin",
 "https://finviz.com/news/279953/sequoia-capital-to-join-25-billion-anthropic-funding-after-openai-and-xai-report",
 "https://techcrunch.com/2026/04/16/new-leaders-new-fund-sequoia-has-raised-7b-to-expand-its-ai-bets/",
 "https://techcrunch.com/2026/11/04/sequoia-hits-rewind-undoing-20-years-of-expansion/"
]

ep = {
    "id": "longform-sequoia-v3",
    "format": "longform",
    "title": "The Entire History of Sequoia Capital",
    "home": {"name": "Sequoia", "city": MP},
    "pins": pins,
    "cams": cams,
    "years": [1972, 2026],
    "people": people,
    "sources": SOURCES,
    # Packaging from the capmap-youtube-packaging skill review (title 1 + thumbnail 1).
    "youtube": {"title": "How One Firm Funded Apple, Google and OpenAI"},
    "thumb": {"number": "$150,000", "text": "SOLD TOO EARLY", "logo": "apple"},
    "scenes": S,
}
out = Path(__file__).with_name("sequoia.json")
out.write_text(json.dumps(ep, indent=1, ensure_ascii=False))
words = sum(len(s["narration"].split()) for s in S)
print(f"{len(S)} scenes, {words} words, ~{words/150:.1f} min at 150 wpm -> {out}")
