#leaflet run file, the browser draws the map, here we check country codes and turn city names into coordinates
import json
import os

here = os.path.dirname(os.path.abspath(__file__))
dataDir = os.path.join(here, "data")
loaded = {}


#a bundled data file, read once
def dataFile(name, key):
    if name not in loaded:
        with open(os.path.join(dataDir, name), encoding="utf-8") as f:
            loaded[name] = json.load(f)[key]
    return loaded[name]


#the iso codes of every bundled country
def countryCodes():
    codes = []
    for country in dataFile("countries.json", "countries"):
        codes.append(country["iso3"])
    return codes


#the bundled cities by lower case name
def cityIndex():
    index = {}
    for city in dataFile("cities.json", "cities"):
        index[city["name"].lower()] = city
    return index


#the iso codes a template names
def codesIn(template, params):
    codes = []
    if template == "choropleth":
        for item in params["values"]:
            codes.append(item["iso3"])
    if template == "regionHighlight":
        for group in params["groups"]:
            codes.extend(group["countries"])
    if template == "blankMapQuiz":
        codes.extend(params["countries"])
    if template == "compareCountries":
        for row in params["rows"]:
            codes.append(row["iso3"])
    return codes


#the problems the schema cannot see
def check(call, params):
    template = call["template"]
    problems = []
    known = countryCodes()
    for code in codesIn(template, params):
        if code not in known:
            problems.append(f"{code} is not a country code on the bundled map")
    if template == "compareCountries":
        count = len(params["metrics"])
        for row in params["rows"]:
            if len(row["values"]) != count:
                problems.append(f"{row['iso3']} has {len(row['values'])} values but there are {count} metrics")
    if template == "routeMap":
        cities = cityIndex()
        for route in params["routes"]:
            for stop in route["stops"]:
                if isinstance(stop, str) and stop.lower() not in cities:
                    problems.append(f"{stop} is not a bundled city, give it as name, lat and lon")
    return problems


#city names in routes become places with coordinates, capitals come from the bundled list
def buildSpec(call, params, spec):
    if spec["kind"] == "routes":
        cities = cityIndex()
        for route in spec["routes"]:
            stops = []
            for stop in route["stops"]:
                if isinstance(stop, str):
                    city = cities[stop.lower()]
                    stop = {"name": city["name"], "lat": city["lat"], "lon": city["lon"]}
                stops.append(stop)
            route["stops"] = stops
    if spec["kind"] == "capitals":
        continents = {}
        for country in dataFile("countries.json", "countries"):
            continents[country["iso3"]] = country["continent"]
        places = []
        for city in dataFile("cities.json", "cities"):
            inside = spec["continent"] == "World" or continents.get(city["country"]) == spec["continent"]
            if city["capital"] and inside:
                places.append({"name": city["name"], "lat": city["lat"], "lon": city["lon"], "note": ""})
        spec["places"] = places
    return spec
