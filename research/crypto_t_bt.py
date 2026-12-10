"""Backtest of the crypto paper-bot strategies (A, T, L) on full daily history.
Faithful port of bot/paper_bot.py's daily logic. Fractional contracts (measures the rules, not
the $5k whole-contract rounding). Funding: constant hourly rate, longs pay / shorts receive."""
import json, math, sys
import numpy as np, pandas as pd

import os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"
COINS = ["BTC", "ETH", "SOL", "XRP"]
SPECS = json.load(open(D + "specs.json"))
FEE, SLIP, MAXM = 0.0012, 0.0005, 0.90


def load():
    bars = {}
    for c in COINS:
        df = pd.read_csv(D + f"{c}.csv", parse_dates=["date"]).set_index("date")[["open", "high", "low", "close"]]
        df = df[~df.index.duplicated()].asfreq("D")
        df = df.ffill()  # rare missing days: carry
        pc = df.close.shift(1)
        tr = np.maximum.reduce([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()])
        df["atr"] = pd.Series(tr, index=df.index).rolling(14).mean().shift(0)
        bars[c] = df
    return bars


BARS = load()


def run(mode="T", risk=0.025, cap=0.075, ma=50, look=20, stop_atr=2.0, trail_atr=3.0, start="2017-01-01", end=None,
        funding_h=8e-6, shorts_receive=True, ma20_filter=False):
    btc = BARS["BTC"]
    bma = btc.close.rolling(ma).mean()
    b20 = btc.close.rolling(20).mean()
    up = {c: BARS[c].close > BARS[c].close.shift(look) for c in COINS}
    dn = {c: BARS[c].close < BARS[c].close.shift(look) for c in COINS}
    days = btc.loc[start:end].index
    cash, pos, eq_hist = 1.0, {}, []
    nlong = nshort = 0
    trades = []
    for d in days:
        prices = {}
        # exits / stop trailing
        for c in list(pos):
            b = BARS[c].loc[d]; p = pos[c]; s = p["side"]
            cash -= b.close * p["size"] * funding_h * 24 * (s if shorts_receive else 1)
            ex = None
            if s > 0:
                if b.open <= p["stop"]: ex = b.open
                elif b.low <= p["stop"]: ex = p["stop"]
            else:
                if b.open >= p["stop"]: ex = b.open
                elif b.high >= p["stop"]: ex = p["stop"]
            if ex is not None:
                fill = ex * (1 - SLIP * s)
                pnl = (fill - p["entry"]) * p["size"] * s - fill * p["size"] * FEE
                cash += pnl; trades.append((c, s, p["d"], d, pnl, p["risk"])); del pos[c]; continue
            if s > 0:
                p["hi"] = max(p["hi"], b.high); p["stop"] = max(p["stop"], p["hi"] - trail_atr * b.atr)
            else:
                p["lo"] = min(p["lo"], b.low); p["stop"] = min(p["stop"], p["lo"] + trail_atr * b.atr)
        exited = {t[0] for t in trades if t[3] == d}
        px = {c: BARS[c].close.get(d, np.nan) for c in COINS}
        unreal = sum((px[c] - p["entry"]) * p["size"] * p["side"] for c, p in pos.items())
        eq = cash + unreal
        bear = btc.close[d] < bma[d] if not np.isnan(bma[d]) else False
        pull = btc.close[d] < b20[d] if not np.isnan(b20[d]) else False
        orisk = sum(max(0, (p["entry"] - p["stop"]) * p["side"]) * p["size"] for p in pos.values())
        mused = sum(px[c] * p["size"] * SPECS[c]["margin_long" if p["side"] > 0 else "margin_short"] for c, p in pos.items())
        for c in COINS:
            b = BARS[c].loc[d] if d in BARS[c].index else None
            if b is None or np.isnan(b.close) or np.isnan(b.atr) or b.atr <= 0 or c in pos or c in exited:
                continue
            if BARS[c].index[0] > d - pd.Timedelta(days=60):
                continue
            longs_ok = mode in ("A", "T", "L", "TL") and not (mode in ("T", "L", "TL") and bear) and not (mode == "L" and pull)
            if mode == "S": longs_ok = False
            if up[c][d] and longs_ok: side = 1
            elif dn[c][d] and bear and mode in ("T", "S"): side = -1
            else: continue
            stop = b.close - stop_atr * b.atr * side
            r1 = abs(b.close - stop)
            size = risk * eq / r1
            size = min(size, max(0, cap * eq - orisk) / r1)
            mr = SPECS[c]["margin_long" if side > 0 else "margin_short"]
            size = min(size, max(0, MAXM * eq - mused) / (b.close * mr))
            if size <= 0:
                continue
            fill = b.close * (1 + SLIP * side)
            cash -= fill * size * FEE
            pos[c] = {"side": side, "entry": fill, "stop": stop, "size": size, "hi": b.close, "lo": b.close, "d": d,
                      "risk": abs(fill - stop) * size}
            orisk += abs(fill - stop) * size; mused += b.close * size * mr
            if side > 0: nlong += 1
            else: nshort += 1
        unreal = sum((px[c] - p["entry"]) * p["size"] * p["side"] for c, p in pos.items())
        eq_hist.append(cash + unreal)
    e = pd.Series(eq_hist, index=days)
    return e, pd.DataFrame(trades, columns=["coin", "side", "entry", "exit", "pnl", "risk"])


def stats(e):
    r = e.pct_change().dropna()
    yrs = (e.index[-1] - e.index[0]).days / 365.25
    cagr = (e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1
    dd = (e / e.cummax() - 1).min()
    sh = r.mean() / r.std() * np.sqrt(365) if r.std() > 0 else 0
    return cagr, sh, dd


def hold(start="2017-01-01", end=None, coins=("BTC",)):
    cl = pd.DataFrame({c: BARS[c].close for c in coins}).loc[start:end]
    return (cl / cl.bfill().iloc[0]).mean(axis=1)
