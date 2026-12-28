# Passive opportunity cost | 2026-12-28 ET

Exploratory benchmarks only. No formal attempt. SPY and QQQ each had 6,539 adjusted daily closes in the public Yahoo chart feed from Jan 3, 2000 to Dec 31, 2025. Buy at first close and liquidate at last, subtracting 2 bp per side. Fully invested annualized growth was 8.03% and 8.15% respectively. Daily peak losses were 55.19% and 82.96%. With an initial quarter allocation, no rebalancing and zero idle yield, drawdowns were 17.87% and 24.30%. Weights drift. Neither meets the strict risk limit. Among 24 overlapping three-calendar-year windows starting each January at the first close and ending at the last December close, fully invested SPY beat the rolling yield proxy in 19 and QQQ in 20. These are dependent observations. Start-date sensitivity is particularly large around the technology bubble. No claim of future alpha. Use the broader index as a research benchmark and retain bills as the hurdle.

Reproduction uses SPY.json and QQQ.json from Yahoo finance chart v8, period1 946684800, period2 1767225600, interval 1d. Use rates.csv from FRED DGS3MO from 1999-12-01 through 2025-12-31. Public data can be revised. No live runner or trading logic included.

```python
import pandas as pd, numpy as np,json
from pathlib import Path
r=pd.read_csv('rates.csv',index_col=0,parse_dates=True).iloc[:,0].dropna()
def bills(t,end):
 b=1
 while t<end:
  j=r.index.searchsorted(t)-1
  assert 0<(t-r.index[j]).days<=7
  u=min(t+pd.Timedelta(days=91),end)
  b*=1+r.iloc[j]/100*(u-t).days/365
  t=u
 return b
for s in ('SPY','QQQ'):
 a=json.loads(Path(s+'.json').read_bytes())['chart']['result'][0]
 dates=pd.to_datetime(a['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()
 z=pd.Series(a['indicators']['adjclose'][0]['adjclose'],index=dates)
 assert z.index.is_unique and z.index.is_monotonic_increasing and (z>0).all()
 print(s,len(z),dates[0],dates[-1])
 b=bills(dates[0],dates[-1]);print('bills',b)
 for pct in [1,.25]:
  v=1-pct+pct*z/z.iloc[0]*.9998
  v.iloc[-1]-=(v.iloc[-1]-1+pct)*.0002
  print(pct,round((v.iloc[-1]-1)*100,2),round(100*(v.iloc[-1]**(365.25/(dates[-1]-dates[0]).days)-1),2),round((1-v/v.cummax().clip(lower=1)).max()*100,2))
 for n in [1,3,5]:
  out=[]
  for year in range(2000,2027-n):
   p=z.loc[str(year):str(year+n-1)]
   assert len(p)>240*n
   gross=p.iloc[-1]/p.iloc[0]*.9998**2-1
   rate=bills(p.index[0],p.index[-1])-1
   out.append([gross,rate])
  m=np.array(out)
  print(n,len(m),'beat full and quarter',sum(m[:,0]>m[:,1]),sum(.25*m[:,0]>m[:,1]),'negative',sum(m[:,0]<0))
```
