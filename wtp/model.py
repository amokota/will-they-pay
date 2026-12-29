"""Risk model, honest range, and the reasons behind each score."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from wtp.data import FEATURES

HIGH = 50       # "high risk" = at least half of the invoices paid late
COVERAGE = 0.8  # the range should contain the truth 8 times out of 10
PARAMS = dict(max_iter=250, learning_rate=0.05, min_samples_leaf=50, random_state=0)
GROUPS = {
    "history": ["last_late", "prev_late", "mean_late", "mean4_late", "std_late"],
    "speed": ["last_days", "last_p30", "last_p60"],
    "terms": ["last_term", "last_maxterm"],
    "disputes": ["last_disp"],
}


class PaymentModel:
    def fit(self, t):
        """Learn from everything; keep the last 12 months of filings aside to size the range."""
        X = t[FEATURES]
        self.risk = HistGradientBoostingClassifier(**PARAMS).fit(X, t.y >= HIGH)
        self.mid = HistGradientBoostingRegressor(loss="absolute_error", **PARAMS).fit(X, t.y)
        cut = t.filed.max() - pd.DateOffset(years=1)
        old, recent = t[t.filed <= cut], t[t.filed > cut]
        self.lo, self.hi = (HistGradientBoostingRegressor(loss="quantile", quantile=q, **PARAMS)
                            .fit(old[FEATURES], old.y) for q in (0.1, 0.9))
        miss = np.maximum(self.lo.predict(recent[FEATURES]) - recent.y,
                          recent.y - self.hi.predict(recent[FEATURES]))
        self.widen = np.quantile(miss, COVERAGE)
        self.typical = X.median()
        return self

    def predict(self, X):
        X = X[FEATURES]
        mid = self.mid.predict(X).clip(0, 100)
        lo = np.minimum((self.lo.predict(X) - self.widen).clip(0, 100), mid)
        hi = np.maximum((self.hi.predict(X) + self.widen).clip(0, 100), mid)
        return pd.DataFrame({"risk": self.risk.predict_proba(X)[:, 1], "late": mid, "lo": lo, "hi": hi},
                            index=X.index)

    def reasons(self, X):
        """Swap one group of facts for those of a typical company; how far does the score move?
        Positive = this group pushes the risk up."""
        X = X[FEATURES]
        base = self.risk.decision_function(X)
        out = {}
        for name, cols in GROUPS.items():
            Z = X.copy()
            for c in cols:
                Z[c] = float(self.typical[c])
            out[name] = base - self.risk.decision_function(Z)
        return pd.DataFrame(out, index=X.index)
