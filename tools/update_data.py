#!/usr/bin/env python3
"""Refresh the crypto snapshot baked into index.html (keyless: alternative.me Crypto API + alternative.me Fear & Greed).

Every run also appends one price snapshot per tracked coin to data/history/prices.json (committed in the repo).
From that saved history the page builds:
  - 7-day sparklines   (shown once the saved history spans >= 6 days)
  - 30-day change     (shown once the saved history reaches back ~30 days)
  - "highest price we've tracked" per coin (shown once a coin has >= 2 days of saved history)
Nothing is backfilled: until enough history exists those parts are hidden.
If a source fails or returns implausible data, the page keeps its current snapshot and the job still succeeds."""
import datetime, json, os, sys
from datautil import fetch_json, read, write, region, js_var, set_data_date, status, warn, ROOT

ALT = "https://api.alternative.me/v2"
HIST = os.path.join(ROOT, "data", "history", "prices.json")
TOP_N = 50
STALE_HOURS = 36          # skip coins alternative.me has not updated for this long
KEEP_DAYS = 40            # prune history older than this
MIN_GAP_MIN = 60          # do not store two snapshots closer than this
SPARK_MIN_SPAN_DAYS = 6.0
C30_MIN_AGE_DAYS = 29.0
HIGH_MIN_SPAN_DAYS = 2.0
STABLES = {"USDT", "USDC", "DAI", "TUSD", "USDP", "FRAX", "USDX", "XSGD", "CUSD", "HBD", "USDS", "PYUSD", "FDUSD", "GUSD", "LUSD", "UST", "USTC"}


def rnd(x, sig=6):
    if x is None:
        return None
    x = float(x)
    if x == 0:
        return 0
    return float(f"{x:.{sig}g}")


def rndp(x):
    """Compact price for the history file: 6 significant digits."""
    return rnd(x, 6)


def r3(x):
    return None if x is None else round(float(x), 3)


def load_hist():
    try:
        with open(HIST, encoding="utf-8") as f:
            h = json.load(f)
        if isinstance(h, dict) and isinstance(h.get("snapshots"), list):
            return h
    except Exception:
        pass
    return {"source": "alternative.me Crypto API (https://alternative.me/crypto/api/)",
            "note": "One snapshot per refresh (about every 3 hours). t = unix seconds UTC; p = price USD per coin id. Pruned after 40 days.",
            "snapshots": []}


