"""Review aid. Run before pushing. CI checks the tracked snapshot again."""
import re
import subprocess
from pathlib import Path

ALLOW = set("""
lab/crosscheck.py
lab/feed.py
lab/install.py
lab/run.py
lab/study.py
tests/test_forward_crosscheck.py
tests/test_forward_feed.py
tests/test_forward_install.py
tests/test_forward_run.py
tests/test_forward_study.py
docs/FORWARD.md
.gitignore CONTRIBUTING.md LICENSE README.md SECURITY.md docs/RESEARCH.md
frozen_probes.py AGENTS.md publication.py research_guard.py tests/test_guard.py
.github/workflows/offline.yml
historical.py tests/test_historical.py docs/HISTORICAL.md
momentum.py calendar_null.py synthetic.py tests/test_momentum.py docs/REPLAY.md
books.py tests/test_books.py audit_run.py stress.py tests/test_audit.py docs/AUDIT.md
watch.py depth.py tests/test_watch.py docs/SOAK.md
capture.py market.py news.py paper.py docs/PAPER.md
archive/dec22/watch.py archive/dec22/paper.py archive/dec22/capture.py
archive/dec22/market.py archive/dec22/news.py archive/dec22/trial.py
archive/dec22/guard.py archive/dec22/audit_run.py .gitattributes
tests/test_audit_findings.py tests/test_review.py tests/test_capture.py tests/test_market.py tests/test_news.py tests/test_paper.py
""".split())
SUSPECT = re.compile(
    r"(?i)-----BEGIN [^-]*PRIVATE KEY|gh[pousr]_[\w]{20,}|github_pat_[\w]{10,}|"
    r"AKIA[A-Z0-9]{16}|discord\S+/api/webhooks/\w+|[\w.+-]+@[\w.-]+\.\w+|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|[a-z]:[\\/]Users[\\/]|/home/[a-z0-9]|"
    r"(?:password|token|cookie|secret|api[_-]?key)\s*[:=]\s*\S{5,}"
)
if __name__ == "__main__":
    files = set(subprocess.check_output(["git","ls-files","-z"]).decode().split("\0")[:-1])
    if files != ALLOW:
        raise SystemExit("file set requires review")
    for name in files:
        p = Path(name)
        if p.resolve() != Path.cwd()/p or p.stat().st_size > 100000 or SUSPECT.search(p.read_text("utf8")):
            raise SystemExit("manual security review required")
    print("Allowlist and pattern checks passed. Manual review required.")
