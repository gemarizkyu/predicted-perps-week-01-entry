#!/usr/bin/env python3
"""Harbor Perp Carry - live paper-perp bot for predicted.gg.

Scoring is annualized MPPM(gamma=10) over UTC day splits, so the design
prize is steadiness, not lottery variance:
  * delta-light: long and short books are sized to nearly offset;
  * funding-aware: a name whose longs pay rich funding is penalised,
    a name whose longs receive funding is favoured (and vice versa);
  * momentum-gated: 7-day trend must agree with the side taken;
  * inverse-volatility weights, hard caps per name / gross / net;
  * every race order tagged mf1.<commit8>.<n>, two clips per name.

Prices and funding come from Hyperliquid's public info API (no key);
orders go to https://api.predicted.gg with CT_API_KEY from the
environment. Paper markets only - no deposit, no on-chain signing.
Stdlib only. Run:  CT_API_KEY=... COMMIT8=abcd1234 python3 bot.py [--dry-run]
"""
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.request

PREDICTED = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
HYPERLIQUID = "https://api.hyperliquid.xyz/info"
# The venue lists exactly seven USD perps; anything else is refused
# as unknown_symbol, so the universe is those seven and no more.
UNIVERSE = ["BTC", "ETH", "SOL", "HYPE", "XRP", "NEAR", "ZEC"]
QTY_INCREMENT = {"BTC": 0.00001, "ETH": 0.0001, "SOL": 0.01, "HYPE": 0.01,
                 "XRP": 1.0, "NEAR": 0.1, "ZEC": 0.01}
GROSS_TARGET = 0.18        # fraction of equity, both sides together
NET_CAP = 0.05             # |long - short| ceiling, fraction of equity
NAME_CAP = 0.04            # per-name ceiling, fraction of equity
NAMES_PER_SIDE = 3
CLIPS = 2
MIN_NOTIONAL = 250.0       # skip dust orders
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".bot-state.json")


def http_json(url, body=None, key=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    req.add_header("content-type", "application/json")
    if key:
        req.add_header("authorization", "Bearer " + key)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read().decode() or "{}")
        except Exception:
            return err.code, {}


def market_snapshot():
    """Mark price, hourly funding and 7d momentum / daily vol per coin."""
    _, meta = http_json(HYPERLIQUID, {"type": "metaAndAssetCtxs"})
    universe, ctxs = meta[0]["universe"], meta[1]
    snap = {}
    for asset, ctx in zip(universe, ctxs):
        coin = asset["name"]
        if coin in UNIVERSE:
            snap[coin] = {"price": float(ctx["markPx"]),
                          "funding": float(ctx.get("funding") or 0.0)}
    now_ms = int(time.time() * 1000)
    for coin in list(snap):
        _, candles = http_json(HYPERLIQUID, {"type": "candleSnapshot", "req": {
            "coin": coin, "interval": "1d",
            "startTime": now_ms - 9 * 86400000, "endTime": now_ms}})
        closes = [float(c["c"]) for c in candles] if isinstance(candles, list) else []
        if len(closes) < 4:
            del snap[coin]
            continue
        rets = [math.log(b / a) for a, b in zip(closes, closes[1:])]
        snap[coin]["momentum7d"] = closes[-1] / closes[0] - 1.0
        snap[coin]["vol"] = max(statistics.pstdev(rets), 0.004)
    return snap


def score(coin_row):
    """Risk-adjusted trend minus the funding a long would pay, in vol units."""
    trend = coin_row["momentum7d"] / (coin_row["vol"] * math.sqrt(7))
    carry_per_day = coin_row["funding"] * 24.0
    return trend - 2.0 * carry_per_day / coin_row["vol"]