def save_hist(h):
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    # compact: one snapshot per line
    lines = [json.dumps(s, separators=(",", ":"), ensure_ascii=False) for s in h["snapshots"]]
    head = {k: v for k, v in h.items() if k != "snapshots"}
    txt = json.dumps(head, ensure_ascii=False)[:-1]
    txt = txt + ("," if head else "") + '"snapshots":[\n' + ",\n".join(lines) + "\n]}\n"
    with open(HIST, "w", encoding="utf-8") as f:
        f.write(txt)


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    now_dt = datetime.datetime.now(datetime.timezone.utc)
    now = int(now_dt.timestamp())
    try:
        tk = fetch_json(f"{ALT}/ticker/?limit=0&structure=array")["data"]
        gl = fetch_json(f"{ALT}/global/")["data"]
        fng = fetch_json("https://api.alternative.me/fng/?limit=30")["data"]
    except Exception as e:
        warn(f"crypto sources unavailable, keeping current snapshot: {e}")
        status(result="skipped", reason=str(e)[:200]); return

    rows = []
    stale = 0
    for c in tk:
        q = (c.get("quotes") or {}).get("USD") or {}
        try:
            price = float(q.get("price")); mcap = float(q.get("market_cap") or 0)
            lu = int(c.get("last_updated") or 0)
        except (TypeError, ValueError):
            continue
        if not price or price <= 0 or mcap <= 0:
            continue
        if now - lu > STALE_HOURS * 3600:
            stale += 1; continue
        rows.append((c, q, price, mcap))
    rows.sort(key=lambda r: -r[3])
    rows = rows[:TOP_N]
    if len(rows) < 40:
        warn("alternative.me returned too few fresh coins; keeping current snapshot"); status(result="skipped", reason="too few coins"); return

    coins = []
    for i, (c, q, price, mcap) in enumerate(rows, 1):
        sym = (c.get("symbol") or "").upper()
        total = c.get("total_supply")
        coins.append({
            "id": c.get("website_slug") or str(c.get("id")), "name": c.get("name"), "symbol": sym, "rank": i,
            "src_rank": int(c.get("rank") or i),
            "price": rnd(price), "mcap": round(mcap), "vol": round(float(q.get("volume_24h") or 0)),
            "fdv": round(price * float(total)) if total else None,
            "c1": r3(q.get("percent_change_1h", q.get("percentage_change_1h"))),
            "c24": r3(q.get("percent_change_24h", q.get("percentage_change_24h"))),
            "c7": r3(q.get("percent_change_7d", q.get("percentage_change_7d"))),
            "c30": None,
            "circ": c.get("circulating_supply"), "total": total, "max": c.get("max_supply") or None,
            "stable": sym in STABLES,
            "spark": [], "spark_t": [], "hi": None, "hi_date": None, "hist_days": 0,
        })

    # ---- history ----
    try:
        total_mcap_now = float(((gl.get("quotes") or {}).get("USD") or {}).get("total_market_cap") or 0)
    except (TypeError, ValueError):
        total_mcap_now = 0
    h = load_hist()
    snaps = [s for s in h["snapshots"] if isinstance(s.get("t"), int) and s["t"] >= now - KEEP_DAYS * 86400]
    snaps.sort(key=lambda s: s["t"])
    if not snaps or now - snaps[-1]["t"] >= MIN_GAP_MIN * 60:
        snap = {"t": now, "p": {c["id"]: rndp(c["price"]) for c in coins}}
        if total_mcap_now:
            snap["g"] = round(total_mcap_now)
        snaps.append(snap)
    h["snapshots"] = snaps

    first_t = snaps[0]["t"]
    span_days = (now - first_t) / 86400
    spark_ready = span_days >= SPARK_MIN_SPAN_DAYS
    for c in coins:
        pts = [(s["t"], s["p"][c["id"]]) for s in snaps if c["id"] in s.get("p", {})]
        if pts:
            c["hist_days"] = round((pts[-1][0] - pts[0][0]) / 86400, 2)
        # 7-day sparkline
        if spark_ready:
            w = [(t, p) for t, p in pts if t >= now - 7 * 86400]
            if len(w) >= 2 and (w[-1][0] - w[0][0]) >= SPARK_MIN_SPAN_DAYS * 86400:
                step = max(1, len(w) // 56)
                w2 = w[::step]
                if w2[-1] != w[-1]:
                    w2.append(w[-1])
                c["spark"] = [p for _, p in w2]
                c["spark_t"] = [t for t, _ in w2]
        # 30-day change: snapshot closest to 30 days ago, within +/- 1.5 days
        target = now - 30 * 86400
        if pts and pts[0][0] <= target + 1.5 * 86400:
            t0, p0 = min(pts, key=lambda x: abs(x[0] - target))
            if abs(t0 - target) <= 1.5 * 86400 and p0:
                c["c30"] = round((c["price"] / p0 - 1) * 100, 2)
        # highest price we've tracked
        if pts and c["hist_days"] >= HIGH_MIN_SPAN_DAYS:
            t_hi, p_hi = max(pts, key=lambda x: x[1])
            c["hi"] = p_hi; c["hi_date"] = iso(t_hi)
    c30_ready = any(c["c30"] is not None for c in coins)
    high_ready = any(c["hi"] is not None for c in coins)

    fngs = [{"date": iso(int(x["timestamp"])), "value": int(x["value"]), "label": x["value_classification"]} for x in fng]
    fngs.sort(key=lambda x: x["date"])

    gq = (gl.get("quotes") or {}).get("USD") or {}
    total_mcap = float(gq.get("total_market_cap") or 0)
    btc_dom = float(gl.get("bitcoin_percentage_of_market_cap") or 0)
    if btc_dom <= 1.5:  # alternative.me returns a fraction (e.g. 0.61)
        btc_dom *= 100
    eth = next((c for c in coins if c["symbol"] == "ETH"), None)
    eth_dom = round(eth["mcap"] / total_mcap * 100, 3) if eth and total_mcap else None
    mcap_c24 = None
    gt = now - 86400
    gs = [s for s in snaps if s.get("g")]
    if gs:
        s0 = min(gs, key=lambda s: abs(s["t"] - gt))
        if abs(s0["t"] - gt) <= 3 * 3600 and s0["g"]:
            mcap_c24 = round((total_mcap / s0["g"] - 1) * 100, 2)
    save_hist(h)
    g = {"mcap": round(total_mcap), "vol": round(float(gq.get("total_volume_24h") or 0)),
         "mcap_c24": mcap_c24, "btc_dom": round(btc_dom, 3), "eth_dom": eth_dom,
         "active": gl.get("active_cryptocurrencies"), "exchanges": gl.get("active_markets")}

    data = {"as_of": now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "alternative.me", "coins": coins, "fng": fngs, "global": g,
            "hist": {"since": iso(first_t), "snapshots": len(snaps), "span_days": round(span_days, 2),
                     "spark_ready": spark_ready, "c30_ready": c30_ready, "high_ready": high_ready}}
    html = read()
    html = region(html, "DATA", js_var("DATA", data))
    write(html)
    set_data_date(data["as_of"][:10])
    status(result="updated", coins=len(coins), stale_skipped=stale, history_snapshots=len(snaps), as_of=data["as_of"])


if __name__ == "__main__":
    main()
