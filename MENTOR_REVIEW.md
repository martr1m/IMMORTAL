# MENTOR_REVIEW

Role: senior quantitative mentor, recorded after the first scoring pass.

## Challenges raised

1. Small-sample positive means on 5-minute ORB and gap rules will look tempting. They must not be promoted.
2. SPY-to-MES conversion can manufacture dollar P&L that no futures fill would match.
3. EOD trailing with an intraday unrealized check is harsher than a close-only model. The simulator uses daily closes and therefore understates some breach paths.
4. Topstep consistency raises the target; treating it as a hard fail would mis-model the rule.
5. A dashboard that shows green P&L from 40 trades would violate the brief.

## Evidence that resolved them

- Qualification required n≥100. The tempting 5-minute rules stayed `insufficient_n`.
- DATA_QUALITY labels every ETF and continuous series as a proxy.
- Prop tests include an exact $2,000 boundary fail and an intraday-trail example. The daily-close limitation is disclosed.
- `test_consistency_raises_target` encodes the official Topstep example.
- Dashboard copy says no strategy qualified and shows no live P&L.

## Remaining disagreement

The mentor would prefer individual-contract MES history before any further intraday claim. That data was not freely available here. The disagreement is recorded; the decision stays “do not buy.”
