# leaflet data

Natural Earth (public domain, https://www.naturalearthdata.com, natural-earth-vector 5.2.0-pre, fetched 21 Nov 2026):
- `countries.json`: ISO3 code, name, continent and label point of the 177 countries in the 1:110m admin 0 layer.
- `cities.json`: the 243 places of the 1:110m populated places (simple) layer.
- The polygons themselves are bundled for the browser in `web/src/tools/renderers/data/countries110m.json`
  (coordinates rounded to 0.01 degrees, 177 KB).
