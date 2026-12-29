"""Backtest: learn from reports filed before 2025, predict periods that start in 2025 or later."""
import json
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, roc_auc_score
from wtp.advice import band
from wtp.data import load, training_table
from wtp.model import HIGH, PaymentModel

SPLIT = pd.Timestamp("2025-01-01")

if __name__ == "__main__":
    t = training_table(load())
    train, test = t[t.filed < SPLIT], t[t.start >= SPLIT]
    p = PaymentModel().fit(train).predict(test)
    y, bad = test.y, test.y >= HIGH
    level = pd.Series([band(r, l) for r, l in zip(p.risk, p.late)], index=p.index)
    flagged = level == "high"
    m = {
        "train_rows": len(train), "test_rows": len(test), "test_companies": int(test.co.nunique()),
        "base_rate": bad.mean(),
        "mae": {"same_for_all": mean_absolute_error(y, np.full(len(y), train.y.median())),
                "last_report": mean_absolute_error(y, test.last_late), "model": mean_absolute_error(y, p.late)},
        "auc": {"last_report": roc_auc_score(bad, test.last_late), "model": roc_auc_score(bad, p.risk)},
        "high_band": {"share": flagged.mean(), "precision": bad[flagged].mean(), "recall": flagged[bad].mean()},
        "medium_band_actual": bad[level == "medium"].mean(),
        "low_band_actual": bad[level == "low"].mean(),
        "range": {"target": 0.8, "coverage": ((y >= p.lo) & (y <= p.hi)).mean(), "median_width": (p.hi - p.lo).median()},
    }
    m = json.loads(json.dumps(m, default=float), parse_float=lambda x: round(float(x), 3))
    open("reports/metrics.json", "w").write(json.dumps(m, indent=2))
    print(json.dumps(m, indent=2))
