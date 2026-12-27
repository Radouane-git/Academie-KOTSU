"""Journal de la synchro : aucun identifiant ne doit y entrer, ni dans le message, ni dans les détails (0.41.0).

Identifiants fictifs, aucun accès réseau. EcoleDirecte simulé échoue avec une erreur qui contient l'identifiant et
le mot de passe sous toutes leurs écritures ; on regarde ce qui est écrit dans « sync_log » et à l'écran.
Usage : python3 tests/simulation_journal.py
"""
from __future__ import annotations

import base64
import contextlib
import copy
import io
import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "scripts"), os.path.join(ROOT, "tests")]
import calendrier  # noqa: E402
import demo_data  # noqa: E402
import ed_fetch  # noqa: E402
import simulation_ent_ferme as sf  # noqa: E402
import simulation_vacances as sv  # noqa: E402
import sync  # noqa: E402

USER, PWD, CLE = "parent.fictif@exemple", 'Mot "dé" passe+1&é/', "sb_secret_exemple_0123456789"
ecritures = {n: [v, urllib.parse.quote(v, safe=""), urllib.parse.quote_plus(v), ed_fetch._enc(v), json.dumps(v)[1:-1],
                 base64.b64encode(v.encode()).decode(), v.upper()] for n, v in (("identifiant", USER), ("mot de passe", PWD), ("clé", CLE))}
rates, n = [], 0


def ok(nom, cond, info=""):
    global n
    n += 1
    if not cond:
        rates.append(f"{nom} {info}")


def fuites(txt: str) -> list[str]:
    bas = txt.lower()
    # le texte peut être du JSON : on cherche aussi l'écriture échappée
    return [nom for nom, l in ecritures.items() for v in l if v.lower() in bas or json.dumps(v)[1:-1].lower() in bas]


async def echec(*a, **k):
    tout = " | ".join(v for l in ecritures.values() for v in l)
    raise ed_fetch.EDError(f"refusé {tout} dans {os.path.expanduser('~')}/dossier {'x' * 1300} fin {PWD}")


def main():
    periods = calendrier.parse_records(sv.API_RECORDS)
    calendrier.vacances_avec_cache = lambda zone, since, cache, acad=None: (periods, None, "ok")
    ed_fetch.fetch = echec
    os.environ.update({"SUPABASE_URL": "http://x", "SUPABASE_SERVICE_KEY": CLE, "ED_USERNAME": USER + " ", "ED_PASSWORD": PWD + "\n"})
    base = {}
    sync.Supa = lambda url, key: base["db"]
    sync._console_visible = lambda: False
    for jour, statut in (("2026-12-17", "error"), ("2026-12-21", "ok")):   # jour d'école, puis vacances (détail « ed_erreur »)
        db = base["db"] = sf.FakeDB(copy.deepcopy(demo_data.CFG))
        ecran = io.StringIO()
        with contextlib.redirect_stdout(ecran):
            os.environ["PLAN_TODAY"] = jour
            sync.main()
        ligne = db.last()
        txt = json.dumps(ligne, ensure_ascii=False)
        ok(f"{jour} : journal écrit", ligne["status"] == statut, ligne["status"])
        ok(f"{jour} : rien dans le message ni les détails", not fuites(txt), fuites(txt))
        ok(f"{jour} : rien à l'écran", not fuites(ecran.getvalue()), fuites(ecran.getvalue()))
        ok(f"{jour} : dossier du PC masqué", os.path.expanduser("~") + "/dossier" not in txt)
        ok(f"{jour} : l'erreur reste lisible", "EDError" in txt and "***" in txt)
    # un secret coupé par le raccourci ne doit pas laisser de morceau
    try:
        raise ValueError(PWD + "y" * (1500 - len(PWD) // 2 - 1))
    except ValueError:
        ok("trace raccourcie : pas de moitié de mot de passe", PWD[len(PWD) // 2:] not in sync._trace())
    ok("listes et dictionnaires imbriqués", not fuites(json.dumps(sync.masquer({"a": [{"b": ("x", f"id={USER}")}], "n": 3}))))
    ok("nombres et textes ordinaires gardés", sync.masquer({"students": 3, "etat": "ok", "x": None}) == {"students": 3, "etat": "ok", "x": None})
    print(f"{n - len(rates)} vérifications réussies sur {n}")
    for r in rates:
        print("RATÉ :", r)
    return 1 if rates else 0


if __name__ == "__main__":
    sys.exit(main())
