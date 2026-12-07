# Builds the demo roster (team.enc.json) with invented people and invented shifts.
# The numbers (team size, staffing per weekday, shifts per employment rate, how often people are
# on leave or sick) follow a real kitchen roster, but no real person or real absence is used.
# usage (from repo root): python3 -I tools/make_data.py
import base64, calendar, datetime, hashlib, json, os, random
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PW, ITER = "demo", 310000
rnd = random.Random(2026)


def enc(obj, pw):
    salt, iv = os.urandom(16), os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER, 32)
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), None)
    b = lambda v: base64.b64encode(v).decode()
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


# ---- people (invented; the presenter's own name is the only real one, without sick leave) ----
BOSS, DEPUTY, PRESENTER = "Brandstätter, Karin", "Leitner, Paul", "Schäfer, Marian"
DEPUTY2 = "Hofer, Markus"                           # steps in when boss and deputy are both away
DEPUTY3 = "Gruber, Lukas"                           # last resort
SPECIAL = ["Lang, Petra", "Fuchs, Martina"]          # Sonderdienst (S) on many weekdays
PEOPLE = [  # name, employment rate
    (BOSS, "100%"), (DEPUTY, "100%"), (PRESENTER, "100%"),
    ("Hofer, Markus", "100%"), ("Gruber, Lukas", "100%"), ("Pichler, Thomas", "100%"), ("Wagner, Stefan", "100%"),
    ("Huber, Florian", "100%"), ("Mair, Andreas", "100%"), ("Moser, Daniel", "100%"), ("Steiner, Christoph", "100%"),
    ("Egger, Martin", "100%"), ("Haller, Josef", "100%"), ("Kofler, Michael", "100%"), ("Plattner, Johannes", "100%"),
    ("Thaler, Matthias", "100%"), ("Rainer, Patrick", "100%"), ("Kovac, Ivan", "100%"), ("Yilmaz, Emre", "100%"),
    ("Unterberger, Simon", "100%"),
    ("Wolf, Manuel", "75%"), ("Gasser, Bernhard", "75%"), ("Strasser, Alexander", "75%"), ("Lechner, Philipp", "75%"),
    ("Auer, Benjamin", "75%"), ("Petrovic, Marko", "75%"), ("Berger, Anna", "75%"), ("Obholzer, Georg", "75%"),
    ("Kirchmair, Sabine", "75%"),
    ("Lang, Petra", "50%"), ("Fuchs, Martina", "50%"), ("Nowak, Tomasz", "50%"), ("Prantl, Hannes", "50%"),
    ("Schett, Raphael", "50%"), ("Demir, Mehmet", "60%"), ("Zangerl, Elias", "40%"), ("Schwarz, Dominik", "Karenz"),
]
RATE = {"100%": 1.0, "75%": .75, "60%": .6, "50%": .5, "40%": .4, "Karenz": 0}
NAMES = [n for n, _ in PEOPLE]
INFO = dict(PEOPLE)
STAFF = [n for n in NAMES if n not in (BOSS,) and RATE[INFO[n]] > 0]

# ---- calendar ----
def easter(y):
    a, b, c = y % 19, y // 100, y % 100; d, e = b // 4, b % 4; f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = c // 4, c % 4; l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451; mo = (h + l - 7 * m + 114) // 31; return datetime.date(y, mo, (h + l - 7 * m + 114) % 31 + 1)
HOL = set()
for _y in (2026, 2027):
    for _m, _d in ((1, 1), (1, 6), (5, 1), (8, 15), (10, 26), (11, 1), (12, 8), (12, 25), (12, 26)):
        HOL.add(datetime.date(_y, _m, _d))
    for _o in (1, 39, 50, 60):
        HOL.add(easter(_y) + datetime.timedelta(days=_o))
START, END = datetime.date(2026, 10, 1), datetime.date(2027, 12, 31)
DAYS = [START + datetime.timedelta(days=i) for i in range((END - START).days + 1)]
offday = lambda t: t.weekday() >= 5 or t in HOL

