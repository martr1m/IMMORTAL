# IMMORTAL public workspace

Read README.md, SECURITY.md and docs/RESEARCH.md first. Check the current branch, open review and latest test status. This repository is a partial public methods release. frozen_probes.py is historical and its simulator is a stub. Never use it to score research.

Paper only. No order interfaces, accounts, production connections or private data. Keep historical verdicts and experiment definitions immutable. Record failures and inconclusive screens. Never infer a formal pass from these tests. Private research checkpoints, participant identities and execution records stay outside Git.

Work on a topic branch. Review the exact file allowlist in publication.py and inspect the diff and commit metadata before publishing. Never stage an entire workspace. Use generated synthetic fixtures only. Run python -B publication.py and python -B -m unittest discover -s tests. Require successful CI and independent review before merging. Track reproducible problems in issues without sensitive material. Tag reviewed releases only.
