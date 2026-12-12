#!/usr/bin/env python3
"""Programmatic, pre-rendered pages for Crypto Price Dashboard (Dec 12, 2026), run by tools/sitekit.py build.
Reads the DATA block (alternative.me Crypto API + Fear & Greed, refreshed every 3 hours by tools/update_data.py) and the saved
price history in data/history/prices.json. Every coin ever listed keeps its page (last snapshot saved in data/coin-archive.json).
Writes: coin/<coin>/ (one per coin), coins/ hub, stablecoins/, fear-and-greed-index/, and pre-renders the home page."""
import os, datetime
from entity_common import E, slug, trunc, page, crumbs, crumbhtml, faqld, faqhtml, table, Out, region_json, load_json, save_json, fill, set_links, fdate

SITE = "Crypto Price Dashboard"
ATTR = '<p class="mut" style="font-size:13px">Data from <a href="https://alternative.me/crypto/api/" target="_blank" rel="noopener">alternative.me</a> (Crypto API: prices, market cap, volume, supply; <a href="https://alternative.me/crypto/fear-and-greed-index/" target="_blank" rel="noopener">Fear &amp; Greed Index</a>). Snapshot refreshed automatically about every 3 hours; not a live ticker and not financial advice.</p>'

def price(p):
    if p is None: return "\u2014"
    if p >= 1000: return "$" + format(p, ",.2f")
    if p >= 10: return "$" + format(p, ",.2f")
    if p >= 1: return "$" + ("%.4f" % p).rstrip("0").rstrip(".") if len(("%.4f" % p).rstrip("0").split(".")[-1]) > 2 else "$%.2f" % p
    if p >= 0.01: return "$%.4f" % p
    import math
    return "$" + ("%.*f" % (2 - int(math.floor(math.log10(p))), p)).rstrip("0")
def big(n):
    if n is None: return "\u2014"
    for v, s in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(n) >= v: return "$%.2f%s" % (n / v, s)
    return "$" + format(n, ",.0f")
def qty(n): return "\u2014" if n is None else format(int(round(n)), ",")
def pct(x): return "\u2014" if x is None else ("+" if x >= 0 else "\u2212") + "%.2f%%" % abs(x)
def pspan(x): return "\u2014" if x is None else '<span class="%s">%s</span>' % ("up" if x >= 0 else "down", pct(x))
def ts(iso):
    d = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return d.strftime("%b %-d, %Y, %-I:%M %p UTC")

