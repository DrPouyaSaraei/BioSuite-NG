import time
from model import TF
from policy import plan
from market import CONFIG


def clock(t):
    return time.strftime("%m/%d %H:%M", time.gmtime(t + 12600))


def stories(n, limit=3):
    if not n:
        return "خبرها قابل دریافت نیستند"
    lines = n["lines"][:limit]
    status = n["risk"] or "مانع خبری پیدا نشد"
    return f"📰 ۲۴ ساعت اخیر | {len(n['sources'])}/5 منبع · {status}\n" + "\n".join(
        lines or ["خبر مرتبط پیدا نشد"]
    )


def diagnostics(d):
    val = lambda k: "↑" if d[k] > 0 else "↓" if d[k] < 0 else "–"
    return (
        f"RSI {d['rsi']:.1f} | ATR {d['atr']:.2f} | ADX {d['adx']:.1f}\n"
        f"EMA {val('trend')} · MACD {val('macd')} · KAMA {val('kama')} · MAMA {val('mama')}\n"
        f"ابر نسبت به مرکز {val('cloud')} · Supertrend {val('st')} · تطبیقی {val('adaptive')}\n"
        f"۶ کندل اخیر | BTC {d['btc']:+.2%} · اختلاف ETH و BTC {d['relative']:+.2%}"
    )


def market_info(v):
    def fmt(key, code):
        return format(v[key], code) if key in v else "—"

    return f"فاندینگ {fmt('funding','+.4%')} · تغییر OI ساعتی {fmt('oi','+.1%')} · نسبت حساب لانگ/شورت {fmt('ls','.2f')}"


def render(x, tf, now, detail=True):
    dec = plan(x, tf, now)
    d = x["data"].get(tf)
    lines = [f"<b>ETH/USDT · {tf} | {clock(now)} ایران</b>"]
    if x.get("price"):
        lines.append(f"بایننس {x['price']:,.2f} USDT · {clock(x['stamp'])}")
    if x.get("kraken"):
        lines.append(f"Kraken · بسته‌شدن 4h برابر {x['kraken'][1]:,.2f} USD")
    if dec["why"]:
        lines.append("<b>⚪ عدم ورود</b> · " + "؛ ".join(dec["why"]))
    else:
        side = "🟢 لانگ" if dec["side"] == 1 else "🔴 شورت"
        lines.extend(
            [
                f"<b>{side} آزمایشی | 1× تا {clock(dec['end'])}</b>",
                f"ورود {dec['entry']:.2f} · حد ضرر {dec['stop']:.2f} · هدف {dec['target']:.2f}",
                f"اندازه فرضی {dec['size']:.1%} سرمایه · بودجه ریسک ۰٫۵٪",
            ]
        )
    if d:
        lines.append(
            f"پایان مرجع {clock(d['start'])} · تأخیر {int((now-d['start'])/60)} دقیقه"
        )
        if detail:
            lines.append(diagnostics(d))
        lines.append(
            "شکست ۱۲۰ کندل · " + {1: "صعودی", -1: "نزولی", 0: "نامشخص"}[d["bias"]]
        )
    lines.extend(
        [market_info(x.get("deriv", {})), "", "<b>رشد / افت تا پایان کندل جاری</b>"]
    )
    for k in TF:
        v = x["data"].get(k)
        if not v:
            if detail:
                lines.append(k + " · داده ناموجود")
            continue
        marker = "⚠" if CONFIG[k]["test"] >= 0.25 or CONFIG[k]["n"] < 100 else ""
        if v["end"] <= now:
            lines.append(k + " · منقضی")
            continue
        lines.append(
            f"{k} · {v['p']:.1%} / {1-v['p']:.1%} · {clock(v['end'])} {marker}"
        )
    lines.append("مبنا قیمت بسته‌شدن قبلی هر دوره است. ⚠ آزمون ضعیف یا کم‌نمونه")
    lines.append("فقط شبیه‌سازی | سفارش واقعی ثبت نمی‌شود")
    lines.append(stories(x.get("news")))
    return "\n".join(lines), dec
