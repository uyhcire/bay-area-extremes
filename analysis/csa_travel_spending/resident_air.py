"""Resident domestic air-fare spending by home airport from BTS DB1B (10% ticket sample).
Round trips -> itinerary origin airport (home). One-way directional markets A->B are split
between A and B using the directional shares of round-trip traffic on the same airport pair."""
import sys, zipfile, pandas as pd, numpy as np
def rd(path, cols):
    z=zipfile.ZipFile(path); n=[x for x in z.namelist() if x.endswith('.csv')][0]
    return pd.read_csv(z.open(n), usecols=cols)
res=[]
for q in sys.argv[2:]:
    t=rd(f'db1b/ticket_{q}.zip',['ItinID','Origin','RoundTrip','DollarCred','ItinFare','Passengers'])
    t=t[t.DollarCred==1].rename(columns={'Origin':'home'})
    m=rd(f'db1b/market_{q}.zip',['ItinID','Origin','Dest','Passengers','MktFare'])
    m=m.merge(t[['ItinID','home','RoundTrip']],on='ItinID',how='inner')
    m['rev']=m.MktFare*m.Passengers
    print(q,'ticket rev',(t.ItinFare*t.Passengers).sum()/1e8,'market rev',m.rev.sum()/1e8,flush=True)
    rt=m[m.RoundTrip==1]
    # resident RT spend by home airport (all markets of the itinerary)
    a=rt.groupby('home').agg(rt_rev=('rev','sum')).reset_index().rename(columns={'home':'apt'})
    a2=rt[rt.Origin==rt.home].groupby('home').Passengers.sum().rename('rt_trips').reset_index().rename(columns={'home':'apt'})
    # directional RT pair traffic: residents of O visiting D
    pair=rt[rt.Origin==rt.home].groupby(['Origin','Dest']).Passengers.sum().rename('fwd').reset_index()
    rev=pair.rename(columns={'Origin':'Dest','Dest':'Origin','fwd':'back'})
    ow=m[m.RoundTrip==0].groupby(['Origin','Dest']).agg(rev=('rev','sum'),pax=('Passengers','sum')).reset_index()
    ow=ow.merge(pair,on=['Origin','Dest'],how='left').merge(rev,on=['Origin','Dest'],how='left').fillna({'fwd':0,'back':0})
    tot=ow.fwd+ow.back
    ow['p']=np.where(tot>=20,ow.fwd/tot.where(tot>0,1),0.5)   # share of A->B one-ways bought by A residents
    o=(ow.assign(v=ow.rev*ow.p,n=ow.pax*ow.p).groupby('Origin')[['v','n']].sum().reset_index().rename(columns={'Origin':'apt'}))
    d=(ow.assign(v=ow.rev*(1-ow.p),n=ow.pax*(1-ow.p)).groupby('Dest')[['v','n']].sum().reset_index().rename(columns={'Dest':'apt'}))
    owr=pd.concat([o,d]).groupby('apt').sum().rename(columns={'v':'ow_rev','n':'ow_dirtrips'}).reset_index()
    owraw=m[m.RoundTrip==0].groupby('Origin').rev.sum().rename('ow_rev_origin_raw').reset_index().rename(columns={'Origin':'apt'})
    x=a.merge(a2,on='apt',how='outer').merge(owr,on='apt',how='outer').merge(owraw,on='apt',how='outer').fillna(0); x['q']=q
    res.append(x)
out=pd.concat(res).groupby('apt').sum(numeric_only=True).reset_index()
for c in out.columns[1:]: out[c]*=10   # 10% sample -> annual totals
out['res_rev']=out.rt_rev+out.ow_rev
out.to_csv(sys.argv[1],index=False)
print(out[['rt_rev','ow_rev','ow_rev_origin_raw','res_rev']].sum()/1e9)
print(out.sort_values('res_rev',ascending=False).head(15))
