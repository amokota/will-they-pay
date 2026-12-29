"""Load the public UK payment reports, clean them, and build features without looking into the future."""
from pathlib import Path
import numpy as np
import pandas as pd

URL = "https://check-payment-practices.service.gov.uk/export/csv/"
CSV = Path("data/payment_practices.csv")
RENAME = {
    "Company": "name", "Company number": "co", "URL": "url",
    "Start date": "start", "End date": "end", "Filing date": "filed",
    "% Invoices not paid within agreed terms": "late", "Average time to pay": "days",
    "% Invoices paid within 30 days": "p30", "% Invoices paid later than 60 days": "p60",
    "% Invoices not paid due to dispute": "disp",
    "Shortest (or only) standard payment period": "term",
    "Maximum contractual payment period": "maxterm",
    "E-Invoicing offered": "einv", "Supply-chain financing offered": "scf",
}
FIELDS = ["late", "days", "p30", "p60", "disp", "term", "maxterm", "einv", "scf"]
FEATURES = [f"last_{f}" for f in FIELDS] + [
    "prev_late", "mean_late", "mean4_late", "std_late", "n_reports", "age_days", "month"]
DAY = np.timedelta64(1, "D")


def load(path=CSV):
    return clean(pd.read_csv(path, usecols=list(RENAME), low_memory=False))


def clean(raw):
    d = raw.rename(columns=RENAME).copy()
    for c in ("start", "end", "filed"):
        d[c] = pd.to_datetime(d[c], errors="coerce")
    length = (d.end - d.start).dt.days
    d = d[d.late.notna() & length.between(60, 400) & (d.filed >= d.end) & (d.start >= "2017-01-01")].copy()
    for c in ("days", "term", "maxterm"):  # e.g. an "average" of 4,323,394 days is a typing error
        d.loc[~d[c].between(0, 365), c] = np.nan
    for c in ("einv", "scf"):
        d[c] = d[c].astype(str).str.lower().map({"true": 1.0, "false": 0.0})
    return d.sort_values(["co", "end", "filed"]).reset_index(drop=True)


def features_at(when, end, filed, values):
    """What was publicly known about one company on the day `when`. Inputs sorted by end, then filed."""
    k = np.flatnonzero((filed <= when) & (end < when))
    if not len(k):
        return None
    k = k[np.append(end[k][1:] != end[k][:-1], True)]  # a corrected report replaces the first version
    late, last = values[k, 0], k[-1]
    return [*values[last], late[-2] if len(k) > 1 else np.nan, late.mean(), late[-4:].mean(),
            late.std() if len(k) > 1 else np.nan, len(k), (when - end[last]) / DAY,
            pd.Timestamp(when).month]


def groups(d):
    for co, g in d.groupby("co", sort=False):
        yield co, g, g.end.to_numpy(), g.filed.to_numpy(), g[FIELDS].to_numpy(float)


def training_table(d):
    """One row per report: what was known on its first day -> the late share it finally showed."""
    rows = []
    for co, g, end, filed, v in groups(d):
        start = g.start.to_numpy()
        for i in range(len(g)):
            if i + 1 < len(g) and end[i + 1] == end[i]:
                continue
            f = features_at(start[i], end, filed, v)
            if f:
                rows.append([co, start[i], filed[i], v[i, 0], *f])
    return pd.DataFrame(rows, columns=["co", "start", "filed", "y"] + FEATURES)


def current_table(d, today):
    """One row per company: what is known today."""
    rows = []
    for co, _, end, filed, v in groups(d):
        f = features_at(np.datetime64(today, "ns"), end, filed, v)
        if f:
            rows.append([co, *f])
    return pd.DataFrame(rows, columns=["co"] + FEATURES)
