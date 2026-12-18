import os, sys, time
from ledger import records, due, append, save_row, performance
from market import series, quote, snapshot, TF
from messages import render, clock, stories
from news4 import report
from telegram4 import api, send, connect


def main(cmd, live=False):
    now = int(time.time())
    slot = now // 14400 * 14400
    if cmd == "connect":
        if live:
            connect()
        return
    if cmd == "disconnect":
        if live:
            api("deleteWebhook", {})
        return
    if cmd == "auto" and due(slot) == False:
        return
    if cmd == "price":
        p, t = quote()
        msg = f"ETH/USDT · {p:,.2f} · {clock(t)} ایران"
    elif cmd == "news":
        msg = stories(report(), 4)
    elif cmd == "performance":
        msg = performance(
            records(),
            lambda tf: {x[0] // 1000: float(x[4]) for x in series("ETH", tf)[:-1]},
            now,
        )
    elif cmd == "status":
        r = records()
        msg = "نسخه ۴ · " + (
            f"آخرین گزارش خودکار {clock(r[-1]['sent'])} ایران · تأخیر {(r[-1]['sent']-r[-1]['slot'])//60} دقیقه"
            if r
            else "هنوز گزارشی ثبت نشده"
        )
    else:
        if cmd not in (*TF, "auto", "analysis", "signal"):
            raise ValueError("unknown command")
        tf = cmd if cmd in TF else "4h"
        detail = cmd in ("auto", "analysis")
        x = snapshot(list(TF) if detail else [tf])
        now = int(time.time())
        if cmd == "auto" and slot != now // 14400 * 14400:
            raise RuntimeError("slot changed")
        msg, dec = render(x, tf, now, detail)
        if cmd == "auto":
            ok = bool(
                x.get("price")
                and x["data"].get("4h", {}).get("start") == slot
                and x.get("kraken", (0,))[0] == slot
            )
            if not ok and any(r["slot"] == slot for r in records()):
                raise RuntimeError("core still unavailable")
            previous = next(
                (
                    r
                    for r in reversed(records())
                    if r["slot"] == slot - 14400 and r["complete"]
                ),
                None,
            )
            if ok and previous:
                change = x["data"]["4h"]["price"] / previous["price"] - 1
                msg += f"\nاز قیمت پیام قبلی تا بسته‌شدن · {change:+.2%}"
    if live:
        send(msg)
        if cmd == "auto":
            append(save_row(slot, x, dec, ok))
    else:
        print(msg)


if __name__ == "__main__":
    command = os.getenv("COMMAND") or (sys.argv[1] if len(sys.argv) > 1 else "analysis")
    main(command, "--send" in sys.argv)
