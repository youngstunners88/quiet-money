"""Writes the 2026-12-22 batch (scripts, captions, plan, picture pack) from one source of truth. Run: PYTHONPATH=. python production/d22_build.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAIL = "vertical 9:16 composition, no text, no letters, no numbers, no watermark"
V = []


def video(n, pillar, lane, title, hook, look, caption, description, comment, facts, beats):
    V.append(dict(n=n, pillar=pillar, lane=lane, title=title, hook=hook, look=look, caption=caption,
                  description=description, comment=comment, facts=facts, beats=beats))


def b(say, callout="", visual="", scene=None):
    d = {"say": say, "callout": callout, "visual": visual}
    if scene:
        d["scene"] = scene
    return d


def f(claim, basis):
    return {"claim": claim, "basis": basis}


video(1, "psychology", "flow", "New Year's Eve Has A Business Model. You Don't Have To Join It", "WHO PROFITS TONIGHT?",
      "cinematic night photography, sodium light and cold blue hour, wet streets, film grain, one subject in the center third",
      "What are you doing differently on January first?\n\n#newyear #money #habits #discipline #focus",
      "Alcohol orders rise about 30% on Dec 31 (Circana). Resolution research: Norcross 2002; Oscarsson 2020. Education, not financial or medical advice.",
      "What is the one thing you will start before midnight?",
      [f("Restaurant alcohol orders are typically about 30% higher on Dec 31", "Circana, 2026-12-18"),
       f("At six months, 46% of resolvers were still succeeding vs 4% of similar people with no resolution (self-reported)", "Norcross et al., J Clin Psychol 2002"),
       f("Goals framed as something to do: 58.9% success vs 47.1% for goals to avoid (self-reported, one year)", "Oscarsson et al., PLOS One 2020")],
      [b("Every New Year's Eve, somebody is making money off your worst decision of the year.", "", "a city street at midnight seen from very high up, confetti and fireworks, thousands of tiny people all moving the same direction"),
       b("Restaurants see alcohol orders jump around thirty percent on December thirty first.", "UP ABOUT 30%", "extreme close up of a long row of champagne glasses being filled under hard bar light, only hands and bottle"),
       b("The countdown, the outfits, the drinks packages. It is all sold so that you don't have to think.", "THE SCRIPT", "a velvet rope and a glowing club doorway, a long queue of silhouettes in rain, low angle"),
       b("Then January first arrives. Foggy head, lighter wallet, and the plan you made is already late.", "JANUARY 1ST", "a messy apartment at grey dawn, deflated balloons, an empty bottle on its side, one sneaker, extreme wide"),
       b("Here is the trick. The party sells you the feeling of a new start, without the start.", "FEELING VS START", "a single sparkler burning out in a dark hand, extreme macro, black background"),
       b("Researchers followed people who made a resolution and similar people who did not.", "", "a fork in a snowy path at blue hour, one set of footprints leaving the crowd's trampled route"),
       b("Six months later, forty six percent of the first group were still succeeding. Four percent of the second.", "46% VS 4%", "a lone runner on an empty bridge at dawn, city asleep behind, extreme wide"),
       b("They reported it themselves, so treat it as a guide, not a law. But the gap is huge.", "", "a paper notebook open on a windowsill with frost on the glass, soft morning light"),
       b("A second study found something useful. Goals to start something did better than goals to stop something.", "START, DON'T STOP", "hands lacing up worn boots beside a front door, hard side light"),
       b("So don't just say drink less. Say walk at seven, or save twenty dollars every Friday.", "WALK AT 7", "a kettle steaming in a quiet dark kitchen, a jar with a few coins beside it, single practical lamp"),
       b("Go if you want. Leave when you decided to. Spend what you decided to.", "DECIDE FIRST", "a person in a coat walking away from a glowing party window into a quiet snowy street, seen from behind"),
       b("The herd wakes up on January first. You can already be moving. Follow for the money rules nobody taught you.", "", "sunrise over rooftops, one lit window, one small silhouette at it, wide shot")])

video(2, "myth", "code-explainer", "Bitcoin Since 2009: Up Over Time, Brutal In Between", "UP OVER TIME. NOT IN A LINE.",
      "explainer",
      "Which drawdown would have shaken you out?\n\n#bitcoin #charts #technicalanalysis #money #investing",
      "Price history from CoinGecko (00:00 UTC snapshots), checked 22 December 2026. Past prices do not predict future prices. This is not financial advice.",
      "Did you know it had fallen this far before?",
      [f("About $210 on 15 Jan 2015; $19,424 on 17 Dec 2017; $3,216 on 16 Dec 2018", "CoinGecko history"),
       f("$67,539 on 9 Nov 2021; $15,794 on 22 Nov 2022; $124,740 on 7 Oct 2025; about $45,700 on 22 Dec 2026", "CoinGecko history and markets"),
       f("2017->2018 fall about 83%, 2021->2022 about 77%, 2025->Dec 2026 about 63% (from those snapshots)", "arithmetic")],
      [b("Bitcoin has been declared finished again and again. Here is what the chart actually shows. This is not financial advice.", "", "title on navy grid", {"type": "phrase", "lines": ["BITCOIN", "THE CHART"], "hl": ["CHART"]}),
       b("Early in twenty fifteen, one coin cost about two hundred and ten dollars.", "$210", "", {"type": "stat", "value": "$210", "label": "JAN 2015", "word": "two"}),
       b("By late twenty seventeen it was about nineteen thousand. A year later, about three thousand.", "", "", {"type": "bars", "items": [{"label": "DEC 2017", "value": 19424, "text": "$19.4K", "word": "nineteen"}, {"label": "DEC 2018", "value": 3216, "text": "$3.2K", "word": "three"}]}),
       b("That is a fall of more than eighty percent.", "DOWN 83%", "", {"type": "ring", "percent": 83, "text": "-83%", "label": "2017 TO 2018", "word": "eighty"}),
       b("Twenty twenty one, about sixty seven thousand. Twenty twenty two, about sixteen thousand.", "", "", {"type": "bars", "items": [{"label": "NOV 2021", "value": 67539, "text": "$67.5K", "word": "sixty"}, {"label": "NOV 2022", "value": 15794, "text": "$15.8K", "word": "sixteen"}]}),
       b("October twenty twenty five, about one hundred twenty five thousand. Today, about forty six thousand.", "", "", {"type": "bars", "items": [{"label": "OCT 2025", "value": 124740, "text": "$125K", "word": "twenty"}, {"label": "DEC 2026", "value": 45725, "text": "$46K", "word": "forty"}]}),
       b("Now the technical analysis. Look at the lows, not the headlines.", "LOOK AT THE LOWS", "", {"type": "phrase", "lines": ["LOOK AT", "THE LOWS"], "hl": ["LOWS"]}),
       b("Two hundred. Three thousand. Sixteen thousand. So far, each cycle's low sat far above the one before.", "HIGHER LOWS", "", {"type": "timeline", "events": [{"year": "2015", "label": "$210", "word": "two"}, {"year": "2018", "label": "$3.2K", "word": "three"}, {"year": "2022", "label": "$15.8K", "word": "sixteen"}], "active": 2}),
       b("Chart readers call that higher lows. It is a pattern in the past, not a law about the future.", "PAST, NOT PROMISE", "", {"type": "catch", "lines": ["A PATTERN", "IS NOT A PROMISE"]}),
       b("Nobody knows where this cycle bottoms. It may already be in, or it may be far lower.", "NOBODY KNOWS", "", {"type": "versus", "left": {"label": "BOTTOM IN?", "sub": "MAYBE"}, "right": {"label": "LOWER?", "sub": "ALSO MAYBE"}}),
       b("So the honest headline is this. Up over many years, with falls that would test anyone.", "UP, WITH FALLS", "", {"type": "phrase", "lines": ["UP OVER YEARS", "BRUTAL IN BETWEEN"], "hl": ["BRUTAL"]}),
       b("Again, not financial advice. Which fall would have shaken you out? Follow for the money rules nobody taught you.", "", "", {"type": "end", "text": "WOULD YOU HAVE HELD?"})])

video(3, "playbook", "flow", "Urban Farming: The Food System That Fits On A Balcony", "GROW FOOD IN A BUCKET",
      "rich macro documentary photography, deep green, morning dew, shallow focus, warm practical light",
      "Which would you try first: windowsill, bucket or sack?\n\n#urbanfarming #microgreens #gardening #food #money",
      "Kibera sack gardens: Gallaher (J. of Agriculture, Food Systems). Microgreens: USDA and University of Maryland, 2012. Education, not nutrition advice.",
      "What would you grow on a windowsill?",
      [f("Sack gardens in Kibera let farmers grow 20 to 40 plants where a few fitted; several thousand households practised it", "Gallaher, Creating Space"),
       f("Those households spent significantly less on food on days they harvested", "Gallaher survey"),
       f("Microgreens had four to forty times more of certain nutrients than mature leaves; varies widely by variety", "Xiao et al., J Agric Food Chem 2012; UMD release")],
      [b("In one of Nairobi's most crowded neighbourhoods, people grow dozens of plants inside a single sack.", "", "a tall green sack garden bursting with leafy kale in a narrow alley of corrugated iron homes, golden light, low angle"),
       b("Farming is not one thing. There are fields, rooftops, community plots, water-grown racks, and buckets.", "FIVE KINDS", "a high aerial view of a city where rooftops alternate between concrete and green garden beds"),
       b("Big farms win on grain. But a city balcony can win on something else: fresh greens.", "FRESH GREENS", "a tiny balcony crowded with herbs in pots against a wall of grey apartment blocks, extreme wide"),
       b("In Kibera, farmers plant through the sides of soil sacks, fitting twenty to forty plants where a few once grew.", "20 TO 40 PLANTS", "extreme close up of seedlings pushing out through slits in a woven sack, dew, side light"),
       b("A study there found families spent less on food on the days they harvested.", "LESS SPENT", "a pair of hands picking leaves into an enamel bowl, warm evening light, face not shown"),
       b("Now the small one. Microgreens. Seedlings you cut after a week or two.", "1 TO 2 WEEKS", "a shallow tray of red cabbage microgreens seen at eye level like a tiny forest, backlit"),
       b("US government and university researchers found some carried four to forty times more of certain vitamins than grown leaves.", "UP TO 40X", "macro of a single microgreen stem with two bright leaves against black, one hard light"),
       b("It depends heavily on the plant. So don't treat it like medicine. Treat it like cheap, dense greens.", "VARIES A LOT", "four small trays of different coloured microgreens lined on a wooden shelf by a window"),
       b("And it does not need a warehouse. High tech vertical farms have struggled with power bills and debt.", "BIG IS HARD", "a huge empty indoor farm hall with dark racks and one purple grow light left on, cavernous"),
       b("A tray, soil, a window and water. That's decentralised food: thousands of tiny farms, no single owner.", "NO SINGLE OWNER", "a night view of an apartment tower, many windows each holding a small glowing tray of green"),
       b("Start with one tray this week. Count what you stop buying.", "ONE TRAY", "kitchen scissors cutting microgreens over a plate of simple food, morning light"),
       b("What would you grow? Follow for the money rules nobody taught you.", "", "a child-height view of a windowsill garden at sunrise, soft glow, no people")])

video(4, "myth", "owner-photos", "Looksmaxxing: What The Pay Research Really Says About Looks", "DO LOOKS PAY?",
      "clean editorial",
      "Do you think looks changed a pay talk you were in?\n\n#looksmaxxing #salary #negotiation #psychology #money",
      "Sources: AP; New York Times; Hamermesh and Biddle 1994; Mobius and Rosenblat 2006; Deryugina and Shurchkov. Charges against Braden Peters are allegations; he has pleaded not guilty. Not advice.",
      "What would you practise before your next pay talk?",
      [f("Braden Peters, 21, streams as Clavicular and is the best-known face of looksmaxxing", "New York Times 2026-02-13; AP"),
       f("On 21 Dec 2026 he pleaded not guilty to rape and alcohol charges involving a 17-year-old", "AP 2026-12-21. VERIFY on render day"),
       f("Below-average looks: about 5 to 10% lower pay; above-average about 5% higher (surveys from the 1970s and 1981)", "Hamermesh and Biddle, NBER w4518"),
       f("Employers wrongly rated attractive workers as more able, and confidence and speaking skill carried part of the premium (lab)", "Mobius and Rosenblat, AER 2006"),
       f("Premium appeared in a bargaining task and not in analytical or data-entry tasks (lab)", "Deryugina and Shurchkov, JEBO")],
      [b("This streamer built an audience on one idea: your face is your fortune. So is he right?", "", "PHOTO 1: front portrait"),
       b("He is Braden Peters, known as Clavicular, the best known face of looksmaxxing, the push to maximise your appearance.", "LOOKSMAXXING", "PHOTO 2: side profile"),
       b("Important context. He faces rape charges involving a seventeen year old, and has pleaded not guilty.", "PLEADED NOT GUILTY", "CARD: plain text on navy, no photo"),
       b("The philosophy: looks are a score you can raise, and the score decides your life.", "A SCORE?", "PHOTO 3: three-quarter angle"),
       b("Part of that has evidence. Economists found people rated below average earned around five to ten percent less.", "5 TO 10% LESS", "CARD: two bars, average pay vs below-average"),
       b("Above average earned about five percent more. These were older surveys, but the pattern kept showing up.", "ABOUT 5% MORE", "PHOTO 4: full body"),
       b("Now negotiation. In lab experiments, employers offered better looking workers more when bargaining.", "IN BARGAINING", "CARD: two chairs across a table"),
       b("But on plain analytical and typing tasks, that premium disappeared.", "NOT EVERY JOB", "CARD: ring, premium gone"),
       b("Another study found employers wrongly assumed attractive people were more skilled. Much of the edge was confidence and how they spoke.", "CONFIDENCE TALKS", "PHOTO 5: speaking to camera"),
       b("That is the part you can train without surgery, needles or a mirror.", "TRAINABLE", "PHOTO 6: close crop of the eyes and brow"),
       b("Before your next pay talk, write your number, your three results, and say them out loud five times.", "3 RESULTS", "CARD: checklist"),
       b("Looks can open a door. Proof keeps you in the room. Follow for the money rules nobody taught you.", "", "CARD: closing question")])

video(5, "playbook", "flow", "Your Phone Is A Shop Or A Slot Machine", "SHOP OR SLOT MACHINE?",
      "vivid street photography, market color, natural light, honest documentary feel, one subject in the center third",
      "What did your phone make today, and what did it take?\n\n#phone #money #youth #business #focus",
      "Sources: Communications Authority of Kenya (Jul-Sep 2026), GSMA youth mobile research (2021), DataReportal Digital 2026. Education, not advice.",
      "What is one thing you could sell or solve from your phone this week?",
      [f("A typical TikTok user spends 1 hour 37 minutes a day in the Android app", "DataReportal Digital 2026, Similarweb"),
       f("591,710 registered mobile money agents in Kenya, July to September 2026", "Communications Authority of Kenya"),
       f("Mobile industry gave informal earning work to 800,000+ young people in sub-Saharan Africa (2018), mostly as extra income", "GSMA Mobile for Development"),
       f("Case studies: a juice seller in Accra takes orders on WhatsApp, Instagram and Snapchat; a designer in Ghana shows work on Instagram and TikTok", "GSMA female micro-entrepreneur stories")],
      [b("The same device in your pocket is a slot machine for one person and a shopfront for another.", "", "two hands holding phones side by side, one lit by cold blue light in a dark bed, one in warm sun at a market stall"),
       b("On average, a TikTok user spends an hour and thirty seven minutes a day in that one app.", "1H 37M A DAY", "a dark bedroom, a face lit only by a phone under a blanket, extreme close up of an eye's reflection"),
       b("That's consumption. Now the other side.", "THE OTHER SIDE", "sunrise over a busy open air market, stalls opening, high angle"),
       b("In Kenya there are nearly six hundred thousand registered mobile money agents, turning cash into phone money.", "590,000+ AGENTS", "a small green kiosk with a counter, hands passing banknotes, a phone on the counter, golden light"),
       b("Researchers counted over eight hundred thousand young people in sub-Saharan Africa earning informally from the mobile economy.", "800,000+", "a young phone repairer at a tiny roadside bench under a single bulb, soldering tools, face turned down"),
       b("Selling airtime. Repairing screens. Running a money desk on school holidays.", "OFFLINE TOO", "extreme macro of a cracked phone screen being lifted with a tool, sparks of reflection"),
       b("A juice seller in Accra takes orders by WhatsApp and films her drinks on the same phone.", "ORDERS + ADS", "a bright juice stand with colorful bottles, hands filming them with a phone, strong sun"),
       b("A clothes designer posts her work, then answers buyers in chat.", "SHOW, THEN SELL", "a tailor's room with patterned fabric, a phone on a tripod facing a dress form, window light"),
       b("Most of it is extra income, not a fortune. But it starts with a habit, not a gadget.", "EXTRA, NOT MAGIC", "a worn phone with a cracked corner resting on a handwritten order book, close up"),
       b("Try this. For one week, post one thing you made or fixed before you scroll anything.", "MAKE FIRST", "a morning desk, phone face down beside tools and a finished handmade item, soft light"),
       b("Then count: how many minutes made something, and how many only watched.", "COUNT MINUTES", "an hourglass next to a phone on a concrete ledge, long shadows"),
       b("Shop or slot machine? You choose daily. Follow for the money rules nobody taught you.", "", "a street at dusk, one lit stall, a small silhouette holding up a phone, wide")])

video(6, "story", "flow+code", "Sun, Wind And Hydrogen: Where Power Is Really Going", "SUN. WIND. HYDROGEN.",
      "epic aerial landscape photography, golden hour and storm skies, huge scale contrast",
      "Which one would power your home?\n\n#solar #wind #hydrogen #energy #money",
      "Sources: IEA Global Energy Review 2026; IRENA Renewable Power Generation Costs 2025; IEA Global Hydrogen Review 2026; Oxford Institute for Energy Studies; Paul Scherrer Institute.",
      "Would you put panels on your roof?",
      [f("Wind and solar made 17% of world electricity in 2025, up from about 5% a decade before", "IEA Global Energy Review 2026"),
       f("Utility solar power cost per unit fell 89% from 2010 to 2025; onshore wind 71%", "IRENA"),
       f("Low-emissions hydrogen is only around 1% of hydrogen production", "IEA Global Hydrogen Review 2026"),
       f("Power to hydrogen and back returns about 27 to 48% with fuel cells; lithium batteries about 85 to 95%", "OIES ET48; PSI")],
      [b("Power from sunlight now costs about ninety percent less than it did in twenty ten.", "DOWN ABOUT 90%", "an endless desert solar farm seen from very high, one tiny maintenance truck, long golden shadows"),
       b("That's for big solar farms. Wind on land fell about seventy percent.", "WIND DOWN 71%", "giant wind turbines rising out of morning fog, a person as a tiny dot at the base"),
       b("Together, wind and solar made about one sixth of the world's electricity in twenty twenty five.", "17% OF POWER", "a night view of a city grid from orbit style altitude, glowing lines"),
       b("Ten years earlier it was about one twentieth.", "FROM 5%", "a single old windmill on an empty hill under a heavy storm sky"),
       b("The catch is timing. The sun sets exactly when people come home and switch everything on.", "THE TIMING PROBLEM", "a suburban street at dusk, windows lighting up one by one as the sun drops behind rooftop panels"),
       b("Batteries help. Their costs have dropped fast, and they give back most of what goes in.", "BATTERIES", "a long row of white grid battery containers beside a solar field under lightning"),
       b("Then there's hydrogen. A fuel cell turns hydrogen and oxygen into electricity, leaving water.", "LEAVES WATER", "extreme macro of clear water droplets falling from a polished metal pipe, industrial light"),
       b("But making clean hydrogen with power, then turning it back, can lose more than half the energy.", "LOSES OVER HALF", "a bucket with holes pouring water in a dark workshop, hard side light"),
       b("And clean hydrogen is still only around one percent of all hydrogen made.", "ABOUT 1%", "a vast refinery at night with one small green-lit tank among countless dark stacks"),
       b("So it's not one winner. Panels and turbines for cheap power, batteries for hours, hydrogen for the hard jobs.", "THREE TOOLS", "a coastline with turbines, rooftop panels and a harbor with one large ship at sunrise, wide"),
       b("At home, check your bill. Know what you pay per unit before anyone sells you panels.", "CHECK YOUR BILL", "hands holding a folded utility bill seen from behind at a kitchen table, single lamp"),
       b("Which would power your home? Follow for the money rules nobody taught you.", "", "a small house with a glowing window under a huge starry sky, a turbine on the far hill")])

video(7, "psychology", "stickman", "Lifestyle Creep: Watch A Raise Disappear", "WHERE DID THE RAISE GO?",
      "stickman",
      "What did your last raise turn into?\n\n#money #raise #budgeting #lifestylecreep #habits",
      "Illustrative arithmetic on a made-up raise. Education, not financial advice.",
      "What did your last raise buy?",
      [f("$400 a month is $4,800 a year", "arithmetic"), f("Half of $400 is $200; $200 x 60 months = $12,000 with no growth assumed", "arithmetic"),
       f("Illustrative upgrades 120 + 90 + 110 + 80 = 400", "arithmetic")],
      [b("Meet Sam. Sam just got a raise of four hundred dollars a month.", "", "STICK: Sam jumps with a paper in hand, gold burst behind"),
       b("That's four thousand eight hundred a year. Sam feels rich for about a week, and tells everyone at work.", "$4,800", "STICK: Sam wears a tiny crown, sunglasses"),
       b("Then a nicer phone plan sneaks in, because why not. A hundred and twenty a month.", "-$120", "STICK: a phone with legs climbs onto Sam's back"),
       b("Two more streaming apps and a delivery habit on busy nights. That is another ninety.", "-$90", "STICK: a pile of screens and a pizza box join the load"),
       b("A newer car with a payment just a little bigger than the old one. A hundred and ten.", "-$110", "STICK: a small car sits on top of the stack, Sam's knees bend"),
       b("And nicer lunches, because Sam earned it. Eighty.", "-$80", "STICK: a sandwich with a bow tie hops on, Sam wobbles"),
       b("Add it up. Four hundred. The raise is gone, and it never felt like spending.", "$0 LEFT", "STICK: Sam flattened under the tower, one hand waving"),
       b("This is called lifestyle creep. Your costs quietly climb to meet your pay, one small yes at a time.", "LIFESTYLE CREEP", "STICK: two staircases, pay and costs, climbing side by side"),
       b("The fix is boring. On raise day, send half of it to savings automatically, before you ever see it.", "HALF FIRST", "STICK: Sam splits a coin in two, one half into a jar with a lock"),
       b("Two hundred a month, five years, is twelve thousand dollars, even with no growth at all.", "$12,000", "STICK: the jar grows taller than Sam, Sam looks up"),
       b("Enjoy the other half without guilt. You planned it.", "THE OTHER HALF", "STICK: Sam eating the bow tie sandwich happily, relaxed in a chair"),
       b("What did your last raise turn into? Follow for the money rules nobody taught you.", "", "STICK: Sam points at the viewer, question mark drawn in gold")])

video(8, "story", "flow", "Japan Repairs Broken Bowls With Gold. Your Stuff Can Come Back Too", "FIX IT WITH GOLD",
      "extreme macro still life, warm gold on deep black, lacquer textures, single window light",
      "What did you throw out that could have been fixed?\n\n#repair #kintsugi #money #frugal #mindset",
      "Kintsugi: Japanese lacquer repair tradition. EU Directive 2024/1799 on repair of goods, to be applied from 31 July 2026. Not legal advice.",
      "What are you fixing next?",
      [f("Kintsugi is a Japanese craft of mending broken pottery with lacquer dusted or mixed with gold", "museum references. VERIFY one before render"),
       f("EU Directive 2024/1799 on repair of goods: member states apply it from 31 July 2026", "EUR-Lex. VERIFY before render")],
      [b("In Japan, a broken bowl can come back more beautiful than before, with seams of gold.", "", "extreme macro of a black ceramic bowl mended with shining gold seams, single window light"),
       b("It's called kintsugi. The crack is not hidden. It becomes the best part.", "KINTSUGI", "hands brushing gold powder along a lacquer seam, dust floating in a beam of light"),
       b("Most of us do the opposite. Something breaks, we bin it, and we buy the same thing again.", "BIN AND BUY", "a mountain of discarded kettles, toasters and phones under a grey sky, huge scale"),
       b("And many things are built so opening them feels impossible.", "SEALED SHUT", "a sealed gadget with a tiny unusual screw, extreme close, hard light"),
       b("In the European Union, a repair law now applies, giving buyers more right to repair certain goods.", "EU REPAIR LAW", "a workshop bench at night with an open washing machine drum and neatly laid tools"),
       b("It does not cover everything. Check what applies where you live.", "CHECK LOCAL", "a drawer of small spare parts sorted in tins, warm light"),
       b("Before replacing anything, run three checks. Is there a warranty? Is there a part? Is there a repairer?", "3 CHECKS", "three objects in a row: a folded paper, a small metal part, a screwdriver, on black"),
       b("Then compare the repair price with the new price, and how long each one buys you.", "COMPARE", "an old brass balance scale with a gear on one side and a boxed item on the other"),
       b("A thirty dollar fix that adds two years can beat a three hundred dollar replacement.", "$30 VS $300", "a mended jacket elbow with visible gold thread, macro, shallow focus"),
       b("Sometimes replacing wins. Unsafe wiring and swollen batteries go to a professional or a recycler.", "SAFETY FIRST", "a fire-safe metal box on a concrete floor, cool light"),
       b("The point is to decide on purpose, not to replace things out of reflex.", "DECIDE", "a hand hovering over a trash bin holding a cracked mug, then the mug on a shelf"),
       b("What could you fix this month? Follow for the money rules nobody taught you.", "", "the gold-seamed bowl full of steaming tea on a wooden table at dawn")])

video(9, "math", "code-explainer", "What Your Hour Is Actually Worth", "YOUR $20 ISN'T $20",
      "explainer",
      "Work out yours. What did you get?\n\n#money #wages #time #math #worklife",
      "Made-up example worker. Arithmetic only. Education, not financial advice.",
      "What is your real hourly number?",
      [f("40 hours at $20 = $800", "arithmetic"), f("$800 minus $80 work costs = $720; 40+10 = 50 hours; 720/50 = $14.40", "arithmetic"),
       f("$144 / $14.40 = 10 hours", "arithmetic"), f("Concept from Vicki Robin and Joe Dominguez, Your Money or Your Life", "book")],
      [b("You earn twenty dollars an hour. Except you really don't, and the math takes one minute.", "", "", {"type": "stat", "value": "$20", "label": "AN HOUR?", "word": "twenty"}),
       b("Say you work forty hours. That's eight hundred a week on paper.", "$800", "", {"type": "stat", "value": "40H", "label": "PAID", "word": "forty", "value2": "$800", "label2": "A WEEK", "word2": "eight"}),
       b("Now add the hours your job takes but never pays. Commuting, getting ready, answering messages.", "UNPAID HOURS", "", {"type": "phrase", "lines": ["COMMUTE", "GET READY", "MESSAGES"], "hl": []}),
       b("Call it ten more hours a week.", "+10 HOURS", "", {"type": "bars", "items": [{"label": "PAID HOURS", "value": 40, "text": "40", "word": "ten"}, {"label": "REAL HOURS", "value": 50, "text": "50", "word": "week"}]}),
       b("Then subtract what work costs you. Fuel, lunches, work clothes. Say eighty dollars.", "-$80", "", {"type": "stat", "value": "-$80", "label": "COSTS OF WORKING", "word": "eighty"}),
       b("Seven hundred and twenty dollars, divided by fifty hours.", "$720 / 50H", "", {"type": "phrase", "lines": ["$720", "÷ 50 HOURS"], "hl": ["50"]}),
       b("Your real number is fourteen dollars and forty cents.", "$14.40", "", {"type": "stat", "value": "$14.40", "label": "REAL HOUR", "word": "fourteen"}),
       b("Now price things in hours. A hundred and forty four dollar pair of shoes is ten hours of your life.", "10 HOURS", "", {"type": "versus", "left": {"label": "SHOES", "sub": "$144"}, "right": {"label": "YOUR LIFE", "sub": "10 HOURS"}}),
       b("Some things are worth every one of those ten hours. Others are not even close, and now you can tell.", "WORTH IT?", "", {"type": "catch", "lines": ["WORTH TEN HOURS?"]}),
       b("This idea comes from the book Your Money or Your Life. The numbers here are made up to show the math.", "THE IDEA", "", {"type": "phrase", "lines": ["YOUR MONEY", "OR YOUR LIFE"], "hl": ["LIFE"]}),
       b("Do yours tonight. Take your weekly pay, subtract what work costs you, then divide by every hour the job takes.", "DO YOURS", "", {"type": "phrase", "lines": ["PAY - COSTS", "÷ ALL HOURS"], "hl": ["ALL"]}),
       b("Write the number somewhere you will see it. What did you get? Follow for the money rules nobody taught you.", "", "", {"type": "end", "text": "WHAT'S YOUR HOUR?"})])

video(10, "psychology", "flow", "The 2 A.M. Cart: A Short Horror Story About Your Money", "IT'S 2 A.M.",
      "moody psychological thriller film still, deep shadows, teal and amber, anamorphic feel",
      "What is sitting in your cart right now?\n\n#money #spending #psychology #impulsebuying #sleep",
      "A dramatised story, no real person. Education, not advice.",
      "What is the strangest thing you bought at night?",
      [f("Dramatised scenario; no factual claims beyond common store design features (countdown timers, low-stock notes, saved cards)", "observation")],
      [b("It's two in the morning. You are not shopping. You told yourself you are only looking.", "", "a dark bedroom lit only by a phone glow on a ceiling, clock hands near two, extreme wide"),
       b("Then a jacket appears. You never searched for it. Somehow it found you.", "IT FOUND YOU", "a jacket standing upright by itself in a shaft of streetlight in an empty room, uncanny"),
       b("Only three left, the page says. Other people are looking right now.", "ONLY 3 LEFT", "three identical empty hangers swinging in a dark wardrobe"),
       b("A little timer starts counting down. Your heart speeds up, and that is exactly the point.", "THE TIMER", "a huge hourglass pouring sand onto a sleeping city skyline"),
       b("Your card is already saved. No wallet to find. No pause to think. One thumb and it is done.", "ONE THUMB", "extreme close up of a thumb hovering over a glowing round button, shallow focus"),
       b("Tired you is making a promise that morning you has to pay.", "MORNING PAYS", "a split scene in a mirror, a tired face half lit and the same face in grey morning light, invented adult"),
       b("Here is how you break the spell. Don't fight the urge. Delay it.", "DELAY IT", "a closed wooden box with a brass latch on a table, one beam of light"),
       b("Take a screenshot of the thing. Close the app. Then charge your phone outside the bedroom.", "OUTSIDE THE ROOM", "a phone charging alone on a hallway floor, bedroom door closing behind, low angle"),
       b("Delete the saved card, so buying takes a walk to your wallet.", "ADD FRICTION", "a leather wallet at the far end of a long dark hallway"),
       b("If you still want it after two sleeps, you can buy it awake.", "2 SLEEPS", "morning sun flooding the same bedroom, curtains moving, calm"),
       b("And most mornings, the jacket is just a jacket again. The spell did not survive breakfast.", "", "a plain jacket on a chair in daylight, ordinary and small"),
       b("What is in your cart right now? Follow for the money rules nobody taught you.", "", "a phone face down on a sunlit table, a cup of coffee, quiet")])


def main():
    from faceless.pipeline.script import word_count, normalize
    plan = {"day": "2026-12-22", "videos": []}
    pack = ["# Picture pack 2026-12-22 (generated by production/d22_build.py)", "",
            "Flow lane: Image mode, 9:16, x1, 0 credits. Paste the prompt as is. Save to the path under each video.", ""]
    for v in V:
        n = v["n"]
        s = {"title": v["title"], "hook_text": v["hook"], "beats": v["beats"], "caption": v["caption"],
             "description": v["description"], "hashtags": [t for t in v["caption"].split() if t.startswith("#")],
             "first_comment": v["comment"], "facts": v["facts"], "source": "human", "pillar": v["pillar"]}
        if v["look"] == "explainer":
            s["look"] = "explainer"
        elif v["lane"].startswith("flow"):
            s["look"] = v["look"]
        rel = f"script-lab/fixed/d22-{n:02d}.json"
        (ROOT / rel).write_text(json.dumps(s, indent=2) + "\n")
        (ROOT / rel.replace(".json", ".caption.txt")).write_text(v["caption"] + "\n")
        words = word_count(normalize(json.loads((ROOT / rel).read_text())))
        entry = {"file_stem": f"{n:02d}", "script": rel, "pillar": v["pillar"], "slot": n, "lane": v["lane"], "title": v["title"], "words": words}
        pack += [f"## {n:02d} · {v['title']}", "", f"Lane: **{v['lane']}** · pillar `{v['pillar']}` · {words} words · script `{rel}`", ""]
        if v["lane"].startswith("flow"):
            entry["beats"] = []
            pack += [f"Save as `production/cache/flow/<render-day>/<job-id>/beatNN.jpg`.", ""]
            for i, bt in enumerate(v["beats"], 1):
                prompt = f"{bt['visual']}. {v['look']}, {TAIL}"
                entry["beats"].append({"beat": i, "prompt": prompt})
                pack += [f"**Beat {i:02d}** {bt['say']}", "", "```", prompt, "```", ""]
        else:
            pack += ["No Flow. See the handoff for how this lane is drawn.", ""]
            for i, bt in enumerate(v["beats"], 1):
                how = bt["visual"] or json.dumps(bt.get("scene", {}), ensure_ascii=False)
                pack += [f"- **{i:02d}** {bt['say']}  \n  `{how}`"]
            pack += [""]
        plan["videos"].append(entry)
        print(n, words, v["title"])
    (ROOT / "production/d22-batch.json").write_text(json.dumps(plan, indent=1) + "\n")
    (ROOT / "production/flow-pack/d22-2026-12-22.md").write_text("\n".join(pack) + "\n")


if __name__ == "__main__":
    main()
