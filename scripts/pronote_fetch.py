"""Lecteur Pronote : connexion par le QR code du parent, puis devoirs et emploi du temps au même format que ed_fetch.py (0.48.0).

Pronote n'a pas d'accès officiel ouvert aux familles : on passe par la bibliothèque libre « pronotepy ».
EN ESSAI : la fenêtre du PC (pronote_fenetre.py) lit et garde tout sur ce PC. La synchro refuse de lire tant que l'essai n'est pas passé en
mode « kotsu » (pronote_kotsu.py) : rien n'arrive dans la base sans l'accord écrit de la famille.

Règles de l'essai, tenues ici et pas seulement promises : lecture seule ; ni messagerie, ni absences, ni notes, ni informations personnelles ;
5 connexions par jour au plus ; arrêt et effacement au bout de 30 jours ; compte du parent, ou celui de l'élève si le parent
et l'élève l'acceptent tous les deux, en attendant l'accès parent.
Aucun mot de passe : le QR code donne une clé propre à ce PC, renouvelée à chaque connexion et chiffrée par Windows (DPAPI).
Ce module n'affiche JAMAIS de données personnelles.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
import uuid
from datetime import date, timedelta
from urllib.parse import urlparse

import planner
from ed_fetch import pretty_subject, strip_html

SANS_SUJET = "sujet pas encore indiqué"
# les mots qui disent « il y a une évaluation » sans dire sur quoi
GENERIQUE = re.compile(r"^(evaluations?|evals?|controles?|interros?|interrogations?|devoirs?|surveilles?|ds|tests?|qcm|flash|bac|brevet|blancs?|blanches?|"
                       r"ecrite?s?|orale?s?|sommatives?|formatives?|bilans?|finale?s?|notee?s?|en|classe|cours|connaissances?|"
                       r"de|d|du|des|la|le|les|l|sur|pour|et|a|au|aux|un|une|n|no|\d+|seance|lecon|matiere)$")
GROS = re.compile(r"\b(DS|devoirs? surveill|bac blanc|brevet blanc)", re.I)
TETE = re.compile(r"^\s*(petite?\s+|grande?\s+)?(évaluations?|evaluations?|éval|eval|contr[ôo]le|interro(gation)?|devoir surveillé|DS|test|QCM)\b"
                  r"(\s+(écrite?|orale?|sommative|formative|bilan|commune?|n\s*°?\s*\d+))*\s*", re.I)
LIEN = re.compile(r"^((portant\s+)?sur|de|du|des|en|:|-|–|—|\.|,)(?=[\s\"«]|$)\s*|^d['’]\s*", re.I)
REVISER = re.compile(r"^\s*(réviser|reviser|revoir|préparer l['’]évaluation|préparer le contrôle|apprendre)\b", re.I)


def _mots(t: str) -> list[str]:
    t = "".join(c for c in unicodedata.normalize("NFD", t or "") if not unicodedata.combining(c)).lower()
    return re.findall(r"[a-z0-9]+", t)


def sujet(texte: str, *matiere: str) -> str:
    """Le sujet d'une évaluation, sans « Évaluation de » ni le nom de la matière. Vide si le texte ne dit pas sur quoi elle porte.
    « Évaluation de Éducation musicale » -> « » ; « Évaluation sur les fractions » -> « Les fractions »."""
    t = strip_html(texte or "").strip()
    connus = {m for x in matiere for m in _mots(x)}
    if not [m for m in _mots(t) if m not in connus and not GENERIQUE.match(m)]:
        return ""
    t = t.split("\n")[0].strip() if [m for m in _mots(t.split("\n")[0]) if m not in connus and not GENERIQUE.match(m)] else t.replace("\n", " ").strip()
    avant = None
    while t != avant:   # « Évaluation », puis « de », puis « Éducation musicale », puis « : »
        avant = t
        court = TETE.sub("", t, count=1)
        t = LIEN.sub("", court, count=1).strip() if court != t else t
        for x in sorted({x for x in matiere if x}, key=len, reverse=True):
            if t.lower().startswith(x.lower()) and re.match(r"\s*([:\-–—,.(]|sur\b|$)", t[len(x):], re.I):
                t = LIEN.sub("", t[len(x):].strip(), count=1).strip()
    return t[:1].upper() + t[1:]


CHAPITRE = re.compile(r"\bch(?:ap)?\.\s*(?=\d|[IVX]+\b)", re.I)   # « ch. 3 » : le point couperait la phrase au milieu


def _titre(texte: str, *matiere: str) -> str:
    """Le texte d'une évaluation donnée dans les devoirs, sans « Contrôle » ou « Évaluation : » au début ; le reste ne change pas."""
    if not TETE.match(texte):
        return texte
    tete, _, suite = texte.partition("\n")
    propre = sujet(tete, *matiere)
    if not propre:
        return texte if not suite else _evaluation([suite], [tete], *matiere) if not sujet(suite, *matiere) else (("DS : " if GROS.search(tete) else "") + suite.strip())
    return ("DS : " if GROS.search(tete) and not GROS.search(propre) else "") + propre + ("\n" + suite if suite else "")


