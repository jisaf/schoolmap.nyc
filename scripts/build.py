"""Build clean static data for the NYC schools map from raw downloads.
Inputs: /tmp/raw/ms/process_*.json (MySchools), /tmp/site/data/_z*.geojson (simplified zones)
Outputs: /tmp/site/data/{schools.geojson, programs.json, zones-*.geojson, index.json}"""
import json, re, os, collections, sys, math

def area_m2(g):
    polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']; A=0
    for poly in polys:
        r=poly[0]; kx=111320*math.cos(math.radians(r[0][1])); ky=110540
        A+=abs(sum((r[i][0]*kx)*(r[i+1][1]*ky)-(r[i+1][0]*kx)*(r[i][1]*ky) for i in range(len(r)-1)))/2
    return A
RAW='/tmp/raw/ms'; OUT='/tmp/site/data'
PROC={1:'HS',6:'MS',4:'K',5:'PK',2:'3K',8:'GT'}
BORO_NAMES={'Manhattan':'Manhattan','Bronx':'Bronx','Brooklyn':'Brooklyn','Queens':'Queens','Staten Island':'Staten Island'}
BORO_LETTER={'M':'Manhattan','X':'Bronx','K':'Brooklyn','Q':'Queens','R':'Staten Island'}

def classify(name):
    n=name.lower()
    cond=[]
    if 'sibling' in n: cond.append('sibling')
    if re.search(r'currently enrolled|continuing|current (students|\w+ graders)|already enrolled', n): cond.append('continuing')
    if 'free or reduced' in n or 'temporary housing' in n or 'low-income' in n or 'low income' in n: cond.append('income')
    if 'english language learner' in n or ' ells' in n: cond.append('ell')
    n=n.replace('in-district','in the district').replace('out-of-district','outside the district')
    if 'public housing' in n or 'coast guard' in n or 'audition' in n or 'geographic boundaries' in n: cond.append('other')
    if 'disabilit' in n or 'iep' in n or 'deaf' in n: cond.append('disability')
    if re.search(r'students attending|attend p\.?s|then to \d+th grade students who attend', n) and not re.search(r'district|zone|borough', n): cond.append('feeder')
    if re.search(r'children of|staff|employee|parent works', n): cond.append('staff')
    if re.search(r'portion of district|part of district|sub-?district', n): cond.append('part-district')
    if re.search(r'^[\w\s\.,&/\'\-()]+ (students|graduates)$', n) and not re.search(r'residents|live|district|zone|new york city|bronx|brooklyn|queens|manhattan|staten', n):
        cond.append('feeder')  # e.g. "Fannie Lou Hamer Middle School students"
    geo=None; dist=None; boro=None
    m=re.search(r'district (\d+)', n) or re.search(r'\bd(\d{1,2})\b', n)
    if re.search(r'\bd\d{1,2} (students|residents)', n): n=n+' in district'
    if re.search(r'outside (the |of )?(district|zone)|outside district', n) and 'in the district' not in n: geo='city'
    elif re.search(r'in the zone|zoned area|zoned students|live in the zoned|in the school.s zone|zone', n): geo='zone'
    elif re.search(r'in the district|district \d+ (students|residents)|residents of district|live in district|in district|district residents', n) or ('district' in n and m): geo='district'
    else:
        bs=[b for b in BORO_NAMES if b.lower() in n]
        if bs: geo='borough'; boro=bs
    if geo is None and re.search(r'new york city|nyc residents|all other|other eligible applicants|all applicants|other applicants|open to', n): geo='city'
    if geo is None and cond: geo='city'
    if 'listed districts' in n: geo='district'
    if geo is None: geo='city'; cond.append('other')
    if m and geo=='district':
        dist=[int(x) for x in re.findall(r'\d+', ' '.join(re.findall(r'(?:districts?|\bd)\s*([\d][\d,\s&and]*)', n)))] or [int(m.group(1))]
    return geo, sorted(set(cond)), dist, boro