def generate(root, cfg):
    p = os.path.join(root, "index.html"); h = open(p, encoding="utf-8").read()
    D = region_json(h, "DATA"); base = cfg["site_url"].rstrip("/"); asof = D["as_of"]
    AR = load_json(root, "data/coin-archive.json", {"coins": {}})
    used = {v["slug"] for v in AR["coins"].values()}
    for c in D["coins"]:
        prev = AR["coins"].get(c["id"])
        if prev: sl = prev["slug"]
        else:
            sl = slug(c["name"])
            if sl in used: sl = slug(c["id"])
            used.add(sl)
        snap = {k: c.get(k) for k in ("name", "symbol", "rank", "price", "mcap", "vol", "fdv", "c1", "c24", "c7", "c30", "circ", "total", "max", "stable", "hi", "hi_date")}
        AR["coins"][c["id"]] = dict(snap, slug=sl, as_of=asof, first_seen=(prev or {}).get("first_seen", asof))
    save_json(root, "data/coin-archive.json", AR)
    hist = load_json(root, "data/history/prices.json", {"snapshots": []}).get("snapshots", [])
    cur = {c["id"]: c for c in D["coins"]}
    allc = sorted(AR["coins"].items(), key=lambda kv: (kv[0] not in cur, kv[1]["rank"] or 999))
    url = lambda cid: "/coin/%s/" % AR["coins"][cid]["slug"]
    o = Out(root, ["coin", "coins", "stablecoins", "fear-and-greed-index"])
    fng = sorted(D.get("fng", []), key=lambda x: x["date"]); fnow = fng[-1] if fng else None
    G = D.get("global", {})
    def daily(cid):
        out = {}
        for s in hist:
            v = s.get("p", {}).get(cid)
            if v is not None: out[datetime.datetime.utcfromtimestamp(s["t"]).date().isoformat()] = v
        return sorted(out.items(), reverse=True)
    def coinrow(cid, c):
        return ['<a href="%s">%s</a> <span class="mut">%s</span>' % (url(cid), E(c["name"]), E(c["symbol"])), price(c["price"]), pspan(c.get("c24")), pspan(c.get("c7")), big(c.get("mcap"))]
    HDR = ["Coin", "Price", "24h", "7d", "Market cap"]
    for cid, c in allc:
        live = cid in cur; nm, sym = c["name"], c["symbol"]
        lab = nm if nm.upper() == sym.upper() else "%s (%s)" % (nm, sym)
        items = [("Coins", "/coins/"), (lab, url(cid))]
        title = trunc("%s Price Today: %s, Market Cap & Stats" % (lab, price(c["price"])), 90)
        desc = trunc("%s price is %s (%s in 24h, %s over 7 days) as of %s. Market cap %s, rank #%s, 24h volume %s, circulating supply %s %s." % (nm, price(c["price"]), pct(c.get("c24")), pct(c.get("c7")), ts(c["as_of"]), big(c.get("mcap")), c.get("rank"), big(c.get("vol")), qty(c.get("circ")), sym), 158)
        faq = [("What is the price of %s today?" % nm, "%s (%s) was %s as of %s, %s over 24 hours and %s over 7 days (alternative.me)." % (nm, sym, price(c["price"]), ts(c["as_of"]), pct(c.get("c24")), pct(c.get("c7")))),
               ("What is the %s market cap?" % nm, "%s has a market cap of %s, ranking #%s by market cap%s." % (nm, big(c.get("mcap")), c.get("rank"), " among the top 50 coins shown here" if live else " at the last snapshot")),
               ("How many %s coins are in circulation?" % sym, "Circulating supply is %s %s%s." % (qty(c.get("circ")), sym, (", with a maximum supply of %s" % qty(c["max"])) if (c.get("max") or 0) > (c.get("circ") or 0) else ""))]
        if c.get("hi"): faq.append(("What is the highest %s price tracked here?" % nm, "The highest price in this site's saved snapshots is %s, on %s. Our history starts %s, so this is not an all-time high." % (price(c["hi"]), ts(c["hi_date"]), ts(hist[0]["iso"]) if hist and hist[0].get("iso") else fdate(datetime.datetime.utcfromtimestamp(hist[0]["t"]).date().isoformat()) if hist else "recently")))
        dl = daily(cid)[:30]
        rk = [x for x in allc if x[0] in cur and x[0] != cid and abs((x[1]["rank"] or 0) - (c["rank"] or 0)) <= 4][:8]
        body = (crumbhtml(items) + "<h1>%s price</h1>" % E(lab) +
                ("" if live else '<div class="card"><b>%s is no longer in the top 50 coins tracked here.</b> Figures below are the last snapshot, from %s.</div>' % (E(nm), E(ts(c["as_of"])))) +
                '<div class="card"><p class="mut" style="margin:0">%s price \u00b7 %s</p><p class="big">%s</p><p style="margin:0">%s 1h \u00b7 %s 24h \u00b7 %s 7d%s</p></div>' % (E(sym), E(ts(c["as_of"])), price(c["price"]), pspan(c.get("c1")), pspan(c.get("c24")), pspan(c.get("c7")), (" \u00b7 %s 30d" % pspan(c["c30"])) if c.get("c30") is not None else "") +
                '<div class="grid"><div class="st">Market cap<b>%s</b><span class="mut">rank #%s</span></div><div class="st">24h volume<b>%s</b></div><div class="st">Fully diluted value<b>%s</b></div><div class="st">Circulating supply<b>%s</b><span class="mut">%s</span></div><div class="st">Total supply<b>%s</b></div><div class="st">Max supply<b>%s</b></div></div>' % (big(c.get("mcap")), c.get("rank"), big(c.get("vol")), big(c.get("fdv")), qty(c.get("circ")), E(sym), qty(c.get("total")), qty(c.get("max")) if (c.get("max") or 0) > (c.get("circ") or 0) else "Not reported") +
                (("<h2>%s price history (saved snapshots)</h2>" % E(nm)) + table(["Date (UTC)", "Last snapshot price"], [[fdate(d, True), price(v)] for d, v in dl]) if len(dl) > 1 else "") +
                (('<p>Highest price tracked here: <b>%s</b> on %s.</p>' % (price(c["hi"]), E(ts(c["hi_date"])))) if c.get("hi") else "") +
                faqhtml(faq) + ("<h2>Coins ranked near %s</h2>" % E(nm) + table(HDR, [coinrow(x, y) for x, y in rk]) if rk else "") +
                '<p><a class="btn" href="/">See the full top-50 dashboard</a> <a href="/coins/">All coin pages</a></p>' + ATTR)
        o.write(url(cid), page(SITE, title, body, [faqld(faq), crumbs(base, items)]), desc)
    live = [(cid, AR["coins"][cid]) for cid in sorted(cur, key=lambda k: cur[k]["rank"])]
    gone = [(cid, c) for cid, c in allc if cid not in cur]
    tot = len(live)
    body = (crumbhtml([("Coins", "/coins/")]) + "<h1>Crypto prices: top %d coins by market cap</h1><p>Snapshot %s. Total crypto market cap %s, 24h volume %s, Bitcoin dominance %.1f%%.</p>" % (tot, E(ts(asof)), big(G.get("mcap")), big(G.get("vol")), G.get("btc_dom") or 0) +
            table(["#"] + HDR, [[str(c["rank"])] + coinrow(cid, c) for cid, c in live]) +
            (("<h2>Previously tracked coins</h2>" + table(HDR, [coinrow(cid, c) for cid, c in gone])) if gone else "") +
            '<p class="links"><a href="/stablecoins/">Stablecoins</a> <a href="/fear-and-greed-index/">Fear &amp; Greed Index</a></p>' + ATTR)
    o.write("coins/", page(SITE, "Crypto Prices Today: Top %d Coins by Market Cap (%s)" % (tot, ts(asof)[:12].rstrip(", ")), body, [crumbs(base, [("Coins", "/coins/")])]),
            trunc("Prices, 24h and 7-day changes and market caps for the top %d cryptocurrencies, from alternative.me. Bitcoin %s. Snapshot %s." % (tot, price(cur.get("bitcoin", {}).get("price")), ts(asof)), 158))
    st = [(cid, c) for cid, c in live if c.get("stable")]
    if st:
        items = [("Coins", "/coins/"), ("Stablecoins", "/stablecoins/")]
        body = (crumbhtml(items) + "<h1>Stablecoin prices and market caps</h1><p>%d stablecoins in the top %d, worth %s combined. A stablecoin aims to hold a fixed value (usually $1); small deviations from the peg show up in the price column.</p>" % (len(st), tot, big(sum(c.get("mcap") or 0 for _, c in st))) +
                table(HDR, [coinrow(cid, c) for cid, c in st]) + ATTR)
        o.write("stablecoins/", page(SITE, "Stablecoin Prices & Market Caps Today (%d in the Top %d)" % (len(st), tot), body, [crumbs(base, items)]),
                trunc("Live snapshot of %d stablecoins in the top %d by market cap: %s. Price vs. peg, market cap and volume from alternative.me." % (len(st), tot, ", ".join(c["symbol"] for _, c in st)), 158))
    if fnow:
        items = [("Coins", "/coins/"), ("Fear & Greed Index", "/fear-and-greed-index/")]
        avg = sum(x["value"] for x in fng) / len(fng)
        faq = [("What is the crypto Fear & Greed Index today?", "The Crypto Fear & Greed Index from alternative.me is %d out of 100 (%s) for %s." % (fnow["value"], fnow["label"], fdate(fnow["date"]))),
               ("What was the Fear & Greed Index over the last 30 days?", "It averaged %.0f over the %d days shown, ranging from %d to %d." % (avg, len(fng), min(x["value"] for x in fng), max(x["value"] for x in fng))),
               ("How is the Fear & Greed Index calculated?", "alternative.me scores sentiment 0-100 daily from volatility (25%), market momentum/volume (25%), social media (15%), surveys (15%), Bitcoin dominance (10%) and Google search trends (10%).")]
        body = (crumbhtml(items) + "<h1>Crypto Fear &amp; Greed Index today</h1>" +
                '<div class="card"><p class="mut" style="margin:0">%s</p><p class="big">%d <span class="mut" style="font-size:20px">/ 100 \u00b7 %s</span></p></div>' % (E(fdate(fnow["date"])), fnow["value"], E(fnow["label"])) +
                "<h2>Last %d days</h2>" % len(fng) + table(["Date", "Score", "Reading"], [[fdate(x["date"], True), str(x["value"]), E(x["label"])] for x in reversed(fng)]) + faqhtml(faq) + ATTR)
        o.write("fear-and-greed-index/", page(SITE, "Crypto Fear & Greed Index Today: %d (%s) + 30-Day History" % (fnow["value"], fnow["label"]), body, [faqld(faq), crumbs(base, items)]),
                trunc("The Crypto Fear & Greed Index is %d (%s) on %s. See the last %d days of daily scores from alternative.me." % (fnow["value"], fnow["label"], fdate(fnow["date"]), len(fng)), 158))
    prerender_home(p, h, D, AR, url, fnow, ts(asof))
    return o.pages