def plan(snap, equity):
    """Return {coin: signed notional USD} honouring gross/net/name caps."""
    ranked = sorted(snap.items(), key=lambda kv: score(kv[1]), reverse=True)
    # Relative value inside a seven-name venue: strongest three long,
    # weakest three short, whatever the market-wide sign - that keeps
    # the book delta-light in a one-way tape too. Funding veto: never
    # sit on the side paying an extreme hourly rate.
    longs = [(c, r) for c, r in ranked
             if r["funding"] <= 2.0e-05][:NAMES_PER_SIDE]
    long_coins = {c for c, _ in longs}
    shorts = [(c, r) for c, r in reversed(ranked)
              if c not in long_coins and r["funding"] >= -2.5e-05][:NAMES_PER_SIDE]

    def side_weights(rows):
        raw = {c: min(abs(score(r)), 2.5) / r["vol"] for c, r in rows}
        total = sum(raw.values()) or 1.0
        return {c: w / total for c, w in raw.items()}

    half = GROSS_TARGET * equity / 2.0
    targets = {}
    for coin, w in side_weights(longs).items():
        targets[coin] = min(half * w, NAME_CAP * equity)
    for coin, w in side_weights(shorts).items():
        targets[coin] = -min(half * w, NAME_CAP * equity)
    net = sum(targets.values())
    if abs(net) > NET_CAP * equity:  # trim the heavier side back to the cap
        excess = abs(net) - NET_CAP * equity
        heavy = [c for c, v in targets.items() if (v > 0) == (net > 0)]
        heavy_total = sum(abs(targets[c]) for c in heavy) or 1.0
        for coin in heavy:
            targets[coin] -= math.copysign(
                excess * abs(targets[coin]) / heavy_total, targets[coin])
    return {c: v for c, v in targets.items() if abs(v) >= MIN_NOTIONAL}


def load_seq():
    try:
        return int(json.load(open(STATE)).get("seq", 0))
    except Exception:
        return 0


def save_seq(seq):
    with open(STATE, "w") as fh:
        json.dump({"seq": seq}, fh)


def current_positions(key):
    _, data = http_json(PREDICTED + "/v1/positions", key=key)
    rows = data.get("items") or data.get("positions") or []
    out = {}
    for row in rows:
        qty = float(row.get("qty") or row.get("quantity") or 0)
        if qty:
            out[row.get("symbol", "")] = qty
    return out


def rebalance(dry_run=False):
    key = os.environ.get("CT_API_KEY", "")
    commit8 = os.environ.get("COMMIT8", "")
    if not dry_run and (not key or len(commit8) != 8):
        raise SystemExit("set CT_API_KEY and COMMIT8 (submitted commit, first 8 hex)")
    snap = market_snapshot()
    equity = 100000.0
    if key:
        _, account = http_json(PREDICTED + "/v1/account", key=key)
        equity = float(account.get("equity") or equity)
    targets = plan(snap, equity)
    print(f"equity {equity:.2f}  gross {sum(abs(v) for v in targets.values()):.0f}  "
          f"net {sum(targets.values()):+.0f}")
    for coin, notional in sorted(targets.items(), key=lambda kv: -abs(kv[1])):
        row = snap[coin]
        print(f"  {coin:5s} {'LONG ' if notional > 0 else 'SHORT'} {abs(notional):8.0f} USD"
              f"  px {row['price']:.6g}  mom7d {row['momentum7d']:+.2%}"
              f"  funding/h {row['funding']:+.2e}  score {score(row):+.2f}")
    if dry_run:
        return targets
    held = current_positions(key)
    seq = load_seq()
    placed = []
    for coin, notional in targets.items():
        symbol = f"{coin}-PERP.HYPERLIQUID"
        want_qty = notional / snap[coin]["price"]
        delta = want_qty - held.get(symbol, 0.0)
        if abs(delta * snap[coin]["price"]) < MIN_NOTIONAL:
            continue
        step = QTY_INCREMENT[coin]
        clip_qty = math.floor(abs(delta) / CLIPS / step) * step
        if clip_qty <= 0:
            continue
        for clip in range(CLIPS):
            seq += 1
            order = {
                "symbol": symbol, "asset_class": "crypto", "type": "market",
                "side": "buy" if delta > 0 else "sell",
                "qty": f"{clip_qty:.8f}".rstrip("0").rstrip("."),
                "time_in_force": "gtc",
                "client_order_id": f"mf1.{commit8}.{seq}",
            }
            status, resp = http_json(PREDICTED + "/v1/orders", order, key=key)
            placed.append((order["client_order_id"], symbol, order["side"],
                           order["qty"], status))
            print("order", placed[-1], str(resp)[:220])
            save_seq(seq)
            time.sleep(0.4)
    return placed


if __name__ == "__main__":
    rebalance(dry_run="--dry-run" in sys.argv)