def general_rule(method, lvl):
    m=method.lower()
    if m.startswith('zoned'):
        L=[('Current students at this site','city',['continuing']),('Zoned students with a sibling at the school','zone',['sibling']),('Other zoned students','zone',[]),
           ('In-district students with a sibling at the school','district',['sibling']),('Out-of-district students with a sibling at the school','city',['sibling']),
           ('Other students in the district','district',[]),('Other students outside the district','city',[])]
    elif m.startswith('non-zoned') or m.startswith('pre-k center') or m.startswith('3-k center'):
        L=[('Current students at this site','city',['continuing']),('In-district students with a sibling at the program','district',['sibling']),
           ('Out-of-district students with a sibling at the program','city',['sibling']),('Other students in the district','district',[]),('Other students outside the district','city',[])]
    else:
        L=[('Current students at this site','city',['continuing']),('Siblings of current students','city',['sibling']),
           ('Families receiving social services from the organization','city',['other'])]
        if lvl=='PK': L.append(('Children who speak a language other than English','city',['ell']))
        L.append(('All other students','city',[]))
    return [dict({'order':i+1,'label':a,'tier':t,'basis':'general-rule'},**({'conditions':c} if c else {})) for i,(a,t,c) in enumerate(L)]

def tidy(s):
    s=(s or '').strip()
    return re.sub(r'\s+',' ',s)

FIX={'Ny':'NY','Ny,':'NY,','Apt.':'Apt.','Pre-k':'Pre-K','3-k':'3-K','Ps':'PS','Is':'IS','Ms':'MS','Nyc':'NYC','Ymca':'YMCA','Ywca':'YWCA','Llc':'LLC','Ii':'II','Iii':'III','Uft':'UFT'}
def unshout(n):
    if n!=n.upper(): return n
    return ' '.join(w.upper() if re.fullmatch(r'([A-Za-z]\.)+[A-Za-z]?',w) else FIX.get(w.capitalize(),w.capitalize()) for w in n.split(' '))
def short_name(n):
    n=re.sub(r'\s*\([0-9A-Za-z]{4,8}\)\s*$','',n).strip()
    return unshout(n)

def level_label(code): return code

