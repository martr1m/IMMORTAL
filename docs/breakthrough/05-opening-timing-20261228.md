# Opening signal timing check • December 28, 2026

Evidence type: synthetic negative control. No actual prices, formal attempts, orders or new datasets.

Public educational references include TJR (YouTube 8PYgFVB0GHE), Al Brooks (yGDYNoY3b68), SMB Capital (CAAIzHsKsYM) and a third-party critique (om9_ic3-kio). See also Zarattini, Barbon and Aziz, SSRN 4729284, and QuantConnect research 18444. Creator performance is unverified. These simplified teaching examples do not reproduce any full system. The academic basket and the single-instrument examples cannot be equated.

Generate 100,000 independent artificial sessions, increments uniform integer basis points from -10 to +10 with no drift. No opening auction, volume, catalyst, bid/ask process or equity series. Compute first occurrence of each generic trigger per path and a ten-step arithmetic move. Compare impossible entry one step before the confirming close with entry one step after. The latter has theoretical conditional expectation zero by construction. Illustrative 4 and 8 bp total costs each charged once. Marginal normal intervals are unadjusted for multiple comparisons. The small negative breakout reading excludes zero at nominal 95% but does not survive a three-test Bonferroni correction. Rules share paths and counts cannot be summed. The timing artifact is the finding. No conclusion about market returns.

The separate expectancy calculation uses rounded figures reported by a third-party video. The final hurdle examples use constant quarter allocation, illustrative 4% bills, equal trade outcomes and zero idle yield. No venue or policy change.

## Output

```
breakout 70487 early, honest, 95% interval, net 4bp, net 8bp
6.7927 -0.2006 -0.3418 -0.0594 -4.2006 -8.2006
reclaim 54605 early, honest, 95% interval, net 4bp, net 8bp
6.942 0.0763 -0.084 0.2365 -3.9237 -7.9237
confirmed 52027 early, honest, 95% interval, net 4bp, net 8bp
6.0751 0.103 -0.0609 0.2669 -3.897 -7.897
reported TJR proxy expectation, required win rate -0.15000000000000002 0.42000000000000004
50 bill tie +4bp cost, 3x cost floor (bp) 35.389 12
100 bill tie +4bp cost, 3x cost floor (bp) 19.691 12
200 bill tie +4bp cost, 3x cost floor (bp) 11.845 12
```

## Reproduce

```python
"""Python 3, NumPy 2.3.5. Illustrative null checks only. No market data."""
import numpy as np
rng=np.random.default_rng(20261228)
def select(x):
    # x columns 0 to 60. First five synthetic minutes set reference levels.
    high=x[:,:6].max(1)[:,None]
    low=x[:,:6].min(1)[:,None]
    prev=x[:,5:30]
    cur=x[:,6:31]
    breakout=(cur>high)&(prev<=high)
    reclaim=(prev<low)&(cur>=low)
    # Sweep then a close above both prior closes, after reclaim
    seen=np.zeros_like(reclaim)
    seen[:,1:]=np.maximum.accumulate(reclaim[:,:-1],axis=1)
    confirm=seen&(cur>np.maximum(prev,x[:,4:29]))
    return breakout,reclaim,confirm
def evaluate(x):
    for mask in select(x):
        i=np.flatnonzero(mask.any(1))
        t=6+mask[i].argmax(1)
        # Fixed ten minutes, entry one full minute after close.
        legit=x[i,t+11]-x[i,t+1]
        invalid=x[i,t+9]-x[i,t-1] # impossible, buys before confirmation
        yield np.array([len(i),legit.sum(),(legit**2).sum(),invalid.sum()])
out=np.zeros((3,4))
for _ in range(100):
    increments=rng.integers(-10,11,size=(1000,60))
    x=np.c_[np.zeros(1000,dtype=int),increments.cumsum(1)]
    changed=x.copy()
    changed[:,31:]+=999
    assert all(np.array_equal(a,b) for a,b in zip(select(x),select(changed)))
    out+=np.array(list(evaluate(x)))
for name,(n,s,s2,bad) in zip(('breakout','reclaim','confirmed'),out):
    m=s/n
    h=1.96*((s2/n-m*m)/(n-1))**.5
    print(name,int(n),'early, honest, 95% interval, net 4bp, net 8bp')
    print(*(round(v,4) for v in [bad/n,m,m-h,m+h,m-4,m-8]))
    assert abs(m)<3*h/1.96
print('reported TJR proxy expectation, required win rate',.36*1.45-.64*1.05,1.05/(1.45+1.05))
for n in [50,100,200]:
    r=40000*(1.04**(1/n)-1)
    print(n,'bill tie +4bp cost, 3x cost floor (bp)',round(r+4,3),12)
```
