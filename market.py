import json, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from model import TF, bars, features, forecast, bias
from news4 import get

BASE = "https://fapi.binance.com"
API = BASE + "/fapi/v1/"
CONFIG = json.loads(Path("choices.json").read_text())


def fetch(url):
    for i in range(2):
        try:
            return json.loads(get(url))
        except Exception:
            if i:
                raise
            time.sleep(1)


def series(s, tf):
    rows = fetch(API + f"klines?symbol={s}USDT&interval={tf}&limit=1500")
    if not isinstance(rows, list) or not rows:
        raise ValueError("no rows")
    return rows


def quote():
    t = fetch(API + "ticker/price?symbol=ETHUSDT")
    if abs(time.time() - int(t["time"]) / 1000) > 90 or not 0 < float(t["price"]) < 1e8:
        raise ValueError("stale")
    return float(t["price"]), int(t["time"]) // 1000


def anchor():
    a = fetch("https://api.kraken.com/0/public/OHLC?pair=ETHUSD&interval=240")[
        "result"
    ]["XETHZUSD"]
    if int(a[-1][0]) - int(a[-2][0]) != 14400:
        raise ValueError("Kraken gap")
    return int(a[-1][0]), float(a[-2][4])


def derivatives():
    now = time.time()
    out = {}
    for name, url in [
        ("funding", API + "premiumIndex?symbol=ETHUSDT"),
        (
            "oi",
            BASE + "/futures/data/openInterestHist?symbol=ETHUSDT&period=1h&limit=2",
        ),
        (
            "ls",
            BASE
            + "/futures/data/globalLongShortAccountRatio?symbol=ETHUSDT&period=1h&limit=2",
        ),
    ]:
        try:
            v = fetch(url)
            if name == "funding":
                if abs(now - v["time"] / 1000) < 300:
                    out[name] = float(v["lastFundingRate"])
            elif abs(now - v[-1]["timestamp"] / 1000) < 5400:
                if name == "oi":
                    if v[-1]["timestamp"] - v[-2]["timestamp"] == 3600000:
                        out[name] = (
                            float(v[-1]["sumOpenInterest"])
                            / float(v[-2]["sumOpenInterest"])
                            - 1
                        )
                else:
                    out[name] = float(v[-1]["longShortRatio"])
        except Exception:
            pass
    return out


def analyze(tf, e, b, now):
    seconds = TF[tf]
    start = e[-1][0] // 1000
    if (
        not start <= now < start + seconds
        or b[-1][0] != e[-1][0]
        or e[-2][0] + seconds * 1000 != e[-1][0]
        or b[-2][0] + seconds * 1000 != b[-1][0]
    ):
        raise ValueError("time")
    d, btc = bars(e[:-1], tf).align(bars(b[:-1], tf), axis=0, join="inner")
    if len(d) < 240:
        raise ValueError("short history")
    f = features(d, btc)
    p = float(forecast(d, f, CONFIG[tf]["key"], len(d) - 1, len(d))[0])
    return dict(
        start=start,
        end=start + seconds,
        p=p,
        bias=int(bias(d).iloc[-1]),
        price=float(d.c.iloc[-1]),
        atr=float(f.vol.iloc[-1] * d.c.iloc[-1]),
        **f.iloc[-1].to_dict(),
    )


def snapshot(tfs):
    from news4 import report

    with ThreadPoolExecutor(7) as pool:
        tasks = {
            "news": pool.submit(report),
            "kraken": pool.submit(anchor),
            "deriv": pool.submit(derivatives),
        }
        jobs = {
            (tf, s): pool.submit(series, s, tf) for tf in tfs for s in ["ETH", "BTC"]
        }
        data = {}
        for tf in tfs:
            try:
                e, b = [jobs[tf, s].result() for s in ["ETH", "BTC"]]
                data[tf] = analyze(tf, e, b, time.time())
            except Exception as ex:
                print("unavailable", tf, type(ex).__name__)
        other = {}
        for k, j in tasks.items():
            try:
                other[k] = j.result()
            except Exception:
                pass
    try:
        price, stamp = quote()
    except Exception:
        price, stamp = None, None
    return dict(data=data, price=price, stamp=stamp, **other)
