import time, json
from pathlib import Path

FILE = Path("eth4-ledger.jsonl")


def records():
    if not FILE.exists():
        return []
    return [
        json.loads(line)
        for line in FILE.read_text(encoding="utf8").splitlines()
        if line
    ]


def due(slot):
    return not any(r["slot"] >= slot and r["complete"] for r in records())


def append(item):
    with FILE.open("a", encoding="utf8") as file:
        print(json.dumps(item, ensure_ascii=False), file=file)


def save_row(slot, x, dec, complete):
    return dict(
        slot=slot,
        sent=int(time.time()),
        complete=complete,
        price=x.get("price"),
        decision=dec,
        frames={
            k: {i: v[i] for i in ["start", "end", "p", "price"]}
            for k, v in x["data"].items()
        },
        risk=x.get("news", {}).get("risk"),
        signs=x.get("news", {}).get("signs"),
        deriv=x.get("deriv"),
    )


def performance(rows, lookup, now):
    from model import TF

    out = [
        "<b>ارزیابی گزارش‌های خودکار نسخه ۴</b>",
        "دقت جهت · Brier (کمتر بهتر، مبنای ۵۰٪ برابر ۰٫۲۵)",
    ]
    for tf in TF:
        signals = {}
        for r in rows:
            v = r["frames"].get(tf)
            if v and r["complete"] and r["sent"] < v["end"] <= now:
                signals.setdefault(v["start"], v)
        if not signals:
            continue
        try:
            prices = lookup(tf)
        except Exception:
            out.append(tf + " · بازار در دسترس نیست")
            continue
        scores = []
        hits = []
        for t, v in signals.items():
            if t not in prices:
                continue
            y = int(prices[t] > v["price"])
            scores.append((y - v["p"]) ** 2)
            hits.append(int((v["p"] > 0.5) == y))
        if scores:
            out.append(
                f"{tf} | {sum(hits)}/{len(hits)} درست · {sum(scores)/len(scores):.4f}"
            )
    if len(out) == 2:
        out.append("هنوز پیش‌بینی سررسیدشده‌ای با داده کافی نیست.")
    out.append(
        "حداکثر ۱۴۹۹ کندل اخیر هر دوره · مبنا قیمت بسته‌شدن مدل، بدون محاسبه سود"
    )
    return "\n".join(out)
