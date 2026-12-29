import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from wtp.advice import advice, band, reasons
from wtp.data import FEATURES, RENAME, clean, current_table, training_table


def raw(rows):
    base = {c: 10 for c in RENAME} | {"Company": "Acme", "Company number": "1", "URL": "u",
                                      "E-Invoicing offered": "True", "Supply-chain financing offered": "False"}
    return pd.DataFrame([base | {"Start date": s, "End date": e, "Filing date": f,
                                 "% Invoices not paid within agreed terms": late} for s, e, f, late in rows])


REPORTS = [("2020-01-01", "2020-06-30", "2020-07-20", 10),
           ("2020-07-01", "2020-12-31", "2021-01-20", 40),
           ("2021-01-01", "2021-06-30", "2021-07-20", 90)]


def test_unpublished_report_is_not_used():
    # On 1 Jan 2021 the July-December report existed but was not filed yet.
    t = training_table(clean(raw(REPORTS)))
    assert t[t.start == "2021-01-01"].last_late.item() == 10


def test_changing_the_future_does_not_change_features():
    a = training_table(clean(raw(REPORTS)))
    b = training_table(clean(raw(REPORTS[:2] + [(*REPORTS[2][:3], 0)])))
    pd.testing.assert_frame_equal(a[FEATURES], b[FEATURES])
    assert a.y.iloc[-1] == 90 and b.y.iloc[-1] == 0


def test_correction_counts_only_after_it_is_filed():
    d = clean(raw([REPORTS[0], ("2020-01-01", "2020-06-30", "2020-10-01", 70)]))
    assert current_table(d, "2020-08-01").last_late.item() == 10
    after = current_table(d, "2020-11-01")
    assert after.last_late.item() == 70 and after.n_reports.item() == 1


def test_clean_drops_impossible_rows_and_values():
    r = raw([REPORTS[0], ("2020-07-01", "3025-06-30", "2021-01-20", 5), ("2020-07-01", "2020-12-31", "2020-08-01", 5)])
    r["Average time to pay"] = 4323394
    d = clean(r)
    assert len(d) == 1 and math.isnan(d.days.item())


@pytest.mark.parametrize("risk,name", [(0, "low"), (.199, "low"), (.2, "medium"), (.499, "medium"), (.5, "high"), (1, "high")])
def test_bands(risk, name):
    assert band(risk) == name


def test_many_late_invoices_are_never_low_risk():
    assert band(.05, 40) == "medium" and band(.05, 20) == "low" and band(.9, 60) == "high"


def test_near_typical_fact_is_not_a_reason():
    row = {"last_late": 60, "mean4_late": 60, "last_days": 34, "last_term": 14, "last_disp": 0}
    typ = {"last_late": 20, "mean4_late": 20, "last_days": 33, "last_term": 14, "last_disp": 0}
    got = reasons({"history": 2, "speed": 1, "terms": 1, "disputes": 1}, row, typ, "high")
    assert len(got) == 1 and "latest report" in got[0]


def test_advice_and_reasons():
    assert any("Ask for 30" in s for s in advice("low", 60))
    assert not any("Ask for 30" in s for s in advice("high", float("nan")))
    row = {"last_late": 80, "mean4_late": 80, "last_days": float("nan"), "last_term": 60, "last_disp": 0}
    typ = {"last_late": 20, "mean4_late": 20, "last_days": 33, "last_term": 14, "last_disp": 0}
    got = reasons({"history": 2, "speed": 1, "terms": -.5, "disputes": 0}, row, typ, "high")
    assert len(got) == 1 and got[0].startswith("80%")


@pytest.mark.skipif(not Path("site/data.js").exists(), reason="run build.py first")
def test_published_data_is_consistent():
    text = Path("site/data.js").read_text(encoding="utf-8")
    d = json.loads(text[len("window.WTP="):].rstrip().rstrip(";"))
    assert len(d["companies"]) > 5000
    assert len({c["c"] for c in d["companies"]}) == len(d["companies"])
    for c in d["companies"]:
        assert 0 <= c["lo"] <= c["l"] <= c["hi"] <= 100 and 0 <= c["r"] <= 100
        assert c["a"] and c["h"] and c["u"].startswith("https://check-payment-practices.service.gov.uk/")
