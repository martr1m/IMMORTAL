"""Frozen execution-cost models. Illustrative, not a personal fee quote."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CostModel:
    name: str
    fee_rt: float
    slip_ticks_per_side: float
    tick_value: float
    dollars_per_point: float

    def round_trip_dollars(self, doubled: bool = False) -> float:
        mult = 2.0 if doubled else 1.0
        slip = 2.0 * self.slip_ticks_per_side * self.tick_value
        return mult * (self.fee_rt + slip)


# TopstepX MES schedule published 2026-09-30: $1.22 RT.
# Slippage assumption: 1 MES tick ($1.25) per side. Not a fill study.
MES_COSTS = CostModel(
    name="MES_topstepx_plus_1tick",
    fee_rt=1.22,
    slip_ticks_per_side=1.0,
    tick_value=1.25,
    dollars_per_point=5.0,
)

# SPY proxy: 1 cent per side, $1 per SPY point per share. Not MES.
SPY_SHARE_COSTS = CostModel(
    name="SPY_1share_1cent_side",
    fee_rt=0.02,
    slip_ticks_per_side=0.0,
    tick_value=0.01,
    dollars_per_point=1.0,
)
