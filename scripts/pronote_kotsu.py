"""Envoyer dans KOTSU ce qui est lu dans Pronote, pour une seule famille qui l'a accepté par écrit, et tout en retirer à la fin (0.50.0).

Appelé par la fenêtre « Relier Pronote » (brancher, arrêter) et par la synchro (retrait automatique à la fin de l'essai).
"""
from __future__ import annotations

from datetime import date, timedelta

import pronote_fetch as pf


def candidats(db, noms: list[str]) -> list[dict]:
    """Les enfants de la base qui portent le prénom lu dans Pronote. Aucun autre enfant, d'aucune famille, n'est montré."""
    import sync
    out = []
    for f in db.get("families", "select=*&order=created_at,id"):
        if f["demo"]:
            continue
        rows = db.pour(f["id"]).get("settings", "select=value&key=eq.famille")
        enfants = [c for c in ((rows[0]["value"] or {}).get("children") or [] if rows else []) if not c.get("archived") and c.get("level") != "primaire"]
        for c in enfants:
            if any(sync.match_child([c], n) for n in noms):
                out.append({"famille": f["id"], "nom_famille": f["name"], "enfant": c["id"], "prenom": c["name"]})
    return out


def _source(db, enfant: str, avant, apres: str) -> bool:
    rows = db.get("settings", "select=key,value&key=eq.famille")
    cfg = rows[0]["value"] if rows else {}
    c = next((c for c in cfg.get("children") or [] if c["id"] == enfant), None)
    if not c or (avant and c.get("source") != avant):
        return False
    c["source"] = apres
    if apres == "pronote":
        c.pop("ed_same_as", None)
    db.upsert("settings", [{"key": "famille", "value": cfg}])
    return True


def brancher(db, famille: str, enfant: str, prenom: str = "") -> None:
    c = pf.lire_coffre()
    if not c.get("cle") or c.get("fini"):
        raise pf.Refus("Reliez d'abord Pronote.")
    if c.get("mode") == "kotsu":
        raise pf.Refus("Pronote est déjà branché sur KOTSU.")
    if not _source(db.pour(famille), enfant, None, "pronote"):
        raise pf.Refus("Cet enfant n'est plus dans KOTSU.")
    pf.ecrire_coffre(dict(c, mode="kotsu", famille=famille, enfant=enfant, prenom=prenom, branche=date.today().isoformat()))


def retirer(db, c: dict) -> None:
    """Retire de la base tout ce qui vient de Pronote : l'enfant repasse en missions à la main. Ses missions ajoutées et ses coches restent."""
    db, enfant = db.pour(c["famille"]), c["enfant"]
    _source(db, enfant, "pronote", "aucun")
    copie = db.kv("ed_cache")
    if copie and enfant in (copie.get("children") or {}):
        del copie["children"][enfant]
        (copie.get("lu_le") or {}).pop("pronote", None)
        db.set_kv("ed_cache", copie)
    jour = date.fromisoformat(c["branche"])
    lundi = (jour - timedelta(days=jour.weekday())).isoformat()   # les semaines écrites depuis le branchement
    for r in db.get("plans", f"select=week_start,data,source&week_start=gte.{lundi}"):
        if (r["data"].get("children") or {}).pop(enfant, None) is not None:
            prenom = c.get("prenom")
            r["data"]["notes"] = [n for n in r["data"].get("notes") or [] if not (prenom and str(n[0]).startswith(prenom + " : "))]
            db.upsert("plans", [{"week_start": r["week_start"], "data": r["data"], "source": r["source"]}])


def arreter(db) -> bool:
    """Arrêt : la clé est détruite tout de suite, puis la base est nettoyée. Faux si la base n'a pas répondu : la prochaine synchro s'en chargera."""
    c = pf.lire_coffre()
    if c.get("mode") == "kotsu":
        c = dict(c, fini=True, cle=None)
        pf.ecrire_coffre(c)
        try:
            retirer(db, c)
        except Exception as e:  # noqa: BLE001
            print(f"Retrait de la base à refaire ({type(e).__name__}).")
            return False
    pf.effacer()
    return True
