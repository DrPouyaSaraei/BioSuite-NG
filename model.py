import numpy as np
import pandas as pd
import talib as ta
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import brier_score_loss

TF = {
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "4h": 14400,
    "12h": 43200,
    "1d": 86400,
    "1w": 604800,
}


def jurik_ma(close: pd.Series, length: int = 7) -> pd.Series:
    """میانگین متحرک تطبیقی سبک Jurik (JMA).
    فرمول دقیق و اختصاصی Jurik Research منتشر نشده؛ این یک پیاده‌سازی باز و رایج است:
    فیلتر دوبل با ضریب هموارسازی متغیر بر اساس نوسان لحظه‌ای (نویز کمتر، تأخیر کمتر از EMA ساده).
    """
    n = len(close)
    cv = close.values.astype(float)
    vol = np.abs(np.diff(cv, prepend=cv[0]))
    vol_ma = pd.Series(vol).ewm(span=max(length * 5, 10), adjust=False).mean().values
    with np.errstate(divide="ignore", invalid="ignore"):
        rel_vol = np.clip(
            np.nan_to_num(vol / np.where(vol_ma == 0, np.nan, vol_ma), nan=1.0),
            0.3,
            3.0,
        )
    base_alpha = 2.0 / (length + 1)
    alpha = np.clip(base_alpha * rel_vol, 0.03, 0.9)

    stage1 = np.empty(n)
    stage1[0] = cv[0]
    for i in range(1, n):
        stage1[i] = stage1[i - 1] + alpha[i] * (cv[i] - stage1[i - 1])

    stage2 = np.empty(n)  # پاس دوم: تأخیر را کم می‌کند (شبیه ساختار دوبل جوریک)
    stage2[0] = stage1[0]
    for i in range(1, n):
        stage2[i] = stage2[i - 1] + alpha[i] * (stage1[i] - stage2[i - 1])
    return pd.Series(stage2, index=close.index)


def bars(rows, tf):
    a = (
        pd.DataFrame([r[:6] for r in rows], columns=["t", "o", "h", "l", "c", "v"])
        .astype(float)
        .set_index("t")
    )
    if (
        len(a) < 240
        or not (np.diff(a.index) == TF[tf] * 1000).all()
        or not np.isfinite(a.values).all()
        or (a.l <= 0).any()
        or (a.h < a[["o", "c"]].max(axis=1)).any()
        or (a.l > a[["o", "c"]].min(axis=1)).any()
    ):
        raise ValueError("invalid OHLC")
    return a


def supertrend(d, atr):
    mid = (d.h + d.l).to_numpy() / 2
    u = mid + 3 * atr
    l = mid - 3 * atr
    c = d.c.to_numpy()
    sign = np.ones(len(c))
    for i in range(15, len(c)):
        if c[i - 1] <= u[i - 1]:
            u[i] = min(u[i], u[i - 1])
        if c[i - 1] >= l[i - 1]:
            l[i] = max(l[i], l[i - 1])
        sign[i] = 1 if c[i] > u[i - 1] else -1 if c[i] < l[i - 1] else sign[i - 1]
    return sign


def features(d, b):
    if not d.index.equals(b.index):
        raise ValueError("alignment")
    c = d.c
    h, l, x = d.h.to_numpy(), d.l.to_numpy(), c.to_numpy()
    atr = ta.ATR(h, l, x)
    ema = lambda k: c.ewm(span=k, adjust=False).mean()
    f = pd.DataFrame(
        dict(
            rsi=ta.RSI(x),
            vol=atr / c,
            trend=(ema(12) - ema(48)) / atr,
            volume=np.log1p(d.v) - np.log1p(d.v.rolling(30).median()),
            body=(c - d.o) / atr,
            location=(c - d.l) / (d.h - d.l),
            btc=b.c.pct_change(6),
            relative=c.pct_change(6) - b.c.pct_change(6),
            momentum=c.pct_change(18),
        ),
        index=d.index,
    )
    mid = lambda n: (d.h.rolling(n).max() + d.l.rolling(n).min()) / 2
    a = ((mid(9) + mid(26)) / 2).shift(26)
    z = mid(52).shift(26)
    mama, fama = ta.MAMA(x)
    f["macd"] = ta.MACD(x)[2] / atr
    f["adx"] = ta.ADX(h, l, x)
    f["kama"] = (c - ta.KAMA(x, timeperiod=10)) / atr
    f["adaptive"] = (c - jurik_ma(c)) / atr
    f["mama"] = (mama - fama) / atr
    f["cloud"] = (c - (a + z) / 2) / atr
    f["tk"] = (mid(9) - mid(26)) / atr
    f["st"] = supertrend(d, atr)
    return f.replace([np.inf, -np.inf], np.nan).fillna(0)


def classifier(key):
    if key in ("base", "full"):
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=300))
    if key == "xgb":
        from xgboost import XGBClassifier

        return XGBClassifier(
            max_depth=2,
            n_estimators=45,
            learning_rate=0.05,
            min_child_weight=10,
            n_jobs=1,
            random_state=42,
        )
    if key == "lgb":
        from lightgbm import LGBMClassifier

        return LGBMClassifier(
            n_estimators=45,
            num_leaves=5,
            learning_rate=0.05,
            min_child_samples=35,
            random_state=42,
            verbosity=-1,
            n_jobs=1,
        )
    raise ValueError(key)


def forecast(d, f, key, i, end):
    # At decision i, only labels through i-1 have settled.
    start = max(90, i - 1320)
    split = i - min(260, max(40, (i - start) // 5))
    X = f.iloc[:, :9] if key == "base" else f
    y = (d.c.shift(-1) > d.c).astype(int)
    m = classifier(key)
    m.fit(X.iloc[start:split], y.iloc[start:split])
    raw = m.predict_proba(X.iloc[split:end])[:, 1].clip(0.001, 0.999)
    logits = np.log(raw / (1 - raw)).reshape(-1, 1)
    k = i - split
    cal = LogisticRegression(C=0.35).fit(logits[:k], y.iloc[split:i])
    return cal.predict_proba(logits[k:])[:, 1]


def bias(d):
    return (
        pd.Series(
            np.where(
                d.c > d.h.rolling(120).max().shift(),
                1.0,
                np.where(d.c < d.l.rolling(120).min().shift(), -1.0, np.nan),
            ),
            index=d.index,
        )
        .ffill()
        .fillna(0)
    )