def _evaluation(textes: list[str], indices: list[str], *matiere: str) -> str:
    """Le premier texte qui dit sur quoi porte l'évaluation. indices : catégorie et statut du cours, qui disent seulement si c'est un DS.
    « DS : » reste devant, car un DS a une séance de préparation en plus."""
    trouve = next((x for x in (sujet(t, *matiere) for t in textes) if x), SANS_SUJET)
    return (("DS : " if any(GROS.search(t or "") for t in textes + indices) and not GROS.search(trouve) else "") + trouve)[:600]


def _attr(o, nom, defaut=None):
    """Lecture d'un champ de pronotepy : le contenu d'un cours demande une requête de plus, qui peut échouer sans gravité."""
    try:
        v = getattr(o, nom, defaut)
        return defaut if v is None else v
    except Exception:  # noqa: BLE001
        return defaut


def _matiere(o) -> tuple[str, str]:
    brut = _attr(_attr(o, "subject"), "name", "") or ""
    return brut, pretty_subject(brut)


def _h(d) -> str:
    return f"{d.hour}h{d.minute:02d}"


def _une_par_jour(devoirs: list[dict]) -> list[dict]:
    """Deux lignes pour la même évaluation (même matière, même jour) : une seule préparation, et aucun texte perdu."""
    out, evals = [], {}
    for d in devoirs:
        k = (d["due"], d["subject"])
        if d["eval"] and k in evals:
            a = evals[k]
            if a["text"].endswith(SANS_SUJET):
                a["text"] = ("DS : " if GROS.search(a["text"]) and not GROS.search(d["text"]) else "") + d["text"]
            elif not d["text"].endswith(SANS_SUJET):
                a["text"] = (a["text"] + "\n" + d["text"])[:600]
            continue
        if d["eval"]:
            evals[k] = d
        out.append(d)
    return out