# ---- absences over the whole period: code per (name, date) ----
ABS = {}
def block(name, start, length, code, workdays_only=True):
    for i in range(length):
        t = start + datetime.timedelta(days=i)
        if t > END: break
        if workdays_only and offday(t): continue
        ABS.setdefault((name, t), code)

# long-term sick leave: always at least one person, two around the presentation (Dec/Jan)
SICK_POOL = [n for n in STAFF if n not in (DEPUTY, DEPUTY2, DEPUTY3, PRESENTER) + tuple(SPECIAL)]
block("Haller, Josef", datetime.date(2026, 11, 23), 84, "K", False)       # Dauerkrank 23.11.–14.2.
block("Kirchmair, Sabine", datetime.date(2026, 12, 2), 45, "K", False)    # Dauerkrank 2.12.–15.1.
t = START
while t <= END:                                                         # a chain of longer sick leaves
    ln = rnd.randint(14, 35); block(rnd.choice(SICK_POOL), t, ln, "K", False); t += datetime.timedelta(days=ln - rnd.randint(0, 6))
for _ in range(int(len(DAYS) / 30 * 4)):                                # short sick leaves, ~4 per month
    block(rnd.choice(SICK_POOL), rnd.choice(DAYS), rnd.randint(2, 5), "K", False)
# vacation: summer peak, Christmas, some single weeks
for n in NAMES:
    if RATE[INFO[n]] == 0: continue
    for y in (2027,):
        block(n, datetime.date(y, rnd.choice([6, 7, 7, 8, 8, 9]), rnd.randint(1, 20)), rnd.randint(10, 16), "U")
    for _ in range(2):
        block(n, rnd.choice(DAYS), rnd.randint(4, 7), "U")
    if rnd.random() < .3: block(n, datetime.date(2026, 12, 21 + rnd.randint(0, 8)), rnd.randint(3, 7), "U")
    for _ in range(rnd.randint(2, 5)): ABS.setdefault((n, rnd.choice(DAYS)), rnd.choice(["ZA", "ZK", "ZK", "FW", "FW"]))
for n in NAMES:                                    # the presenter: no sick leave in the demo
    for t in DAYS:
        if ABS.get((n, t)) == "K" and n == PRESENTER: del ABS[(n, t)]

# ---- shifts, day by day ----
CODE = {}
done = {n: 0 for n in NAMES}            # shifts this month
streak = {n: 0 for n in NAMES}          # consecutive working days
cur_month = None
for t in DAYS:
    if (t.year, t.month) != cur_month:
        cur_month = (t.year, t.month); done = {n: 0 for n in NAMES}
    nd = calendar.monthrange(t.year, t.month)[1]
    target = {n: RATE[INFO[n]] * nd * 0.57 for n in NAMES}   # 100% ≈ 17–18 shifts a month
    free = lambda n: (n, t) not in ABS and RATE[INFO[n]] > 0
    today = {}
    # Leitung: boss Mon–Fri; the two deputies share the weekends and cover her days off
    ok = lambda n: free(n) and streak[n] < 5
    if not offday(t): order = [BOSS, DEPUTY, DEPUTY2]
    else: order = [DEPUTY, DEPUTY2] if t.isocalendar()[1] % 2 else [DEPUTY2, DEPUTY]
    who = next((n for n in order + [DEPUTY3] if ok(n)), None) or next((n for n in order + [DEPUTY3, BOSS] if free(n)), None)
    if who: today[who] = "L"
    # Sonderdienst (S) on many weekdays
