from model import TF

COST = 0.0014


def direction(p):
    return int(p >= 0.57) - int(p <= 0.43)


def plan(x, tf, now):
    d = x["data"].get(tf)
    price = x.get("price")
    if not d or not price or abs(now - x["stamp"]) > 90:
        return {"why": ["قیمت یا مدل تازه در دسترس نیست"]}
    why = []
    atr = d["atr"]
    age = now - d["start"]
    s = direction(d["p"])
    if age < 0 or age > min(900, TF[tf] * 0.15):
        why.append(f"گذشت {int(age/60)} دقیقه از بسته‌شدن")
    if abs(price - d["price"]) > 0.35 * atr:
        why.append("فاصله زیاد از قیمت مرجع")
    if not s:
        why.append("احتمال رشد بین ۴۳ و ۵۷ درصد")
    elif s != d["bias"]:
        why.append("شکست قیمت تأیید نمی‌کند")
    if tf == "4h" and x.get("kraken", (0,))[0] != d["start"]:
        why.append("تأیید Kraken موجود نیست")
    if tf == "1w":
        why.append("نمونه هفتگی کم است")
    news = x.get("news", {})
    if news.get("risk", "خبر ناموجود"):
        why.append(news.get("risk", "خبر ناموجود"))
    elif -s in news.get("signs", []):
        why.append("خبر خلاف جهت")
    deriv = x.get("deriv", {})
    if s * deriv.get("funding", 0) > 0.0005:
        why.append("فاندینگ سنگین")
    if (
        s
        and deriv.get("oi", 0) > 0.03
        and s * (deriv.get("ls", 1) - 1) > (0.9 if s > 0 else 0.45)
    ):
        why.append("ازدحام موقعیت‌ها")
    if atr <= 0 or price <= 1.8 * atr:
        why.append("نوسان نامعتبر")
    if why:
        return dict(why=why)
    size = min(1, 0.005 / (1.2 * atr / price + COST))
    return dict(
        why=[],
        side=s,
        entry=price,
        stop=price - s * 1.2 * atr,
        target=price + s * 1.8 * atr,
        size=size,
        end=d["end"],
    )