def normaliser(lessons: list, homework: list) -> dict:
    """Cours et devoirs de pronotepy -> {"homework": [...], "schedule": [...]}, le format d'ed_fetch."""
    visibles = {}   # à la même heure, Pronote montre le cours au plus grand numéro (remplacement, changement de salle)
    for c in lessons:
        k = c.start
        if k not in visibles or _attr(c, "num", 0) > _attr(visibles[k], "num", 0):
            visibles[k] = c
    schedule = []
    for c in sorted(visibles.values(), key=lambda c: c.start):
        row = {"date": c.start.date().isoformat(), "start": _h(c.start), "end": _h(c.end) if _attr(c, "end") else None, "subject": _matiere(c)[1]}
        if _attr(c, "classroom"):
            row["room"] = re.sub(r"^salle\s+", "", str(c.classroom).strip(), flags=re.I)[:30]
        if _attr(c, "canceled", False):
            row["cancelled"] = "Annulé sur Pronote"
        schedule.append(row)

    devoirs, vus = [], set()
    for h in homework:
        brut, subj = _matiere(h)
        text = CHAPITRE.sub("chapitre ", strip_html(_attr(h, "description", "")))
        due = h.date.isoformat()
        d = {"due": due, "subject": subj, "text": (text or f"Devoir de {subj} (détail sur Pronote)")[:600], "eval": False}
        k = (due, subj, d["text"][:80])
        if k not in vus:
            vus.add(k)
            devoirs.append(dict(d, _brut=brut))
    devoirs = planner.interrogations(devoirs)
    for d in devoirs:
        brut, subj, text = d.pop("_brut"), d["subject"], d["text"]
        if planner.classify(d) == "eval" and not planner.is_cancel_note(d) and text != f"Devoir de {subj} (détail sur Pronote)":
            # « Évaluation de Éducation musicale » et rien d'autre : sujet à trouver ailleurs ; sinon le texte du professeur, sans son en-tête
            d.update(text=(_titre(text, brut, subj) if sujet(text, brut, subj) else _evaluation([text], [], brut, subj))[:600], eval=True)

    # une évaluation peut n'être qu'un repère posé sur un cours : son sujet est dans le contenu du cours, ou dans un devoir du même jour
    faits = set()
    for c in sorted(visibles.values(), key=lambda c: c.start):
        if not _attr(c, "test", False) or _attr(c, "canceled", False):
            continue
        brut, subj = _matiere(c)
        due = c.start.date().isoformat()
        if (due, subj) in faits:   # deux heures de suite : une seule évaluation
            continue
        faits.add((due, subj))
        meme = [d for d in devoirs if d["due"] == due and d["subject"] == subj]
        contenu = _attr(c, "content")
        textes = [_attr(contenu, "title", ""), _attr(contenu, "description", ""), _attr(c, "memo", "")]
        indices = [_attr(contenu, "category", ""), _attr(c, "status", "")]
        annonce = next((d for d in meme if planner.classify(d) == "eval" and not planner.is_cancel_note(d)), None)
        if annonce:   # déjà dans les devoirs : on ne la compte pas deux fois, on complète seulement un sujet absent
            annonce["eval"] = True
            if annonce["text"].endswith(SANS_SUJET):
                annonce["text"] = _evaluation(textes, indices + [annonce["text"]], brut, subj)
            continue
        reviser = [d for d in meme if REVISER.search(d["text"])]
        if len(reviser) == 1 and not any(sujet(t, brut, subj) for t in textes):
            devoirs.remove(reviser[0])   # « Réviser le chapitre 3 » pour ce jour-là : c'est le sujet, pas un devoir de plus
            textes = [reviser[0]["text"]]
        devoirs.append({"due": due, "subject": subj, "text": _evaluation(textes, indices, brut, subj), "eval": True})
    return {"homework": sorted(_une_par_jour(devoirs), key=lambda d: d["due"]), "schedule": schedule}


# ---------------------------------------------------------------- la clé de Pronote, chiffrée sur ce PC

PAR_JOUR, DUREE = 5, 30   # connexions par jour, jours d'essai


class PasRelie(Exception):
    """Aucune famille n'est reliée à Pronote sur ce PC, ou l'essai est terminé."""


class Refus(Exception):
    """Une règle de l'essai, ou une saisie à corriger : le message est écrit pour la famille."""


def dossier() -> str:
    d = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "KidzHomeworks")
    os.makedirs(d, exist_ok=True)
    return d


def _fichier(nom: str) -> str:
    return os.path.join(dossier(), nom)


def _dpapi(donnees: bytes, chiffrer: bool) -> bytes:
    """Chiffrement de Windows : seule la même session, sur le même PC, peut relire."""
    if os.name != "nt":
        raise Refus("La clé de Pronote ne peut être gardée que sur un PC Windows.")
    import ctypes
    from ctypes import wintypes

    class Bloc(ctypes.Structure):
        _fields_ = [("taille", wintypes.DWORD), ("octets", ctypes.POINTER(ctypes.c_char))]
    tampon = ctypes.create_string_buffer(donnees, len(donnees))
    entree, sortie = Bloc(len(donnees), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char))), Bloc()
    f = ctypes.windll.crypt32.CryptProtectData if chiffrer else ctypes.windll.crypt32.CryptUnprotectData
    if not f(ctypes.byref(entree), None, None, None, None, 1, ctypes.byref(sortie)):   # 1 : jamais de fenêtre de Windows
        raise Refus("Windows n'a pas pu " + ("chiffrer" if chiffrer else "relire") + " la clé de Pronote.")
    try:
        return ctypes.string_at(sortie.octets, sortie.taille)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(sortie.octets, ctypes.c_void_p))