PEOPLE = [  # name, employment rate
    (BOSS, "100%"), (DEPUTY, "100%"), (PRESENTER, "100%"),
    ("Hofer, Markus", "100%"), ("Gruber, Lukas", "100%"), ("Pichler, Thomas", "100%"), ("Wagner, Stefan", "100%"),
    ("Huber, Florian", "100%"), ("Mair, Andreas", "100%"), ("Moser, Daniel", "100%"), ("Steiner, Christoph", "100%"),
    ("Egger, Martin", "100%"), ("Haller, Josef", "100%"), ("Kofler, Michael", "100%"), ("Plattner, Johannes", "100%"),
    ("Thaler, Matthias", "100%"), ("Rainer, Patrick", "100%"), ("Kovac, Ivan", "100%"), ("Yilmaz, Emre", "100%"),
    ("Unterberger, Simon", "100%"),
    ("Wolf, Manuel", "75%"), ("Gasser, Bernhard", "75%"), ("Strasser, Alexander", "75%"), ("Lechner, Philipp", "75%"),
    ("Auer, Benjamin", "75%"), ("Petrovic, Marko", "75%"), ("Berger, Anna", "75%"), ("Obholzer, Georg", "75%"),
    ("Kirchmair, Sabine", "75%"),
    ("Lang, Petra", "50%"), ("Fuchs, Martina", "50%"), ("Nowak, Tomasz", "50%"), ("Prantl, Hannes", "50%"),
    ("Schett, Raphael", "50%"), ("Demir, Mehmet", "60%"), ("Zangerl, Elias", "40%"), ("Schwarz, Dominik", "Karenz"),
]
RATE = {"100%": 1.0, "75%": .75, "60%": .6, "50%": .5, "40%": .4, "Karenz": 0}
NAMES = [n for n, _ in PEOPLE]
INFO = dict(PEOPLE)
STAFF = [n for n in NAMES if n not in (BOSS,) and RATE[INFO[n]] > 0]

# ---- calendar ----
def easter(y):
    a, b, c = y % 19, y // 100, y % 100; d, e = b // 4, b % 4; f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = c // 4, c % 4; l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451; mo = (h + l - 7 * m + 114) // 31; return datetime.date(y, mo, (h + l - 7 * m + 114) % 31 + 1)
HOL = set()
for _y in (2026, 2027):
    for _m, _d in ((1, 1), (1, 6), (5, 1), (8, 15), (10, 26), (11, 1), (12, 8), (12, 25), (12, 26)):
        HOL.add(datetime.date(_y, _m, _d))
    for _o in (1, 39, 50, 60):
        HOL.add(easter(_y) + datetime.timedelta(days=_o))
START, END = datetime.date(2026, 10, 1), datetime.date(2027, 12, 31)
DAYS = [START + datetime.timedelta(days=i) for i in range((END - START).days + 1)]
offday = lambda t: t.weekday() >= 5 or t in HOL

# ---- absences over the whole period: code per (name, date) ----
ABS = {}
def block(name, start, length, code, workdays_only=True):
    for i in range(length):
        t = start + datetime.timedelta(days=i)
        if t > END: break
        if workdays_only and offday(t): continue
        ABS.setdefault((name, t), code)

# long-term sick leave: always at least one person, two around the presentation (Dec/Jan)
SICK_POOL = [n for n in STAFF if n not in (DEPUTY, DEPUTY2, DEPUTY3, PRESENTER) + tuple(SPECIAL)]
block("Haller, Josef", datetime.date(2026, 11, 23), 84, "K", False)       # Dauerkrank 23.11.–14.2.
block("Kirchmair, Sabine", datetime.date(2026, 12, 2), 45, "K", False)    # Dauerkrank 2.12.–15.1.
t = START
while t <= END:                                                         # a chain of longer sick leaves
    ln = rnd.randint(14, 35); block(rnd.choice(SICK_POOL), t, ln, "K", False); t += datetime.timedelta(days=ln - rnd.randint(0, 6))
for _ in range(int(len(DAYS) / 30 * 4)):                                # short sick leaves, ~4 per month
    block(rnd.choice(SICK_POOL), rnd.choice(DAYS), rnd.randint(2, 5), "K", False)
# vacation: summer peak, Christmas, some single weeks
for n in NAMES:
    if RATE[INFO[n]] == 0: continue
    for y in (2027,):
        block(n, datetime.date(y, rnd.choice([6, 7, 7, 8, 8, 9]), rnd.randint(1, 20)), rnd.randint(10, 16), "U")
    for _ in range(2):
        block(n, rnd.choice(DAYS), rnd.randint(4, 7), "U")
    if rnd.random() < .3: block(n, datetime.date(2026, 12, 21 + rnd.randint(0, 8)), rnd.randint(3, 7), "U")
    for _ in range(rnd.randint(2, 5)): ABS.setdefault((n, rnd.choice(DAYS)), rnd.choice(["ZA", "ZK", "ZK", "FW", "FW"]))
