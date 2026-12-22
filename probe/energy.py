import sys, requests, os, json, re, io, traceback
import pandas as pd
from pathlib import Path
O=Path('probe/out'); O.mkdir(parents=True,exist_ok=True); K=os.environ['EIA_API_KEY']; H={"User-Agent":"Mozilla/5.0 (BMR-Com research; github actions)"}
def g(u,**k):
    try:
        r=requests.get(u,headers=H,timeout=120,**k); print(r.status_code,len(r.content),r.headers.get('content-type'),u[:150]); return r
    except Exception as e: print('ERR',u,e)
r=g('https://api.eia.gov/v2/steo/facet/seriesId/',params={'api_key':K})
f=[(x['id'],x.get('name')) for x in r.json()['response']['facets']]; (O/'steo_facets.txt').write_text('\n'.join(f'{a}\t{b}' for a,b in f)); print(len(f))
base='https://www.eia.gov/naturalgas/'
for u in [base+'importsexports/liquefactioncapacity/U.S.liquefactioncapacity.xlsx',base+'pipelines/EIA-NaturalGasPipelineProjects.xlsx',base+'pipelines/EIA-StatetoStateCapacity.xlsx',
          'https://www.eia.gov/petroleum/xls/EIA_LiqPipProject.xlsx','https://www.eia.gov/naturalgas/data.php','https://www.eia.gov/petroleum/data.php',base+'weekly/',
          'https://www.eia.gov/outlooks/steo/archives/nov26_base.xlsx','https://www.eia.gov/outlooks/steo/archives/dec24_base.xlsx','https://www.eia.gov/outlooks/steo/xls/STEO_m.xlsx','https://www.eia.gov/outlooks/steo/data.php']:
    r=g(u)
    if r is None or r.status_code!=200: continue
    n=re.sub(r'\W+','_',u.split('eia.gov/')[1])
    if r.content[:2]==b'PK':
        x=pd.read_excel(io.BytesIO(r.content),sheet_name=None,header=None)
        t=''
        for s,d in x.items(): t+=f'### {s} {d.shape}\n'+d.head(14).to_csv(index=False,header=False)[:3500]+'\n'
        (O/(n+'.txt')).write_text(t[:90000])
    else:
        (O/(n+'.html')).write_text(r.text[:400000])
q={'where':'1=1','returnCountOnly':'true','f':'json'}
for s in ['NaturalGas_InterIntrastate_Pipelines_US_EIA','Natural_Gas_Interstate_and_Intrastate_Pipelines','Crude_Oil_Trunk_Pipelines','CrudeOil_Pipelines_US_EIA','LiquifiedNaturalGas_ImportExportTerminals_US_EIA','Natural_Gas_Underground_Storage','Lng_ImportExportTerminals_US_EIA']:
    for h in ['https://services7.arcgis.com/FGr1D95XCGALKXqM/ArcGIS/rest/services/','https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/']:
        r=g(h+s+'/FeatureServer/0/query',params=q); 
        if r is not None: print(s,r.text[:200])
r=g('https://services7.arcgis.com/FGr1D95XCGALKXqM/ArcGIS/rest/services?f=json')
if r is not None: (O/'arcgis7.txt').write_text(r.text[:60000])
