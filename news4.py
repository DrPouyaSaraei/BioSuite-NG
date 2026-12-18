import re, time, urllib.request, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from html import escape

feeds = {
    "Fed": "https://www.federalreserve.gov/feeds/press_all.xml",
    "BBC": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
}


def get(url):
    with urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "ETHMonitor/4.0"}),
        timeout=12,
    ) as r:
        return r.read(3000000)


def classify(title):
    t = title.lower()

    def has(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", t) is not None

    eth = has("ethereum|eth|ether")
    coin = eth or has("bitcoin|btc|stablecoins?|crypto|binance|coinbase|defi|usdt|usdc")
    macro = has(
        "fomc|fed|federal reserve|ecb|boj|bank of japan|central bank|interest rates?|inflation|nonfarm|payrolls?|cpi|treasury yields?"
    )
    geo = has(
        "hormuz|oil supply|oil prices?|tariffs?|trade war|oil embargo|nuclear escalation|red sea shipping|trade sanctions|shipping disruption"
    )
    if not (coin or macro or geo):
        return None
    if has("what happened|price prediction|sponsored|best coins|price forecast|how to"):
        return None
    label = (
        "اتریوم"
        if eth
        else "سیاست پولی" if macro else "اقتصاد جهانی" if geo else "رمزارز"
    )
    effects = []
    if coin:
        if has(
            r"hacks?|hacked|exploit|breach|depeg|insolven\w*|halts? withdrawals|outflows?|bans?|rejects?"
        ):
            effects.append((-1, "خروج سرمایه یا ریسک بازار"))
        if has("inflows?|approves?|approval|adoption"):
            effects.append((1, "ورود سرمایه یا پذیرش"))
    if macro:
        if has("hikes?|raises?|lifts?|tightening|hawkish|higher than expected"):
            effects.append((-1, "احتمال فشار پولی"))
        if has("cuts?|easing|dovish|lower than expected"):
            effects.append((1, "احتمال تسهیل پولی"))
    if geo and has("blockade|escalation|disruption|embargo|war|imposes"):
        effects.append((-1, "ریسک تجارت و انرژی"))
    uncertain = (
        has(
            "may|might|could|if|unlikely|not|denies|no|rumor|expects?|expected|forecast|would|plans?|fears?"
        )
        or "?" in t
    )
    side, note = (
        effects[0] if len(effects) == 1 and not uncertain else (0, "اثر نامشخص")
    )
    critical = has(
        "hack|hacked|exploit|breach|depeg|halts? withdrawals|blockade|embargo|fomc|interest rates?|rate hike|rate cut|cpi"
    )
    return label, side, note, critical, 3 * eth + 2 * macro + geo + 2 * critical


def feed(name):
    items = ET.fromstring(get(feeds[name])).findall(".//item")
    if not items:
        raise ValueError("empty feed")
    rows = []
    for item in items:
        try:
            stamp = parsedate_to_datetime(item.findtext("pubDate")).timestamp()
            title = " ".join(item.findtext("title").split())
            url = item.findtext("link").strip()
            result = classify(title)
            if (
                result
                and url.startswith("https://")
                and len(url) < 450
                and 0 <= time.time() - stamp < 86400
            ):
                rows.append((stamp, name, title, url, *result))
        except (ValueError, TypeError, AttributeError):
            continue
    return rows


def report():
    rows = []
    good = []
    with ThreadPoolExecutor(5) as pool:
        jobs = {k: pool.submit(feed, k) for k in feeds}
        for k, j in jobs.items():
            try:
                rows.extend(j.result())
                good.append(k)
            except Exception:
                print("RSS unavailable", k)
    active = {x[1] for x in rows}
    ok = bool(active & {"BBC", "Business", "Fed"}) and bool(
        active & {"CoinDesk", "Cointelegraph"}
    )
    risk = "پوشش خبری ناکافی" if not ok else ""
    recent = [r for r in rows if time.time() - r[0] <= 14400]
    if any(r[7] for r in recent):
        risk = "رویداد حساس در ۴ ساعت اخیر"
    signs = {r[5] for r in recent if r[5]}
    seen = set()
    topics = set()
    out = []
    for stamp, name, title, url, label, side, note, critical, priority in sorted(
        rows, key=lambda r: (time.time() - r[0] < 14400, r[8], r[0]), reverse=True
    ):
        key = re.sub(r"\W", "", title.lower())[:60]
        if key in seen or label in topics:
            continue
        seen.add(key)
        topics.add(label)
        clock = time.strftime("%H:%M", time.gmtime(stamp + 12600))
        icon = {0: "⚪", 1: "🟢", -1: "🔴"}[side]
        out.append(
            f'{icon} {label} | {note} · {name} {clock}\n<a href="{escape(url)}">{escape(title[:130])}</a>'
        )
    return dict(risk=risk, signs=sorted(signs), lines=out, sources=good)
