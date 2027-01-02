"""Synchro avec deux ENT (0.48.0) : EcoleDirecte et Pronote sont lus à part, une panne chez l'un n'arrête pas l'autre, et chacun est nommé.

Famille fictive, aucun accès réseau, aucun compte : faux Supabase en mémoire, EcoleDirecte et Pronote simulés.
Usage : python3 tests/simulation_deux_ent.py
"""
import copy
import json
import os
import types

import simulation_ent_ferme as sf   # règle aussi les chemins
import calendrier
import demo_data
import ed_fetch
import simulation_vacances as sv
import sync

R, PANNE, LUS = [], {}, []
ECOLE, VAC, S1 = "2026-12-17", "2026-12-22", "2026-12-14"


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond:
        print("ÉCHEC", nom, info)


async def ed(*a, **k):
    LUS.append("ed")
    if "ed" in PANNE:
        raise PANNE["ed"]
    return {"students": [s for s in copy.deepcopy(sf.ed_data()) if not k["ignorer"](s["name"])], "device_state": {}, "qcm_state": {}, "shapes": {}, "answered": None}


def pronote(start, end, ignorer=None):
    LUS.append("pronote")
    if "pronote" in PANNE:
        raise PANNE["pronote"]
    sarah = copy.deepcopy(sf.ed_data()[1])
    sarah["homework"].append({"due": "2026-12-18", "subject": "Anglais", "text": "Finir la fiche venue de Pronote", "eval": False})
    if PANNE.get("tiers"):
        sarah["name"] = "Quelqu'un"
    return {"students": [sarah]}


def famille(**chg):
    cfg = copy.deepcopy(demo_data.CFG)
    for c in cfg["children"]:
        c.update(chg.get(c["id"], {}))
    return cfg


P = {"sarah": {"source": "pronote"}}
base = {}


def run(jour, cfg=None, db=None, **panne):
    PANNE.clear(), PANNE.update(panne), LUS.clear()
    db = base["db"] = db or sf.FakeDB(cfg)
    if cfg:
        db.t["settings"] = [{"key": "famille", "value": cfg}]
    os.environ["PLAN_TODAY"] = jour
    return sync.main(), db


def rendre(db, cid, w=S1):
    return {x for v in db.plan(w)["data"]["children"][cid]["due"].values() for x in v}


def notes(db, w=S1):
    return " | ".join(" : ".join(n) for n in db.plan(w)["data"]["notes"])


def dire(db):
    d = db.last()
    return d["message"], d["details"]


