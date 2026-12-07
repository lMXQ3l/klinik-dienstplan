# Background import: roster as Excel (.xlsx) -> encrypted plan file for the app.
# Runs on a PC/server, never on the phone. The app only sees the new plan.
#
# usage (from repo root):
#   python3 -I tools/import_excel.py PLAN.xlsx --target team.enc.json --copy-to chef.enc.json --pw-env BP_TEAM_PW [--month 2026-12] [--dry-run]
#
# Expected sheet layout (auto-detected, extra rows/columns are ignored):
#   - one row with the day numbers 1, 2, 3, ... or real dates (the header row)
#   - names in the column left of day 1 ("Nachname, Vorname")
#   - optional column with the employment rate (e.g. "100%") between name and day 1
#   - the shift codes (I9a, I6, LD, U, ZA, K, ...) in the day cells
#   - month: "--month YYYY-MM", or a cell like "Dezember 2026" anywhere above the header row
#
# The previous plan of the same month is kept as a reference: every changed cell becomes a
# "tag" change entry, every new person a "neu" entry, so the app shows what changed.
import argparse, base64, calendar, datetime, hashlib, json, os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import openpyxl

ITER = 310000
MONTHS = ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"]
ALIAS = {"jänner": "januar", "jaenner": "januar", "feber": "februar", "maerz": "märz"}
KNOWN = {"I9a", "I6", "LD", "A2", "C2", "I2", "U", "AB", "K", "KA", "ZA", "ZK", "FW", "L", "F", "T", "S"}


def b64(v): return base64.b64encode(v).decode()


def enc(obj, pw):
    salt, iv = os.urandom(16), os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER, 32)
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), None)
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": ITER, "salt": b64(salt), "iv": b64(iv), "ct": b64(ct)}


def dec(box, pw):
    key = hashlib.pbkdf2_hmac("sha256", pw.encode(), base64.b64decode(box["salt"]), box.get("iter", ITER), 32)
    return json.loads(AESGCM(key).decrypt(base64.b64decode(box["iv"]), base64.b64decode(box["ct"]), None))


HDR_MONTHS = []   # (year, month) of date cells in the header (exports often use real dates)


def cell(c):
    v = c.value
    if v is None: return ""
    if isinstance(v, (datetime.datetime, datetime.date)):
        HDR_MONTHS.append((v.year, v.month)); return str(v.day)
    if isinstance(v, (int, float)) and "%" in (c.number_format or ""):
        return f"{round(v * 100)}%"      # 1.0 formatted as percent -> "100%"
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return str(v).strip()


