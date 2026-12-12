"""Price and stock check that runs on YOUR computer, in a real Chrome window, on your own internet connection.

    python3 check_prices.py            # check every product link in the material list
    python3 check_prices.py --setup    # first time: sign in to Costco, set your Morgantown store at Home Depot / Lowe's / Menards
    python3 check_prices.py --only lowes menards     # just some stores (homedepot lowes menards amazon costco online)
    python3 check_prices.py --missing  # only links that have no result yet, or failed last time

It reads the product links from ../prices_*.json and ../extra_offers.json and writes ../local_live.json
(same format as live.json). build.py uses whichever check of a link is newest.

How it behaves: one page at a time, a few seconds apart, in a normal visible Chrome window with its own profile
(kept in ~/.material-list-chrome, so your Costco sign-in and chosen stores are remembered). If a site shows a
"are you a human" check, the script stops and waits for you to finish it in the window, then carries on. It does
not hide that it is automated or try to get around a site's checks. A screenshot of every page is saved in
shots/, so you can see what it saw."""
import argparse, datetime, glob, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
EST = os.path.dirname(HERE)
OUT = os.path.join(EST, "local_live.json")
SHOTS = os.path.join(HERE, "shots")
PROFILE = os.path.expanduser("~/.material-list-chrome")
DELAY = 4.0                                     # seconds between pages

STORE_OF = [("homedepot.com", "homedepot"), ("lowes.com", "lowes"), ("menards.com", "menards"), ("amazon.com", "amazon"), ("costco.com", "costco")]
SETUP_PAGES = [("Costco: sign in (member prices)", "https://www.costco.com/LogonForm"),
               ("Home Depot: set your store to Morgantown (top left, 'My Store')", "https://www.homedepot.com/l/search/26505/full/"),
               ("Lowe's: set your store to Morgantown", "https://www.lowes.com/store/WV-Morgantown/0567"),
               ("Menards: set your store to Westover / Morgantown", "https://www.menards.com/main/storeLocator.html")]
BLOCK_WORDS = ("captcha", "are you a human", "robot check", "access denied", "verify you are human", "press & hold", "press and hold",
               "type the characters", "unusual traffic", "request unsuccessful", "pardon our interruption")


def store_of(url):
    h = url.split("/")[2] if "//" in url else ""
    for k, v in STORE_OF:
        if k in h: return v
    return "online"


def links():
    out = {}
    for f in glob.glob(os.path.join(EST, "prices_*.json")):
        for it in json.load(open(f))["items"]:
            for o in it.get("offers") or []:
                if o.get("url"): out.setdefault(o["url"], (it["id"], o.get("store", ""), o.get("product", "")))
    ex = os.path.join(EST, "extra_offers.json")
    if os.path.exists(ex):
        for iid, lst in json.load(open(ex)).items():
            for o in lst:
                if o.get("url"): out.setdefault(o["url"], (iid, o.get("store", ""), o.get("product", "")))
    return out


def is_product(url):
    u = url.lower()
    bad = ("/b/", "/s?", "/pl/", "/collections/", "/search", "searchterm", "/c/", "category", ".html?", "/l/", "/sb/")
    if "homedepot.com" in u: return "/p/" in u and "/p/reviews/" not in u
    if "lowes.com" in u: return "/pd/" in u
    if "amazon.com" in u: return "/dp/" in u or "/gp/product/" in u
    if "costco.com" in u: return ".product." in u
    return not any(b in u for b in bad)


def num(x):
    try: return float(str(x).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError): return None


def read_page(page, url):
    """price, availability, discontinued flags from what the page itself publishes (JSON-LD, meta tags, a few known spots)."""
    res = {}
    for s in page.locator('script[type="application/ld+json"]').all_text_contents():
        try: d = json.loads(s)
        except Exception: continue
        items = d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []
        for x in items:
            if not isinstance(x, dict) or "Product" not in str(x.get("@type")): continue
            off = x.get("offers") or {}
            if isinstance(off, list): off = off[0] if off else {}
            if off.get("@type") == "AggregateOffer": price = num(off.get("lowPrice"))
            else: price = num(off.get("price"))
            res = dict(name=x.get("name"), price=price, avail=str(off.get("availability") or "").split("/")[-1])
            break
        if res.get("price"): break
    if not res.get("price"):
        for sel in ('meta[itemprop="price"]', 'meta[property="product:price:amount"]', 'meta[property="og:price:amount"]'):
            el = page.locator(sel)
            if el.count():
                p = num(el.first.get_attribute("content"))
                if p: res["price"] = p; res["how"] = sel; break
    st = store_of(url)
    if st == "amazon" and not res.get("price"):
        for sel in ("#corePrice_feature_div .a-offscreen", "#apex_desktop .a-offscreen", ".a-price .a-offscreen"):
            el = page.locator(sel)
            if el.count():
                p = num(el.first.text_content())
                if p: res["price"] = p; res["how"] = sel; break
        av = page.locator("#availability")
        if av.count(): res["avail_text"] = (av.first.text_content() or "").strip()[:80]
        t = page.locator("#productTitle")
        if t.count(): res["name"] = (t.first.text_content() or "").strip()
    html = page.content()
    if st == "homedepot":
        m = re.search(r'"availabilityType":\{[^}]*"discontinued":(true|false)[^}]*"buyable":(true|false)', html)
        if m: res.update(discontinued=m.group(1) == "true", buyable=m.group(2) == "true")
    body = (page.locator("body").inner_text(timeout=5000) or "").lower()[:60000]
    if re.search(r"\bdiscontinued\b|no longer available|this item is no longer", body) and "discontinued" not in res: res["discontinued_text"] = True
    if re.search(r"out of stock|currently unavailable|sold out|not available (online|for delivery)", body): res["oos_text"] = True
    if not res.get("name"): res["name"] = page.title()
    return res


