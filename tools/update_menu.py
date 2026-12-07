# Weekly menu update without any manual step: fetches the current staff menu (PDF) from the
# public works-council page, reads it with parse_menu.py and merges it into menu.json.
# Runs on GitHub (see .github/workflows/speiseplan.yml) or on any Linux server.
#
# usage (from repo root): python3 -I tools/update_menu.py [--dry-run]
# needs: python3, pdftotext (poppler-utils)
import datetime, json, os, re, subprocess, sys, tempfile, urllib.request

PAGE = "https://www.i-med.ac.at/de/betriebsrat2/aktuelles/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MENU = os.path.join(ROOT, "menu.json")
KEEP_DAYS = 14
UA = {"User-Agent": "Mozilla/5.0 (compatible; menu-update)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def main():
    dry = "--dry-run" in sys.argv
    page = get(PAGE).decode("utf-8", "replace")
    links = re.findall(r'href="([^"]*/betriebsrat2/media/speiseplan_w[^"]*\.pdf)"', page)
    if not links: sys.exit("Kein Speiseplan-PDF auf der Seite gefunden – nichts geändert.")
    url = urllib.request.urljoin(PAGE, links[0])
    name = url.rsplit("/", 1)[-1]
    with tempfile.TemporaryDirectory() as tmp:
        pdf, bbox = os.path.join(tmp, "plan.pdf"), os.path.join(tmp, "bbox.html")
        open(pdf, "wb").write(get(url))
        subprocess.run(["pdftotext", "-bbox", pdf, bbox], check=True)
        res = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "parse_menu.py"), bbox], capture_output=True, text=True)
        if res.returncode: sys.exit("Speiseplan konnte nicht gelesen werden – nichts geändert.\n" + res.stderr[-500:])
        week = json.loads(res.stdout)
    # sanity checks: a normal week has 7 days with most of the 5 categories filled
    days = week.get("tage", {})
    if len(days) < 5 or sum(len(v) >= 3 for v in days.values()) < 5:
        sys.exit(f"{name}: Inhalt sieht unvollständig aus ({len(days)} Tage) – zur Sicherheit nichts geändert.")
    menu = json.load(open(MENU, encoding="utf-8"))
    if any(w.get("kw") == week["kw"] and w.get("von") == week["von"] for w in menu.get("wochen", [])):
        print(f"KW {week['kw']} ist schon drin – nichts Neues."); return
    today = datetime.date.today()
    cut = (today - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    menu["tage"] = {k: v for k, v in {**menu.get("tage", {}), **days}.items() if k >= cut}
    menu["wochen"] = [w for w in menu.get("wochen", []) if w.get("bis", "") >= cut] + \
                     [{"kw": week["kw"], "von": week["von"], "bis": week["bis"], "quelle": name}]
    menu["aktualisiert"] = today.isoformat()
    print(f"KW {week['kw']} ({week['von']} bis {week['bis']}) übernommen: {len(days)} Tage aus {name}.")
    if dry: print("Probelauf – nichts gespeichert."); return
    json.dump(menu, open(MENU, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