def main():
    periods = calendrier.parse_records(sv.API_RECORDS)
    calendrier.vacances_avec_cache = lambda zone, since, cache, acad=None: (periods, None, "ok")
    ed_fetch.fetch = ed
    faux = types.SimpleNamespace(fetch=pronote)
    os.environ.update({"SUPABASE_URL": "http://x", "SUPABASE_SERVICE_KEY": "x", "ED_USERNAME": "u", "ED_PASSWORD": "p"})
    sync.Supa = lambda url, key: base["db"]
    sync._console_visible = lambda: False
    E, PR = ed_fetch.EDError("70018 fermé"), ConnectionError("https://0750000x.index-education.net/pronote/parent.html injoignable")

    # 1) le lecteur Pronote n'est pas installé, ou aucune famille n'est désignée : dit clairement, EcoleDirecte est lu comme avant
    for lecteur, fam in ((None, "f1"), (faux, None)):
        sync.pronote_fetch = lecteur
        os.environ.pop("PRONOTE_FAMILY", None)
        if fam:
            os.environ["PRONOTE_FAMILY"] = fam
        rc, db = run(ECOLE, famille(**P))
        ok("Pronote pas relié : EcoleDirecte lu, Pronote jamais appelé", rc == 0 and LUS == ["ed"], (rc, LUS))
        ok("Pronote pas relié : le dit avec le bon nom", "Sarah : Pronote pas encore relié" in notes(db) and "identifiants Pronote" in notes(db), notes(db))
        ok("Pronote pas relié : pas compté comme élève inconnu", dire(db)[1]["unmatched"] == 0 and dire(db)[1]["ents"] == ["ed"], dire(db))
    sync.pronote_fetch = faux
    os.environ["PRONOTE_FAMILY"] = "f1"

    # 2) les deux répondent : même planning que tout en EcoleDirecte pour Léo et Inès
    _, seul = run(ECOLE, famille())
    rc, db = run(ECOLE, famille(**P))
    ok("Les deux lus, une fois chacun, EcoleDirecte en dernier", rc == 0 and LUS == ["pronote", "ed"], LUS)
    ok("Planning des enfants d'EcoleDirecte inchangé", all(db.plan(S1)["data"]["children"][c] == seul.plan(S1)["data"]["children"][c] for c in ("leo", "ines")))
    ok("Devoir de Pronote chez Sarah seulement", any("venue de Pronote" in x for x in rendre(db, "sarah")) and not any("venue de Pronote" in x for x in rendre(db, "leo")))
    ok("Journal : deux ENT, personne d'inconnu", dire(db)[1]["ents"] == ["pronote", "ed"] and dire(db)[1]["unmatched"] == 0, dire(db))
    ok("Copie datée pour chacun", db.kv("ed_cache")["lu_le"] == {"pronote": ECOLE, "ed": ECOLE}, db.kv("ed_cache").get("lu_le"))
    avant = {c: rendre(db, c) for c in ("leo", "ines", "sarah")}

    # 3) un jour d'école, l'un tombe : l'autre continue, les devoirs connus restent, la panne est dite
    for mort, nom, vif, perdus in (("pronote", "Pronote", "EcoleDirecte", ["sarah"]), ("ed", "EcoleDirecte", "Pronote", ["leo", "ines"])):
        db2 = copy.deepcopy(db)
        rc, _ = run("2026-12-18", db=db2, **{mort: PR if mort == "pronote" else E})
        m, d = dire(db2)
        ok(f"{nom} en panne : la synchro passe", rc == 0 and sorted(LUS) == ["ed", "pronote"] and db2.last()["status"] == "ok", (rc, LUS, m))
        ok(f"{nom} en panne : nommé, lui seul", m.startswith(f"{nom} n'a pas répondu") and f"{vif} : lu" in m and d["ent_pannes"] == [mort] and d["ed_erreur"], m)
        ok(f"{nom} en panne : date de sa dernière lecture", d["devoirs_lus_le"] == ECOLE, d)
        ok(f"{nom} en panne : ses devoirs connus sont gardés", all(avant[c] == rendre(db2, c) for c in perdus), [avant[c] ^ rendre(db2, c) for c in perdus])
        ok(f"{nom} en panne : la copie garde les deux", set(db2.kv("ed_cache")["children"]) >= {"leo", "ines", "sarah"} and db2.kv("ed_cache")["lu_le"][mort] == ECOLE
           and db2.kv("ed_cache")["lu_le"]["ed" if mort == "pronote" else "pronote"] == "2026-12-18", db2.kv("ed_cache")["lu_le"])
        ok(f"{nom} en panne : aucune alerte « introuvable »", "introuvable" not in notes(db2), notes(db2))
        rc, _ = run("2026-12-18", db=db2)
        ok(f"{nom} revenu : tout est normal", rc == 0 and "réussie" in dire(db2)[0] and "ent_pannes" not in dire(db2)[1])
        ok("L'adresse de l'établissement n'est écrite nulle part", "index-education" not in json.dumps(db2.t["sync_log"]))

    # 4) première synchro, Pronote déjà en panne : EcoleDirecte passe, aucune date inventée
    rc, d4 = run(ECOLE, famille(**P), pronote=PR)
    ok("Panne dès la première fois : l'autre passe, sans date", rc == 0 and dire(d4)[1]["devoirs_lus_le"] is None and rendre(d4, "leo") == avant["leo"], dire(d4))

    # 5) les deux en panne : jour d'école = erreur et planning intact ; vacances = devoirs gardés
    d5 = copy.deepcopy(db)
    rc, _ = run("2026-12-18", db=d5, ed=E, pronote=PR)
    ok("Deux pannes un jour d'école : une erreur, les deux nommés", rc == 1 and d5.last()["status"] == "error" and "EcoleDirecte et Pronote" in dire(d5)[0], dire(d5)[0])
    ok("Deux pannes un jour d'école : planning intact", d5.t["plans"] == db.t["plans"])
    rc, _ = run(VAC, db=d5, ed=E, pronote=PR)
    ok("Deux pannes en vacances : ok, devoirs gardés", rc == 0 and "Vacances scolaires : EcoleDirecte et Pronote n'ont pas répondu" in dire(d5)[0]
       and all(avant[c] == rendre(d5, c) for c in avant), dire(d5)[0])
    d5 = copy.deepcopy(db)
    rc, _ = run(VAC, db=d5, ed=E)
    ok("Vacances, EcoleDirecte seul fermé : Pronote lu", rc == 0 and dire(d5)[1]["ents"] == ["pronote"] and dire(d5)[1]["ed"] == "ferme_vacances", dire(d5))

    # 6) EcoleDirecte pose sa question : Pronote passe quand même, la question reste signalée
    d6 = copy.deepcopy(db)
    rc, _ = run("2026-12-18", db=d6, ed=ed_fetch.NeedMFA("?", []))
    ok("Question de sécurité : signalée, et Pronote planifié", rc == 2 and d6.last()["status"] == "mfa" and d6.kv("ed_cache")["lu_le"]["pronote"] == "2026-12-18", (rc, d6.last()))
    rc, d6 = run(ECOLE, famille(), ed=ed_fetch.NeedMFA("?", []))
    ok("Question de sécurité, EcoleDirecte seul : comme avant", rc == 2 and d6.last()["status"] == "mfa" and not d6.t["plans"], rc)

    # 7) famille tout en Pronote : EcoleDirecte n'est jamais ouvert, ni nommé
    tous = {c: {"source": "pronote"} for c in ("leo", "ines")}
    rc, d7 = run(ECOLE, famille(**P, **tous))
    ok("Tout en Pronote : EcoleDirecte jamais ouvert", rc == 0 and LUS == ["pronote"], LUS)
    ok("Tout en Pronote : enfants absents du compte, dit avec le bon nom", "Léo : introuvable dans Pronote" in notes(d7), notes(d7))
    ok("Tout en Pronote : « EcoleDirecte » écrit nulle part", "EcoleDirecte" not in json.dumps([d7.t["plans"], d7.t["sync_log"]], ensure_ascii=False))
    rc, d7 = run(ECOLE, famille(**P), tiers=1)
    ok("Élève inconnu dans Pronote : compté, Sarah signalée", dire(d7)[1]["unmatched"] == 1 and "Sarah : introuvable dans Pronote" in notes(d7))

    # 8) enfant sans ENT : plus d'« agenda EcoleDirecte » (A14)
    H = {str(j): ["8h30", "16h30"] for j in range(1, 6)}
    rc, d8 = run("2026-12-10", famille(sarah={"source": "aucun", "school_fallback": H}))   # un dimanche d'école : en vacances, plus de semaine à préparer (0.51)
    blocs = {c: json.dumps(d8.plan("2026-12-07")["data"]["children"][c]["blocks"], ensure_ascii=False) for c in ("leo", "sarah")}
    ok("Dimanche : « Agenda » seul sans ENT, « Agenda EcoleDirecte » sinon", "EcoleDirecte" not in blocs["sarah"] and "genda, devoirs" in blocs["sarah"] and "genda EcoleDirecte" in blocs["leo"])

    # 9) une ancienne copie (avant la 0.48.0) reste lisible
    d9 = copy.deepcopy(seul)
    c = d9.kv("ed_cache")
    d9.set_kv("ed_cache", {"saved": "2026-12-16", "children": c["children"]})
    rc, _ = run(VAC, db=d9, ed=E)
    ok("Ancienne copie : devoirs gardés et date dite", rc == 0 and dire(d9)[1]["devoirs_lus_le"] == "2026-12-16" and rendre(d9, "leo") == avant["leo"], dire(d9)[1])

    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1


if __name__ == "__main__":
    raise SystemExit(main())
