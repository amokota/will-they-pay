# Will they pay on time?

Look up a large UK company before you work for it, and see how likely it is to pay its invoices late.

Invoice tools usually score a customer from **your own** history with it. That does not help with a new customer. This project uses the payment reports that large UK companies must publish by law.

You get a risk level, the reasons behind it, simple advice on upfront payment, and the company's record over time. A full build scores about 6,400 companies.

## Results

Tested on 16,170 reports from 5,935 companies for periods that started in 2025 or later. The model learned only from reports filed before 2025.

| Method | Average error in late share | AUC, at least half paid late |
|---|---|---|
| Same guess for everyone | 16.3 points | 0.500 |
| Repeat the last report | 8.5 points | 0.895 |
| **This model** | **8.1 points** | **0.914** |

- Of the companies marked high risk, 71% did pay at least half of their invoices late. Across all companies it was 12%.
- High risk caught 57% of such cases.
- The last report alone does most of the work. The model adds a small gain on top.

## How it avoids looking into the future

A report is often filed weeks after its period ends. For each prediction, the code uses only reports **already filed on the first day of that period**. Corrections count only from the day they were filed. The tests check both.

## Limits

- The data describes all suppliers of a company together, not your invoice.
- Companies report their own numbers, and nobody checks them independently.
- Small companies do not report. A missing company is not a safe one.
- The likely range was built to hold the true value 80% of the time. In the test it held 76%.
- The advice is a rule of thumb. Its effect has not been tested.

## Run it

Open `site/index.html` in a browser and type "example". It shows a few **made-up** companies, so nothing needs to be installed.

Scores for real companies are not published here. To build them yourself (Python 3.12):

```
pip install -r requirements.txt
mkdir data
curl -L -o data/payment_practices.csv https://check-payment-practices.service.gov.uk/export/csv/
python evaluate.py
python build.py
python -m pytest
```

## Files

| File | What it does |
|---|---|
| `wtp/data.py` | Cleans the reports and builds features |
| `wtp/model.py` | Risk model, likely range, reasons |
| `wtp/advice.py` | Risk levels and plain-word advice |
| `evaluate.py` | Backtest, writes `reports/metrics.json` |
| `build.py` | Scores every company, writes `site/data.js` |
| `site/data.sample.js` | Made-up companies for the demo page |
| `feasibility.py` | First experiment, kept for reference |

Data: [Check when businesses pay invoices](https://www.gov.uk/check-when-businesses-pay-invoices), UK government.
