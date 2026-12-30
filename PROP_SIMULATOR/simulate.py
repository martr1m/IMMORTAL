"""Exact-boundary prop evaluation and payout Monte Carlo."""

from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Sequence

from .configs import get_config

D = Decimal


def money(x) -> Decimal:
    return D(str(x)).quantize(D("0.01"), rounding=ROUND_HALF_EVEN)


def _floor_eod(hwm: Decimal, start: Decimal, max_loss: Decimal, lock_at: Decimal) -> Decimal:
    trailed = hwm - max_loss
    if trailed >= lock_at - max_loss and hwm >= lock_at:
        return lock_at - (lock_at - (lock_at - max_loss) if lock_at == start else D("0"))
    # Topstep: lock when floor reaches starting balance.
    locked_floor = lock_at if lock_at == start else lock_at
    # For Topstep lock_at=50000, floor locks at 50000 after HWM>=52000? 
    # Official: MLL starts 48000, trails EOD, locks at starting balance 50000.
    # So floor = min(max(start-max_loss, hwm-max_loss), start) when lock_at==start.
    floor = hwm - max_loss
    if lock_at == start:
        return min(max(floor, start - max_loss), start) if hwm >= start else max(floor, start - max_loss)
    # Lucid: lock at start+100 once trail balance reached.
    if hwm >= lock_at + max_loss - D("100"):
        return lock_at
    return max(floor, start - max_loss)


def simulate_path(daily_pnls: Sequence[float], cfg_name: str = "topstep_50k_standard", stage: str = "eval") -> dict:
    cfg = get_config(cfg_name)
    start = money(cfg["eval_start_balance"] if stage == "eval" else cfg.get("xfa_start_balance", 0.0))
    max_loss = money(cfg["max_loss"] if stage == "eval" else cfg.get("xfa_max_loss", cfg["max_loss"]))
    lock_at = money(cfg["lock_at"] if stage == "eval" else 0.0)
    target = money(cfg["profit_target"]) if stage == "eval" else None
    bal = start
    hwm_eod = start
    peak_intraday = start
    floor = start - max_loss
    days = 0
    best_day = money(0)
    failed = False
    fail_reason = None
    passed = False
    for pnl in daily_pnls:
        days += 1
        day = money(pnl)
        # unrealized path unknown: treat day PnL as close; check close vs floor.
        # exact boundary: balance <= floor fails (Topstep: hit or go below).
        close = bal + day
        if cfg["drawdown_mode"] == "intraday_trail":
            peak_intraday = max(peak_intraday, close)
            floor = peak_intraday - max_loss
            if lock_at and peak_intraday >= lock_at + max_loss:
                floor = max(floor, lock_at)
        if close <= floor:
            failed = True
            fail_reason = "max_loss"
            bal = close
            break
        if cfg.get("daily_loss") is not None and day <= -money(cfg["daily_loss"]):
            # Topstep optional DLL is a pause, not a fail. Generic intraday example treats as fail-closed day halt only.
            pass
        bal = close
        if day > best_day:
            best_day = day
        hwm_eod = max(hwm_eod, bal)
        if cfg["drawdown_mode"] != "intraday_trail":
            floor = hwm_eod - max_loss
            if cfg["firm"] == "Topstep":
                floor = min(floor, money(cfg["eval_start_balance"] if stage == "eval" else 0.0))
                if stage != "eval":
                    floor = min(hwm_eod - max_loss, money(0))
                    # XFA starts at 0, MLL -2000, locks at 0
                    floor = min(max(hwm_eod - max_loss, money(-2000)), money(0))
            elif cfg.get("lock_at") and hwm_eod >= money(cfg.get("trail_balance", cfg["lock_at"])):
                floor = money(cfg["lock_at"])
        profit = bal - start
        if stage == "eval" and profit >= target and days >= int(cfg["min_days"]):
            if cfg.get("consistency_mode") == "raise_target":
                # Topstep: best day must stay below 55% of profit target; else target rises to best/0.55
                need = target
                if best_day >= money(cfg["consistency_eval"]) * target:
                    need = (best_day / money(cfg["consistency_eval"])).quantize(D("0.01"))
                if profit >= need:
                    passed = True
                    break
            elif cfg.get("consistency_mode") == "block_pass":
                if profit > 0 and best_day / profit <= money(cfg["consistency_eval"]):
                    passed = True
                    break
            else:
                passed = True
                break
    return {
        "passed": passed,
        "failed": failed,
        "fail_reason": fail_reason,
        "days": days,
        "balance": float(bal),
        "floor": float(floor),
        "best_day": float(best_day),
        "profit": float(bal - start),
    }


