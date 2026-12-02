#worked examples of each micro task from topics that have nothing to do with the section, shown as one earlier turn
import re

topics = [
    {"topic": "photosynthesis", "words": ["photosynthesis", "plant", "leaf", "light", "glucose", "chlorophyll"],
     "heading": "Plants make their own food from light", "stepTitle": "Step 1: what photosynthesis does",
     "level": "simple", "concepts": "Photosynthesis: how a plant turns light, water and carbon dioxide into sugar.",
     "ground": "[p. 4] A leaf takes in carbon dioxide and water. Chlorophyll catches light. The plant makes "
               "glucose and releases oxygen. Six carbon dioxide molecules are needed for one glucose molecule.",
     "text": "A plant does not eat. It builds its own food inside the leaf. The leaf takes in carbon dioxide and "
             "water, and chlorophyll catches the light. With that light the plant makes glucose, a sugar, and "
             "releases oxygen [p. 4]. So light is the energy, and the sugar is where that energy is stored.",
     "title": "what photosynthesis does",
     "ideas": ["light is the energy source", "makes glucose", "releases oxygen"],
     "question": {"prompt": "What does a plant make from light, water and carbon dioxide?",
                  "correct": "Glucose, a sugar that stores energy", "why_right": "The plant stores the light energy "
                  "in glucose."},
     "wrong": {"wrong": ["Only oxygen, with nothing stored", "Carbon dioxide, which it already took in",
                         "Chlorophyll, which it uses up"],
               "wrong_why": ["Oxygen is released, but the sugar is the stored food.",
                             "Carbon dioxide is an input, not something made.",
                             "Chlorophyll catches light, it is not the product."]},
     "worked": {"text": "Six carbon dioxide molecules make one glucose. For 18 molecules of carbon dioxide the plant "
                        "makes 18 / 6 = 3 glucose molecules.", "expr": "18 / 6"},
     "summary": "A leaf turns light, water and carbon dioxide into glucose and oxygen."},
    {"topic": "the water cycle", "words": ["water", "cycle", "evaporation", "cloud", "rain", "condensation", "pond"],
     "heading": "Water moves in a loop between sea, air and land", "stepTitle": "Step 1: how water leaves a pond",
     "level": "simple", "concepts": "Evaporation: liquid water turning into a gas because of heat.",
     "ground": "[p. 9] The sun warms a pond and some water evaporates. A shallow pond can lose about 4 mm of water "
               "each day in summer. Water vapour rises, cools and condenses into clouds.",
     "text": "Heat from the sun turns some of the pond water into an invisible gas called water vapour. This is "
             "evaporation. A shallow pond can lose about 4 mm of water every summer day [p. 9]. The vapour rises, "
             "cools and condenses into clouds, which later fall as rain.",
     "title": "how water leaves a pond",
     "ideas": ["sun heats the water", "evaporation makes vapour", "vapour condenses into clouds"],
     "question": {"prompt": "What is it called when the sun turns pond water into a gas?",
                  "correct": "Evaporation", "why_right": "Heat turns liquid water into vapour, which is evaporation."},
     "wrong": {"wrong": ["Condensation", "Precipitation", "Freezing"],
               "wrong_why": ["Condensation is the reverse: vapour turning back into drops.",
                             "Precipitation is water falling from clouds.",
                             "Freezing needs cold, and here the sun is adding heat."]},
     "worked": {"text": "A pond loses 4 mm a day. Over 7 days it loses 4 x 7 = 28 mm.", "expr": "4 * 7"},
     "summary": "Sun heat turns pond water into vapour, which rises and forms clouds."},
    {"topic": "compound interest", "words": ["interest", "compound", "bank", "saving", "balance", "rate", "money"],
     "heading": "Interest earns interest", "stepTitle": "Step 1: what compounding means", "level": "simple",
     "concepts": "Compounding: interest is added to the balance, so next year interest is paid on the larger sum.",
     "ground": "[p. 2] With 5% interest a balance of 1000 pounds grows to 1050 pounds after one year. In the "
               "second year the 5% is paid on 1050 pounds, not on 1000.",
     "text": "Put 1000 pounds in an account that pays 5% a year. After one year you have 1050 pounds. In the "
             "second year the bank pays 5% on 1050, not on the first 1000 [p. 2]. That is compounding: the "
             "interest you already earned starts earning interest too.",
     "title": "what compounding means",
     "ideas": ["interest is added to the balance", "next interest is paid on the larger sum"],
     "question": {"prompt": "In the second year, which amount is the 5% paid on?",
                  "correct": "The balance including last year's interest", "why_right": "Compounding pays interest "
                  "on the whole balance, interest included."},
     "wrong": {"wrong": ["Only the first deposit", "Only last year's interest", "The bank's own money"],
               "wrong_why": ["That would be simple interest, not compound.",
                             "The deposit also keeps earning, not just the interest.",
                             "The bank pays on the account balance, nothing else."]},
     "worked": {"text": "After one year 1000 grows by 5%: 1000 x 1.05 = 1050 pounds.", "expr": "1000 * 1.05"},
     "summary": "With compounding, earned interest is added and then earns interest itself."},
]
wordPattern = re.compile(r"[a-z]+")


#the example whose topic shares the fewest words with the section, so nothing of it can be copied as content
def pickExample(*parts):
    mine = set(wordPattern.findall(" ".join(parts).lower()))
    best = topics[0]
    low = 10 ** 6
    for t in topics:
        overlap = len(mine & set(t["words"]))
        if overlap < low:
            low = overlap
            best = t
    return best
