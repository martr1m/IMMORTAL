"""Fixed, prospective paper screen. All times UTC. No order interfaces."""
from collections import defaultdict
from decimal import Decimal as D, localcontext, ROUND_DOWN
from hashlib import sha256
from math import prod, comb
from random import Random

from lab.crosscheck import verify
from lab.feed import validate

H = 3600000
N = 365
CAP = D(10000)
LOT = D("0.00000001")
FEE = D(".008")
SLIP = D(".0015")


def need(test, reason):
    if not test:
        raise ValueError(reason)


def read(get, h):
    r = get(h)
    if r is None:
        return None
    validate(r)
    need(0 <= r['start_ms']-h*H <= 120000 and r['recv_ms']<(h+1)*H, 'wrong slot')
    return r


def pressure(get, h):
    value = D(0)
    for i in range(h-24, h):
        r = read(get, i)
        if r is None:
            return None
        bid, ask = D(r['bid_size']), D(r['ask_size'])
        value += (bid-ask)/(bid+ask)
    return D(0) if abs(value)<D("1e-65") else value / 24


def mid(row):
    return (D(row['bid'])+D(row['ask']))/2


def executable(row, buy, k):
    center = mid(row)
    price = center+k*(D(row['ask' if buy else 'bid'])-center)
    need(price > 0, 'invalid stressed price')
    sign = 1 if buy else -1
    return price, price*(1+sign*SLIP*k)*(1+sign*FEE*k)


def pair(get, h, k):
    a, b = read(get, h), read(get, h+24)
    need(a and b, 'missing execution')
    ask, debit = executable(a, True, k)
    bid, credit = executable(b, False, k)
    # A veto on the entire experiment, never look ahead to shrink quantities.
    limit = D(a['ask_size'])
    for i in range(h,h+25):
        mark = read(get,i)
        need(mark is not None,'missing hourly mark')
        limit = min(limit,D(mark['bid_size']))
    return (debit, credit, limit, ask, bid, a['recv_ms'], b['recv_ms'],
            mid(a), mid(b))


def size(cash, debit, available):
    q = (cash/4/debit).quantize(LOT, rounding=ROUND_DOWN)
    # Do not select a more favorable population by omitting illiquid fills.
    need(q >= D('.0001') and q <= available, 'missed or partial fill')
    return q


def book(get, table, days, k):
    cash = peak = CAP
    draw = gross = cost = D(0)
    invested = duration = 0
    ledger = []
    for h in days:
        debit, credit, avail, ask, bid, entry, exit_time, m0, m1 = table[h]
        q = size(cash, debit, avail)
        base = cash
        cash -= q*debit
        for hour in range(h, h+25):
            row = read(get, hour)
            need(row is not None, 'missing hourly mark')
            need(D(row['bid_size']) >= q, 'insufficient liquidation depth')
            mark = cash + q*executable(row, False, k)[1]
            peak = max(peak, mark)
            draw = max(draw, 1-mark/peak)
        cash += q*credit
        duration += exit_time-entry
        invested += (exit_time-entry)*q*debit/base
        gross += (m1-m0)/m0
        cost += ((m1-m0)-(credit-debit))/m0
        ledger.append(dict(entry_ms=entry, exit_ms=exit_time, qty=str(q), ask=str(ask),
                           bid=str(bid), fee=str(k*FEE), slip=str(k*SLIP), net=str(cash-base)))
    need(len(ledger) >= 100, 'short ledger')
    verify(ledger, cash)
    total = N*48*H
    return dict(equity=cash, drawdown_sampled=draw, gross_mean=gross/len(days),
                cost_mean=cost/len(days), time_in_market=D(duration)/total,
                utilization=invested/total, fills=ledger)


