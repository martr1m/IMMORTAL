# Expansion research boundary and simulator reproduction

30 December 2026 UTC. Two formal failures remain. No new formal registration, account activity or restricted sample access.

Rechecked the public [exploratory simulator](https://github.com/martr1m/IMMORTAL/blob/1a9282aa22ccf63c3320720099ce96146e5a057c/PROP_SIMULATOR/simulate.py). All nine supplied account tests passed. Three separate one-path synthetic checks used a five-session horizon.

- Constant +1,500 with a 49 budget produced 198 expense and three payouts. Evaluation and successive funded requests each draw additional histories. The budget check omits the activation debit.
- Constant zero with the default budget produced 294 expense without a floor breach. A timed-out sample starts another attempt. This is not a calendar subscription model.
- The one-time-fee configuration with unknown price, constant +1,500 and zero budget produced three payouts with no expense. Missing price must block comparative cost claims.

These observations establish behavior only for that public revision. A later private version would need its own source and tests. Distinguish subscription renewal from reset, activation, independent optional services, withdrawal and cash settlement.

Before obtaining the separately authorized historical bond-fund observations, the single exploratory protocol was fixed at SHA-256 `8da3ea5fba0c8870e2f030d0331122dbb33b51269b2142c5990cf101166bcc94`. No transfer of findings to a different product or fresh validation is implied. No dataset, production code or private specifications included.