def lire_coffre() -> dict:
    """{"debut", "mode", "eleve", "cle"} ; vide si rien n'est relié. L'essai terminé est effacé tout de suite."""
    if not os.path.exists(_fichier("pronote.bin")):
        return {}
    with open(_fichier("pronote.bin"), "rb") as f:
        c = json.loads(_dpapi(f.read(), False).decode())
    if c.get("debut") and date.today() > date.fromisoformat(c["debut"]) + timedelta(days=DUREE):
        if c.get("mode") == "kotsu":   # la base est à nettoyer d'abord : la synchro s'en charge (pronote_kotsu.retirer)
            return dict(c, fini=True, cle=None)
        effacer()
        return {}
    return c


def ecrire_coffre(c: dict) -> None:
    tmp = _fichier("pronote.tmp")
    with open(tmp, "wb") as f:
        f.write(_dpapi(json.dumps(c).encode(), True))
    os.replace(tmp, _fichier("pronote.bin"))   # jamais un fichier à moitié écrit : la clé précédente ne sert plus


def effacer() -> None:
    """La clé et ce qui a été lu."""
    for nom in ("pronote.bin", "pronote.tmp", "pronote-essai.json"):
        if os.path.exists(_fichier(nom)):
            os.remove(_fichier(nom))


def connexions() -> int:
    """Connexions déjà faites aujourd'hui. Compteur à part, en clair : il survit à « tout effacer », sinon la limite ne tiendrait pas."""
    try:
        with open(_fichier("pronote-jour.txt"), encoding="ascii") as f:
            jour, n = f.read().split()
        return int(n) if jour == date.today().isoformat() else 0
    except (OSError, ValueError):
        return 0


def _compter() -> None:
    """Une connexion de plus, notée AVANT d'essayer : un échec compte aussi."""
    n = connexions()
    if n >= PAR_JOUR:
        raise Refus(f"Déjà {PAR_JOUR} connexions à Pronote aujourd'hui, c'est la limite de l'essai. Réessayez demain.")
    with open(_fichier("pronote-jour.txt"), "w", encoding="ascii") as f:
        f.write(f"{date.today().isoformat()} {n + 1}")


def _pronotepy():
    lib = _fichier("pronote-lib")   # installée à part par windows/pronote.ps1, pour s'enlever d'un coup
    if os.path.isdir(lib) and lib not in sys.path:
        sys.path.insert(0, lib)
    import pronotepy
    return pronotepy


# ---------------------------------------------------------------- connexion

def controler_qr(texte: str, eleve: bool = False) -> dict:
    """Le contenu du QR code de Pronote, vérifié avant toute connexion. eleve : le parent et l'élève ont tous les deux accepté ce compte."""
    try:
        qr = json.loads(texte)
        url = urlparse(qr["url"])
        bytes.fromhex(qr["login"]), bytes.fromhex(qr["jeton"])
    except (ValueError, KeyError, TypeError):
        raise Refus("Ce QR code n'est pas celui de Pronote. Prenez celui qui s'affiche après le code à 4 chiffres.") from None
    if url.scheme != "https" or not url.hostname or url.username:
        raise Refus("L'adresse contenue dans ce QR code n'est pas sûre : rien n'a été envoyé.")
    page = url.path.lower()
    if page.endswith("eleve.html") and not eleve:
        raise Refus("C'est le QR code d'un compte élève. L'essai se fait avec le compte parent. En attendant, cochez « C'est le compte de l'élève » : le parent et l'élève doivent être d'accord.")
    if not page.endswith("eleve.html" if eleve else "parent.html"):
        raise Refus("Ce QR code n'est pas celui d'un compte " + ("élève. Décochez « C'est le compte de l'élève » si c'est celui du parent." if eleve else "parent."))
    return qr


