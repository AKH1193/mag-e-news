"""Copy Mag-e editions from the shared Drive folder into editions/ and rebuild index.json."""
import datetime, html, json, os, re, sys, urllib.request

FOLDER = "1C0YsXDGydRpnjod_LxyRlu-INyZYT7te"
B, E = "GAZETTE-EDITION-BEGIN", "GAZETTE-EDITION-END"
KEEP_DAYS, RECHECK_DAYS = 14, 3
UA = {"User-Agent": "Mozilla/5.0 (Mag-e relay)"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", "replace")

def listing():
    page = get(f"https://drive.google.com/embeddedfolderview?id={FOLDER}")
    out = {}
    for m in re.finditer(r'id="entry-([\w-]+)".*?class="flip-entry-title">([^<]+)<', page, re.S):
        fid, title = m.group(1), html.unescape(m.group(2))
        d = re.search(r"\d{4}-\d{2}-\d{2}", title)
        if "Mag-e edition" in title and d:
            out.setdefault(d.group(0), fid)
    return out

def fetch(fid):
    for url in (f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t",
                f"https://drive.google.com/uc?export=download&id={fid}"):
        try:
            t = get(url)
        except Exception as e:
            print("  fetch failed", url, e); continue
        a, b = t.find(B), t.find(E)
        if a >= 0 and b > a:
            d = json.loads(t[a + len(B):b])
            if d.get("edition") and d.get("lead") and len(d.get("sections", [])) == 8:
                return d
    return None

def main():
    os.makedirs("editions", exist_ok=True)
    have = {f[:-5] for f in os.listdir("editions") if f.endswith(".json")}
    files = listing()
    print("Drive has:", sorted(files, reverse=True))
    if not files:
        print("No editions visible in the shared folder"); sys.exit(1)
    newest = max(files)
    cutoff_recheck = (datetime.date.fromisoformat(newest) - datetime.timedelta(days=RECHECK_DAYS)).isoformat()
    for date, fid in sorted(files.items()):
        if date in have and date < cutoff_recheck:
            continue
        d = fetch(fid)
        if not d or d["edition"] != date:
            print("  skipped", date); continue
        body = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        path = f"editions/{date}.json"
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != body:
            open(path, "w", encoding="utf-8").write(body); print("  wrote", path)
    dates = sorted((f[:-5] for f in os.listdir("editions") if f.endswith(".json")), reverse=True)
    keep_from = (datetime.date.fromisoformat(dates[0]) - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    for dt in dates:
        if dt < keep_from:
            os.remove(f"editions/{dt}.json"); print("  pruned", dt)
    dates = [d for d in dates if d >= keep_from]
    json.dump({"latest": dates[0], "dates": dates}, open("index.json", "w"))
    print("latest:", dates[0])

main()
