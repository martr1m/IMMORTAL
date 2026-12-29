# Withdrawal frequency audit | 2026-12-29

Keep validation closed. No new prices, empirical variants, formal attempts or orders.

A counting bound can use both the number and size of winning trades. Assume one contract, all reported trades assigned to individual days, a fresh cycle, five distinct days of at least $150 net each, no outside gains and no carry-in. At most 461 winners averaging under $144.575 each provide under $66,650. Removing the largest five removes at least $3,678 under nearest-dollar reporting. At most five days can contain those trades. The remaining wins can finance at most 419 additional qualifying days even before losses. This permits at most 84 full cycles over 1,461 sessions, or 28.75 per hundred five-session periods. This is a conditional ceiling, not a payout probability or a statement of current terms.

Separate software check of the exploratory branch at 1a9282a. A synthetic five-day horizon with constant $1,500 daily gains and a $49 budget returns $198 of expense and three payouts. The implementation checks affordability before activation and draws fresh funded histories for subsequent requests. Nine supplied account tests passed. This finding concerns that public simulator only. Require an uninterrupted clock, persistent balance, independent billing, pending settlement and terminal transitions before using cash-flow results.
