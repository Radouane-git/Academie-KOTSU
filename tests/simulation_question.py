"""Question de sécurité EcoleDirecte (0.41.1) : elle n'apparaît plus dans le journal, et la réponse est effacée dès que le PC est reconnu.

Vraie connexion (ed_fetch.EDClient) face à un faux EcoleDirecte, faux Supabase en mémoire, aucun accès réseau, données fictives.
Usage : python3 tests/simulation_question.py
"""
from __future__ import annotations

import base64
import contextlib
import copy
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tests")]
import calendrier  # noqa: E402
import demo_data  # noqa: E402
import ed_fetch  # noqa: E402
import simulation_ent_ferme as sf  # noqa: E402
import simulation_vacances as sv  # noqa: E402
import sync  # noqa: E402

Q, CHOIX, BONNE = "Quel est le mois de naissance de Capucine ?", ["janvier", "octobre", "novembre"], "octobre"
b = lambda x: base64.b64encode(x.encode()).decode()  # noqa: E731
R, ENT = [], {"jeton": "", "ouvert": True}


def ok(nom, cond, info=""):
    R.append(bool(cond))
    print(("OK    " if cond else "ÉCHEC ") + nom + ("" if cond else f" — {info}"))


def post(self, url, data=None, params=None, raw=None):
    """Faux EcoleDirecte : une question tant que le jeton de l'appareil n'est pas le bon."""
    if "doubleauth" in url:
        if params["verbe"] == "get":
            return {"code": 200, "data": {"question": b(Q), "propositions": [b(c) for c in CHOIX]}}
        if data["choix"] != b(BONNE):
            return {"code": 505, "message": "refusé"}
        ENT["jeton"] = ENT["prochain"]
        return {"code": 200, "data": {"cn": "cn", "cv": ENT["jeton"]}}
    if url.endswith("login.awp"):
        if not ENT["ouvert"]:
            return {"code": 70018, "message": "fermé"}
        if ENT["jeton"] and f'"cv":"{ENT["jeton"]}"' in raw:
            return {"code": 200, "data": {"accounts": [{"profile": {"eleves": [{"id": 1, "prenom": "Léo", "nom": "Martin"}]}}]}}
        return {"code": 250, "message": "question"}
    return {"code": 200, "data": {}}


def synchro(db, jour, reponse=None):
    """reponse : ce que le père tape dans la fenêtre ; None = synchro automatique, personne devant l'écran."""
    sync.Supa = lambda url, key: db
    sync._console_visible = lambda: reponse is not None
    sync.ask_console = lambda q, c: reponse
    sync.pause_console = lambda t: None
    os.environ["PLAN_TODAY"] = jour
    ecran = io.StringIO()
    with contextlib.redirect_stdout(ecran):
        rc = sync.main()
    return rc, ecran.getvalue()


def main():
    ed_fetch.EDClient._post, ed_fetch.EDClient._gtk = post, lambda self: None
    periods = calendrier.parse_records(sv.API_RECORDS)
    calendrier.vacances_avec_cache = lambda zone, since, cache, acad=None: (periods, None, "ok")
    os.environ.update({"SUPABASE_URL": "http://x", "SUPABASE_SERVICE_KEY": "sb_secret_fictive_000", "ED_USERNAME": "fictif", "ED_PASSWORD": "fictif-mdp"})
    prive = lambda db, ecran="": [x for x in [Q, *CHOIX] if x in json.dumps(db.t["sync_log"], ensure_ascii=False) + ecran]  # noqa: E731
    for nom, jour in (("école", "2026-12-15"), ("vacances", "2026-12-22")):
        ENT.update(jeton="", prochain="cv-un", ouvert=True)
        db = sf.FakeDB(copy.deepcopy(demo_data.CFG))
        rc, e = synchro(db, jour)
        ok(f"{nom} : question sans personne devant l'écran, signalée", rc == 2 and db.last()["status"] == "mfa", (rc, db.last()))
        ok(f"{nom} : ni la question ni les réponses dans le journal ou à l'écran", not prive(db, e), prive(db, e))
        rc, e = synchro(db, jour, "janvier")
        ok(f"{nom} : mauvaise réponse, rien n'est retenu", not db.t["mfa_answers"] and not db.kv("ed_device") and not prive(db, e), (rc, db.t["mfa_answers"]))
        rc, e = synchro(db, jour, BONNE)
        ok(f"{nom} : bonne réponse, synchro réussie, jeton gardé", rc == 0 and db.last()["status"] == "ok" and db.kv("ed_device")["cv"] == "cv-un", (rc, db.last()))
        ok(f"{nom} : la réponse attend la preuve que le jeton suffit", len(db.t["mfa_answers"]) == 1 and not prive(db, e))
        ENT["ouvert"] = False
        synchro(db, "2026-12-22")
        ok(f"{nom} : EcoleDirecte fermé, rien n'est effacé", len(db.t["mfa_answers"]) == 1)
        ENT["ouvert"] = True
        rc, e = synchro(db, jour)
        ok(f"{nom} : PC reconnu sans question, réponse effacée", rc == 0 and not db.t["mfa_answers"] and db.kv("ed_device")["cv"] == "cv-un", db.t["mfa_answers"])
        rc, e = synchro(db, jour)
        ok(f"{nom} : synchro suivante, toujours reconnu", rc == 0 and db.last()["status"] == "ok")
        # un jour, EcoleDirecte oublie l'appareil : on répond de nouveau dans la fenêtre
        ENT.update(jeton="oublié", prochain="cv-deux")
        rc, _ = synchro(db, jour)
        ok(f"{nom} : appareil oublié, la question est signalée", rc == 2 and db.last()["status"] == "mfa")
        rc, _ = synchro(db, jour, BONNE)
        ok(f"{nom} : on répond, c'est reparti", rc == 0 and db.kv("ed_device")["cv"] == "cv-deux")
        # réponse déjà connue mais question encore posée : on la garde, elle sert
        ENT.update(jeton="encore oublié", prochain="cv-trois")
        rc, _ = synchro(db, jour)
        ok(f"{nom} : réponse gardée réutilisée sans déranger personne, et conservée ce jour-là", rc == 0 and len(db.t["mfa_answers"]) == 1, (rc, db.t["mfa_answers"]))

        def casse(table):
            raise RuntimeError("base injoignable")
        db.vider = casse
        rc, _ = synchro(db, jour)
        ok(f"{nom} : effacement impossible, la synchro réussit quand même", rc == 0 and db.last()["status"] == "ok")
    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1


if __name__ == "__main__":
    sys.exit(main())
