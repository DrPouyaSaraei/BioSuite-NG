import os, json, time, urllib.request, urllib.error, re


def api(method, data):
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    for i in range(3):
        try:
            req = urllib.request.Request(
                "https://api.telegram.org/bot" + token + "/" + method,
                data=json.dumps(data).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                result = json.load(resp)
                if result["ok"]:
                    return result["result"]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(
                    min(
                        60,
                        json.loads(e.read())
                        .get("parameters", {})
                        .get("retry_after", 10),
                    )
                )
                continue
            if e.code < 500:
                break
        except Exception:
            break
        time.sleep(2)
    raise RuntimeError("Telegram request failed: " + method)


def send(msg):
    if len(msg) > 4000:
        msg = msg.split("📰")[0] + "\nبرای تیترها /news"
    api(
        "sendMessage",
        dict(
            chat_id=os.environ["TELEGRAM_CHAT_ID"].strip(),
            text=msg,
            parse_mode="HTML",
            disable_web_page_preview=True,
        ),
    )


def connect():
    url = os.environ["WORKER_URL"].strip().rstrip("/")
    secret = os.environ["HOOK_SECRET"].strip()
    if not re.fullmatch(
        r"https://[a-zA-Z0-9.-]+\.workers\.dev", url
    ) or not re.fullmatch("[a-zA-Z0-9_-]{32,128}", secret):
        raise ValueError("Check URL and secret")
    api(
        "setWebhook",
        dict(
            url=url + "/telegram",
            secret_token=secret,
            allowed_updates=["message"],
            max_connections=1,
        ),
    )
    commands = [
        "analysis",
        "signal",
        "price",
        "news",
        "performance",
        "status",
        "m15",
        "m30",
        "h1",
        "h4",
        "h12",
        "daily",
        "weekly",
    ]
    desc = [
        "تحلیل همه دوره‌ها",
        "وضعیت شبیه‌سازی چهارساعته",
        "قیمت بایننس",
        "اخبار مرتبط",
        "دقت پیش‌بینی‌ها",
        "آخرین اجرا",
        "۱۵ دقیقه",
        "۳۰ دقیقه",
        "یک ساعت",
        "چهار ساعت",
        "۱۲ ساعت",
        "روزانه",
        "هفتگی",
    ]
    api(
        "setMyCommands",
        {"commands": [dict(command=c, description=d) for c, d in zip(commands, desc)]},
    )