def read_sheet(path, month_arg):
    ws = openpyxl.load_workbook(path, data_only=True).active
    rows = [[cell(c) for c in r] for r in ws.iter_rows()]
    # header row: the first row that contains 1,2,3,...,28+ in consecutive cells
    hdr = None
    for ri, r in enumerate(rows):
        for ci in range(len(r)):
            k = 0
            while ci + k < len(r) and r[ci + k] == str(k + 1): k += 1
            if k >= 28: hdr = (ri, ci, k); break
        if hdr: break
    if not hdr: sys.exit("Keine Zeile mit den Tagen 1, 2, 3, … gefunden.")
    hr, d1, ndays = hdr
    # month
    if month_arg: y, m = map(int, month_arg.split("-"))
    else:
        found = None
        for r in rows[:hr + 1]:
            for v in r:
                mm = re.search(r"(" + "|".join(MONTHS + list(ALIAS)) + r")\s+(20\d\d)", v.lower())
                if mm: found = (int(mm.group(2)), MONTHS.index(ALIAS.get(mm.group(1), mm.group(1))) + 1); break
            if found: break
        if not found and HDR_MONTHS:     # header made of dates: the most common month
            found = max(set(HDR_MONTHS), key=HDR_MONTHS.count)
        if not found: sys.exit("Monat nicht gefunden – bitte --month JJJJ-MM angeben.")
        y, m = found
    n = calendar.monthrange(y, m)[1]
    if ndays < n: sys.exit(f"Der Plan hat nur {ndays} Tage, der Monat aber {n}.")
    # name column: the right-most text column left of day 1 in which most rows look like "Name, Vorname"
    body = rows[hr + 1:]
    def namelike(v): return len(v) <= 40 and bool(re.match(r"^[A-Za-zÀ-ɏ'. -]+,\s*[A-Za-zÀ-ɏ'. -]+$", v))
    ncol = max(range(d1), key=lambda c: sum(namelike(r[c]) for r in body if c < len(r)))
    icol = next((c for c in range(ncol + 1, d1) if any(re.match(r"^\d+\s*%$", r[c]) for r in body if c < len(r))), None)
    people, unknown = [], set()
    for r in body:
        if ncol >= len(r) or not namelike(r[ncol]): continue
        days = []
        for d in range(n):
            v = r[d1 + d] if d1 + d < len(r) else ""
            v = v.split()[-1] if v else ""        # "LD I9a" (handwritten fix in export) -> last value
            if v and v not in KNOWN: unknown.add(v)
            days.append(v)
        info = r[icol].replace(" ", "") if icol is not None and icol < len(r) else ""
        people.append({"name": re.sub(r"\s*,\s*", ", ", r[ncol]), "info": info, "days": days})
    if not people: sys.exit("Keine Namen gefunden.")
    return f"{y}-{m:02d}", people, unknown


def diff(key, old, new, at):
    ch, before = [], {p["name"]: p["days"] for p in old}
    for p in new:
        if p["name"] not in before:
            ch.append({"type": "neu", "p": p["name"], "at": at}); continue
        for i, (a, b) in enumerate(zip(before[p["name"]], p["days"])):
            if a != b: ch.append({"type": "tag", "p": p["name"], "d": f"{key}-{i + 1:02d}", "from": a, "to": b, "at": at})
    return ch


def main():
    ap = argparse.ArgumentParser(description="Dienstplan aus Excel in die App übernehmen")
    ap.add_argument("xlsx"); ap.add_argument("--target", required=True); ap.add_argument("--pw-env", required=True)
    ap.add_argument("--month"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--copy-to", nargs="*", default=[], help="identische Kopien, z. B. chef.enc.json")
    a = ap.parse_args()
    pw = os.environ.get(a.pw_env) or sys.exit(f"Passwort fehlt: Umgebungsvariable {a.pw_env} ist nicht gesetzt.")
    key, people, unknown = read_sheet(a.xlsx, a.month)
    try:
        data = dec(json.load(open(a.target)), pw) if os.path.exists(a.target) else {"role": "team", "boss": "", "favs": [], "plans": {}}
    except Exception:
        sys.exit("Die bestehende Plan-Datei lässt sich mit diesem Passwort nicht öffnen – nichts geändert.")
    old = data["plans"].get(key)
    at = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    changes = (old.get("changes", []) if old else []) + (diff(key, old["people"], people, at) if old else [])
    # keep people that are in the old plan but missing in the new export? No: the export is the truth.
    data["plans"][key] = {"month": key, "source": "Excel-Import " + os.path.basename(a.xlsx), "people": people, "changes": changes}
    new_ch = len(changes) - (len(old.get("changes", [])) if old else 0)
    print(f"{key}: {len(people)} Personen, {'neuer Monat' if not old else f'{new_ch} Änderungen gegenüber vorher'}")
    if unknown: print("Achtung, unbekannte Kürzel:", ", ".join(sorted(unknown)))
    if old and new_ch > 60: print("Achtung, sehr viele Änderungen – ist es der richtige Monat? Im Zweifel erst mit --dry-run prüfen.")
    if a.dry_run: print("Probelauf – nichts gespeichert."); return
    box = enc(data, pw)
    for t in [a.target] + a.copy_to:
        json.dump(box, open(t, "w")); print("Gespeichert:", t)


if __name__ == "__main__":
    main()
