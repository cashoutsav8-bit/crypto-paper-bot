"""Research only: download full daily price history for BTC, ETH, SOL, XRP.
Runs in GitHub Actions (open internet), writes research/data/*.csv. Nothing here trades."""
import csv, json, os, time, urllib.request
from datetime import datetime, timezone

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "paper-bot-research/1.0"}
log = []

def get(url, tries=5):
    err = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            err = e; time.sleep(2 + 2 * k)
    raise err

def coinbase(prod):
    bars, end, empty = {}, int(time.time()) // 86400 * 86400, 0
    while end > 1420070400:
        start = end - 299 * 86400
        s = datetime.fromtimestamp(start, timezone.utc).isoformat(); e = datetime.fromtimestamp(end, timezone.utc).isoformat()
        j = get(f"https://api.exchange.coinbase.com/products/{prod}/candles?granularity=86400&start={s}&end={e}")
        time.sleep(0.4)
        if not j:
            empty += 1
            if empty >= 3: break          # 3 empty windows (~2.5 years) in a row: history is over
        else:
            empty = 0
            for t, lo, hi, o, c, v in j:
                bars[int(t)] = (o, hi, lo, c, v)
        end = start - 86400
    return bars

def bitstamp(pair):
    bars, end = {}, int(time.time())
    for _ in range(20):
        j = get(f"https://www.bitstamp.net/api/v2/ohlc/{pair}/?step=86400&limit=1000&end={end}")
        rows = j.get("data", {}).get("ohlc", [])
        time.sleep(0.5)
        if not rows: break
        for r in rows:
            bars[int(r["timestamp"])] = (float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r["volume"]))
        first = min(int(r["timestamp"]) for r in rows)
        if len(rows) < 2 or first >= end: break
        end = first - 86400
    return bars

today0 = int(time.time()) // 86400 * 86400
for coin in ["BTC", "ETH", "SOL", "XRP"]:
    src = {}
    for name, fn, arg in [("coinbase", coinbase, f"{coin}-USD"), ("bitstamp", bitstamp, f"{coin.lower()}usd")]:
        try:
            src[name] = fn(arg); log.append(f"{coin} {name}: {len(src[name])} days")
        except Exception as e:
            src[name] = {}; log.append(f"{coin} {name}: FAILED {e}")
    merged = dict(src["bitstamp"]); merged.update(src["coinbase"])   # Coinbase wins where both exist
    with open(os.path.join(OUT, f"{coin}.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "open", "high", "low", "close", "volume", "source"])
        for t in sorted(merged):
            if t >= today0: continue
            w.writerow([datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d"), *merged[t], "coinbase" if t in src["coinbase"] else "bitstamp"])
    log.append(f"{coin} merged: {len(merged)} days from {datetime.fromtimestamp(min(merged), timezone.utc):%Y-%m-%d}" if merged else f"{coin}: no data")
try:
    pid = {"BTC": "BIP-20DEC30-CDE", "ETH": "ETP-20DEC30-CDE", "SOL": "SLP-20DEC30-CDE", "XRP": "XPP-20DEC30-CDE"}
    specs = {}
    for c, p in pid.items():
        f = get(f"https://api.coinbase.com/api/v3/brokerage/market/products/{p}")["future_product_details"]
        specs[c] = {"contract_size": float(f["contract_size"]), "funding_hourly": float(f.get("funding_rate") or 0),
                    "margin_long": float(f["overnight_margin_rate"]["long_margin_rate"]),
                    "margin_short": float(f["overnight_margin_rate"].get("short_margin_rate") or f["overnight_margin_rate"]["long_margin_rate"])}
    json.dump(specs, open(os.path.join(OUT, "specs.json"), "w"), indent=1)
except Exception as e:
    log.append(f"specs FAILED {e}")
open(os.path.join(OUT, "log.txt"), "w").write("\n".join(log) + "\n")
print("\n".join(log))