def _garder(c: dict, client) -> None:
    """La clé change à chaque connexion : la nouvelle est écrite tout de suite, avant de lire quoi que ce soit."""
    if not getattr(client, "logged_in", True):
        raise Refus("Pronote a refusé la connexion. Le QR code ne sert qu'une fois et ne dure que quelques minutes : faites-en un nouveau.")
    c["cle"] = client.export_credentials()
    ecrire_coffre(c)


def relier(texte_qr: str, code: str, code_compte: str = "", eleve: bool = False) -> object:
    """Première connexion, avec le QR code et le code à 4 chiffres choisi dans Pronote. Rend le client connecté."""
    qr = controler_qr(texte_qr, eleve)
    if not re.fullmatch(r"\d{4}", code or ""):
        raise Refus("Tapez les 4 chiffres que vous venez de choisir dans Pronote.")
    P, ancien = _pronotepy(), lire_coffre()
    if ancien.get("fini"):
        raise Refus("L'essai est terminé. Lancez « Synchro planning » pour tout effacer, puis recommencez.")
    c = {"debut": ancien.get("debut") or date.today().isoformat(), "mode": "essai", "eleve": eleve,
         **{k: ancien[k] for k in ("mode", "famille", "enfant", "prenom", "branche") if k in ancien}}   # relier de nouveau ne rallonge pas l'essai
    _compter()
    try:
        # skip_2fa : sans lui, pronotepy ouvrirait la page des informations personnelles, ce que l'essai interdit
        client = (P.Client if eleve else P.ParentClient).qrcode_login(qr, code, "kotsu-" + uuid.uuid4().hex, account_pin=code_compte or None, device_name="KOTSU", skip_2fa=True)
    except (P.QRCodeDecryptError, UnicodeDecodeError):
        raise Refus("Le code à 4 chiffres ne correspond pas à ce QR code. Vérifiez-le, ou faites un nouveau QR code.") from None
    _garder(c, client)
    return client


def rouvrir(code_compte: str = "") -> object:
    """Connexions suivantes, avec la clé gardée sur ce PC."""
    c = lire_coffre()
    if not c.get("cle"):
        raise PasRelie("Pronote n'est pas relié sur ce PC")
    P = _pronotepy()
    _compter()
    client = (P.Client if c.get("eleve") else P.ParentClient).token_login(**c["cle"], account_pin=code_compte or None, device_name="KOTSU")
    _garder(c, client)
    return client


def lire(client, start: date, end: date, ignorer=None) -> dict:
    """{"students": [{"name", "homework", "schedule"}]}. client : un client pronotepy connecté (compte parent, ou élève)."""
    out = []
    for e in _attr(client, "children", []) or [None]:   # un passage par enfant ; compte élève : lui seul
        nom = (e or client.info).name
        if ignorer and ignorer(nom):
            continue
        if e is not None:
            client.set_child(e)
        out.append({"name": nom, **normaliser(list(client.lessons(start, end)), list(client.homework(start, end)))})
    return {"students": out}


def fermer(client) -> None:
    """Après chaque lecture : garde la dernière clé (pronotepy a pu se reconnecter seul en cours de route), puis ferme la connexion.
    Rien ne la maintient ouverte : pronotepy n'a pas de commande « se déconnecter », Pronote la termine donc faute d'activité."""
    try:
        c = lire_coffre()
        if c.get("cle"):
            ecrire_coffre(dict(c, cle=client.export_credentials()))
    finally:
        s = _attr(_attr(client, "communication"), "session")
        if s is not None:
            s.close()


def fetch(start: str, end: str, ignorer=None, client=None) -> dict:
    """Lecture demandée par la synchro. Pendant l'essai, elle est refusée : les données restent sur ce PC."""
    ouvert = client is None
    if ouvert:
        c = lire_coffre()
        if not c.get("cle"):
            raise PasRelie("Pronote n'est pas relié sur ce PC")
        if c.get("mode") != "kotsu":
            raise PasRelie("Pronote est en essai : les données restent sur ce PC")
        client = rouvrir()
    try:
        return lire(client, date.fromisoformat(start), date.fromisoformat(end), ignorer)
    finally:
        if ouvert:
            fermer(client)
