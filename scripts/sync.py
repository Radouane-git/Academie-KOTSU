"""Synchronisation : ENT (EcoleDirecte, Pronote) -> planificateur -> Supabase.

Variables d'environnement (secrets GitHub) :
  ED_USERNAME, ED_PASSWORD        identifiants EcoleDirecte du compte parent
  SUPABASE_URL                    https://xxxx.supabase.co
  SUPABASE_SERVICE_KEY            clé service_role (secrète, jamais dans le site)
Optionnel :
  ED_MFA_ANSWERS                  JSON {"question": "réponse"} (sinon : posée dans la fenêtre de la synchro)
  PLAN_TODAY                      date forcée (tests), format AAAA-MM-JJ
  PRONOTE_FAMILY                  famille dont ce PC lit Pronote (0.48.0 ; sinon, celle branchée dans la fenêtre « Relier Pronote », 0.50.0)

Le dépôt et les journaux GitHub Actions sont publics : ce script n'affiche
que des messages génériques et des compteurs, jamais de données personnelles.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import sys
import traceback
import unicodedata
from datetime import date, timedelta
from urllib.parse import quote, quote_plus

import requests

sys.path.insert(0, os.path.dirname(__file__))
import calendrier  # noqa: E402
import ed_fetch  # noqa: E402
import planner  # noqa: E402

try:
    import pronote_fetch  # noqa: E402 : lecteur Pronote, en essai (0.48.0)
except ImportError:
    pronote_fetch = None

# Les ENT que la synchro sait distinguer (0.48.0). Chacun est lu à part : une panne chez l'un n'arrête pas l'autre.
# EcoleDirecte en dernier : il peut attendre une réponse dans la fenêtre.
ENTS = planner.ENTS
ORDRE = ("pronote", "ed")


class Supa:
    """Accès à la base avec la clé secrète. Cette clé passe outre les règles d'accès : c'est donc ici que la famille est imposée.
    « famille » : chaque lecture est limitée à elle, chaque écriture lui est rattachée. None : base d'avant la 0.37 (une seule famille)."""

    def __init__(self, url: str, key: str, famille: str | None = None):
        self.url, self.key, self.famille = url, key, famille
        self.base = url.rstrip("/") + "/rest/v1"
        self.h = {"apikey": key, "Content-Type": "application/json"}
        if key.startswith("eyJ"):  # ancienne clé service_role (JWT) ; une clé sb_secret_ passe seulement par « apikey »
            self.h["Authorization"] = f"Bearer {key}"

    def pour(self, famille: str | None) -> "Supa":
        return Supa(self.url, self.key, famille)

    def _a_elle(self, row: dict) -> dict:
        return dict(row, family_id=self.famille) if self.famille else row

    def get(self, table: str, query: str = "select=*"):
        if self.famille:
            query += f"&family_id=eq.{self.famille}"
        r = requests.get(f"{self.base}/{table}?{query}", headers=self.h, timeout=30)
        r.raise_for_status()
        return r.json()

    def upsert(self, table: str, rows):
        h = dict(self.h, Prefer="resolution=merge-duplicates,return=minimal")
        r = requests.post(f"{self.base}/{table}", headers=h, data=json.dumps([self._a_elle(x) for x in rows], ensure_ascii=False).encode(), timeout=30)
        r.raise_for_status()

    def insert(self, table: str, row):
        h = dict(self.h, Prefer="return=minimal")
        r = requests.post(f"{self.base}/{table}", headers=h, data=json.dumps(self._a_elle(row), ensure_ascii=False).encode(), timeout=30)
        r.raise_for_status()

    def rpc(self, fonction: str):
        r = requests.post(f"{self.base}/rpc/{fonction}", headers=self.h, data="{}", timeout=60)
        r.raise_for_status()
        return r.json()

    def vider(self, table: str):
        """Efface toutes les lignes de cette famille dans une table (jamais celles d'une autre)."""
        q = "created_at=gte.2000-01-01" + (f"&family_id=eq.{self.famille}" if self.famille else "")
        r = requests.delete(f"{self.base}/{table}?{q}", headers=dict(self.h, Prefer="return=minimal"), timeout=30)
        r.raise_for_status()

    def kv(self, key: str):
        rows = self.get("private_kv", f"select=value&key=eq.{key}")
        return rows[0]["value"] if rows else None

    def set_kv(self, key: str, value):
        if value is not None:
            self.upsert("private_kv", [{"key": key, "value": value}])


QUESTION = "EcoleDirecte pose une question de sécurité : sur le PC, double-cliquez sur « Synchro planning » et répondez dans la fenêtre."


