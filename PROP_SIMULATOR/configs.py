"""Versioned prop-firm rule snapshots. Verify before any purchase."""

from copy import deepcopy

CONFIGS = {
    "topstep_50k_standard": {
        "firm": "Topstep",
        "plan": "50K Trading Combine Standard",
        "version": "2026-12-28",
        "advertised_balance": 50000.0,
        "eval_start_balance": 50000.0,
        "profit_target": 3000.0,
        "max_loss": 2000.0,
        "drawdown_mode": "eod_trail_intraday_check",
        "lock_at": 50000.0,
        "daily_loss": None,
        "consistency_eval": 0.55,  # of profit target; exceeding raises target
        "consistency_mode": "raise_target",
        "min_days": 2,
        "monthly_fee": 49.0,
        "activation_fee": 149.0,
        "reset_fee": 49.0,
        "xfa_start_balance": 0.0,
        "xfa_max_loss": 2000.0,
        "payout_split": 0.90,
        "payout_min": 125.0,
        "payout_cap": 2000.0,
        "winning_days_needed": 5,
        "winning_day_min": 150.0,
        "mll_after_first_payout": 0.0,
        "sources": [
            "https://help.topstep.com/en/articles/8284197-trading-combine-parameters",
            "https://help.topstep.com/en/articles/14289835-topstep-pricing-and-payment-questions",
            "https://help.topstep.com/en/articles/8284233-topstep-payout-policy",
        ],
    },
    "lucidflex_50k": {
        "firm": "Lucid Trading",
        "plan": "LucidFlex 50K",
        "version": "2026-12-28",
        "advertised_balance": 50000.0,
        "eval_start_balance": 50000.0,
        "profit_target": 3000.0,
        "max_loss": 2000.0,
        "drawdown_mode": "eod_trail_intraday_check",
        "lock_at": 50100.0,
        "trail_balance": 52100.0,
        "daily_loss": None,
        "consistency_eval": 0.40,
        "consistency_mode": "block_pass",
        "min_days": 3,
        "monthly_fee": 0.0,
        "one_time_fee": None,  # official static price table not published in fetched pages
        "activation_fee": 0.0,
        "reset_fee": None,
        "payout_split": 0.90,
        "payout_min": 500.0,
        "payout_cap": 2000.0,
        "winning_days_needed": 5,
        "winning_day_min": 150.0,
        "sources": [
            "https://support.lucidtrading.com/en/articles/12945790-lucidflex-evaluation-account",
            "https://support.lucidtrading.com/en/articles/12945815-lucidflex-drawdown",
            "https://lucidtrading.com/general-faq/",
        ],
    },
    "intraday_trail_example": {
        "firm": "Generic",
        "plan": "Intraday trailing illustration",
        "version": "2026-12-28",
        "advertised_balance": 50000.0,
        "eval_start_balance": 50000.0,
        "profit_target": 3000.0,
        "max_loss": 2000.0,
        "drawdown_mode": "intraday_trail",
        "lock_at": 50100.0,
        "daily_loss": 1000.0,
        "consistency_eval": None,
        "consistency_mode": None,
        "min_days": 1,
        "monthly_fee": 0.0,
        "activation_fee": 0.0,
        "reset_fee": 0.0,
        "payout_split": 0.90,
        "payout_min": 500.0,
        "payout_cap": 2000.0,
        "winning_days_needed": 5,
        "winning_day_min": 150.0,
        "sources": ["synthetic engineering configuration"],
    },
}


def get_config(name: str) -> dict:
    if name not in CONFIGS:
        raise KeyError(name)
    return deepcopy(CONFIGS[name])
