# IMMORTAL

Reproducible quantitative research and paper-trading infrastructure.

## Status
Paper research only. No profitable trading edge has been established.

See the [public feed recorder and diagnostic-only simulator](docs/PAPER.md).
External access is opt-in. Tests use fictional data.

Run the [daily momentum simulator and matched control audit](docs/REPLAY.md)
with synthetic fixtures or your own authorized daily inputs. The historical
`frozen_probes.py` is a stub retained for regression tests. It accepts missing
bars and can produce misleading rankings. Never use it for evaluation.

## Goals
- Reproducible strategy experiments and independent verification.
- Realistic fees, slippage and execution modeling.
- Transparent reporting of failed hypotheses and statistical uncertainty.
- Treasury bill and matched random baselines.

## Roadmap
1. Sanitize existing research code for public release.
2. Publish reproducible tests and example datasets with provenance.
3. Document execution models and validation procedures.
4. Invite independent review and contributions.

Research software, not investment advice.
