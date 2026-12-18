import json, unittest, tempfile, time, os
from unittest.mock import patch
from pathlib import Path
from model import *
from policy import plan
import ledger, bot
from news4 import classify
from market import analyze


def fixture():
    return dict(
        price=100,
        stamp=10100,
        kraken=[10000, 100],
        news=dict(risk="", signs=[]),
        data={"4h": dict(price=100, atr=2, start=10000, end=24400, p=0.61, bias=1)},
    )


class Test(unittest.TestCase):
    def test_decision(self):
        x = fixture()
        p = plan(x, "4h", 10100)
        self.assertEqual(p["side"], 1)
        self.assertAlmostEqual(p["stop"], 97.6)
        self.assertLessEqual(p["size"], 1)
        x["data"]["4h"].update(p=0.37, bias=-1)
        self.assertLess(plan(x, "4h", 10100)["target"], 100)

    def test_delay(self):
        x = fixture()
        x["stamp"] = 11000
        self.assertTrue(plan(x, "4h", 11000)["why"])

    def test_drift(self):
        x = fixture()
        x["price"] = 110
        self.assertTrue(plan(x, "4h", 10100)["why"])

    def test_block(self):
        x = fixture()
        x["news"]["signs"] = [-1]
        self.assertIn("خبر خلاف جهت", plan(x, "4h", 10100)["why"])

    def test_news(self):
        self.assertIsNone(classify("Bondi attack inquiry says more resources needed"))
        self.assertEqual(classify("Ethereum ETFs see strong inflows")[1], 1)
        self.assertEqual(classify("Fed may cut interest rates")[1], 0)
        self.assertEqual(classify("Japan lifts interest rate again")[1], -1)

    def test_no_future(self):
        rng = np.random.default_rng(4)
        c = 100 + rng.normal(size=800).cumsum()
        rows = [[i * 14400000, v, v + 1, v - 1, v, 800] for i, v in enumerate(c)]
        d = bars(rows, "4h")
        f = features(d, d)
        g = features(d.iloc[:601], d.iloc[:601])
        np.testing.assert_allclose(f.iloc[:601], g)
        p = forecast(d, f, "base", 600, 601)
        np.testing.assert_allclose(p, forecast(d.iloc[:601], g, "base", 600, 601))
        with self.assertRaises(ValueError):
            bars(rows[:300] + rows[301:], "4h")
        with self.assertRaises(ValueError):
            analyze("4h", rows, rows, 1)

    def test_ledger(self):
        x = fixture()
        with tempfile.TemporaryDirectory() as t, patch.object(
            ledger, "FILE", Path(t) / "test"
        ):
            self.assertTrue(ledger.due(10000))
            row = ledger.save_row(10000, x, {}, True)
            row["sent"] = 10100
            ledger.append(row)
            self.assertFalse(ledger.due(10000))
            self.assertIn(
                "1/1", ledger.performance([row, row], lambda k: {10000: 102}, 25000)
            )

    def test_manual_repeat(self):
        with patch.object(bot, "due", return_value=False), patch.object(
            bot, "snapshot", return_value={}
        ), patch.object(bot, "render", return_value=("ok", {})), patch.object(
            bot, "send"
        ) as send:
            bot.main("auto", True)
            bot.main("analysis", True)
            bot.main("analysis", True)
            self.assertEqual(send.call_count, 2)

    def test_no_false_delivery(self):
        with patch.object(bot, "due", return_value=True), patch.object(
            bot, "snapshot", return_value={"data": {}}
        ), patch.object(bot, "render", return_value=("ok", {})), patch.object(
            bot, "send", side_effect=RuntimeError
        ), patch.object(
            bot, "append"
        ) as append:
            with self.assertRaises(RuntimeError):
                bot.main("auto", True)
            append.assert_not_called()