schools={}; programs=collections.defaultdict(list); unmatched=collections.Counter()
for p,lvl in PROC.items():
    fn=f'{RAW}/process_{p}.json'
    if not os.path.exists(fn): print('missing',fn); continue
    for r in json.load(open(fn)):
        s=r['school']; dbn=s['dbn']; a=s.get('address') or {}
        try: lat=float(a.get('latitude')); lng=float(a.get('longitude'))
        except: lat=lng=None
        d=s.get('district') or {}
        home_based = dbn[2:3]=='H' or 'home-based' in (r.get('overview') or '').lower()[:200]
        if home_based and lat:
            lat=round(lat,3); lng=round(lng,3)
            s=dict(s); a=dict(a); s['full_address']=f"{' '.join(w.capitalize() for w in (a.get('address_1') or '').split())} area, {(a.get('city') or '').title()}, NY {a.get('zip_code') or ''}".strip()
        rec=schools.setdefault(dbn,{'dbn':dbn,'name':short_name(r['name']).strip(),'levels':[],
            'district':int(d['code']) if (d.get('code') or '').isdigit() else None,
            'borough':d.get('borough'),'address':unshout(tidy(s.get('full_address'))),
            'type':(s.get('school_type') or {}).get('name'),'lat':lat,'lng':lng,
            'grades':{}, 'home_based':home_based, 'accessibility':r.get('accessibility'),'overview':tidy(r.get('overview'))[:600],'myschools_id':r['id']})
        if lat and not rec['lat']: rec['lat'],rec['lng']=lat,lng
        # official School Quality Snapshot figures that MySchools shows (first process that has them wins)
        st=rec.setdefault('stats',{})
        def put(k,v):
            if v not in (None,'',[],{}) and k not in st: st[k]=v
        try: put('students',int(str(r.get('total_enrollment') or '').replace(',','')))
        except ValueError: pass
        put('enrollment_range',r.get('enrollment_range'))
        for k,src in (('instruction','instruction_and_performance_rating'),('climate','safety_and_school_climate_rating'),('families','relationships_with_families_rating')):
            v=r.get(src)
            if isinstance(v,dict) and v.get('score'): put(k,int(v['score']))
        for k,src in (('graduation','stat_graduation'),('college_career','stat_enroll_college_career'),('parents_satisfied','stat_parents_satisfaction'),('feel_safe','stat_safety')):
            put(k,r.get(src))
        m=re.search(r'href="(https://tools\.nycenet\.edu/snapshot/[^"?]+)',(r.get('performance_labels') or {}).get('school_quality_snapshot_html') or '')
        if m: put('snapshot_url',m.group(1))
        if lvl not in rec['levels']: rec['levels'].append(lvl)
        if r.get('grades_description'): rec['grades'][lvl]=tidy(r['grades_description'])
        if not r['programs'] and lvl in ('3K','PK'):
            programs[dbn].append({'code':dbn+lvl,'name':('3-K' if lvl=='3K' else 'Pre-K')+(' (family child care)' if home_based else ''),'level':lvl,
                'method':'Family Child Care' if home_based else 'NYC Early Education Center','method_desc':'Home-based or community program; apply through MySchools.',
                'groups':general_rule('family child care',lvl),'synthesized':True})
        for pg in r['programs']:
            pr=pg['program']; am=pg.get('admissions_method') or {}
            groups=[]
            for g in sorted(pg.get('program_priority_groups') or [],key=lambda g:g['order']):
                geo,cond,dist,boro=classify(g['name'])
                if 'other' in cond: unmatched[g['name']]+=1
                gg={'order':g['order'],'label':tidy(g['name']),'tier':geo}
                if cond: gg['conditions']=cond
                if dist: gg['districts']=dist
                if geo=='zone':
                    zd=re.findall(r'\b\d{2}[MXKQR]\d{3}\b', g['name'])
                    if zd: gg['zone_dbns']=zd
                if boro: gg['boroughs']=boro
                odds=tidy(g.get('ge_priority_group_description'))
                if odds: gg['odds']=odds
                groups.append(gg)
            if not groups and lvl in ('PK','3K'):
                groups=general_rule(am.get('name') or '', lvl)
            dem=(pg.get('demand_last_year') or {}).get('general_education') or {}
            prog={'code':pr['code'],'name':short_name(pg.get('name') or pr['name']),'level':lvl,
                  'method':am.get('name'),'method_desc':tidy(am.get('description')),'groups':groups}
            if pg.get('interest_areas'):
                its=[]
                for i in pg['interest_areas']:
                    for t in re.split(r',(?=\S)', i['name']):
                        t=t.strip()
                        if t and t!='Hospitality, Travel, & Tourism' and ', ' in t: its+= [x.strip() for x in t.split(', ')]
                        elif t: its.append(t)
                prog['interests']=sorted(set(its))
            if dem.get('seats'): prog['seats']=dem['seats']
            if dem.get('applicants') is not None and dem.get('seats'): prog['applicants']=dem['applicants']
            if dem.get('applications_per_seat'): prog['apps_per_seat']=dem['applications_per_seat']
            if pg.get('eligibility_description'): prog['eligibility']=tidy(re.sub('<[^>]+>',' ',pg['eligibility_description']))[:400]
            if pg.get('selection_criteria'): prog['criteria']=[c['name'] for c in pg['selection_criteria']]
            programs[dbn].append(prog)

# dedupe programs by code+level
for dbn,ps in programs.items():
    seen=set(); out=[]
    for p in ps:
        k=(p['code'],p['level'])
        if k in seen: continue
        seen.add(k); out.append(p)
    programs[dbn]=out

# ---- zones ----
zone_meta={}
def zones(src,level,idkey):
    fc=json.load(open(f'{OUT}/_z{src}.geojson'))
    feats=[]
    for f in fc['features']:
        if not f.get('geometry'): continue
        p=f['properties']; dbns=[x.strip() for x in (p.get('dbn') or '').split(',') if x.strip()]
        rem=re.sub(r'\s*Contact [\d-]+ for more information\.?','',tidy(p.get('remarks')))
        kind='zoned' if dbns else ('park' if re.search(r'^park|pelham bay park|^park$',rem.lower()) else ('choice' if 'choice' in rem.lower() else 'no-zoned-school'))
        if kind=='park' and rem.lower() not in ('park','pelham bay park') and 'park' not in rem.lower(): kind='no-zoned-school'
        zd=p.get('zoned_dist') or p.get('schooldist')
        props={'zone_id':f"{level}-{int(float(p.get(idkey) or 0))}",'level':level,'dbns':dbns,'kind':kind,
               'district':int(float(re.split(r'[,/ ]',str(zd))[0])) if zd else None,
               'names':[schools[d]['name'] for d in dbns if d in schools],'remarks':rem or None}
        if p.get('sch_name') and not props['names'] and dbns: props['names']=[p['sch_name'].title()]
        if area_m2(f['geometry'])<2500: continue  # slivers left by digitizing/clipping: smaller than any real block
        feats.append({'type':'Feature','properties':props,'geometry':f['geometry']})
        for d in dbns: zone_meta.setdefault(d,{}).setdefault(level,[]).append(props['zone_id'])
    json.dump({'type':'FeatureCollection','name':f'zones-{level}','features':feats},open(f'{OUT}/zones-{level}.json','w'),separators=(',',':'))
    return feats
