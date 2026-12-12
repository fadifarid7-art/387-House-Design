"""Live price and stock check for the material list.

python3 price_check.py            # checks every checkable product link, writes live.json
python3 price_check.py --stale 3  # only links not checked in the last 3 days

Reads the offers in prices_*.json and extra_offers.json. Only sites that answer an ordinary request are read
(Home Depot, and online HVAC sellers on Shopify such as Got Ductless). Lowe's, Menards, Amazon, Costco, SupplyHouse,
HVACDirect, Build.com and HD Supply refuse automated requests: those links are listed as "check by hand" and are
never worked around. One request every 2 seconds, plain browser headers, nothing else."""
import json, glob, os, re, subprocess, sys, time, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "live.json")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
CHECKABLE = ("www.homedepot.com", "homedepot.com", "gotductless.com", "www.acdirect.com", "acdirect.com")


def urls():
    out = set()
    files = glob.glob(os.path.join(HERE, "prices_*.json"))
    for f in files:
        for it in json.load(open(f))["items"]:
            for o in it.get("offers") or []:
                if o.get("url"): out.add(o["url"])
    ex = os.path.join(HERE, "extra_offers.json")
    if os.path.exists(ex):
        for lst in json.load(open(ex)).values():
            for o in lst:
                if o.get("url"): out.add(o["url"])
    return sorted(out)


def host(u): return u.split("/")[2] if "//" in u else ""


def target(u):
    """the product page to read, or None (category / search pages can't be checked)."""
    h = host(u)
    if h not in CHECKABLE: return None
    if "homedepot.com" in h:
        m = re.search(r"/p/(?:questions/)?(?:[^/]+/)?(\d{9})(?:/|$|\?)", u)
        return f"https://www.homedepot.com/p/{m.group(1)}" if m else None
    return u if "/products/" in u else None


def fetch(u):
    r = subprocess.run(["curl", "-s", "-L", "-m", "45", "-A", UA, "-H", "Accept-Language: en-US", "-w", "\n%{http_code} %{url_effective}", u],
                       capture_output=True, text=True, errors="ignore")
    body, _, tail = r.stdout.rpartition("\n")
    code, _, final = tail.partition(" ")
    return int(code or 0), final, body


def parse(body, page):
    res = {}
    for s in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', body, re.S):
        try: d = json.loads(s)
        except Exception: continue
        for x in (d if isinstance(d, list) else [d]):
            if not isinstance(x, dict) or x.get("@type") != "Product": continue
            off = x.get("offers") or {}
            off = off[0] if isinstance(off, list) and off else off
            price = off.get("price") if isinstance(off, dict) else None
            try: price = float(price)
            except (TypeError, ValueError): price = None
            if price and "gotductless" in page and price > 20000: price = price / 100        # Shopify sometimes gives cents
            res = dict(name=x.get("name"), price=price, avail=(off.get("availability") or "").split("/")[-1] if isinstance(off, dict) else "")
            break
        if res: break
    if "homedepot.com" in page:
        m = re.search(r'"availabilityType":\{[^}]*"discontinued":(true|false)[^}]*"buyable":(true|false)', body)
        if m: res.update(discontinued=m.group(1) == "true", buyable=m.group(2) == "true")
        if re.search(r'"isOutOfStock"\s*:\s*true|Out of Stock Online', body): res["online_oos"] = True
    return res


def main():
    stale = None
    if "--stale" in sys.argv: stale = float(sys.argv[sys.argv.index("--stale") + 1])
    live = json.load(open(OUT)) if os.path.exists(OUT) else {}
    now = datetime.datetime.now(datetime.timezone.utc)
    n = 0
    for u in urls():
        t = target(u)
        if t is None:
            live.setdefault(u, {})["checkable"] = False
            live[u]["why"] = "store blocks automated checks" if host(u) not in CHECKABLE else "category or search page, not a product"
            continue
        old = live.get(u, {})
        if stale and old.get("checked"):
            age = (now - datetime.datetime.fromisoformat(old["checked"])).total_seconds() / 86400
            if age < stale: continue
        code, final, body = fetch(t)
        rec = dict(checkable=True, checked=now.isoformat(timespec="seconds"), http=code, page=t, final=final)
        if code == 200 and body:
            rec.update(parse(body, t))
            if "homedepot.com" in t and "/p/" not in final: rec["dead"] = True                   # redirected to a search / category page
        else: rec["dead"] = code in (404, 410)
        live[u] = rec; n += 1
        print(code, rec.get("price"), rec.get("discontinued"), rec.get("avail"), (rec.get("name") or "")[:60], flush=True)
        time.sleep(2)
        if n % 10 == 0: json.dump(live, open(OUT, "w"), indent=1)
    json.dump(live, open(OUT, "w"), indent=1)
    print("checked", n, "of", len(live))


if __name__ == "__main__":
    main()
