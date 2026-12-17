"""Map each DB1B home airport to its county (point-in-polygon on Census county shapes),
then to its CBSA / CSA (OMB July 2023 delineation). Needs: pip install shapely pyshp."""
import pandas as pd, shapefile
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
d=pd.read_csv('out/resident_air_by_airport.csv')
ap=d.rename(columns={'apt':'Origin','rt_trips':'pax'})[['Origin','pax']]
oa=pd.read_csv('ref/airports.csv',usecols=['iata_code','latitude_deg','longitude_deg','name','type','iso_country','scheduled_service'])
oa=oa[oa.iata_code.notna()]
oa['rank']=oa['type'].map({'large_airport':0,'medium_airport':1,'small_airport':2}).fillna(3)
oa=oa.sort_values('rank').drop_duplicates('iata_code')
ap=ap.merge(oa,left_on='Origin',right_on='iata_code',how='left')
print('unmatched airports:',ap[ap.latitude_deg.isna()].sort_values('pax',ascending=False).head(10)[['Origin','pax']].to_dict('records'))
sf=shapefile.Reader('ref/county/cb_2023_us_county_5m')
geoms=[shape(s) for s in sf.shapes()]; recs=[r.as_dict() for r in sf.records()]
tree=STRtree(geoms)
def fips(lat,lon):
    if pd.isna(lat): return None
    p=Point(lon,lat)
    for i in tree.query(p):
        if geoms[i].contains(p): return recs[i]['GEOID']
    i=tree.nearest(p)
    return recs[i]['GEOID'] if geoms[i].distance(p)<0.05 else None
ap['fips']=[fips(a,b) for a,b in zip(ap.latitude_deg,ap.longitude_deg)]
x=pd.read_excel('ref/list1_2023.xlsx',header=2,dtype=str).dropna(subset=['FIPS State Code'])
x['fips']=x['FIPS State Code']+x['FIPS County Code']
x=x[['fips','CBSA Code','CBSA Title','CSA Code','CSA Title']]
ap=ap.merge(x,on='fips',how='left')
ap[['Origin','name','pax','fips','CBSA Code','CBSA Title','CSA Code','CSA Title']].to_csv('out/airport_csa.csv',index=False)
print(ap.sort_values('pax',ascending=False).head(45)[['Origin','pax','fips','CSA Title','CBSA Title']].to_string())
print('pax share with no county:',ap[ap.fips.isna()].pax.sum()/ap.pax.sum())
