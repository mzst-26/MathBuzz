#what kind of subject a request is, a subject can belong to several domains
domainWords = {
    "maths": ["math", "algebra", "calculus", "geometry", "statistic", "probability", "trigonometry", "linear",
              "equation", "regression", "matrix"],
    "coding": ["programming", "python", "code", "coding", "algorithm", "software", "javascript", "machine learning",
               "neural", "data structure", "agent", "matlab", "sql", "computer"],
    "music": ["music", "guitar", "piano", "chord", "scale", "melody", "rhythm", "song", "violin", "harmony"],
    "art": ["art", "drawing", "painting", "design", "colour", "color", "typography", "illustration", "3d",
            "photography", "perspective"],
    "biology": ["biology", "anatomy", "cell", "organ", "heart", "brain", "lung", "neuron", "dna", "genetics", "ecology",
                "physiology", "botany", "zoology", "evolution", "body", "blood", "immune", "plant", "animal"],
    "science": ["chemistry", "physics", "molecule", "atom", "astronomy", "geology", "energy", "force", "motion",
                "electric", "wave", "planet", "space", "quantum", "thermodynamics"],
    "health": ["medicine", "nursing", "clinical", "physiology", "health", "nutrition", "anatomy", "pharmacology",
               "patient", "disease"],
    "geography": ["geography", "map", "country", "climate", "continent", "earth", "weather", "terrain"],
    "engineering": ["engineering", "circuit", "electronics", "mechanical", "robot", "arduino", "signal", "control",
                    "structures"],
    "language": ["language", "spanish", "french", "german", "japanese", "grammar", "vocabulary", "pronunciation",
                 "english", "writing"],
    "humanities": ["history", "philosophy", "literature", "politics", "law", "economics", "culture", "religion", "war",
                   "psychology", "sociology"],
    "business": ["business", "finance", "marketing", "accounting", "management", "market", "startup"],
}


#the domains of a text, the strongest first, general when nothing matches
def domainsOf(text):
    s = (text or "").lower()
    scored = []
    for name in domainWords:
        hits = 0
        for w in domainWords[name]:
            if w in s:
                hits += 1
        if hits:
            scored.append((hits, name))
    scored.sort(reverse=True)
    out = []
    for hits, name in scored[:3]:
        out.append(name)
    if not out:
        out.append("general")
    return out


#the words of a text for cue matching
def cueText(*parts):
    out = []
    for p in parts:
        out.append(str(p or ""))
    return " ".join(out).lower()