def blocked(page):
    t = (page.title() or "").lower()
    try: b = (page.locator("body").inner_text(timeout=3000) or "").lower()[:4000]
    except Exception: b = ""
    return any(w in t or w in b for w in BLOCK_WORDS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--setup", action="store_true"); ap.add_argument("--only", nargs="*"); ap.add_argument("--missing", action="store_true"); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--headless", action="store_true", help="for testing only; sites block headless browsers")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    live = json.load(open(OUT)) if os.path.exists(OUT) else {}
    todo = {u: v for u, v in links().items() if is_product(u) and (not a.only or store_of(u) in a.only)}
    if a.missing: todo = {u: v for u, v in todo.items() if not (live.get(u) or {}).get("price")}
    if a.limit: todo = dict(list(todo.items())[:a.limit])
    print(f"{len(todo)} product links to check" + (f" ({', '.join(a.only)})" if a.only else ""))
    with sync_playwright() as pw:
        kw = dict(headless=a.headless, viewport={"width": 1280, "height": 900}, locale="en-US")
        if os.environ.get("CHECK_PROXY"): kw["proxy"] = {"server": os.environ["CHECK_PROXY"]}
        if os.environ.get("CHECK_CHROME_PATH"): kw["executable_path"] = os.environ["CHECK_CHROME_PATH"]
        try:
            if "executable_path" in kw: raise RuntimeError
            ctx = pw.chromium.launch_persistent_context(PROFILE, channel="chrome", **kw)        # your installed Google Chrome
        except Exception: ctx = pw.chromium.launch_persistent_context(PROFILE, **kw)             # or Playwright's Chromium
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if a.setup:
            for what, u in SETUP_PAGES:
                page.goto(u, timeout=60000)
                input(f"\n{what}\n  Do it in the Chrome window, then press Enter here... ")
            print("Setup saved in", PROFILE); ctx.close(); return
        n = 0
        for u, (iid, store, prod) in sorted(todo.items(), key=lambda kv: (store_of(kv[0]), kv[1][0])):
            n += 1
            rec = dict(checkable=True, checked=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), page=u, by="local")
            try:
                r = page.goto(u, timeout=60000, wait_until="domcontentloaded")
                page.wait_for_timeout(3000)
                if blocked(page):
                    input(f"\n[{iid}] {store_of(u)} wants a human check. Finish it in the Chrome window, then press Enter... ")
                    page.wait_for_timeout(2000)
                rec["http"] = r.status if r else 0
                rec["final"] = page.url
                rec.update(read_page(page, u))
                if store_of(u) == "homedepot" and "/p/" not in page.url: rec["dead"] = True
                if rec["http"] in (404, 410): rec["dead"] = True
                if rec.get("oos_text") and rec.get("avail") in (None, "", "InStock"): rec["avail"] = "OutOfStock?"
                page.screenshot(path=os.path.join(SHOTS, f"{iid}_{store_of(u)}_{n}.png"))
            except Exception as e:
                rec.update(http=0, error=str(e)[:200])
            live[u] = rec
            print(f"{n:3d}/{len(todo)} {iid:5s} {store_of(u):9s} {rec.get('http')} ${rec.get('price')}  {rec.get('avail') or ''} "
                  f"{'DISCONTINUED ' if rec.get('discontinued') or rec.get('discontinued_text') else ''}{(rec.get('name') or '')[:50]}", flush=True)
            json.dump(live, open(OUT, "w"), indent=1)
            time.sleep(DELAY)
        ctx.close()
    got = sum(1 for u in todo if (live.get(u) or {}).get("price"))
    print(f"\nDone: {got} of {len(todo)} links have a price. Results: {OUT}")
    print("Next: python3 ../build.py ../Material_List_441_390.xlsx   (or send local_live.json back to Claude)")


if __name__ == "__main__":
    main()
