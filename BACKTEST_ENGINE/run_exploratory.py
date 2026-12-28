"""Run frozen exploratory tests. Does not open formal holdouts."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from BACKTEST_ENGINE.costs import MES_COSTS
from BACKTEST_ENGINE.data_io import complete_sessions, load_yahoo_chart, rth_sessions
from BACKTEST_ENGINE.engine import simulate_session_trades, summarize
from BACKTEST_ENGINE.stats import block_bootstrap_mean, deflated_sharpe, matched_random_percentile
from BACKTEST_ENGINE.strategies import STRATEGIES_1H, STRATEGIES_5M

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "results"


def split_dates(dates, holdout_frac=0.20):
    dates = sorted(dates)
    cut = int(len(dates) * (1 - holdout_frac))
    return dates[:cut], dates[cut:]


def daily_tsmom(path: Path, lookback=252):
    bars = load_yahoo_chart(path)
    trades = []
    for i in range(lookback + 1, len(bars) - 1):
        # signal on close i using only past lookback; fill next open
        ret = bars[i].close / bars[i - lookback].close - 1.0
        side = 1 if ret > 0 else -1
        entry = bars[i + 1].open
        exit_px = bars[i + 1].close
        gross = side * (exit_px - entry)
        # daily swing diagnostic in SPY points, MES overlay
        net = gross * 10.0 * 5.0 - MES_COSTS.round_trip_dollars()
        trades.append(net)
    return trades


def cross_index(spy_sessions, qqq_sessions):
    nets = []
    dates = sorted(set(spy_sessions) & set(qqq_sessions))
    prev_q = None
    for d in dates:
        q = qqq_sessions[d]
        s = spy_sessions[d]
        if prev_q is None:
            prev_q = q[-1].close
            continue
        overnight = q[0].open / prev_q - 1.0
        prev_q = q[-1].close
        if abs(overnight) < 0.0015:
            continue
        side = 1 if overnight > 0 else -1
        if len(s) < 3:
            continue
        entry = s[1].open
        exit_px = s[-1].close
        gross = side * (exit_px - entry)
        nets.append(gross * 10.0 * 5.0 - MES_COSTS.round_trip_dollars())
    return nets


def score_trades(name, trades, doubled_trades, all_session_nets):
    s = summarize(trades)
    sd = summarize(doubled_trades)
    nets = [t.net_dollars for t in trades]
    boot = block_bootstrap_mean(nets) if nets else None
    sr = s.get("sharpe_trade")
    dsr = deflated_sharpe(sr, s["n"], n_trials=10) if sr is not None and s["n"] else None
    rnd = matched_random_percentile(sum(nets), all_session_nets, s["n"]) if s["n"] and all_session_nets else None
    qualify = (
        s["n"] >= 100
        and s.get("mean_net", 0) > 0
        and sd.get("mean_net", 0) > 0
        and rnd is not None
        and rnd["percentile"] >= 95
    )
    return {
        "strategy": name,
        "summary": s,
        "doubled": sd,
        "bootstrap": boot,
        "dsr": dsr,
        "random": rnd,
        "qualified": qualify,
        "disposition": "qualify_exploratory" if qualify else ("insufficient_n" if s["n"] < 100 else "reject"),
    }


def run():
    OUT.mkdir(exist_ok=True)
    spy5 = complete_sessions(rth_sessions(load_yahoo_chart(RAW / "SPY_5m_60d.json")), 70)
    qqq5 = complete_sessions(rth_sessions(load_yahoo_chart(RAW / "QQQ_5m_60d.json")), 70)
    spy1h = complete_sessions(rth_sessions(load_yahoo_chart(RAW / "SPY_1h_730d.json")), 6)
    es5 = complete_sessions(rth_sessions(load_yahoo_chart(RAW / "ESF_5m_60d.json")), 70)

    report = {"data": {}, "results": []}
    report["data"]["spy_5m_complete_sessions"] = len(spy5)
    report["data"]["spy_1h_complete_sessions"] = len(spy1h)
    report["data"]["es_5m_complete_sessions"] = len(es5)

    dev_dates, hold_dates = split_dates(spy5)
    # timing-only counts on development sample first
    timing = {}
    dev_sessions = {d: spy5[d] for d in dev_dates}
    for name, fn in STRATEGIES_5M.items():
        n_sig = 0
        ctx_dates = sorted(dev_sessions)
        # count without scoring: reuse simulator but ignore pnl
        trades = simulate_session_trades(name, dev_sessions, fn, MES_COSTS)
        timing[name] = len(trades)
    report["timing_only_dev"] = timing

    # session buy-hold nets for random control universe
    session_nets = []
    for d in dev_dates:
        bars = spy5[d]
        if len(bars) < 3:
            continue
        gross = bars[-1].close - bars[1].open
        session_nets.append(gross * 50.0 - MES_COSTS.round_trip_dollars())

    for name, fn in STRATEGIES_5M.items():
        trades = simulate_session_trades(name, dev_sessions, fn, MES_COSTS, doubled=False)
        doubled = simulate_session_trades(name, dev_sessions, fn, MES_COSTS, doubled=True)
        report["results"].append(score_trades(name + "_SPY5m_dev", trades, doubled, session_nets))

    # ES proxy, conversion 1.0 because ES points == MES points
    es_dev_dates, _ = split_dates(es5)
    es_dev = {d: es5[d] for d in es_dev_dates}
    es_session_nets = []
    for d in es_dev_dates:
        bars = es5[d]
        if len(bars) < 3:
            continue
        es_session_nets.append((bars[-1].close - bars[1].open) * 5.0 - MES_COSTS.round_trip_dollars())
    for name, fn in STRATEGIES_5M.items():
        trades = simulate_session_trades(name, es_dev, fn, MES_COSTS, spy_to_mes_points=1.0)
        doubled = simulate_session_trades(name, es_dev, fn, MES_COSTS, doubled=True, spy_to_mes_points=1.0)
        report["results"].append(score_trades(name + "_ES5m_dev", trades, doubled, es_session_nets))

    h_dev_dates, h_hold = split_dates(spy1h)
    h_dev = {d: spy1h[d] for d in h_dev_dates}
    h_session = []
    for d in h_dev_dates:
        bars = spy1h[d]
        if len(bars) < 3:
            continue
        h_session.append((bars[-1].close - bars[1].open) * 50.0 - MES_COSTS.round_trip_dollars())
    for name, fn in STRATEGIES_1H.items():
        trades = simulate_session_trades(name, h_dev, fn, MES_COSTS)
        doubled = simulate_session_trades(name, h_dev, fn, MES_COSTS, doubled=True)
        report["results"].append(score_trades(name + "_SPY1h_dev", trades, doubled, h_session))

    # daily diagnostics
    tsmom = daily_tsmom(RAW / "SPY_1d_long.json")
    report["results"].append(
        {
            "strategy": "E09_tsmom_SPY_daily",
            "summary": {
                "n": len(tsmom),
                "mean_net": sum(tsmom) / len(tsmom) if tsmom else None,
                "sum_net": sum(tsmom) if tsmom else 0,
            },
            "qualified": False,
            "disposition": "reject_overnight_prop_incompatible_and_proxy_only",
        }
    )
    xnets = cross_index(spy5, qqq5)
    report["results"].append(
        {
            "strategy": "E10_cross_index_QQQ_to_SPY_5m",
            "summary": {
                "n": len(xnets),
                "mean_net": sum(xnets) / len(xnets) if xnets else None,
                "sum_net": sum(xnets) if xnets else 0,
            },
            "qualified": False,
            "disposition": "insufficient_n" if len(xnets) < 100 else "descriptive",
        }
    )

    # open exploratory holdout only after development scoring
    hold_sessions = {d: spy5[d] for d in hold_dates}
    holdout = []
    for name, fn in STRATEGIES_5M.items():
        trades = simulate_session_trades(name, hold_sessions, fn, MES_COSTS)
        holdout.append({"strategy": name, "n": len(trades), "sum_net": sum(t.net_dollars for t in trades)})
    report["exploratory_holdout_spy5m"] = holdout
    report["any_qualified"] = any(r.get("qualified") for r in report["results"])

    (OUT / "exploratory_results.json").write_text(json.dumps(report, indent=2, default=str))
    # trade journal for dashboard
    journal = []
    for name, fn in STRATEGIES_5M.items():
        for t in simulate_session_trades(name, spy5, fn, MES_COSTS):
            journal.append(t.to_dict())
    (OUT / "trade_journal.json").write_text(json.dumps(journal, indent=2))
    print(json.dumps({"any_qualified": report["any_qualified"], "timing": timing, "n_results": len(report["results"])}, indent=2))
    for r in report["results"]:
        s = r.get("summary", {})
        print(r["strategy"], "n=", s.get("n"), "mean=", s.get("mean_net"), "disp=", r.get("disposition"))
    return report


if __name__ == "__main__":
    run()
