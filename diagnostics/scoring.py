"""Score a methodology and turn raw scores into readable result rows."""
from django.utils.translation import gettext as _


def collect_answers(methodology, data):
    """Read q<id> radio values from POST data. Returns ({qid: index}, complete?)."""
    answers, complete = {}, True
    for q in methodology.questions.all():
        value = data.get(f"q{q.id}")
        try:
            index = int(value)
        except (TypeError, ValueError):
            complete = False
            continue
        if not 0 <= index < len(q.option_list):
            complete = False
            continue
        answers[str(q.id)] = index
    return answers, complete


def score(methodology, answers):
    total, scales = [0, 0, 0], {}  # [score, max, min] so scales with negative points also work
    for q in methodology.questions.all():
        opts = q.option_list
        if not opts:
            continue
        best = max(o["points"] for o in opts)
        worst = min(o["points"] for o in opts)
        index = answers.get(str(q.id))
        points = opts[index]["points"] if index is not None and index < len(opts) else 0
        for pair in [total] + ([scales.setdefault(str(q.scale_id), [0, 0, 0])] if q.scale_id else []):
            pair[0] += points
            pair[1] += best
            pair[2] += worst
    return {"total": total, "scales": scales}


def _band(bands, scale_id, value):
    for b in bands:
        if b.scale_id == scale_id and b.min_score <= value <= b.max_score:
            return b
    return None


def _unpack(pair):
    value, best, worst = (list(pair or [0, 0]) + [0])[:3]
    span = best - worst
    percent = round(100 * (value - worst) / span) if span > 0 else 0
    return value, best, percent


def _row(title, pair, band, total):
    value, best, percent = _unpack(pair)
    level = band.level if band else ("low" if percent < 40 else "mid" if percent < 75 else "high")
    return {
        "title": title, "score": value, "max": best, "percent": percent, "level": level,
        "label": band.label if band else "", "text": band.text if band else "", "total": total,
    }


def describe(submission):
    """Rows for the report: the total first, then every scale, in the current language."""
    m = submission.methodology
    bands = list(m.bands.all())
    raw = submission.raw or {}
    total = raw.get("total") or [0, 0]
    rows = [_row(_("Total score"), total, _band(bands, None, total[0]), True)]
    for scale in m.scales.all():
        pair = (raw.get("scales") or {}).get(str(scale.id))
        if pair:
            rows.append(_row(scale.title, pair, _band(bands, scale.id, pair[0]), False))
    return rows
