import json,os,datetime,collections
D='/tmp/site/data'
def n(f): return len(json.load(open(f'{D}/{f}'))['features'])
S=json.load(open(f'{D}/schools.json'))['features']
lv=collections.Counter(l for f in S for l in f['properties']['levels'])
progs={}
for f in os.listdir(f'{D}/programs'):
    j=json.load(open(f'{D}/programs/{f}')); progs[f[:-5]]=sum(len(v) for v in j.values())
m={
 "name":"NYC public schools: unified static data layer",
 "version":"0.1.0","generated":datetime.date.today().isoformat(),
 "description":"Static GeoJSON/JSON describing every NYC public school site, its programs, admissions priority groups, attendance zones (elementary, middle, high) and community school districts. Designed to be read by people's tools and by AI agents with plain HTTP GET; no server, no keys.",
 "coverage":{"school_year":"2026-27 admissions (MySchools directory)","zones_year":"2024-25 (NYC Open Data)","schools":len(S),"schools_by_level":lv,"programs_by_level":progs},
 "files":{
  "data/schools.json":{"type":"FeatureCollection<Point>","count":len(S),"id":"properties.dbn","fields":{"dbn":"NYC school code (district+borough+number), e.g. 30Q429","name":"School name","borough":"Manhattan|Bronx|Brooklyn|Queens|Staten Island","district":"Community school district 1-32 (75/79/84 = citywide/special)","address":"Street address","levels":"Admissions processes the school takes part in: 3K, PK, K, GT (gifted & talented), MS, HS","zoned":"Map of zone layer (es|ms|hs) -> zone_ids where this school is the zoned school. Empty = no attendance zone of its own","reach":"Per level: widest = widest geographic group admitted; top = highest-priority geographic group (zone|district|borough|city)","program_count":"Number of programs","myschools_id":"Id in the MySchools directory","stats":"Optional. Official NYC School Quality Snapshot figures as shown on MySchools: students (enrollment), size (small <500, medium 500-999, large 1000+), instruction / climate / families ratings (1 Not Meeting Target, 2 Fair, 3 Good, 4 Excellent), graduation and college_career (% , high schools), parents_satisfied and feel_safe (% of survey respondents), snapshot_url. Not a ranking."}},
  "data/programs/{level}.json":{"type":"object: dbn -> Program[]","levels":["3K","PK","K","GT","MS","HS"],"fields":{"code":"Program code","name":"Program name","level":"Admissions process","method":"Admissions method, e.g. Zoned, Screened, Open, Ed. Opt., Test","groups":"Ordered priority groups. Lower order = offered first","groups[].tier":"zone | district | borough | city: the geography the group requires","groups[].conditions":"Optional extra requirements: sibling, continuing, feeder, income, ell, disability, staff, part-district, other","groups[].districts":"Districts named by the group (else the school's own)","groups[].boroughs":"Boroughs named by the group (else the school's own)","groups[].zone_dbns":"For zone groups that point at another school's zone (e.g. M.S. 429 -> I.S. 125's zone)","groups[].odds":"Last year's outcome for general-education applicants in that group, as published","seats":"General-education seats last year","applicants":"Applicants last year","apps_per_seat":"Applicants per seat last year","interests":"HS interest areas"}},
  "data/zones-es.json":{"type":"FeatureCollection<Polygon>","count":n('zones-es.json'),"fields":{"zone_id":"Stable id within this release","dbns":"Zoned school(s); more than one = shared or split zone","kind":"zoned | choice | no-zoned-school | park","district":"District the zone sits in","remarks":"Official note, e.g. grade splits or 'zoned to IS 223, located in District 20'"}},
  "data/zones-ms.json":{"type":"FeatureCollection<Polygon>","count":n('zones-ms.json'),"fields":"same as zones-es"},
  "data/zones-hs.json":{"type":"FeatureCollection<Polygon>","count":n('zones-hs.json'),"fields":"same as zones-es; most of the city is 'Citywide High School Choice'"},
  "data/districts.json":{"type":"FeatureCollection<Polygon>","count":n('districts.json'),"fields":{"district":"1-32"}},
  "data/boroughs.json":{"type":"FeatureCollection<Polygon>","fields":{"boroname":"Borough"}},
  "data/neighborhoods.json":{"type":"FeatureCollection<Polygon>","fields":{"ntaname":"2020 Neighborhood Tabulation Area name","ntatype":"0 = residential"}}
 },
 "recipes":{
  "what_can_i_apply_to":["Geocode the home address to lon/lat (e.g. NYC GeoSearch https://geosearch.planninglabs.nyc/v2/search?text=...).","Point-in-polygon against districts, boroughs and zones-{es,ms,hs} to get district, borough and zoned dbns per level.","For each program at the level, walk groups in order; the first group whose tier matches the home location and that has no conditions is the family's standing. zone matches if any of (zone_dbns or [school dbn]) is a zoned dbn for the level's zone layer (3K/PK/K/GT->es, MS->ms, HS->hs).","Groups with conditions (sibling etc.) are upgrades the family may also qualify for; ask before assuming."],
  "is_school_zoned":"schools.geojson properties.zoned is empty -> no attendance zone of its own (e.g. 30Q429).",
  "who_gets_in":"Read programs/{level}.json[dbn][].groups in order; odds gives last year's result per group."
 },
 "sources":[
  {"name":"NYC Public Schools MySchools directory","url":"https://www.myschools.nyc/en/schools/","note":"Programs, priority groups, demand. Public JSON used by the directory."},
  {"name":"School Zones 2024-2025 (Elementary)","url":"https://data.cityofnewyork.us/d/cmjf-yawu"},
  {"name":"School Zones 2024-2025 (Middle)","url":"https://data.cityofnewyork.us/d/t26j-jbq7"},
  {"name":"School Zones 2024-2025 (High)","url":"https://data.cityofnewyork.us/d/ruu9-egea"},
  {"name":"School Districts","url":"https://data.cityofnewyork.us/d/8ugf-3d8u"},
  {"name":"Borough Boundaries","url":"https://data.cityofnewyork.us/d/gthc-hcne"},
  {"name":"2020 Neighborhood Tabulation Areas","url":"https://data.cityofnewyork.us/d/9nt8-h7nd"}],
 "caveats":["Not an official NYCPS product. Always confirm on MySchools before applying.","Zones are the 2024-25 release; programs are the 2026-27 directory. Zones can change year to year.","Priority-group geography is parsed from published text; unusual groups are tagged conditions:['other'].","Geometries are simplified for the web (about 30 m tolerance); addresses near a boundary should be checked with the DOE's own zone lookup."]
}
json.dump(m,open(f'{D}/../index.json','w'),indent=1)
open(f'{D}/../llms.txt','w').write(f"""# NYC public schools: unified static data layer

> Static files that join NYC school sites, admissions programs and priority groups with attendance zones and districts. Read index.json first; it documents every file, field and the lookup recipe.

- [index.json](index.json): manifest, schema, recipes, sources, caveats
- [data/schools.json](data/schools.json): {len(S)} school sites (points), keyed by dbn
- [data/programs/HS.json](data/programs/HS.json), MS, K, PK, 3K, GT: programs and ordered priority groups per school
- [data/zones-es.json](data/zones-es.json), zones-ms, zones-hs: attendance zones
- [data/districts.json](data/districts.json): 32 community school districts

Recipe: geocode address -> point-in-polygon on districts and zones -> walk each program's groups in order; first unconditional group whose tier (zone/district/borough/city) matches is the family's priority.
Not official. Confirm on https://www.myschools.nyc before applying.
""")
print('ok',lv,progs)
