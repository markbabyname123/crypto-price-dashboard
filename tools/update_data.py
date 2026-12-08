#!/usr/bin/env python3
"""Refresh the crypto snapshot baked into index.html (keyless: CoinGecko public API + alternative.me).
If any source fails or returns implausible data, the page keeps its current snapshot and the job still succeeds."""
import datetime, json, sys
from datautil import fetch_json, read, write, region, js_var, set_data_date, status, warn

CG = "https://api.coingecko.com/api/v3"

def r3(x):
    return None if x is None else round(float(x), 3)

def main():
    try:
        mk = fetch_json(f"{CG}/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=50&page=1&sparkline=true&price_change_percentage=1h,24h,7d,30d")
        try:
            stab = {c["id"] for c in fetch_json(f"{CG}/coins/markets?vs_currency=usd&category=stablecoins&order=market_cap_desc&per_page=100&page=1")}
        except Exception as e:
            warn(f"stablecoin list unavailable ({e}); using the page's built-in list only"); stab = set()
        gl = fetch_json(f"{CG}/global")["data"]
        tr = fetch_json(f"{CG}/search/trending")
        fng = fetch_json("https://api.alternative.me/fng/?limit=30")["data"]
    except Exception as e:
        warn(f"crypto sources unavailable, keeping current snapshot: {e}")
        status(result="skipped", reason=str(e)[:200]); return
    if len(mk) < 40 or not mk[0].get("current_price"):
        warn("CoinGecko returned too few coins; keeping current snapshot"); status(result="skipped", reason="too few coins"); return
    coins = []
    for c in mk:
        sp = (c.get("sparkline_in_7d") or {}).get("price") or []
        coins.append({
            "id": c["id"], "name": c["name"], "symbol": (c["symbol"] or "").upper(), "rank": c.get("market_cap_rank"),
            "price": c.get("current_price"), "mcap": c.get("market_cap"), "fdv": c.get("fully_diluted_valuation"),
            "vol": c.get("total_volume"), "high24": c.get("high_24h"), "low24": c.get("low_24h"),
            "c1": r3(c.get("price_change_percentage_1h_in_currency")), "c24": r3(c.get("price_change_percentage_24h_in_currency")),
            "c7": r3(c.get("price_change_percentage_7d_in_currency")), "c30": r3(c.get("price_change_percentage_30d_in_currency")),
            "circ": c.get("circulating_supply"), "total": c.get("total_supply"), "max": c.get("max_supply"),
            "ath": c.get("ath"), "ath_pct": None if c.get("ath_change_percentage") is None else round(c["ath_change_percentage"], 2),
            "ath_date": c.get("ath_date"), "spark": sp[::3] if len(sp) > 60 else sp,
            "stable": c["id"] in stab,
        })
    coins = [c for c in coins if c["rank"] is not None and c["price"] is not None]
    coins.sort(key=lambda c: c["rank"])
    trending = []
    for it in tr.get("coins", [])[:15]:
        i = it["item"]; d = i.get("data") or {}
        ch = (d.get("price_change_percentage_24h") or {}).get("usd")
        trending.append({"id": i["id"], "name": i["name"], "symbol": (i.get("symbol") or "").upper(), "rank": i.get("market_cap_rank"),
                         "price": d.get("price"), "c24": None if ch is None else round(ch, 2)})
    fngs = [{"date": datetime.datetime.fromtimestamp(int(x["timestamp"]), datetime.timezone.utc).strftime("%Y-%m-%dT00:00:00Z"),
             "value": int(x["value"]), "label": x["value_classification"]} for x in fng]
    fngs.sort(key=lambda x: x["date"])
    g = {"mcap": gl["total_market_cap"]["usd"], "vol": gl["total_volume"]["usd"],
         "mcap_c24": round(gl.get("market_cap_change_percentage_24h_usd") or 0, 2),
         "btc_dom": round(gl["market_cap_percentage"]["btc"], 3), "eth_dom": round(gl["market_cap_percentage"]["eth"], 3),
         "active": gl.get("active_cryptocurrencies"), "markets": gl.get("markets")}
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = {"as_of": now, "coins": coins, "trending": trending, "fng": fngs, "global": g}
    html = read()
    html = region(html, "DATA", js_var("DATA", data))
    write(html)
    set_data_date(now[:10])
    status(result="updated", coins=len(coins), as_of=now)

if __name__ == "__main__":
    main()
