"""Une mission cochée ne revient pas un autre soir ; pas cochée, elle est encore proposée (A23, 0.49.0). Vraie synchro, faux Supabase, aucun réseau.
Usage : python3 tests/simulation_coches.py"""
import copy
import os
from datetime import date

import simulation_ent_ferme as sf
import calendrier
import demo_data
import ed_fetch
import simulation_vacances as sv
import sync

R, S = [], "2026-12-07"


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond:
        print("ÉCHEC", nom, str(info)[:500])


def main():
    periods = calendrier.parse_records(sv.API_RECORDS)
    calendrier.vacances_avec_cache = lambda zone, since, cache, acad=None: (periods, None, "ok")
    os.environ.update({"SUPABASE_URL": "http://x", "SUPABASE_SERVICE_KEY": "x", "ED_USERNAME": "u", "ED_PASSWORD": "p"})
    sync._console_visible = lambda: False
    hw = []

    async def fetch(*a, **k):
        sched = demo_data.schedule(demo_data.COLLEGE, date(2026, 12, 7))
        return {"students": [{"name": "Léo", "id": 1, "homework": copy.deepcopy(hw), "schedule": sched}], "device_state": {}, "qcm_state": {}, "shapes": {}, "answered": None}
    ed_fetch.fetch = fetch

    def semaine(devoirs, coche, extras=(), jours=range(7, 14), casse=False):
        """coche(jour, bloc) : l'enfant coche-t-il cette mission, le soir, entre la synchro de 18h et celle du lendemain ?"""
        hw[:] = devoirs
        db = sf.FakeDB(copy.deepcopy(demo_data.CFG))
        db.t["extras"] = [dict(e) for e in extras]
        if casse:
            get = db.get
            db.get = lambda t, q="select=*": (_ for _ in ()).throw(OSError("base occupée")) if t == "checks" else get(t, q)
        sync.Supa = lambda u, k: db
        for j in jours:
            os.environ["PLAN_TODAY"] = f"2026-12-{j:02d}"
            for n in range(2):
                assert sync.main() == 0
                if n == 0:   # coché entre 7h et 18h : la synchro du soir ne doit pas déplacer la mission
                    for w in db.t["plans"]:
                        for d, bl in w["data"]["children"]["leo"]["blocks"].items():
                            for b in bl:
                                if b.get("id") and coche(j, d, b) and b["id"] not in [c["id"] for c in db.t["checks"]]:
                                    db.t["checks"].append({"id": b["id"], "done": True})
        out = {}
        for w in db.t["plans"]:
            for d, bl in w["data"]["children"]["leo"]["blocks"].items():
                for b in bl:
                    if b["k"] in ("rev", "dev", "app"):
                        out.setdefault(b["l"], []).append(int(d[-2:]))
        return {k: sorted(v) for k, v in out.items()}, db

    ev = [{"due": "2026-12-11", "subject": "Maths", "text": "Les fractions", "eval": True}]
    F, X, I, M = ("Maths : " + x for x in ("faire la fiche de révision", "s’entraîner (exercices)", "se faire interroger", "relire la fiche (10 min)"))
    jour = lambda j, d, b: d == f"2026-12-{j:02d}"   # il coche tout ce qui est prévu le jour même
    p, _ = semaine(ev, jour)
    ok("Tout coché : chaque séance une seule fois", {k: p[k] for k in (F, X, I, M)} == {F: [8], X: [9], I: [10], M: [11]}, p)
    p, _ = semaine(ev, lambda j, d, b: False)
    ok("Rien de coché : la séance manquée est encore proposée le lendemain", p[F] == [8, 9] and p[X] == [9, 10], p)
    p, _ = semaine(ev, lambda j, d, b: jour(j, d, b) and b["l"] != F or (j == 9 and jour(j, d, b)))
    ok("Fiche oubliée mardi, faite mercredi : mercredi, puis plus", p[F] == [8, 9] and p[X] == [9], p)
    p, _ = semaine(ev, lambda j, d, b: j == 8 and d in ("2026-12-08", "2026-12-09"))
    ok("Cochée en avance : elle reste à son jour, sans disparaître", p[F] == [8] and p[X] == [9], p)
    p, _ = semaine(ev, jour, casse=True)
    ok("Coches illisibles : le planning se fait quand même, comme avant", p[F] == [8, 9], p)
    deux = ev + [{"due": "2026-12-15", "subject": "Maths", "text": "Les angles", "eval": True}]
    p, db = semaine(deux, jour, jours=range(7, 16))
    ok("Deux évaluations de la même matière : chacune garde sa fiche", len(p[F]) == 2 and p[F][0] == 8 and p[F][1] >= 11, p)
    p, _ = semaine([{"due": "2026-12-10", "subject": "SVT", "text": "Finir le schéma de la cellule", "eval": False}], jour)
    ok("Devoir coché : une seule fois", list(p["SVT : Finir le schéma de la cellule"]) == [9], p)
    a = [{"id": f"x{i}", "child": "leo", "due": f"2026-12-{i:02d}", "subject": "", "text": "Relire le poème", "kind": "app"} for i in (9, 10, 11)]
    p, _ = semaine([], jour, extras=a)
    ok("Mission ajoutée trois soirs par les parents : trois soirs, même cochée", p["Relire le poème"] == [8, 9, 10], p)
    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1


if __name__ == "__main__":
    raise SystemExit(main())
