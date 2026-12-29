"""Train on everything, score every company with a recent report, write site/data.js."""
import argparse
import json
import pandas as pd
from wtp.advice import advice, band, reasons
from wtp.data import FEATURES, current_table, load, training_table
from wtp.model import PaymentModel

MAX_AGE = 550  # days; older than about 18 months is too stale to score

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--today", default=str(pd.Timestamp.today().date()))
    today = a.parse_args().today
    d = load()
    d = d[d.filed <= today]
    model = PaymentModel().fit(training_table(d))
    now = current_table(d, today)
    fresh = now[now.age_days <= MAX_AGE].reset_index(drop=True)
    p, effect = model.predict(fresh), model.reasons(fresh)
    typical = model.typical.to_dict()
    hist = {co: g.drop_duplicates("end", keep="last") for co, g in d.groupby("co")}
    out = []
    for i, r in fresh.iterrows():
        g, level = hist[r.co], band(p.risk[i], p.late[i])
        out.append({
            "n": g["name"].iloc[-1], "c": r.co,
            "u": g.url.iloc[-1], "b": level, "r": round(p.risk[i] * 100), "l": round(p.late[i]),
            "lo": round(p.lo[i]), "hi": round(p.hi[i]),
            "w": reasons(effect.loc[i].to_dict(), r[FEATURES].to_dict(), typical, level),
            "a": advice(level, r.last_term),
            "h": [[str(e.date()), round(v)] for e, v in zip(g.end, g.late)]})
    out.sort(key=lambda x: x["n"].lower())
    stale = sorted({hist[c]["name"].iloc[-1] for c in now.co[now.age_days > MAX_AGE]})
    body = json.dumps({"date": today, "companies": out, "stale": stale}, ensure_ascii=False, separators=(",", ":"))
    open("site/data.js", "w", encoding="utf-8").write("window.WTP=" + body + ";\n")
    print(len(out), "scored,", len(stale), "too old;", round(len(body) / 1e6, 1), "MB;",
          pd.Series([x["b"] for x in out]).value_counts().to_dict(), "no reasons:",
          pd.Series([x["b"] for x in out if not x["w"]]).value_counts().to_dict())
