# NYC School Map

One static site that joins NYC public school sites, admissions programs and priority groups with attendance zones and districts in one public site. No server, no build step: deploy the folder to GitHub Pages, Vercel, Netlify or any static host.

## Pages
- `index.html` Find schools: pick the grade + where you live; zoned schools, district, every program grouped by your priority (stage-specific guidance built in)
- `school.html#<dbn>` a school's admissions priorities, drawn on the map
- `explore.html` all districts and ES/MS/HS zones (expert view)
- `data.html` sources, caveats, developer/agent docs

## Agent / data layer
`index.json` (manifest + schema + recipes) and `llms.txt`, plus:
- `data/schools.json` school sites
- `data/programs/{3K,PK,K,GT,MS,HS}.json` programs and ordered priority groups
- `data/zones-{es,ms,hs}.json`, `data/districts.json`, `data/boroughs.json`, `data/neighborhoods.json`

## Rebuilding the data
`scripts/fetch_ms.py` pulls the MySchools directory JSON (`/en/api/v2/schools/process/{p}/`, p: 1=HS, 6=MS, 4=K, 5=PK, 2=3K, 8=G&T), politely paced.
Zone/district/borough/NTA GeoJSON comes from NYC Open Data (`cmjf-yawu`, `t26j-jbq7`, `ruu9-egea`, `8ugf-3d8u`, `gthc-hcne`, `9nt8-h7nd`), clipped to the shoreline and simplified with mapshaper (30-40 m).
`scripts/build.py` normalises everything; `scripts/manifest.py` writes `index.json` and `llms.txt`.

## Known gaps
- Typed street-address search uses NYC GeoSearch (geosearch.planninglabs.nyc) and only works when self-hosted; the sandboxed preview supports neighborhood/school search and tapping the map.
- MySchools does not publish program-specific priority groups for 3-K/Pre-K; those use the standard order for the program type (tagged `basis: "general-rule"`).
- Zones are the 2024-25 Open Data release; programs are the 2026-27 directory.
- Not an official NYC Public Schools product. Confirm on MySchools before applying.

## Credits
Map rendering: [Leaflet](https://leafletjs.com) (BSD-2-Clause), vendored in `vendor/` as a fallback for the CDN copy.
Data: NYC Open Data and NYC Public Schools (MySchools).
