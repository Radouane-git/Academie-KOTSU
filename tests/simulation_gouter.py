"""Goûter et trajet (0.51) : le goûter ne tombe jamais pendant une mission, le trajet décale le goûter et les devoirs, rien n'est perdu.

Usage : python3 tests/simulation_gouter.py [ancien_planner.py]   (sans réseau ; avec un ancien planificateur, compare aussi les missions placées)
"""
from __future__ import annotations

import copy
import importlib.util
import os
import random
import re
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import calendrier  # noqa: E402
import demo_data  # noqa: E402
import planner  # noqa: E402

old = None
if len(sys.argv) > 1:
    sp = importlib.util.spec_from_file_location("ancien", sys.argv[1])
    old = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(old)
n, bad = 0, []


def ok(c, t):
    global n
    n += 1
    if not c:
        bad.append(t)


def duree(b):
    r = re.search(r"\((\d+) min\)", b["l"])
    return b.get("min") or (int(r.group(1)) if r else 0)


m, PER = planner.m, [{"l": "Vacances d'essai", "start": "2027-02-06", "end": "2027-02-22"}]
R = random.Random(51)
surplus = [0, 0]
for essai in range(160):
    lun = date(2027, 1, 11) + timedelta(days=7 * (essai % 8))
    off = calendrier.off_days(lun - timedelta(days=14), lun + timedelta(days=20), PER)
    cfg = copy.deepcopy(demo_data.CFG)
    cfg["children"].append(dict(demo_data.MALO))
    hc, hl = demo_data.homework(lun)
    data = {"leo": {"homework": hc, "schedule": demo_data.schedule(demo_data.COLLEGE, lun)}, "ines": {"homework": hc, "schedule": demo_data.schedule(demo_data.COLLEGE, lun)},
            "sarah": {"homework": hl, "schedule": demo_data.schedule(demo_data.LYCEE, lun)}}
    ex = [{"id": f"e{i}", "child": R.choice(["leo", "ines", "sarah", "malo"]), "due": (lun + timedelta(days=R.choice([3, 5, 6, 6, 7, 7]))).isoformat(), "subject": "Maths",
           "text": f"Exercice {i} ({R.choice([15, 20, 30, 45, 50])} min)", "kind": "dev"} for i in range(R.randint(0, 14))]
    for e in cfg["children"]:
        if essai % 2:
            e["activities"] = [a for a in e["activities"] if R.random() < .5]
    w = planner.build_week(cfg, lun, data, ex, today=lun, off=off)
    for cid, c in w["children"].items():
        for k, bl in c["blocks"].items():
            gs = [b for b in bl if b["l"].startswith("Goûter")]
            ok(len(gs) <= 1, f"{k} {cid} : {len(gs)} goûters")
            for g in gs:
                for b in bl:
                    fin = m(b["t"]) + (duree(b) if b["k"] in ("dev", "app", "rev", "lec", "ran", "cor") else 0)
                    ok(not (m(b["t"]) < m(g["t"]) < fin), f"{k} {cid} : goûter à {g['t']} pendant « {b['l']} » de {b['t']}")
    if old:
        wo = old.build_week(cfg, lun, data, ex, today=lun, off=off)
        for cid, c in w["children"].items():
            for k, bl in c["blocks"].items():
                keep = lambda x: sorted(b["l"] for b in x if b["k"] in ("dev", "app", "rev", "lec"))  # noqa: E731
                ok(keep(bl) == keep(wo["children"][cid]["blocks"][k]), f"{k} {cid} : missions différentes de l'ancien planificateur")
                surplus[0] += sum(1 for b in wo["children"][cid]["blocks"][k] if b.get("over"))
                surplus[1] += sum(1 for b in bl if b.get("over"))
                if k not in off and planner.jsw(date.fromisoformat(k)) in (1, 2, 4, 5):
                    ok(bl == wo["children"][cid]["blocks"][k], f"{k} {cid} : un jour d'école a changé")

# trajet : 0, 15, 30, 60 minutes ; goûter à l'arrivée, premier devoir au moins 30 minutes après
lun = date(2027, 1, 11)
for cid, niveau in (("leo", "college"), ("malo", "primaire")):
    for t in (0, 15, 30, 60):
        e = dict(next(x for x in demo_data.CFG["children"] + [demo_data.MALO] if x["id"] == cid), commute_min=t, activities=[], source="aucun", school_fallback={j: ["8h30", "16h30"] for j in "1245"})
        ex = [{"id": "a", "child": cid, "due": (lun + timedelta(days=1)).isoformat(), "subject": "Maths", "text": "Exercice 3", "kind": "dev"}]
        bl = planner.build_week(dict(demo_data.CFG, children=[e]), lun, {}, ex, today=lun, off={})["children"][cid]["blocks"][lun.isoformat()]
        g = next(b for b in bl if b["l"].startswith("Goûter"))
        d = next(b for b in bl if b["k"] == "dev")
        ok(m(g["t"]) == m("16h30") + t, f"{niveau}, trajet {t} : goûter à {g['t']}")
        ok(m(d["t"]) == m(g["t"]) + 30, f"{niveau}, trajet {t} : devoirs à {d['t']}")

for b in bad[:12]:
    print("ERREUR", b)
if old:
    print(f"Missions après le dîner : {surplus[0]} avant, {surplus[1]} maintenant")
print(f"{n - len(bad)} vérifications réussies sur {n}")
sys.exit(1 if bad else 0)
