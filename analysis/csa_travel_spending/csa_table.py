"""Resident domestic air-fare spending per capita by CSA (CBSA where a county is in no CSA),
with 2024 Census population and IRS SOI TY2022 AGI per capita for comparison."""
import pandas as pd, numpy as np
pd.set_option('display.width',250)
air=pd.read_csv('out/resident_air_by_airport.csv')
m=pd.read_csv('out/airport_csa.csv',dtype=str)
m.loc[m.Origin=='PBI','fips']='12099'
x=pd.read_excel('ref/list1_2023.xlsx',header=2,dtype=str).dropna(subset=['FIPS State Code'])
x['fips']=x['FIPS State Code']+x['FIPS County Code']
x=x[['fips','CBSA Code','CBSA Title','CSA Code','CSA Title']]
m=m[['Origin','name','fips']].merge(x,on='fips',how='left')
air=air.merge(m,left_on='apt',right_on='Origin',how='left')
pop=pd.read_csv('ref/co-est2024-alldata.csv',encoding='latin-1',dtype={'STATE':str,'COUNTY':str},usecols=['SUMLEV','STATE','COUNTY','POPESTIMATE2024'])
pop=pop[pop.SUMLEV==50]; pop['fips']=pop.STATE+pop.COUNTY
pop=pop.merge(x,on='fips',how='left')
print('county pop unmatched to delineation (non-CBSA):',pop['CBSA Code'].isna().sum(), 'US pop',pop.POPESTIMATE2024.sum())
irs=pd.read_csv('ref/irs/22incyallnoagi.csv',dtype={'STATEFIPS':str,'COUNTYFIPS':str},usecols=['STATEFIPS','COUNTYFIPS','N1','A00100'],encoding='latin-1')
irs['fips']=irs.STATEFIPS.str.zfill(2)+irs.COUNTYFIPS.str.zfill(3); irs=irs[irs.COUNTYFIPS.astype(int)>0]
pop=pop.merge(irs[['fips','A00100']],on='fips',how='left')
# area = CSA if any, else CBSA
for d in (air,pop):
    d['area']=d['CSA Title'].fillna(d['CBSA Title']); d['is_csa']=d['CSA Title'].notna()
P=pop.groupby(['area','is_csa']).agg(pop=('POPESTIMATE2024','sum'),agi=('A00100','sum')).reset_index()
A=air.groupby('area').agg(rt_rev=('rt_rev','sum'),ow_rev=('ow_rev','sum'),res_rev=('res_rev','sum'),rt_trips=('rt_trips','sum'),ow_dirtrips=('ow_dirtrips','sum'),ow_raw=('ow_rev_origin_raw','sum'),airports=('apt',lambda s:' '.join(s[air.loc[s.index,'res_rev']>2e7]))).reset_index()
T=P.merge(A,on='area',how='left').fillna({'res_rev':0})
T['air_pc']=T.res_rev/T['pop']; T['rt_pc']=T.rt_rev/T['pop']; T['raw_pc']=(T.rt_rev+T.ow_raw)/T['pop']
T['trips_pc']=(T.rt_trips+T.ow_dirtrips/2)/T['pop']
T['avg_fare']=T.res_rev/(T.rt_trips+T.ow_dirtrips/2)
T['agi_pc']=T.agi*1000/T['pop']
T.to_csv('out/csa_air_spend.csv',index=False)
us=air.res_rev.sum()/pop.POPESTIMATE2024.sum(); print('US resident domestic air fare per capita: %.0f'%us)
cols=['area','pop','air_pc','rt_pc','raw_pc','trips_pc','avg_fare','agi_pc','airports']
f=lambda d:d[cols].assign(pop=(d['pop']/1e6).round(2)).round({'air_pc':0,'rt_pc':0,'raw_pc':0,'trips_pc':2,'avg_fare':0,'agi_pc':-2}).to_string(index=False)
big=T[T.is_csa&(T['pop']>=1e6)].sort_values('air_pc',ascending=False)
print('\nCSAs >=1M pop, top 25 by resident domestic airfare per capita'); print(f(big.head(25)))
print('\nCSAs 250k-1M, top 12'); print(f(T[T.is_csa&(T['pop']<1e6)&(T['pop']>=2.5e5)].sort_values('air_pc',ascending=False).head(12)))
print('\nCSAs <250k, top 10'); print(f(T[T.is_csa&(T['pop']<2.5e5)].sort_values('air_pc',ascending=False).head(10)))
print('\nNon-CSA metros >=500k, top 10'); print(f(T[~T.is_csa&(T['pop']>=5e5)].sort_values('air_pc',ascending=False).head(10)))
print('\nCSAs >=1M by AGI per capita (IRS TY2022)'); print(big.sort_values('agi_pc',ascending=False)[['area','pop','agi_pc','air_pc']].head(12).round(0).to_string(index=False))
print('\ncorr(air_pc, agi_pc) among CSAs>=1M:',big[['air_pc','agi_pc']].corr().iloc[0,1].round(2))