def _formes(v: str) -> set[str]:
    """Les écritures possibles d'un même secret : telle quelle, sans espaces autour, dans une adresse, en JSON, en base64."""
    out = set()
    for x in {v, v.strip()}:
        js = json.dumps(x)[1:-1]
        out |= {x, js, ed_fetch._enc(x), json.dumps(ed_fetch._enc(x))[1:-1], quote(x, safe=""), quote_plus(x), repr(x)[1:-1],
                base64.b64encode(x.encode()).decode()}
    return {x for x in out if len(x) >= 4}   # plus court : ce serait des lettres de tous les jours


def masquer(x):
    """Remplace par « *** » les identifiants de l'ENT et la clé secrète, partout : texte, listes, dictionnaires (0.41.0).
    Le dossier de l'utilisateur du PC (il contient souvent un nom) devient « ~ »."""
    if isinstance(x, dict):
        return {k: masquer(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [masquer(v) for v in x]
    if not isinstance(x, str):
        return x
    formes = {f for k in ("ED_USERNAME", "ED_PASSWORD", "SUPABASE_SERVICE_KEY") for f in _formes(os.environ.get(k) or "")}
    for f in sorted(formes, key=len, reverse=True):   # le plus long d'abord : jamais un morceau oublié
        x = re.sub(re.escape(f), "***", x, flags=re.I)
    x = re.sub(r"[\w.-]+\.index-education\.net[^\s'\"]*", "***", x, flags=re.I)   # l'adresse Pronote désigne l'établissement (0.48.0)
    maison = os.path.expanduser("~")
    if len(maison) > 3:
        x = re.sub(re.escape(maison), "~", x, flags=re.I)
    return x


def _trace() -> str:
    """Pile d'appels de l'erreur en cours, masquée AVANT d'être raccourcie (sinon un mot de passe coupé en deux passerait)."""
    return masquer(traceback.format_exc())[-1500:]


def log(db: Supa, status: str, message: str, details: dict | None = None):
    message = masquer(message)
    print(f"[{status}] {message}")
    try:
        db.insert("sync_log", {"status": status, "message": message, "details": masquer(details or {})})
    except Exception:
        print("Impossible d’écrire dans sync_log")


# ---------------------------------------------------------------- mode interactif (PC)

def _console_visible() -> bool:
    """Vrai si la synchro est lancée à la main (fenêtre visible), faux pour la tâche planifiée cachée."""
    if os.environ.get("ED_INTERACTIVE") == "1":
        return True
    if os.name != "nt":
        return False
    try:
        import ctypes
        h = ctypes.windll.kernel32.GetConsoleWindow()
        return bool(h) and bool(ctypes.windll.user32.IsWindowVisible(h))
    except Exception:
        return False


def _console():
    """Écrit et lit directement dans la fenêtre (contourne la redirection du journal)."""
    if os.name == "nt":
        import ctypes
        enc = f"cp{ctypes.windll.kernel32.GetConsoleOutputCP()}"
        return (open("CONOUT$", "w", encoding=enc, errors="replace"),
                open("CONIN$", "r", encoding=f"cp{ctypes.windll.kernel32.GetConsoleCP()}", errors="replace"))
    return sys.stdout, sys.stdin


def ask_console(question: str, choices: list[str]) -> str | None:
    out, inp = _console()
    out.write("\n=== Question de sécurité EcoleDirecte ===\n" + question + "\n")
    for i, c in enumerate(choices, 1):
        out.write(f"   {i}. {c}\n")
    for _ in range(3):
        out.write("Tapez le numéro de la bonne réponse puis Entrée : ")
        out.flush()
        r = inp.readline().strip()
        if r.isdigit() and 1 <= int(r) <= len(choices):
            return choices[int(r) - 1]
        out.write("Numéro invalide.\n")
    return None


def pause_console(text: str):
    try:
        out, inp = _console()
        out.write("\n" + text + "\nAppuyez sur Entrée pour fermer cette fenêtre.")
        out.flush()
        inp.readline()
    except Exception:
        pass


def _mots(t: str) -> str:
    """« Zoé-Lou MARTIN » -> « zoe lou martin » (sans accents, en minuscules, un espace entre les mots)."""
    t = "".join(c for c in unicodedata.normalize("NFD", t or "") if not unicodedata.combining(c)).lower()
    return " ".join(re.findall(r"[a-z0-9]+", t))


def utilise_ent(child: dict) -> bool:
    """L'enfant a-t-il ses devoirs dans un ENT ? (source absente = EcoleDirecte, comme avant la 0.35)"""
    return not child.get("archived") and child.get("source") != "aucun"


def ent_de(child: dict) -> str:
    """L'ENT où lire cet enfant : « pronote », sinon « ed »."""
    return "pronote" if child.get("source") == "pronote" else "ed"


def noms(ents) -> str:
    """« EcoleDirecte », « Pronote » ou « EcoleDirecte et Pronote »."""
    return " et ".join(ENTS[e] for e in ENTS if e in ents)


def enfants_lus(children: list[dict]) -> list[dict]:
    """Comptes à lire : les enfants affichés qui ont un ENT, et ceux dont le compte sert à un frère ou une sœur
    (« ed_same_as »), même archivés."""
    besoin = {c.get("ed_same_as") for c in children if utilise_ent(c)}
    return [c for c in children if utilise_ent(c) or c["id"] in besoin]


def donnees_par_enfant(children: list[dict], lus: dict) -> dict:
    """Devoirs et cours de chaque enfant affiché : les siens, sinon ceux du frère ou de la sœur de la même classe.
    Archivé ou sans ENT : rien."""
    out = {}
    for c in children:
        if utilise_ent(c):
            d = lus.get(c["id"]) or lus.get(c.get("ed_same_as"))
            if d:
                out[c["id"]] = d
    return out


def garder_connus(lus: dict, copie: dict, ids: list[str]) -> None:
    """Un jour de vacances, l'ENT peut répondre à moitié (élève absent, liste vide). Un enfant dont les devoirs
    ou les cours reviennent vides garde ceux de la copie."""
    for cid in ids:
        old = copie.get(cid)
        if old:
            d = lus.get(cid) or {}
            lus[cid] = {k: d.get(k) or old.get(k) or [] for k in ("homework", "schedule")}


def _sans_secret(e: Exception) -> str:
    return masquer(str(e))[:300]


def match_child(children: list[dict], ed_name: str) -> str | None:
    # d'abord le prénom entier (« Ana » ne doit pas prendre le compte d'« Anaïs »), puis la recherche d'origine
    mots = f" {_mots(ed_name)} "
    exact = [c["id"] for c in children if _mots(c.get("ed_name") or c["name"]) and f" {_mots(c.get('ed_name') or c['name'])} " in mots]
    if len(exact) == 1:
        return exact[0]
    n = (ed_name or "").lower()
    for c in children:
        key = (c.get("ed_name") or c["name"]).lower()
        if key and key in n:
            return c["id"]
    return None


def _update_windows_runner():
    """Sur le PC, remplace le lanceur local par la dernière version du dépôt."""
    if os.name != "nt":
        return
    try:
        import shutil
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows", "sync-windows.ps1")
        dst = os.path.join(os.environ.get("LOCALAPPDATA", ""), "KidzHomeworks", "sync-windows.ps1")
        if os.path.exists(src) and os.path.isdir(os.path.dirname(dst)):
            shutil.copyfile(src, dst)
    except Exception:
        pass


def _libelle(h: dict) -> str:
    """Libellé « à rendre » d'un devoir : le même calcul que planner.build_week (pour reconnaître les lignes du planning)."""
    kind = planner.classify(h)
    subj = h.get("subject") or ""
    core = h["text"] if h["text"].lower().startswith(subj.lower()) else f"{subj} : {h['text']}"
    return planner.short_text(("Évaluation – " if kind == "eval" else "") + core, 140)


def devoirs_depuis_planning(cfg: dict, existing: dict, extras: list[dict]) -> dict:
    """Relit les devoirs de l'ENT déjà inscrits dans les plannings enregistrés (« à rendre », évaluations, cours).
    Sert une seule fois, la première vacance qui suit la mise en place de la copie « ed_cache ».
    On retire ce qui vient d'ailleurs : missions ajoutées à la main et tâches récurrentes."""
    out = {}
    for child in cfg["children"]:
        cid = child["id"]
        mine = [{"due": e["due"], "subject": e.get("subject") or "", "text": e["text"], "eval": e.get("kind") == "rev", "kind": e.get("kind")}
                for e in extras if e["child"] in (cid, "tous")]
        skip = {(h["due"], _libelle(h)) for h in mine}
        skip_ev = {(h["due"], f"{h['subject']} : {planner.short_text(h['text'], 60)}") for h in mine if planner.classify(h) == "eval"}
        for ws, row in existing.items():
            monday = date.fromisoformat(ws)
            _, virtual = planner.recurring_tasks(child, [monday + timedelta(days=i) for i in range(7)])
            skip |= {(h["due"], _libelle(h)) for h in virtual}
        homework, schedule, seen_h, seen_s = [], [], set(), set()
        for ws, row in sorted(existing.items()):
            ch = (row["data"].get("children") or {}).get(cid) or {}
            locked = row["source"] != "auto"
            due = (ch.get("due_ed") if locked else None) or ch.get("due") or {}
            evals = (ch.get("evals_ed") if locked else None) or ch.get("evals") or []
            for d, labels in due.items():
                for lbl in labels:
                    if lbl.startswith("Évaluation – ") or "pas cours (" in lbl or (d, lbl) in skip or (d, lbl) in seen_h:
                        continue
                    seen_h.add((d, lbl))
                    homework.append({"due": d, "subject": "", "text": lbl, "eval": False})
            for d, txt in evals:
                if (d, txt) in skip_ev or ("ev", d, txt) in seen_h:
                    continue
                seen_h.add(("ev", d, txt))
                subj, _, text = txt.partition(" : ")
                homework.append({"due": d, "subject": subj if text else "", "text": text or txt, "eval": True})
            for d, rows in (ch.get("lessons") or {}).items():
                for r in rows:
                    key = (d, r.get("s"), r.get("m"))
                    if key in seen_s:
                        continue
                    seen_s.add(key)
                    item = {"date": d, "start": r.get("s"), "end": r.get("e") or None, "subject": r.get("m") or ""}
                    if r.get("r"):
                        item["room"] = r["r"]
                    if r.get("x"):
                        item["cancelled"] = r["x"]
                    schedule.append(item)
        out[cid] = {"homework": homework, "schedule": schedule}
    return out


def familles(db: Supa) -> list[tuple[str | None, bool, bool]]:
    """Les familles de la base (identifiant, famille de démo ?, celle des identifiants EcoleDirecte de ce PC ?), de la plus ancienne
    à la plus récente ; [(None, False, True)] tant que le bloc SQL v0.37.0 n'est pas lancé."""
    try:
        rows = db.get("families", "select=*&order=created_at,id")
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:   # table absente ; toute autre erreur arrête la synchro
            return [(None, False, True)]
        raise
    # avant le bloc SQL v0.42.0 : la plus ancienne. Après : la famille marquée « ent », et aucune autre si elle est partie.
    aine = next((r["id"] for r in rows if not r["demo"]), None)
    return [(r["id"], bool(r["demo"]), bool(r["ent"]) if "ent" in r else r["id"] == aine) for r in rows]


def menage(db: Supa) -> None:
    """Efface ce qui a dépassé sa durée de conservation (règles : fonction « menage » de schema.sql). Ne fait jamais échouer la synchro."""
    try:
        r = db.rpc("menage")
        n = sum(v for k, v in r.items() if k != "limite")
        if n:
            print(f"Ménage : {n} ligne(s) anciennes effacées.")
    except Exception as e:  # noqa: BLE001 : fonction absente (bloc SQL pas encore lancé) ou base occupée, on réessaiera
        print(f"Ménage non fait ({type(e).__name__}) : bloc SQL v0.42.0 à lancer ?")


def main() -> int:
    """Une famille après l'autre : un échec chez l'une n'arrête pas les autres.
    Les identifiants EcoleDirecte de ce PC servent à une seule famille : ED_FAMILY, sinon la famille marquée « ent » (jamais la famille de démo).
    Pronote : seulement la famille nommée par PRONOTE_FAMILY, et seulement si le lecteur est installé (0.48.0).
    Elle passe en dernier, car sa synchro peut attendre une réponse dans la fenêtre."""
    db = Supa(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    toutes = familles(db)
    vraies = [f for f, demo, _ in toutes if not demo]
    if not vraies:
        print("Aucune famille dans la base.")
        return 1
    a_acces = os.environ.get("ED_FAMILY") or next((f for f, demo, ent in toutes if ent and not demo), "aucune")
    if a_acces not in vraies and a_acces != "aucune":
        print("ED_FAMILY ne correspond à aucune famille de la base.")
        return 1
    a_pronote = os.environ.get("PRONOTE_FAMILY") if pronote_fetch else None
    if pronote_fetch:
        try:
            coffre = pronote_fetch.lire_coffre()   # un essai de plus de 30 jours est effacé, même si personne ne rouvre la fenêtre « Relier Pronote »
            if coffre.get("fini"):
                import pronote_kotsu
                print("Essai Pronote terminé : " + ("tout est effacé." if pronote_kotsu.arreter(db) else "effacement à refaire."))
            elif coffre.get("mode") == "kotsu":
                a_pronote = coffre["famille"]
        except Exception as e:  # noqa: BLE001
            print(f"Essai Pronote non relu ({type(e).__name__}).")
    codes = []
    for i, (f, demo, _) in enumerate(sorted(toutes, key=lambda x: x[0] == a_acces), 1):
        if len(toutes) > 1:
            print(f"--- Synchro {i} sur {len(toutes)}" + (" (démo)" if demo else ""))
        fdb = db.pour(f)
        acces = {e for e, x in (("ed", a_acces), ("pronote", a_pronote)) if x == f and not demo}
        if f == a_acces:
            if any(codes) and _console_visible():
                out, _ = _console()
                out.write("\nAttention : le planning d'une autre famille n'a pas pu être recalculé (raison : table sync_log dans Supabase).\n")
                out.flush()
            codes.append(synchro_famille(fdb, acces))
            continue
        try:
            codes.append(synchro_famille(fdb, acces, demo=demo))
        except Exception as e:  # noqa: BLE001 : la famille suivante doit passer quand même
            log(fdb, "error", f"Planning non recalculé ({type(e).__name__}).", {"trace": _trace()})
            codes.append(1)
    menage(db)
    return max(codes)


def lire_ent(ent: str, db: Supa, start: date, end: date, answers: dict, interactive: bool, ignorer) -> dict:
    """Une lecture d'un ENT. Même format pour tous : {"students": [{"name", "homework", "schedule"}], …}."""
    if ent == "pronote":
        return pronote_fetch.fetch(start.isoformat(), end.isoformat(), ignorer=ignorer)
    return asyncio.run(ed_fetch.fetch(
        os.environ["ED_USERNAME"].strip(), os.environ["ED_PASSWORD"].strip("\r\n"), start.isoformat(), end.isoformat(),
        answers, db.kv("ed_device"), db.kv("ed_qcm"), ask=ask_console if interactive else None, ignorer=ignorer))


def dates_lues(cache: dict) -> dict:
    """Date de la dernière vraie lecture de chaque ENT gardée dans la copie (avant la 0.48.0 : une seule date, celle d'EcoleDirecte)."""
    if "lu_le" in cache:
        return dict(cache["lu_le"])
    return {"ed": cache["saved"]} if cache.get("saved") and not cache.get("reconstruit") else {}


def synchro_famille(db: Supa, acces: set[str] | frozenset[str] = frozenset({"ed"}), demo: bool = False) -> int:
    """Synchro d'une famille. acces : les ENT dont ce PC a les identifiants pour elle ; vide : seules ses missions ajoutées sont planifiées.
    demo=True : famille fictive, devoirs inventés par demo_data.py, aucune connexion."""
    today = date.fromisoformat(os.environ["PLAN_TODAY"]) if os.environ.get("PLAN_TODAY") else date.today()
    if demo:
        import demo_data
        demo_data.remplir_0(db, today)
    settings = {r["key"]: r["value"] for r in db.get("settings")}
    cfg = settings.get("famille")
    if not acces and not (cfg and any(not c.get("archived") for c in cfg.get("children") or [])):
        print("Pas encore d'enfant : rien à planifier.")   # famille qui vient d'arriver, ce n'est pas une erreur
        return 0
    if not cfg:
        log(db, "error", "Réglages « famille » absents : importez l’historique ou les réglages depuis la page.")
        return 1

    # 0.35 : enfants archivés (rien n'est effacé, la synchro les ignore) et enfants sans ENT (missions à la main)
    famille = [dict(c, _rang=i) for i, c in enumerate(cfg["children"])]
    actifs = [c for c in famille if not c.get("archived")]
    a_lire = [c for c in enfants_lus(famille) if ent_de(c) in acces]
    sans_acces = [] if demo else [c for c in enfants_lus(famille) if ent_de(c) not in acces]
    cfg = dict(cfg, children=actifs)

    monday = today - timedelta(days=today.weekday())
    # semaine en cours + suivante ; le week-end, une semaine de plus (la « prochaine » vue depuis lundi)
    weeks = [monday + timedelta(days=7 * k) for k in range(3 if today.weekday() >= 5 else 2)]
    start, end = weeks[0], weeks[-1] + timedelta(days=9)

    answers = {r["question"]: r["answer"] for r in db.get("mfa_answers", "select=question,answer")}
    gardees = bool(answers)
    if os.environ.get("ED_MFA_ANSWERS"):
        try:
            answers.update(json.loads(os.environ["ED_MFA_ANSWERS"]))
        except ValueError:
            pass

    # vacances scolaires (API officielle, copie de secours dans private_kv) et jours fériés (calculés)
    cal_state, next_vac = "absent", None
    try:
        zone = str(cfg.get("zone_vacances") or "C")
        periods, new_cache, cal_state = calendrier.vacances_avec_cache(
            zone, weeks[0] - timedelta(days=7), db.kv("calendrier_scolaire"), cfg.get("academie_vacances"))
        if new_cache:
            db.set_kv("calendrier_scolaire", new_cache)
    except Exception:  # noqa: BLE001 : le calendrier ne doit jamais bloquer la synchro
        periods = []
    off = calendrier.off_days(weeks[0] - timedelta(days=7), weeks[-1] + timedelta(days=6), periods)   # 7 jours de plus : reconnaître un pont (0.51)
    next_vac = next((p for p in periods if p["end"] > today.isoformat()), None)
    cal_info = {"zone": str(cfg.get("zone_vacances") or "C"), "etat": cal_state, "next": next_vac}

    existing = {r["week_start"]: r for r in db.get("plans", "select=week_start,source,data")}

    # Pendant les vacances scolaires, l'ENT est parfois fermé (EcoleDirecte : erreur 70018 à la connexion), parfois ouvert :
    # on essaie à chaque synchro (0.35.1). Fermé, ce n'est pas une panne : on garde les devoirs déjà récupérés
    # et on planifie les missions ajoutées à la main.
    # Un jour d'école (0.48.0) : si un ENT répond et pas l'autre, on fait pareil pour celui qui manque. Si aucun ne répond, c'est une erreur.
    vacances = off.get(today.isoformat(), {}).get("k") == "vac"
    lus, pannes = {}, {}   # par ENT : ce qu'il a répondu, ou son échec
    ed_source, ed_question, ed_lu_le = "", False, None
    extras = db.get("extras", f"select=*&due=gte.{start.isoformat()}")
    annul_ko = False
    try:
        cancellations = db.get("cancellations", f"select=*&date=gte.{start.isoformat()}")
    except Exception as e:  # noqa: BLE001 : le planning se fait quand même, mais on le dit (0.37.1)
        cancellations, annul_ko = [], True
        print(f"Cours annulés non lus ({type(e).__name__}) : bloc SQL v0.37.1 à lancer ?")

    try:   # missions cochées récemment : une révision faite ne revient pas le lendemain (0.49.0). Les plus récentes d'abord : la base rend 1 000 lignes au plus
        coches = {r["id"] for r in db.get("checks", f"select=id&updated_at=gte.{(today - timedelta(days=16)).isoformat()}&order=updated_at.desc")}
    except Exception as e:  # noqa: BLE001 : le planning se fait quand même
        coches = None
        print(f"Coches non lues ({type(e).__name__}).")

    interactive = "ed" in acces and _console_visible()   # une seule famille pose des questions dans la fenêtre
    data_by_child, unmatched, introuvables = {}, 0, []
    if demo:
        data_by_child = demo_data.devoirs_0(weeks)
    elif not a_lire:
        _update_windows_runner()
        print("Aucun ENT à lire : pas de connexion, seules les missions ajoutées sont planifiées.")
    else:
        for ent in ORDRE:
            siens = [c for c in a_lire if ent_de(c) == ent]
            if not siens:
                continue
            autres = [c for c in famille if c not in siens]   # archivés, sans ENT, ou lus dans un autre : leur compte n'est pas ouvert

            def ignorer(nom: str) -> bool:
                return not match_child(siens, nom) and bool(match_child(autres, nom))
            try:
                res = lire_ent(ent, db, start, end, answers, interactive, ignorer)
            except Exception as e:  # noqa: BLE001 : l'autre ENT doit être lu quand même
                pannes[ent] = {"e": e, "msg": _sans_secret(e), "trace": _trace()}
                print(f"{'Vacances scolaires : ' if vacances else ''}{ENTS[ent]} ne répond pas ({type(e).__name__}).")
                continue
            lus[ent] = res
            eux = {}
            for st in res["students"]:
                if ignorer(st["name"]):
                    continue   # pas une anomalie
                cid = match_child(siens, st["name"])
                if not cid and len(res["students"]) == 1 and len(famille) == 1:
                    cid = siens[0]["id"]
                if not cid:
                    unmatched += 1
                    continue
                eux[cid] = {"homework": st["homework"], "schedule": st["schedule"]}
            data_by_child.update(eux)
        ed_question = bool(pannes.get("ed")) and isinstance(pannes["ed"]["e"], ed_fetch.NeedMFA)

        if pannes and not lus and not vacances:
            # un jour d'école et rien n'a pu être lu : une vraie panne, on ne touche pas au planning
            if ed_question:
                log(db, "mfa", QUESTION)   # ni la question ni les réponses : la famille lit ce journal (0.41.1)
                if interactive:
                    pause_console("La question n'a pas pu être validée. Relancez « Synchro planning ».")
                return 2
            quoi, dit = noms(pannes), " ; ".join(f"{type(x['e']).__name__} : {x['msg']}" for x in pannes.values())
            log(db, "error", f"Connexion ou lecture {quoi} impossible ({dit}).", {"trace": "\n".join(x["trace"] for x in pannes.values()), "ent_pannes": list(pannes)})
            # Pile d'appels sans valeurs : seulement fichiers / lignes / types d'erreur
            for x in pannes.values():
                for fr in traceback.extract_tb(x["e"].__traceback__)[-6:]:
                    print(f"  à {os.path.basename(fr.filename)}:{fr.lineno} dans {fr.name}")
            if interactive:
                pause_console(f"La connexion à {quoi} n'a pas fonctionné : {dit if len(pannes) > 1 else next(iter(pannes.values()))['msg']}\n"
                              f"Vérifiez les devoirs directement dans l'appli {quoi}, puis relancez « Synchro planning ».")
            return 1

    if "ed" in lus:
        res = lus["ed"]
        db.set_kv("ed_device", res.get("device_state"))
        if res.get("answered"):
            q, a = res["answered"]
            db.upsert("mfa_answers", [{"question": q, "answer": a}])
        elif gardees and res.get("question_posee") is False:
            # 0.41.1 : le PC a été reconnu sans question, son jeton suffit : la réponse en clair ne sert plus
            try:
                db.vider("mfa_answers")
            except Exception as e:  # noqa: BLE001 : on réessaiera à la prochaine synchro
                print(f"Réponse de sécurité pas encore effacée ({type(e).__name__}).")
        db.set_kv("ed_qcm", res.get("qcm_state"))
    if lus:
        _update_windows_runner()

    if lus or pannes:
        cache = db.kv("ed_cache") or {}   # copie des devoirs de la dernière lecture réussie, tous ENT confondus
        copie, lu_le = cache.get("children") or {}, dates_lues(cache)
        reussis = [c for c in a_lire if ent_de(c) in lus]
        rates = [c for c in a_lire if ent_de(c) in pannes]
        # enfants sans compte distinct (ex. jumeaux) : « ed_same_as »
        for c in reussis:
            if c["id"] not in data_by_child and c.get("ed_same_as") in data_by_child:
                data_by_child[c["id"]] = data_by_child[c["ed_same_as"]]
        if vacances:
            garder_connus(data_by_child, copie, [c["id"] for c in reussis])
        introuvables = [c for c in actifs if c in reussis and utilise_ent(c) and c["id"] not in data_by_child]
        relu = False
        if rates:
            # copie de la dernière lecture réussie ; à défaut (première fois), relecture des plannings déjà enregistrés
            relu = not copie
            anciens = devoirs_depuis_planning(dict(cfg, children=rates), existing, extras) if relu else copie
            data_by_child.update({c["id"]: anciens[c["id"]] for c in rates if c["id"] in anciens})
            ed_lu_le = min((lu_le.get(e) or "" for e in pannes)) or None   # la plus ancienne ; aucune date si l'une manque
            ed_source = "planning enregistré" if relu else "copie du " + str(cache.get("saved", "?"))
            print(f"Devoirs déjà connus gardés ({ed_source}).")
        if lus or relu:
            # copie pour les prochaines pannes ou vacances (privée : table sans accès depuis le site)
            lu_le = {e: d for e, d in {**lu_le, **{e: today.isoformat() for e in lus}}.items() if any(ent_de(c) == e for c in a_lire)}
            db.set_kv("ed_cache", {"saved": today.isoformat(), "lu_le": lu_le, "children": data_by_child, **({} if lus else {"reconstruit": True})})

    data_by_child = donnees_par_enfant(famille, data_by_child)

    written = []
    for wk in weeks:
        cur = existing.get(wk.isoformat())
        prev = existing.get((wk - timedelta(days=7)).isoformat())
        week = planner.build_week(cfg, wk, data_by_child, extras,
                                  prev_week=prev and prev["data"], today=today,
                                  frozen=cur and cur["data"], cancellations=cancellations, off=off, coches=coches)
        week["calendrier"] = cal_info
        for c in introuvables:
            week["notes"].append([f"{c['name']} : introuvable dans {ENTS[ent_de(c)]}",
                                  f"Aucun élève de votre compte {ENTS[ent_de(c)]} ne porte ce prénom : ses devoirs ne sont pas lus. "
                                  "Vérifiez le prénom dans Paramètres → Enfants."])
        if annul_ko:
            week["notes"].append(["Cours annulés sur le site : non pris en compte",
                                  "La synchro n'a pas pu les lire. La personne qui gère l'Académie doit lancer le dernier bloc SQL dans Supabase."])
        for c in sans_acces:
            week["notes"].append([f"{c['name']} : {ENTS[ent_de(c)]} pas encore relié",
                                  f"Ses devoirs ne sont pas lus : le PC de la synchro n'a pas vos identifiants {ENTS[ent_de(c)]}. "
                                  "En attendant, ajoutez ses missions à la main."])
        if cal_state == "absent":
            week["notes"].append(["Calendrier des vacances indisponible",
                                  "Le site officiel du calendrier scolaire n’a pas répondu et aucune copie n’est encore enregistrée : "
                                  "les jours fériés sont pris en compte, pas les vacances. Relancez « Synchro planning » plus tard."])
        if cur and cur["source"] != "auto":
            # semaine verrouillée (faite à la main) : seuls « à rendre » et évaluations sont mis à jour
            # + les jours à venir sont recalculés (les jours passés et leurs coches restent tels quels)
            data = cur["data"]
            data["notes"] = week["notes"]
            for k in ("off", "neutral", "vac", "calendrier"):   # calendrier de la semaine (0.25)
                if k in week:
                    data[k] = week[k]
                else:
                    data.pop(k, None)
            for cid, ch in week["children"].items():
                tgt = data.setdefault("children", {}).setdefault(cid, {})
                tgt["due_ed"] = ch["due"]
                tgt["evals_ed"] = ch["evals"]
                tgt["lessons"] = ch.get("lessons", {})
                blocks = tgt.setdefault("blocks", {})
                for day_key, fresh_blocks in ch["blocks"].items():
                    if day_key < today.isoformat():
                        continue
                    # à partir d'aujourd'hui, la journée est recalculée en entier : les devoirs ajoutés
                    # trouvent une vraie place avant le coucher (au lieu d'être collés à la fin)
                    blocks[day_key] = fresh_blocks
                    tgt.setdefault("school", {})[day_key] = ch.get("school", {}).get(day_key, "")
            db.upsert("plans", [{"week_start": wk.isoformat(), "data": data, "source": cur["source"]}])
            written.append(f"{wk.isoformat()} (verrouillée)")
            continue
        # enfant archivé : ce qui était déjà enregistré pour lui reste tel quel
        for c in famille:
            old = cur and (cur["data"].get("children") or {}).get(c["id"])
            if c.get("archived") and old:
                week["children"].setdefault(c["id"], old)
        week["generated_at"] = today.isoformat()
        db.upsert("plans", [{"week_start": wk.isoformat(), "data": week, "source": "auto"}])
        written.append(wk.isoformat())

    n_hw = sum(len(v["homework"]) for v in data_by_child.values())
    n_x = sum(1 for e in extras if e["due"] >= today.isoformat())
    if not a_lire:
        log(db, "ok", ("Démo : données fictives" if demo else "Planning recalculé avec vos missions ajoutées (aucun ENT lu)") + f", semaines {', '.join(written)}.",
            {"ed": "aucun", "demo": demo, "missions_manuelles": n_x, "calendrier": cal_state, "jours_sans_cours": len(off)})
        if interactive:
            pause_console("Le planning est à jour avec vos missions ajoutées. Aucun ENT n'est lu.")
        return 0
    if ed_question:   # EcoleDirecte est ouvert mais attend une réponse : le planning est à jour, la question reste signalée
        log(db, "mfa", QUESTION)
        if interactive:
            pause_console("La question n'a pas pu être validée. Relancez « Synchro planning ».")
        return 2
    if pannes:
        quoi, pluriel = noms(pannes), len(pannes) > 1
        pas = f"{quoi} n'{'ont' if pluriel else 'a'} pas répondu"
        erreurs = " ; ".join(f"{type(x['e']).__name__} : {x['msg']}" for x in pannes.values())
        log(db, "ok", ("Vacances scolaires : " if vacances else "") + f"{pas} (un essai)." + (f" {noms(lus)} : lu." if lus else "")
            + f" Planning recalculé avec {n_hw} devoirs{'' if lus else ' gardés'} et vos missions ajoutées, semaines {', '.join(written)}.",
            {"ed": "ferme_vacances" if vacances else "panne", "ed_erreur": erreurs, "ent_pannes": list(pannes), "ents": list(lus),
             "devoirs_lus_le": ed_lu_le, "devoirs_depuis": ed_source, "missions_manuelles": n_x, "calendrier": cal_state, "jours_sans_cours": len(off),
             **({} if vacances else {"trace": "\n".join(x["trace"] for x in pannes.values())})})
        if interactive:
            pause_console(f"La connexion à {quoi} n'a pas fonctionné" + (" (il est souvent fermé pendant les vacances)" if vacances and not pluriel else "")
                          + f".\nVérifiez directement dans l'appli {quoi} s'il y a de nouveaux devoirs.\n"
                          "Dans l'Académie, les devoirs déjà connus sont gardés et vos missions ajoutées sont planifiées.")
        return 0
    log(db, "ok", f"Synchronisation réussie : {n_hw} devoirs lus, semaines {', '.join(written)}.",
        {"students": sum(len(x["students"]) for x in lus.values()), "unmatched": unmatched, "shapes": (lus.get("ed") or {}).get("shapes"), "ents": list(lus),
         "calendrier": cal_state, "jours_sans_cours": len(off)})
    if interactive:
        pause_console(f"Synchronisation réussie : {n_hw} devoirs lus. Le planning est à jour.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