def prerender_home(p, h, D, AR, url, fnow, dstr):
    C = D["coins"]; G = D.get("global", {}); btc, eth = C[0], C[1]
    h = fill(h, "snap-date", E(dstr)); h = fill(h, "foot-date", E(dstr))
    if fnow:
        h = fill(h, "hero-mood", E(fnow["label"].lower())); h = fill(h, "gauge-num", str(fnow["value"])); h = fill(h, "gauge-label", E(fnow["label"]))
        h = fill(h, "hero-lede", E("Bitcoin at %s (%s in 24h, %s on the week), Ethereum at %s, and a Fear & Greed reading of %d out of 100. Prices, movers and per-coin stats for the top 50 coins tracked by alternative.me \u2014 captured %s." % (price(btc["price"]), pct(btc["c24"]), pct(btc["c7"]), price(eth["price"]), fnow["value"], dstr)))
    tiles = [("Total market cap", big(G.get("mcap")), (pspan(G["mcap_c24"]) + " in 24h") if G.get("mcap_c24") is not None else "all coins tracked by alternative.me"),
             ("24h volume", big(G.get("vol")), ("%s exchanges tracked" % G["exchanges"]) if G.get("exchanges") else ""), ("BTC dominance", "%.1f%%" % (G.get("btc_dom") or 0), "ETH %.1f%%" % (G.get("eth_dom") or 0)),
             ("Bitcoin", price(btc["price"]), pspan(btc["c24"]) + " \u00b7 24h"), ("Ethereum", price(eth["price"]), pspan(eth["c24"]) + " \u00b7 24h"), ("Coins tracked", format(G.get("active") or 0, ","), "by alternative.me \u00b7 top 50 shown here")]
    h = fill(h, "market-tiles", "".join('<div class="tile"><div class="k">%s</div><div class="v">%s</div><div class="s">%s</div></div>' % t for t in tiles))
    h = fill(h, "tbody", "".join('<tr><td class="rank">%d</td><td><a href="%s"><span class="mname">%s</span></a><br><span class="msym">%s</span></td><td>%s</td><td class="col-1h">%s</td><td>%s</td><td class="col-7d">%s</td><td class="col-30d">%s</td><td class="col-mcap">%s</td><td class="col-vol">%s</td><td class="col-spark"></td></tr>' % (c["rank"], url(c["id"]), E(c["name"]), E(c["symbol"]), price(c["price"]), pspan(c.get("c1")), pspan(c.get("c24")), pspan(c.get("c7")), pspan(c.get("c30")), big(c.get("mcap")), big(c.get("vol"))) for c in C))
    ns = [c for c in C if not c.get("stable") and c.get("c24") is not None]
    mv = lambda rows: "".join('<a class="mover" href="%s"><span class="mname">%s</span> %s %s</a>' % (url(c["id"]), E(c["name"]), price(c["price"]), pspan(c["c24"])) for c in rows)
    h = fill(h, "gainers", mv(sorted(ns, key=lambda c: -c["c24"])[:5])); h = fill(h, "losers", mv(sorted(ns, key=lambda c: c["c24"])[:5]))
    links = ('<section aria-label="Coin pages"><div class="card"><h2>Coin price pages</h2><p>' + " \u00b7 ".join('<a href="%s">%s price</a>' % (url(c["id"]), E(c["name"])) for c in C) +
             '</p><p><a href="/coins/">All coins</a> \u00b7 <a href="/stablecoins/">Stablecoins</a> \u00b7 <a href="/fear-and-greed-index/">Fear &amp; Greed Index history</a></p></div></section>')
    h = set_links(h, links, "<!--SITEKIT:FOOT:START-->")
    open(p, "w", encoding="utf-8").write(h)