for n in NAMES:                                    # the presenter: no sick leave in the demo
    for t in DAYS:
        if ABS.get((n, t)) == "K" and n == PRESENTER: del ABS[(n, t)]

# ---- shifts, day by day ----
CODE = {}
done = {n: 0 for n in NAMES}            # shifts this month
streak = {n: 0 for n in NAMES}          # consecutive working days
cur_month = None
for t in DAYS:
    if (t.year, t.month) != cur_month:
        cur_month = (t.year, t.month); done = {n: 0 for n in NAMES}
    nd = calendar.monthrange(t.year, t.month)[1]
    target = {n: RATE[INFO[n]] * nd * 0.57 for n in NAMES}   # 100% ≈ 17–18 shifts a month
    free = lambda n: (n, t) not in ABS and RATE[INFO[n]] > 0
    today = {}
    # Leitung: boss on workdays; deputy on her days off and every other weekend
    if not offday(t) and free(BOSS): today[BOSS] = "L"
    elif offday(t):
        wk = t.isocalendar()[1]
        who = BOSS if wk % 2 else DEPUTY
        if free(who) and streak[who] < 6: today[who] = "L"
        elif free(DEPUTY): today[DEPUTY] = "L"
    elif free(DEPUTY): today[DEPUTY] = "L"
    if "L" not in today.values() and free(DEPUTY2): today[DEPUTY2] = "L"   # second deputy if both are away
    # Sonderdienst on most workdays
    if not offday(t):
        for n in SPECIAL:
            if free(n) and n not in today and rnd.random() < .45 and done[n] < target[n] + 1: today[n] = "S"
    need_f = 2
    need_t = (14 if offday(t) else 15) + rnd.choice([-1, 0, 0, 1])
    pool = [n for n in STAFF if free(n) and n not in today and n not in SPECIAL and streak[n] < 5 and done[n] < target[n] + 4]
    pool.sort(key=lambda n: (done[n] / max(target[n], 1)) + rnd.random() * .25)
    for n in pool[:need_f]: today[n] = "F"
    for n in pool[need_f:need_f + need_t]: today[n] = "T"
    for n in NAMES:
        c = today.get(n) or ABS.get((n, t), "")
        CODE[(n, t)] = c
        if c in ("L", "F", "T", "S"): done[n] += 1; streak[n] += 1
        else: streak[n] = 0

# ---- plans per month ----
plans = {}
months = sorted({(t.year, t.month) for t in DAYS})
for (y, m) in months:
    key = f"{y}-{m:02d}"; nd = calendar.monthrange(y, m)[1]
    people = [{"name": n, "info": INFO[n], "days": [CODE.get((n, datetime.date(y, m, d)), "") for d in range(1, nd + 1)]} for n in NAMES]
    # one shift swap per month that matches the plan: a works d1 (b free), b works d2 (a free)
    ch = []
    for _ in range(200):
        a, b = rnd.sample([n for n in STAFF if n not in (DEPUTY,)], 2)
        da = [d for d in range(1, nd + 1) if CODE[(a, datetime.date(y, m, d))] == "T" and CODE[(b, datetime.date(y, m, d))] == ""]
        db = [d for d in range(1, nd + 1) if CODE[(b, datetime.date(y, m, d))] == "T" and CODE[(a, datetime.date(y, m, d))] == ""]
        if da and db:
            ch.append({"type": "tausch", "a": a, "b": b, "d1": f"{key}-{rnd.choice(da):02d}", "d2": f"{key}-{rnd.choice(db):02d}", "at": f"{key}-01T08:00:00"}); break
    plans[key] = {"month": key, "source": "Beispielplan", "people": people, "changes": ch}

json.dump(enc({"role": "demo", "boss": "", "favs": [BOSS, DEPUTY], "plans": plans}, PW), open(os.path.join(ROOT, "team.enc.json"), "w"))
print(f"demo ok: {len(NAMES)} Personen, {months[0][0]}-{months[0][1]:02d} … {months[-1][0]}-{months[-1][1]:02d}")
