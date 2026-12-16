import json, time, urllib.request, sys, os
out='/tmp/raw/ms'
for p in [1,6,4,5,2,8]:
    page=1; allr=[]
    while True:
        fn=f'{out}/p{p}_{page}.json'
        if os.path.exists(fn):
            d=json.load(open(fn))
        else:
            for attempt in range(4):
                try:
                    req=urllib.request.Request(f'https://myschools.nyc/en/api/v2/schools/process/{p}/?page={page}',headers={'Accept':'application/json','User-Agent':'nyc-schools-map-research/0.1'})
                    d=json.load(urllib.request.urlopen(req,timeout=60)); break
                except Exception as e:
                    print('err',p,page,e,flush=True); time.sleep(5)
            json.dump(d,open(fn,'w'))
            time.sleep(0.7)
        allr+=d['results']
        if not d.get('next'): break
        page+=1
    json.dump(allr,open(f'{out}/process_{p}.json','w'))
    print('done',p,len(allr),flush=True)