def controls(table, days, observed):
    buckets = defaultdict(list)
    for h in table:
        buckets[h//24 % 7].append(h)
    groups = [(pool, len(set(pool).intersection(days))) for pool in buckets.values()]
    need(prod(comb(len(p), n) for p, n in groups) > 5000, 'control support')
    rng = Random(4001)
    seen = {days}
    outcomes = set()
    wins = 0
    evidence = sha256()
    for _ in range(250000):
        pick = tuple(sorted(h for pool, n in groups for h in rng.sample(pool, n)))
        if pick in seen:
            continue
        seen.add(pick)
        cash = CAP
        for h in pick:
            debit, credit, available = table[h][:3]
            cash += size(cash, debit, available)*(credit-debit)
        outcomes.add(cash)
        evidence.update((str(pick)+' '+str(cash)+'\n').encode())
        wins += cash < observed
        if len(seen)==5001:
            need(len(outcomes)>1, 'constant controls')
            return dict(beaten=wins, trials=5000, tail=(5001-wins)/5001,
                        family_two_tail=min(1, 2*(5001-wins)/5001), digest=evidence.hexdigest())
    raise ValueError('incomplete controls')


def screen(get, first, last):
    """Fixed horizon, no repeated interim return tests. Use a validated journal."""
    with localcontext() as ctx:
        ctx.prec = 80
        start = ((first+24+47)//48)*48
        horizon = start+N*48-24
        pool = {}
        unavailable = 0
        for h in range(start, min(last+1,horizon+1), 48):
            v = pressure(get, h)
            if v is None:
                unavailable += 1
            else:
                pool[h] = v
        out = dict(first_decision_hour=start, last_exit_hour=horizon, missing_signals=unavailable,
                   eligible=len(pool), formal=False, approved=False, rolling_bills='UNKNOWN',
                   idle_interest='UNKNOWN', books={})
        for name, direction in [('pressure',1),('absorption',-1)]:
            days = tuple(h for h,v in pool.items() if direction*v>0)
            closed = sum(bool(read(get,h) and read(get,h+24)) for h in days if h+24<=last)
            row = out['books'][name] = dict(decisions=len(days), paired_quotes=closed)
            if last < horizon:
                row['status']='COLLECTING'
                continue
            if unavailable or closed != len(days):
                row.update(status='BLOCKED',reason='incomplete calendar')
                continue
            if len(days)<100 or closed<100:
                row['status']='INSUFFICIENT'
                continue
            try:
                need(not unavailable, 'incomplete calendar')
                need(all(read(get,i) for i in range(start-24,horizon+1)), 'calendar gap')
                table = {h:pair(get,h,1) for h in pool}
                main = book(get,table,days,1)
                stress = book(get,{h:pair(get,h,2) for h in days},days,2)
                null = controls(table,days,main['equity'])
                gates = dict(count=len(main['fills'])>=100, triple=main['gross_mean']>=3*main['cost_mean'],
                             controls=null['beaten']>=4750, doubled=stress['equity']>CAP,
                             drawdown=main['drawdown_sampled']<D('.10'), bills='UNKNOWN')
                # Scenario only. Constant annual effective rate, not bill data.
                annual = D('.0445')
                idle = CAP
                cursor = read(get,start)['recv_ms']
                for f in main['fills']:
                    idle *= (1+annual)**(D(f['entry_ms']-cursor)/(8760*H))
                    unspent = idle-D(f['qty'])*table[f['entry_ms']//H][0]
                    idle += D(f['net'])+unspent*((1+annual)**(D(f['exit_ms']-f['entry_ms'])/(8760*H))-1)
                    cursor = f['exit_ms']
                opening = read(get,start)
                closing = read(get,horizon)
                debit = executable(opening,True,1)[1]
                credit = executable(closing,False,1)[1]
                limit = min(D(opening['ask_size']),D(closing['bid_size']))
                q = (CAP*main['utilization']/debit).quantize(LOT,rounding=ROUND_DOWN)
                row['passive_utilization_diagnostic'] = CAP+q*(credit-debit) if q<=limit else 'UNKNOWN'
                row['idle_fixed_445bp_scenario'] = idle*(1+annual)**(D(closing['recv_ms']-cursor)/(8760*H))
                row.update(status='NO_GO' if False in gates.values() else 'UNVERIFIED',
                           base=main,stress=stress,controls=null,gates=gates)
            except ValueError as err:
                row.update(status='BLOCKED',reason=str(err))
        return out
