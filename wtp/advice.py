"""Turn a score into plain words. The advice is our own rule of thumb, not a tested result."""
import math

BANDS = [(0.5, "high"), (0.2, "medium"), (0.0, "low")]
LATE_LIMIT = 35
MIN_EFFECT = 0.15  # ignore reasons that barely move the score


def band(risk, late=0):
    """`late` = expected share of late invoices. 35% or more is never called low risk."""
    level = next(name for limit, name in BANDS if risk >= limit)
    return "medium" if level == "low" and late >= LATE_LIMIT else level


def known(x):
    return x is not None and not math.isnan(x)


def advice(level, term=None):
    tips = {
        "high": ["Ask for 40–50% upfront before you start.",
                 "Split the rest into milestones and pause work if one is missed.",
                 "Put the due date and late fee in the contract."],
        "medium": ["Ask for about 25% upfront.",
                   "Invoice in stages instead of once at the end.",
                   "Send a reminder a week before the due date."],
        "low": ["Your normal terms should be fine.",
                "Still put the due date in writing."],
    }[level][:]
    if known(term) and term > 30:
        tips.append(f"Their shortest standard term is {term:.0f} days. Ask for 30 before you sign.")
    return tips


def stands_out(value, usual, level):
    """Is the fact itself clearly different from a typical company, in the direction of the verdict?"""
    if not known(value):
        return False
    return value <= usual * 0.75 if level == "low" else value >= usual * 1.25 and value >= usual + 5


def reasons(effect, row, typical, level):
    """Up to three facts that move the score towards the verdict and that a reader would find notable."""
    text = {
        "history": ("last_late", "{:.0f}% of invoices were paid late in its latest report. A typical company: {:.0f}%."),
        "speed": ("last_days", "It takes {:.0f} days to pay on average. A typical company: {:.0f}."),
        "terms": ("last_term", "Its shortest standard payment term is {:.0f} days. A typical company: {:.0f}."),
        "disputes": ("last_disp", "{:.0f}% of invoices were not paid on time because of a dispute. A typical company: {:.0f}%."),
    }
    sign = -1 if level == "low" else 1
    out = []
    for k in sorted(effect, key=lambda k: -sign * effect[k]):
        col, words = text[k]
        if k == "history" and not stands_out(row[col], typical[col], level):
            col, words = "mean4_late", "On average, {:.0f}% of invoices were late over its last reports. A typical company: {:.0f}%."
        if sign * effect[k] >= MIN_EFFECT and stands_out(row[col], typical[col], level):
            out.append(words.format(row[col], typical[col]))
    return out[:3]
