"""Can public payment reports predict how late a company will pay NEXT period?
Decision date = first day of the target period. Only reports already FILED by then are used."""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor as R, HistGradientBoostingClassifier as C
from sklearn.metrics import mean_absolute_error as mae, roc_auc_score as auc, average_precision_score as ap, brier_score_loss as brier
LATE='% Invoices not paid within agreed terms'; HIGH=50; TEST=pd.Timestamp('2025-01-01')
d=pd.read_csv('data/payment_practices.csv',low_memory=False)
d=d.rename(columns={'Company number':'co',LATE:'late','Average time to pay':'days','% Invoices paid within 30 days':'p30',
 '% Invoices paid later than 60 days':'p60','% Invoices not paid due to dispute':'disp','Shortest (or only) standard payment period':'term',
 'Maximum contractual payment period':'maxterm','E-Invoicing offered':'einv','Supply-chain financing offered':'scf'})
for a,b in (('Start date','start'),('End date','end'),('Filing date','filed')): d[b]=pd.to_datetime(d[a])
n0=len(d); d=d[d.late.notna()]; n1=len(d)
L=(d.end-d.start).dt.days; d=d[L.between(60,400)&(d.filed>=d.end)&(d.start>='2017-01-01')]; n2=len(d)
d=d.sort_values('filed').drop_duplicates(['co','end'],keep='last'); print('rows raw/with data/valid dates/deduped',n0,n1,n2,len(d))
d.loc[~d.days.between(0,365),'days']=np.nan
for c in ('term','maxterm'): d.loc[~d[c].between(0,365),c]=np.nan
for c in ('einv','scf'): d[c]=d[c].astype(str).str.lower().map({'true':1.,'false':0.})
F=['late','days','p30','p60','disp','term','maxterm','einv','scf']
rows=[]
for co,g in d.sort_values('end').groupby('co',sort=False):
    V=g[F].to_numpy(float); s,e,f=g.start.to_numpy(),g.end.to_numpy(),g.filed.to_numpy()
    for i in range(len(g)):
        k=np.flatnonzero((f<=s[i])&(e<s[i]))
        if not len(k): continue
        h=V[k,0]; a=k[-1]
        rows.append([co,s[i],f[i],V[i,0],*V[a],h[-2] if len(h)>1 else np.nan,h.mean(),h[-4:].mean(),h.std() if len(h)>1 else np.nan,len(h),(s[i]-e[a])/np.timedelta64(1,'D'),pd.Timestamp(s[i]).month])
X=[f'last_{c}' for c in F]+['prev_late','mean_late','mean4_late','std_late','n_reports','age_days','month']
t=pd.DataFrame(rows,columns=['co','start','filed','y']+X)
tr=t[t.filed<TEST]; te=t[t.start>=TEST]
cut=pd.Timestamp('2024-01-01'); fit=tr[tr.filed<cut]; cal=tr[tr.start>=cut]
print('train',len(tr),'test',len(te),'test companies',te.co.nunique(),'test high-risk share',round((te.y>=HIGH).mean(),3))
kw=dict(max_iter=250,learning_rate=.05,min_samples_leaf=50,random_state=0)
P={'everyone = median':np.full(len(te),tr.y.median()),'last report':te.last_late.values,'mean of last 4':te.mean4_late.values,
   'MODEL':R(loss='absolute_error',**kw).fit(tr[X],tr.y).predict(te[X]).clip(0,100)}
p=C(**kw).fit(tr[X],tr.y>=HIGH).predict_proba(te[X])[:,1]; yb=(te.y>=HIGH).values
print('\nlate % next period: MAE (points) | AUC and avg precision for "at least half paid late"')
for k,v in P.items(): print(f'{k:20s} MAE {mae(te.y,v):5.2f}  AUC {auc(yb,v):.3f}  AP {ap(yb,v):.3f}')
print(f'{"MODEL classifier":20s} {"":9s}  AUC {auc(yb,p):.3f}  AP {ap(yb,p):.3f}  Brier {brier(yb,p):.4f} (base rate {brier(yb,np.full(len(p),(tr.y>=HIGH).mean())):.4f})')
E=pd.DataFrame({'co':te.co.values,'m':abs(te.y.values-P['MODEL']),'l':abs(te.y.values-P['last report']),'a':abs(te.y.values-P['mean of last 4'])})
g=E.groupby('co').agg(m=('m','sum'),l=('l','sum'),a=('a','sum'),n=('m','size')).to_numpy(float); rng=np.random.default_rng(0)
B=[]
for _ in range(1000):
    z=g[rng.integers(0,len(g),len(g))].sum(0); B.append(((z[1]-z[0])/z[3],(z[2]-z[0])/z[3]))
print('MAE gain vs last report / vs mean4, 95% CI by company:',np.percentile(B,[2.5,97.5],axis=0).round(2).T.tolist())
q=[R(loss='quantile',quantile=a,**kw).fit(fit[X],fit.y) for a in (.1,.9)]
lo,hi=q[0].predict(cal[X]),q[1].predict(cal[X]); s=np.maximum(lo-cal.y,cal.y-hi); adj=np.quantile(s,.8)
lo,hi=(q[0].predict(te[X])-adj).clip(0,100),(q[1].predict(te[X])+adj).clip(0,100)
print(f'80% interval: covers {((te.y>=lo)&(te.y<=hi)).mean():.1%}, median width {np.median(hi-lo):.0f} points')
print('\ncalibration (predicted -> actual high-risk):'); print(pd.DataFrame({'p':p,'y':yb}).groupby(pd.cut(p,[0,.05,.2,.4,.6,.8,1]),observed=True).agg(pred=('p','mean'),actual=('y','mean'),n=('y','size')).round(3).to_string())
ch=(te.last_late<HIGH).values
print(f'\nonly companies that looked OK last time: n={ch.sum()}, turned high-risk {yb[ch].mean():.1%}, AUC last {auc(yb[ch],te.last_late[ch]):.3f} mean4 {auc(yb[ch],te.mean4_late[ch]):.3f} model {auc(yb[ch],p[ch]):.3f}')
