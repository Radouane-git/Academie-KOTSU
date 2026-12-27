"""Chaque soir : la synchro du PC marche-t-elle ? (0.45.0, lancé par .github/workflows/veille.yml, jamais sur le PC)

En cas de panne, ce programme s'arrête en erreur : GitHub envoie alors un e-mail au propriétaire du dépôt. Un PC éteint est vu aussi,
ce qu'une alerte partie du PC ne pourrait pas faire. Le journal de GitHub est public : on n'y écrit ni famille, ni message, ni devoir.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMITE = 24   # heures sans synchro réussie, comme l'alerte de l'appli


def verdict(d):
    """(tout va bien ?, phrase). d : la réponse de etat_synchro()."""
    etat, h = d.get("etat"), d.get("heures")
    if etat is None:
        return True, "Aucune synchro à surveiller."
    if etat == "mfa":
        return False, "EcoleDirecte attend une réponse. Sur le PC : double-clic sur « Synchro planning », puis taper le numéro de la bonne réponse."
    if h is None or h >= LIMITE:
        return False, f"Aucune synchro réussie depuis {'toujours' if h is None else f'{int(h)} h'}. Vérifier que le PC est allumé et connecté, puis double-clic sur « Synchro planning »."
    if etat != "ok":
        return False, "La dernière synchro a échoué. La raison est dans l'appli : Parents, onglet Semaine. Puis double-clic sur « Synchro planning »."
    return True, f"La synchro marche (dernière réussite il y a {int(h)} h)."


def demander():
    cfg = open(os.path.join(RACINE, "site", "config.js"), encoding="utf-8").read()   # valeurs publiques, déjà dans le site
    url, cle = (re.search(k + r':\s*"([^"]+)"', cfg)[1] for k in ("SUPABASE_URL", "SUPABASE_ANON_KEY"))
    url = os.environ.get("VEILLE_URL", url)
    for essai in range(3):
        try:
            q = urllib.request.Request(url + "/rest/v1/rpc/etat_synchro", b"{}", {"apikey": cle, "Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(q, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except OSError:
            pass
        if essai < 2:
            time.sleep(float(os.environ.get("VEILLE_PAUSE", 20)))
    return False


def main():
    if os.environ.get("ESSAI") == "true":
        print("::error title=Essai de l'alerte::Tout va bien : c'est un essai demandé à la main, pour vérifier que l'e-mail arrive.")
        return 1
    d = demander()
    if d is None:
        print("::warning title=Veille pas encore en place::Le bloc SQL v0.45.0 n'est pas lancé dans Supabase.")
        return 0
    bien, phrase = (False, "La base ne répond pas : l'appli ne marche sans doute plus. Regarder l'état du projet dans Supabase.") if d is False else verdict(d)
    print(phrase if bien else f"::error title=Synchro KOTSU en panne::{phrase}")
    return 0 if bien else 1


if __name__ == "__main__":
    sys.exit(main())
