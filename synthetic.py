"""Generate fictional full-grid data for software tests only."""
from datetime import date, timedelta
from random import Random
import json
from momentum import DAY, START, FIRST, END, SYMBOLS


def fixture():
    rng = Random(9401)
    data = {}
    for symbol in SYMBOLS:
        rows = []
        p = 100.
        for t in range(START, END, DAY):
            # Deliberate year-end pause leaves room for cross-year resampling.
            month = (date(1970,1,1)+timedelta(days=t//DAY)).month
            drift = -.01 if month == 12 else .001
            c = p * (1+drift + rng.uniform(-.012, .012))
            rows.append([t, .997*min(p,c), 1.003*max(p,c), p, c, 1])
            p = c
        data[symbol] = rows
    data["yields"] = {(date(1970,1,1)+timedelta(days=t//DAY-1)).isoformat(): 3.
                      for t in range(FIRST, END, DAY*91)}
    return data


if __name__ == "__main__":
    print(json.dumps(fixture(), allow_nan=False))
