# Leaflet maps guide

## Overview
Leaflet draws interactive maps in the student's browser, fully offline: the base layer is the Natural Earth world
map of 177 countries (public domain, 1:110m, so small islands and microstates are missing). There are no street
tiles and no network. You never write code or GeoJSON. You pick one template and fill its params as JSON.

Rules for every template:
- Countries are ISO 3166 alpha-3 codes in capitals: `GBR`, `FRA`, `DEU`, `USA`, `CHN`, `IND`, `BRA`, `NGA`, `KEN`,
  `RUS`, `TUR` (not `UK`, `GER` or `England`). Codes missing from the bundled map are refused with a message.
- Coordinates are decimal degrees: `lat` -85 to 85 (north positive), `lon` -180 to 180 (east positive). London is
  lat 51.5, lon -0.13. Do not swap them.
- `focus` zooms the map to `Africa`, `Asia`, `Europe`, `North America`, `Oceania`, `South America` or `World`.
- Labels are plain short text without quotes, backslash, angle brackets, braces, #, $, backticks, | or ;.
- Numbers you put on a map are facts: give approximate values only when you are sure of them, say "approx." and
  the year in the title, and prefer a smaller sure set of countries to a large guessed one.
- The map uses the Web Mercator projection, so areas near the poles look much bigger than they are. Say so when
  sizes are compared.

## Action map
Shows one map. Pick the template by the request:

| Request sounds like | Template |
|---|---|
| a number for each country, shaded | choropleth |
| where are these places | pointsOfInterest |
| a journey or trade route | routeMap |
| colour groups of countries (alliances, blocs) | regionHighlight |
| the countries of a continent | continentFocus |
| test me on where countries are | blankMapQuiz |
| latitude, longitude, equator, tropics | latLongGrid |
| compare two to six countries with facts | compareCountries |
| battles or events with dates | historicalEvents |
| capital cities | capitalCities |

## Template choropleth
Use for data by country. `title` (with unit and year), `unit`, `values`: 2 to 200 `{iso3, value}`, `scale`:
`sequential` (light to dark, for amounts) or `diverging` (two colours around the middle, for change or difference).
Countries without a value stay grey. Good: life expectancy for 10 European countries. Bad: values you are not sure of.

## Template pointsOfInterest
Use for places. `places`: 1 to 50 `{name, lat, lon, note}`; the note shows when the marker is clicked.

## Template routeMap
Use for journeys. `routes`: 1 to 10 `{name, colour, stops}`. A stop is a bundled city name (most capitals and large
cities: `London`, `Lisbon`, `Istanbul`, `Beijing`, `Cairo`, `Mumbai`, `New York`, `Sydney`) or an object
`{name, lat, lon}` for anything else. Unknown city names are refused, then give coordinates. Lines are straight on the
map; say so for long sea voyages. Colour is `#rrggbb`.

## Template regionHighlight
Use for groups of countries. `groups`: 1 to 6 `{name, colour, countries}` with up to 60 codes each. Use today's
borders only: for historical states pick the modern countries that cover them and say "modern borders" in the title.

## Template continentFocus
Use for an overview of a continent. `labels` writes country names at their centres.

## Template blankMapQuiz
Use for retrieval practice. `countries`: 3 to 20 codes. The page asks for each country by name; the student clicks
it and sees right or wrong, then the next one. Choose countries big enough to click at 1:110m.

## Template latLongGrid
Use for coordinates. `step` is `10`, `15` or `30` degrees between lines, `specialLines` draws the equator, the
tropics and the polar circles, `places` adds up to 10 markers to read off.

## Template compareCountries
Use for case studies. `metrics`: 1 to 4 column names; `rows`: 2 to 6 `{iso3, values}` with exactly one short text
value per metric. The countries are highlighted and the table sits under the map.

## Template historicalEvents
Use for events in place and time. `events`: 1 to 30 `{name, date, lat, lon, note}` in time order; markers are
numbered in that order and listed under the map. `date` is free text (`Jun 1815`, `c. 1200 BCE`).

## Template capitalCities
Use for capitals. `continent` (or `World`), `hideNames` hides the labels for a quiz (names show on click).

## Mistakes
- Using two letter codes or names instead of ISO alpha-3 codes.
- Swapping latitude and longitude (a point in the sea is the usual sign).
- Inventing statistics. Say approx. and the year, or choose a qualitative template.
- Drawing historical empires as if the modern countries were the empire; label it as modern borders.
- Tiny countries (Malta, Singapore) are not on the 1:110m map; use a point marker instead.
