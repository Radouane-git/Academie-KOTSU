"""0.45.0 : l'alerte par e-mail si la synchro ne passe plus. Vraie base d'essai, vraie fonction SQL.

Usage : python3 tests/base_essai.py essai && python3 tests/simulation_veille.py essai
"""
import os
import subprocess
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI]
import mini_base  # noqa: E402

BASE, PORT, R = sys.argv[1], 8793, []


def lancer(url=f"http://127.0.0.1:{PORT}", **env):
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(ICI), "scripts", "veille.py")], capture_output=True, text=True,
                       env=dict(os.environ, VEILLE_URL=url, VEILLE_PAUSE="0", **env))
    return r.returncode, r.stdout + r.stderr


def ok(n, c, i=""):
    R.append(bool(c))
    print(("OK    " if c else "ÉCHEC ") + n + ("" if c else f" — {i}"))


def etat(*lignes):
    """lignes : (état, il y a combien d'heures). Un message secret ne doit jamais sortir."""
    mini_base.psql(BASE, "delete from sync_log;" + "".join(
        f"insert into sync_log(family_id,status,message,ran_at) select id,'{s}','SECRET Léo',now()-interval '{h} hours' from families where name='Famille 1';" for s, h in lignes))


threading.Thread(target=mini_base.servir(BASE, PORT, {}).serve_forever, daemon=True).start()
for nom, lignes, code, mot in (
        ("Synchro à l'heure : pas d'e-mail", [("ok", 2)], 0, "marche"),
        ("Passage de 18h manqué, 7h réussi : pas d'e-mail", [("ok", 13)], 0, "marche"),
        ("PC éteint depuis la veille : e-mail", [("ok", 26)], 1, "26 h"),
        ("Dernier passage en échec : e-mail", [("ok", 13), ("error", 2)], 1, "a échoué"),
        ("Échec puis réussite : pas d'e-mail", [("error", 13), ("ok", 2)], 0, "marche"),
        ("EcoleDirecte attend une réponse : e-mail", [("ok", 13), ("mfa", 2)], 1, "attend une réponse"),
        ("Jamais réussie : e-mail", [("error", 2)], 1, "depuis toujours"),
        ("Aucun passage : rien à surveiller", [], 0, "Aucune synchro")):
    etat(*lignes)
    c, t = lancer()
    ok(nom, c == code and mot in t and "SECRET" not in t and "Léo" not in t and "Famille" not in t, (c, t))
c, t = lancer(ESSAI="true")
ok("Essai demandé à la main : e-mail", c == 1 and "essai" in t, t)
c, t = lancer("http://127.0.0.1:9")
ok("Base injoignable : e-mail", c == 1 and "ne répond pas" in t, t)
mini_base.psql(BASE, "insert into sync_log(family_id,status,ran_at) select id,'ok',now() from families where demo; drop function etat_synchro()")
c, t = lancer()
ok("Bloc SQL pas lancé : simple avertissement", c == 0 and "v0.45.0" in t, t)
print(f"{sum(R)} sur {len(R)} OK")
sys.exit(0 if all(R) else 1)
