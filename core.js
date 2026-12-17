/* NYC Schools Map — shared core: data loading, geography, admissions-priority logic, map helpers.
   No build step. Exposes window.NS. */
(function(){
const NS = window.NS = {};

/* ---------- vocabulary ---------- */
NS.LEVELS = {
  '3K':{label:'3-K',  long:'3-K (age 3)',          cls:'early', zone:'es', stage:'early'},
  'PK':{label:'Pre-K',long:'Pre-K (age 4)',        cls:'early', zone:'es', stage:'early'},
  'K': {label:'Kindergarten',long:'Kindergarten (elementary)', cls:'elem', zone:'es', stage:'elem'},
  'MS':{label:'Middle school',long:'Middle school (6th grade)',cls:'middle',zone:'ms', stage:'middle'},
  'HS':{label:'High school',long:'High school (9th grade)',   cls:'high', zone:'hs', stage:'high'},
  'GT':{label:'Gifted & Talented',long:'Gifted & Talented',   cls:'elem', zone:'es', stage:'elem'}
};
NS.TIERS = {
  zone:    {label:'Zoned',              short:'Your zone',   rank:1, desc:'Students who live in this school’s attendance zone'},
  district:{label:'District priority',  short:'Your district',rank:2, desc:'Students who live (or go to school) in the district'},
  borough: {label:'Borough priority',   short:'Your borough',rank:3, desc:'Students who live (or go to school) in the borough'},
  city:    {label:'Open citywide',      short:'Citywide',    rank:4, desc:'Any New York City resident'},
  no:      {label:'Not open to you',    short:'Not open',    rank:9, desc:'No priority group covers where you live'}
};
NS.BORO = {M:'Manhattan',X:'Bronx',K:'Brooklyn',Q:'Queens',R:'Staten Island'};

/* small inline icons so reach is never colour-only: filled dot, ring, double ring, globe, slash */
NS.reachIcon = t => ({
  zone:'<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="5" fill="currentColor"/></svg>',
  district:'<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="6" cy="6" r="1.6" fill="currentColor"/></svg>',
  borough:'<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.6" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="6" cy="6" r="2" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>',
  city:'<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.8" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M1.2 6h9.6M6 1.2c-2.4 2.6-2.4 7 0 9.6M6 1.2c2.4 2.6 2.4 7 0 9.6" fill="none" stroke="currentColor" stroke-width="1.2"/></svg>',
  no:'<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.8" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M2.6 9.4l6.8-6.8" stroke="currentColor" stroke-width="1.6"/></svg>'
}[t]||'');
NS.reachBadge = (t, text) => `<span class="reach ${t}">${NS.reachIcon(t)}${NS.esc(text||NS.TIERS[t].label)}</span>`;
NS.levelBadge = l => `<span class="lv ${NS.LEVELS[l].cls}">${NS.LEVELS[l].label}</span>`;
NS.esc = s => String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

/* ---------- data ---------- */
NS.data = {};
NS.load = async function(names, onProgress){
  const files = {schools:'data/schools.json', districts:'data/districts.json',
    boroughs:'data/boroughs.json', neighborhoods:'data/neighborhoods.json',
    zones_es:'data/zones-es.json', zones_ms:'data/zones-ms.json', zones_hs:'data/zones-hs.json'};
  let done=0;
  await Promise.all(names.map(async n=>{
    if(NS.data[n]) return;
    const r = await fetch(files[n]); NS.data[n] = await r.json();
    if(NS.data[n].features) NS.data[n].features.forEach(f=>{f.bbox=f.bbox||bboxOf(f.geometry)});
    done++; onProgress&&onProgress(done,names.length,n);
  }));
  if(NS.data.schools && !NS.byDbn){ NS.byDbn={}; NS.data.schools.features.forEach(f=>NS.byDbn[f.properties.dbn]=f); }
  return NS.data;
};

NS.data.programs={}; NS._pl={};
NS.loadPrograms = function(levels){
  return Promise.all(levels.map(l=>NS._pl[l]||(NS._pl[l]=fetch('data/programs/'+l+'.json').then(r=>r.json()).then(j=>{
    for(const [d,ps] of Object.entries(j)) (NS.data.programs[d]=NS.data.programs[d]||[]).push(...ps);
  }))));
};
/* ---------- geometry ---------- */
function bboxOf(g){let a=[180,90,-180,-90];const w=c=>{if(typeof c[0]==='number'){a[0]=Math.min(a[0],c[0]);a[1]=Math.min(a[1],c[1]);a[2]=Math.max(a[2],c[0]);a[3]=Math.max(a[3],c[1])}else c.forEach(w)};w(g.coordinates);return a}
function inRing(x,y,r){let i=false;for(let a=0,b=r.length-1;a<r.length;b=a++){const[xa,ya]=r[a],[xb,yb]=r[b];if(((ya>y)!==(yb>y))&&(x<(xb-xa)*(y-ya)/(yb-ya)+xa))i=!i}return i}
function inPoly(x,y,p){if(!inRing(x,y,p[0]))return false;for(let i=1;i<p.length;i++)if(inRing(x,y,p[i]))return false;return true}
NS.contains = (f,lng,lat)=>{const b=f.bbox;if(lng<b[0]||lng>b[2]||lat<b[1]||lat>b[3])return false;const g=f.geometry;return g.type==='Polygon'?inPoly(lng,lat,g.coordinates):g.coordinates.some(p=>inPoly(lng,lat,p))};
NS.hit = (fc,lng,lat)=>fc?fc.features.filter(f=>NS.contains(f,lng,lat)):[];
NS.dist = (a,b)=>{const R=3958.8,t=Math.PI/180,dLat=(b[1]-a[1])*t,dLng=(b[0]-a[0])*t;const h=Math.sin(dLat/2)**2+Math.cos(a[1]*t)*Math.cos(b[1]*t)*Math.sin(dLng/2)**2;return 2*R*Math.asin(Math.sqrt(h))};

/* Where does this point sit? -> borough, district, neighborhood, zones per level */
NS.locate = function(lng,lat){
  const d=NS.data, one=fc=>NS.hit(fc,lng,lat)[0];
  const b=one(d.boroughs), di=one(d.districts), n=one(d.neighborhoods);
  const ctx={lng,lat, borough:b&&b.properties.boroname, district:di&&+di.properties.district, nta:n&&n.properties.ntaname,
    zones:{es:NS.hit(d.zones_es,lng,lat), ms:NS.hit(d.zones_ms,lng,lat), hs:NS.hit(d.zones_hs,lng,lat)}};
  ctx.zoned={}; for(const k of ['es','ms','hs']) ctx.zoned[k]=[].concat(...ctx.zones[k].map(z=>z.properties.dbns||[]));
  ctx.inCity=!!b;
  return ctx;
};

/* ---------- admissions-priority logic ----------
   A program has ordered priority groups. Each group has a geographic tier (zone/district/borough/city)
   or a non-geographic condition (current students, siblings, ELLs...). For a given home location we find
   the best-ordered group that the location alone qualifies for. */
NS.COND = {sibling:'a sibling at the school',continuing:'already a student there',feeder:'attending a specific feeder school',
  income:'eligible for free or reduced-price lunch',ell:'an English Language Learner',disability:'a student with a disability',staff:'a child of staff','part-district':'in a specific part of the district',other:'meeting a specific condition'};
/* geography only: does the home location satisfy this group's place requirement? */
NS.geoOK = function(g, prog, school, ctx){
  if(!ctx||!ctx.inCity) return false;
  const lvl=NS.LEVELS[prog.level]; const zk=lvl?lvl.zone:'es';
  switch(g.tier){
    case 'zone': return (g.zone_dbns||[school.dbn]).some(d=>ctx.zoned[zk].includes(d));
    case 'district': return (g.districts||[school.district]).includes(ctx.district);
    case 'borough': return (g.boroughs||[school.borough]).includes(ctx.borough);
    case 'city': return true;
    default: return false;
  }
};
NS.qualifies = (g,prog,school,ctx)=>!(g.conditions&&g.conditions.length) && NS.geoOK(g,prog,school,ctx);
/* best group by address alone, plus the best higher group you might reach with a condition (sibling etc.) */
NS.standing = function(prog, school, ctx){
  const gs=prog.groups||[];
  if(!gs.length) return {tier:'city', order:null, of:0, label:'Open to NYC residents', odds:''};
  let maybe=null;
  for(const g of gs){
    if(NS.qualifies(g,prog,school,ctx)) return {tier:g.tier, order:g.order, of:gs.length, label:g.label, odds:g.odds||'', group:g, maybe};
    if(!maybe && g.conditions && NS.geoOK(g,prog,school,ctx)) maybe=g;
  }
  return {tier:'no', order:null, of:gs.length, label:'No priority group matches your address', odds:'', maybe};
};
/* widest geographic reach of a program, independent of the viewer */
NS.reach = function(prog){
  const t=(prog.groups||[]).map(g=>g.tier);
  return t.includes('city')?'city':t.includes('borough')?'borough':t.includes('district')?'district':t.includes('zone')?'zone':(t.length?'other':'city');
};
NS.topTier = prog => (prog.groups&&prog.groups[0]&&prog.groups[0].tier)||'city';
NS.programsFor = (dbn, level) => ((NS.data.programs||{})[dbn]||[]).filter(p=>!level||p.level===level);

/* ---------- search: neighborhoods + schools locally; addresses via NYC GeoSearch when hosted ---------- */
NS.searchLocal = function(q, limit=8){
  q=q.trim().toLowerCase(); if(q.length<2) return [];
  const out=[];
  for(const f of (NS.data.neighborhoods||{features:[]}).features){const n=f.properties.ntaname; if(n.toLowerCase().includes(q)&&+f.properties.ntatype===0) out.push({kind:'Neighborhood',label:n,sub:f.properties.boroname,center:center(f)})}
  for(const f of (NS.data.schools||{features:[]}).features){const p=f.properties; if(p.name.toLowerCase().includes(q)||p.dbn.toLowerCase()===q||(p.short||'').toLowerCase().includes(q)) out.push({kind:'School',label:p.name,sub:p.dbn+' · '+p.address,center:f.geometry.coordinates,dbn:p.dbn})}
  return out.slice(0,limit);
};
NS.geocode = async function(q){
  try{
    const r=await fetch('https://geosearch.planninglabs.nyc/v2/autocomplete?text='+encodeURIComponent(q));
    const j=await r.json();
    return (j.features||[]).slice(0,5).map(f=>({kind:'Address',label:f.properties.label.replace(/, New York, NY, USA$/,''),sub:f.properties.borough,center:f.geometry.coordinates}));
  }catch(e){ NS.geocodeBlocked=true; return []; }
};
function center(f){const g=f.geometry;const polys=g.type==='Polygon'?[g.coordinates]:g.coordinates;let best=null,ba=-1;
  for(const p of polys){const b=bboxOf({coordinates:p});const a=(b[2]-b[0])*(b[3]-b[1]);if(a>ba){ba=a;best={p,b}}}
  const {p,b}=best; const cy=(b[1]+b[3])/2; // scanline through the middle: midpoint of the widest inside span
  const xs=[];for(const r of p)for(let i=0,j=r.length-1;i<r.length;j=i++){const[x1,y1]=r[i],[x2,y2]=r[j];if((y1>cy)!==(y2>cy))xs.push(x1+(cy-y1)*(x2-x1)/(y2-y1))}
  xs.sort((a,b)=>a-b);let bw=-1,bx=(b[0]+b[2])/2;for(let i=0;i+1<xs.length;i+=2){if(xs[i+1]-xs[i]>bw){bw=xs[i+1]-xs[i];bx=(xs[i]+xs[i+1])/2}}
  return [bx,cy]}
NS.center=center;

/* Search box widget: input + listbox, keyboard accessible */
NS.searchBox = function(input, list, onPick){
  let items=[], idx=-1, t;
  const render=()=>{ list.hidden=!items.length; input.setAttribute('aria-expanded',items.length?'true':'false');
    list.innerHTML=items.map((it,i)=>`<li role="option" id="${list.id}-${i}" aria-selected="${i===idx}" data-i="${i}"><b>${NS.esc(it.label)}</b><br><small>${NS.esc(it.kind)} · ${NS.esc(it.sub||'')}</small></li>`).join('');
    if(idx>=0) input.setAttribute('aria-activedescendant',`${list.id}-${idx}`); else input.removeAttribute('aria-activedescendant'); };
  const pick=i=>{const it=items[i]; if(!it) return; input.value=it.label; items=[]; idx=-1; render(); onPick(it);};
  input.setAttribute('role','combobox'); input.setAttribute('aria-autocomplete','list'); input.setAttribute('aria-controls',list.id);
  list.setAttribute('role','listbox');
  input.addEventListener('input',()=>{clearTimeout(t); const q=input.value; t=setTimeout(async()=>{
    items=NS.searchLocal(q,6); idx=-1; render();
    if(/\d/.test(q)&&q.length>4&&!NS.geocodeBlocked){ const a=await NS.geocode(q); if(input.value===q){items=a.concat(items).slice(0,8); render();} }
  },160)});
  input.addEventListener('keydown',e=>{
    if(e.key==='ArrowDown'){idx=Math.min(items.length-1,idx+1);render();e.preventDefault()}
    else if(e.key==='ArrowUp'){idx=Math.max(0,idx-1);render();e.preventDefault()}
    else if(e.key==='Enter'){ if(items.length){pick(idx<0?0:idx);e.preventDefault()} }
    else if(e.key==='Escape'){items=[];render()}
  });
  list.addEventListener('click',e=>{const li=e.target.closest('li'); if(li) pick(+li.dataset.i)});
};

/* ---------- map ---------- */
NS.lastZoom = def => { try{const z=+sessionStorage.getItem('ns-zoom'); return z>=12&&z<=17?z:def;}catch(e){return def;} };
NS.color = name => { const el=document.createElement('i'); el.style.color=`var(${name})`; el.style.display='none'; document.body.appendChild(el); const c=getComputedStyle(el).color; el.remove(); return c; };
NS.palette = () => Object.fromEntries(['--water','--land','--land-line','--ink','--ink-2','--bg','--line','--brand','--accent','--early','--elem','--middle','--high','--r-zone','--r-district','--r-borough','--r-city','--r-no','--bg-3'].map(n=>[n.slice(2),NS.color(n)]));
NS.makeMap = function(el, opts={}){
  const touch=matchMedia('(pointer:coarse)').matches;
  L.Canvas.prototype.options.tolerance = touch?14:2; // bigger hit area for fingers, in every pane's canvas
  const map=L.map(el,{zoomControl:true,preferCanvas:true,minZoom:10,maxZoom:18,zoomSnap:.25,
    maxBounds:[[40.40,-74.40],[41.00,-73.55]],attributionControl:true});
  map.attributionControl.setPrefix(false).addAttribution('NYC Open Data · NYC Public Schools (MySchools)');
  map.fitBounds([[40.50,-74.26],[40.92,-73.70]]);
  map.on('zoomend',()=>{try{sessionStorage.setItem('ns-zoom',map.getZoom())}catch(e){}});
  const P=NS.palette();
  map._ns={P};
  map.createPane('base').style.zIndex=200;
  map.createPane('zones').style.zIndex=300;
  map.createPane('lines').style.zIndex=350;
  map.createPane('pts').style.zIndex=420;
  L.geoJSON(NS.data.boroughs,{pane:'base',interactive:false,style:{fillColor:P.land,fillOpacity:1,color:P['land-line'],weight:1}}).addTo(map);
  if(opts.neighborhoodLines!==false && NS.data.neighborhoods)
    L.geoJSON(NS.data.neighborhoods,{pane:'base',interactive:false,style:{fill:false,color:P['land-line'],weight:.5,opacity:.6}}).addTo(map);
  return map;
};
NS.pinIcon = () => L.divIcon({className:'',html:'<div class="pin" role="img" aria-label="Your location"></div>',iconSize:[22,22],iconAnchor:[11,11]});
NS.levelColor = (P,l)=>P[{early:'early',elem:'elem',middle:'middle',high:'high'}[NS.LEVELS[l].cls]];

/* theme follow: reload styles when the host flips data-theme */
NS.onTheme = fn => { new MutationObserver(fn).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']}); matchMedia('(prefers-color-scheme: dark)').addEventListener('change',fn); };

/* shared header + footer */
NS.LOGO='<svg width="28" height="28" viewBox="0 0 26 26" aria-hidden="true"><rect width="26" height="26" rx="7" fill="var(--brand)"/><path d="M6 17.5 13 7l7 10.5" fill="none" stroke="#fff" stroke-width="2.6" stroke-linejoin="round"/><circle cx="13" cy="17.5" r="2.4" fill="var(--accent)"/></svg>';
NS.header = function(active){
  const links=[['index.html','Find schools'],['explore.html','Explore the map'],['data.html','About the data']];
  return `<a class="skip" href="#main">Skip to content</a><header class="top"><a class="mark" href="index.html">${NS.LOGO}<span>NYC School Map</span></a><nav aria-label="Main">${links.map(([h,t])=>`<a href="${h}"${h===active?' aria-current="page"':''}>${t}</a>`).join('')}</nav></header>`;
};
NS.footer = () => `<footer class="foot"><div class="wrap"><p><b>NYC School Map</b> is an independent guide, not an official NYC Public Schools site. Admissions rules change each year: always confirm on <a href="https://www.myschools.nyc/en/">MySchools</a> before you apply.</p><p class="small">Data: NYC Public Schools MySchools directory (2026-27 programs and priority groups) and NYC Open Data (2024-25 school zones, school districts, borough and neighborhood boundaries). <a href="data.html">About the data</a> · <a href="data.html#developers">For developers and AI agents</a></p></div></footer>`;
})();

/* ---------- phone helpers ---------- */
NS.isPhone = () => matchMedia('(max-width:820px)').matches;
// add a "Key" toggle to a legend; collapsed by default on phones
NS.legendKey = lg => {
  if(lg.dataset.open==null) lg.dataset.open = NS.isPhone() ? '0' : '1';
  const b=document.createElement('button'); b.className='keybtn'; b.type='button';
  const set=()=>{ const o=lg.dataset.open==='1'; lg.classList.toggle('closed',!o); b.setAttribute('aria-expanded',o); b.textContent=o?'Key ▾':'Key ▸'; };
  b.onclick=()=>{ lg.dataset.open = lg.dataset.open==='1'?'0':'1'; set(); };
  lg.prepend(b); set();
};
// bottom card for a tapped map point (phones)
NS.sheet = html => {
  let s=document.getElementById('sheet');
  if(!html){ if(s) s.remove(); return; }
  if(!s){ s=document.createElement('div'); s.id='sheet'; s.className='sheet'; s.setAttribute('role','dialog'); s.setAttribute('aria-label','Selected place'); document.body.appendChild(s); }
  s.innerHTML=`<button class="x" aria-label="Close">×</button>${html}`;
  s.querySelector('.x').onclick=()=>NS.sheet(null);
  s.querySelector('a,button:not(.x)')?.focus({preventScroll:true});
};

/* ---------- size & quality (official School Quality Snapshot via MySchools) ---------- */
NS.RATING = ['', 'Not meeting target', 'Fair', 'Good', 'Excellent'];
NS.sizeR = (s, base=5) => { const z=s&&s.stats&&s.stats.size; return z==='large'?base+3:z==='medium'?base+1:z==='small'?base-1:base; };
NS.statLine = s => { const t=s&&s.stats; if(!t) return ''; const a=[];
  if(t.students!=null) a.push(`${t.students.toLocaleString()} students`);
  if(t.instruction) a.push(`Instruction: ${NS.RATING[t.instruction]}`);
  return a.join(' · '); };
NS.meter = (label, v) => `<div class="meter"><span class="ml">${label}</span><span class="mb" role="img" aria-label="${label}: ${NS.RATING[v]||'not rated'}">${[1,2,3,4].map(i=>`<i class="${v&&i<=v?'on q'+v:''}"></i>`).join('')}</span><span class="mv">${v?NS.RATING[v]:'Not rated'}</span></div>`;

// on touch screens a hover tooltip turns the first tap into "show tooltip"; skip them there
NS.tip = (layer, html, opts={}) => (!opts.permanent && matchMedia('(pointer:coarse)').matches) ? layer : layer.bindTooltip(html, opts);