zes=zones('es','es','esid_no'); zms=zones('ms','ms','msid_no'); zhs=zones('hs','hs','hsid_no')

# ---- schools geojson ----
LORDER=['3K','PK','K','GT','MS','HS']
feats=[]; nogeo=0
for dbn,s in schools.items():
    if s['lat'] is None: nogeo+=1; continue
    ps=programs.get(dbn,[])
    s['levels']=sorted(s['levels'],key=LORDER.index)
    reach={}
    for lvl in s['levels']:
        tiers=[g['tier'] for p in ps if p['level']==lvl for g in p['groups'] if not g.get('conditions')]
        for t in ['zone','district','borough','city']:
            pass
        widest=next((t for t in ['city','borough','district','zone'] if t in tiers),'city' if not tiers else 'other')
        top=None
        for p in ps:
            if p['level']!=lvl: continue
            t=next((g['tier'] for g in p['groups'] if not g.get('conditions')),None)
            if t and (top is None or ['zone','district','borough','city'].index(t)<['zone','district','borough','city'].index(top)): top=t
        reach[lvl]={'widest':widest,'top':top}
    props={'dbn':dbn,'name':s['name'],'borough':s['borough'] or BORO_LETTER.get(dbn[2:3]),'district':s['district'],
           'address':s['address'],'type':s['type'],'levels':s['levels'],'grades':s['grades'],
           'zoned':{k:v for k,v in zone_meta.get(dbn,{}).items()},'reach':reach,'program_count':len(ps),
           'accessibility':s['accessibility'],'myschools_id':s['myschools_id']}
    st=s.get('stats') or {}
    if st:
        n=st.get('students'); rg=st.get('enrollment_range') or ''
        lo=int(re.match(r'(\d+)',rg).group(1)) if re.match(r'\d+',rg) else None
        base=n if n is not None else lo
        if base is not None: st['size']='small' if base<500 else 'medium' if base<1000 else 'large'
        st.pop('enrollment_range',None)
        props['stats']=st
    if s.get('home_based'): props['home_based']=True
    if not props['grades']: del props['grades']
    if not props['zoned']: del props['zoned']
    feats.append({'type':'Feature','geometry':{'type':'Point','coordinates':[round(s['lng'],5),round(s['lat'],5)]},'properties':props})
json.dump({'type':'FeatureCollection','name':'schools','features':feats},open(f'{OUT}/schools.json','w'),separators=(',',':'))
os.makedirs(f'{OUT}/programs',exist_ok=True)
for lvl in LORDER:
    sub={d:[p for p in ps if p['level']==lvl] for d,ps in programs.items()}
    sub={d:v for d,v in sub.items() if v}
    json.dump(sub,open(f'{OUT}/programs/{lvl}.json','w'),separators=(',',':'))
if os.path.exists(f'{OUT}/programs.json'): os.remove(f'{OUT}/programs.json')
print('schools',len(schools),'mapped',len(feats),'nogeo',nogeo,'programs',sum(len(v) for v in programs.values()))
print('levels',collections.Counter(l for f in feats for l in f['properties']['levels']))
print('other-condition groups',len(unmatched)); [print('  ',v,k) for k,v in unmatched.most_common(30)]
zdbn=set(d for f in zes+zms+zhs for d in f['properties']['dbns'])
print('zone dbns not in MySchools:',sorted(zdbn-set(schools))[:40], len(zdbn-set(schools)))