def payout_from_xfa(daily_pnls: Sequence[float], cfg_name: str = "topstep_50k_standard") -> dict:
    cfg = get_config(cfg_name)
    bal = money(cfg.get("xfa_start_balance", 0.0))
    max_loss = money(cfg.get("xfa_max_loss", cfg["max_loss"]))
    floor = bal - max_loss
    hwm = bal
    win_days = 0
    days = 0
    failed = False
    for pnl in daily_pnls:
        days += 1
        day = money(pnl)
        close = bal + day
        if close <= floor:
            failed = True
            bal = close
            break
        bal = close
        hwm = max(hwm, bal)
        floor = min(max(hwm - max_loss, money(-2000) if cfg["firm"] == "Topstep" else hwm - max_loss), money(0) if cfg["firm"] == "Topstep" else hwm)
        if cfg["firm"] != "Topstep":
            floor = hwm - max_loss
        if day >= money(cfg["winning_day_min"]):
            win_days += 1
        if win_days >= int(cfg["winning_days_needed"]) and bal >= money(cfg["payout_min"]):
            gross = min(bal * D("0.5"), money(cfg["payout_cap"]), bal)
            if gross >= money(cfg["payout_min"]):
                net = (gross * money(cfg["payout_split"])).quantize(D("0.01"))
                return {
                    "reached_payout": True,
                    "failed": False,
                    "days": days,
                    "gross_request": float(gross),
                    "net_payout": float(net),
                    "balance_after": float(bal - gross),
                }
    return {"reached_payout": False, "failed": failed, "days": days, "gross_request": 0.0, "net_payout": 0.0, "balance_after": float(bal)}


def monte_carlo(
    daily_pnls: Sequence[float],
    cfg_name: str = "topstep_50k_standard",
    paths: int = 2000,
    horizon: int = 60,
    seed: int = 20261228,
    personal_budget: float = 400.0,
) -> dict:
    rng = random.Random(seed)
    cfg = get_config(cfg_name)
    src = list(daily_pnls) or [0.0]
    n_pass = n_fail = n_payout = n_three = 0
    expenses = []
    nets = []
    days_to_pass = []
    fee = float(cfg.get("monthly_fee") or 0.0) + float(cfg.get("one_time_fee") or 0.0)
    if fee == 0 and cfg.get("one_time_fee") is None and cfg["firm"] == "Lucid Trading":
        fee = 0.0  # price unknown; economics incomplete
    reset = float(cfg.get("reset_fee") or fee)
    activation = float(cfg.get("activation_fee") or 0.0)
    for _ in range(paths):
        spent = 0.0
        got_payouts = 0
        net = 0.0
        passed_once = False
        failed_eval = False
        # limited attempts within budget
        attempts = 0
        while spent + fee <= personal_budget and attempts < 6:
            attempts += 1
            spent += fee if attempts == 1 or cfg.get("monthly_fee") else reset
            sample = [src[rng.randrange(len(src))] for _ in range(horizon)]
            ev = simulate_path(sample, cfg_name, "eval")
            if ev["failed"]:
                failed_eval = True
                continue
            if ev["passed"]:
                passed_once = True
                spent += activation
                # funded stage uses remaining unused sample plus fresh draws
                funded = [src[rng.randrange(len(src))] for _ in range(horizon)]
                pay = payout_from_xfa(funded, cfg_name)
                if pay["reached_payout"]:
                    got_payouts = 1
                    net += pay["net_payout"]
                    # attempt two more payouts on residual path
                    for _k in range(2):
                        more = [src[rng.randrange(len(src))] for _ in range(horizon)]
                        pay2 = payout_from_xfa(more, cfg_name)
                        if pay2["reached_payout"]:
                            got_payouts += 1
                            net += pay2["net_payout"]
                        if pay2["failed"]:
                            break
                days_to_pass.append(ev["days"])
                break
        if passed_once:
            n_pass += 1
        if failed_eval and not passed_once:
            n_fail += 1
        if got_payouts >= 1:
            n_payout += 1
        if got_payouts >= 3:
            n_three += 1
        expenses.append(spent)
        nets.append(net - spent)
    def pct(x):
        return x / paths
    return {
        "paths": paths,
        "pass_prob": pct(n_pass),
        "fail_prob": pct(n_fail),
        "first_payout_prob": pct(n_payout),
        "three_payout_prob": pct(n_three),
        "mean_expense": sum(expenses) / paths,
        "mean_net_after_fees": sum(nets) / paths,
        "ev_per_dollar": (sum(nets) / paths) / (sum(expenses) / paths) if sum(expenses) else None,
        "median_days_to_pass": sorted(days_to_pass)[len(days_to_pass)//2] if days_to_pass else None,
        "assumptions": "IID resample of supplied daily PnL; not a guarantee; budget-capped attempts.",
        "never_buy_ev": 0.0,
    }
