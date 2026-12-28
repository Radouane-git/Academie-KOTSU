"""La fenêtre « Relier Pronote » (0.48.0) : QR code collé, code à 4 chiffres, clé renouvelée, limites de l'essai, effacement.

Aucun réseau, aucun vrai compte : faux pronotepy dans un dossier temporaire, chiffrement de Windows remplacé. Usage : python3 tests/recette_pronote.py
"""
import asyncio
import base64
import datetime
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

import cv2
from playwright.async_api import async_playwright

from navigateur import CHROME

RACINE = pathlib.Path(__file__).resolve().parent.parent
R = []
FAUX = '''
import datetime, json, os
from types import SimpleNamespace as O
J = os.path.join(os.environ["LOCALAPPDATA"], "appels.json")
def note(x):
    l = json.load(open(J)) if os.path.exists(J) else []
    l.append(x); json.dump(l, open(J, "w"))
class QRCodeDecryptError(Exception): pass
class MFAError(Exception): pass
class PronoteAPIError(Exception): pronote_error_code = 25
def h(d, a): return datetime.datetime.combine(d, datetime.time(a))
class ParentClient:
    logged_in = True
    def __init__(s, n): s.n = n; s.children = [O(name="EXEMPLE Zoé"), O(name="EXEMPLE Tom")]; s.qui = s.premier = s.children[0]
    @classmethod
    def qrcode_login(c, qr, pin, uuid, account_pin=None, client_identifier=None, device_name=None, skip_2fa=False):
        note(["qr", skip_2fa, device_name, uuid.startswith("kotsu-")])
        if pin == "0000": raise QRCodeDecryptError("x")
        if pin == "1111": raise MFAError("x")
        if pin == "2222": raise PronoteAPIError("https://0750000x.index-education.net refus")
        return c(1)
    @classmethod
    def token_login(c, pronote_url, username, password, uuid, account_pin=None, client_identifier=None, device_name=None):
        note(["cle", password]); return c(int(password[3:]) + 1)
    @property
    def communication(s): return O(session=O(close=lambda: open(J + ".ferme", "a").write("x")))
    def export_credentials(s): return dict(pronote_url="https://0750000x.index-education.net/pronote/mobile.parent.html", username="secret-nom", password="cle%d" % s.n, client_identifier="i", uuid="u")
    def set_child(s, e): s.qui = e
    def lessons(s, a, b):
        d = datetime.date.today() + datetime.timedelta(days=3)
        def c(t, mat, test, titre, ann=False): return O(start=h(d, t), end=h(d, t + 1), subject=O(name=mat), test=test, canceled=ann, num=0, content=O(title=titre, description=None, category=None))
        return [c(8, "ED.MUSICALE", True, "Évaluation de Éducation musicale"), c(9, "MATHEMATIQUES", True, "Contrôle : <b>les fractions</b>"), c(10, "SVT", False, None, True)] if s.qui is s.premier else []
    def homework(s, a, b):
        return [O(date=datetime.date.today() + datetime.timedelta(days=9 + i), subject=O(name="ANGLAIS"), description="Exercice %d" % i) for i in range(9)] * (s.qui.name == "EXEMPLE Seul") + [O(date=datetime.date.today() + datetime.timedelta(days=2), subject=O(name="FRANCAIS"), description="Lire <img src=x onerror=alert(1)> le chapitre 2")] if s.qui is s.premier else []
class Client(ParentClient):
    def __init__(s, n): s.n = n; s.info = O(name="EXEMPLE Seul"); s.qui = s.premier = s.info
    @classmethod
    def token_login(c, **k): note(["eleve", k["password"]]); return c(int(k["password"][3:]) + 1)
'''


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond: print("ÉCHEC", nom, "—", str(info)[:300])


def capture(url="https://0750000x.index-education.net/pronote/parent.html", contenu=None):
    t = contenu or json.dumps({"avecPageConnexion": False, "jeton": "ab" * 112, "login": "cd" * 16, "url": url})
    q = cv2.resize(cv2.QRCodeEncoder.create().encode(t), None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST)
    return cv2.imencode(".png", cv2.copyMakeBorder(q, 80, 60, 240, 60, cv2.BORDER_CONSTANT, value=235))[1].tobytes()


async def run():
    tmp = pathlib.Path(tempfile.mkdtemp()); maison = tmp / "KidzHomeworks"; (maison / "pronote-lib").mkdir(parents=True)
    (maison / "pronote-lib" / "pronotepy.py").write_text(FAUX, encoding="utf-8")
    lance = tmp / "lance.py"
    lance.write_text(f"import sys; sys.path.insert(0, {str(RACINE / 'scripts')!r})\nimport pronote_fetch as pf, pronote_fenetre as w\npf._dpapi = lambda b, c: bytes(x ^ 90 for x in b)\nsys.exit(w.main())", encoding="utf-8")
    env = dict(os.environ, LOCALAPPDATA=str(tmp), KOTSU_ESSAI="1", PYTHONUNBUFFERED="1")
    p = subprocess.Popen([sys.executable, str(lance)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    adr = p.stdout.readline().strip()
    base, cle = adr.rsplit("/", 1)
    coffre = lambda: json.loads(bytes(x ^ 90 for x in (maison / "pronote.bin").read_bytes()))
    appels = lambda: json.loads((tmp / "appels.json").read_text()) if (tmp / "appels.json").exists() else []

    def demande(chemin, entetes, corps=b"{}"):
        try: return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(base + chemin, corps, entetes), timeout=5).status
        except urllib.error.HTTPError as e: return e.code
    try:
        ok("Ouverte pour ce PC seulement", base.startswith("http://127.0.0.1:"))
        ok("Sans la clé de l'adresse : refusé", demande("/etat", {}) == 403 and demande("/", {}, None) == 404 and demande("/etat", {"X-Kotsu": "faux"}) == 403)
        ok("Depuis un autre nom de site : refusé", demande("/etat", {"X-Kotsu": cle, "Host": "mechant.example"}) == 403)
        async with async_playwright() as pw:
            b = await pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
            c = await b.new_context(viewport={"width": 900, "height": 1000}); await c.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            pg = await c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: errs.append("dialogue"))
            await pg.goto(adr); await pg.wait_for_timeout(400)

            async def colle(octets):
                await pg.evaluate("""async b=>{const t=new DataTransfer();t.items.add(new File([Uint8Array.from(atob(b),c=>c.charCodeAt(0))],'c.png',{type:'image/png'}));dispatchEvent(new ClipboardEvent('paste',{clipboardData:t}))}""", base64.b64encode(octets).decode())
                await pg.wait_for_timeout(150)
            async def relie(code, octets=None, accord=True):
                await colle(octets or capture()); await pg.fill("#code", code); await pg.set_checked("#accord", accord); await pg.click("#go"); await pg.wait_for_timeout(700)
                return await pg.inner_text("#msg") if await pg.locator("#msg").is_visible() else ""

            ok("Premier écran : pas encore relié", await pg.locator("#non").is_visible() and not await pg.locator("#oui").is_visible())
            await pg.click("#go"); ok("Sans capture : dit quoi faire", "Collez" in await pg.inner_text("#msg"))
            await colle(capture()); await pg.screenshot(path=str(pathlib.Path(tempfile.gettempdir()) / "pronote-1.png"), full_page=True)
            ok("Sans accord du parent : rien n'est tenté", "accord" in await relie("1234", accord=False) and not appels())
            ok("Code incomplet : rien n'est tenté", "4 chiffres" in await relie("12") and not appels())
            blanc = cv2.imencode(".png", cv2.resize(cv2.QRCodeEncoder.create().encode("x")[:1] * 0 + 255, (300, 300)))[1].tobytes()
            ok("Capture sans QR code", "Aucun QR code" in await relie("1234", blanc) and not appels())
            ok("Un autre QR code", "n'est pas celui de Pronote" in await relie("1234", capture(contenu="https://exemple.fr")) and not appels())
            ok("Compte de l'élève sans rien cocher : refusé", "le parent et l'élève doivent être d'accord" in await relie("1234", capture("https://0750000x.index-education.net/pronote/eleve.html")) and not appels())
            ok("Adresse non chiffrée : refusée", "pas sûre" in await relie("1234", capture("http://0750000x.index-education.net/pronote/parent.html")) and not appels())
            ok("Mauvais code à 4 chiffres", "ne correspond pas" in await relie("0000") and not (maison / "pronote.bin").exists())
            m = await relie("2222"); ok("Refus de Pronote : phrase claire, sans l'adresse de l'établissement", "code 25" in m and "arrêtez l'essai" in m and "index-education" not in m, m)
            m = await relie("1234"); ok("Relié", "C'est fait" in m and await pg.locator("#oui").is_visible(), m)
            ok("Ne passe pas par les informations personnelles", appels()[-1] == ["qr", True, "KOTSU", True], appels())
            t = await pg.inner_text("#enf")
            ok("Les deux enfants, et les bons titres", "EXEMPLE Zoé" in t and "EXEMPLE Tom" in t and "Évaluation – Maths : Les fractions" in t and "Éducation musicale : sujet pas encore indiqué" in t and "3 cours lus (annulés : 1) · 1 devoir · 2 évaluations" in t, t)
            ok("Un devoir piégé reste du texte", await pg.locator("#enf img").count() == 0)
            ok("Emploi du temps : heures, matière, cours annulé", "8h00 – 9h00 · Éducation musicale" in t and "10h00 – 11h00 · SVT · ANNULÉ" in t, t)
            r = await pg.inner_text("#rap"); ok("Compte rendu : des nombres seulement", "Enfant 1 : 3 cours, 1 annulés, 1 devoirs, 2 évaluations dont 1 sans sujet" in r and not any(x in r for x in ("EXEMPLE", "Maths", "fractions", "http")), r)
            await pg.click("#cop"); await pg.wait_for_timeout(200); ok("Compte rendu copié", await pg.evaluate("navigator.clipboard.readText()") == r)
            brut = (maison / "pronote.bin").read_bytes(); ok("Clé chiffrée sur le disque", b"secret-nom" not in brut and b"cle1" not in brut and coffre()["cle"]["password"] == "cle1" and coffre()["mode"] == "essai")
            await pg.evaluate("scrollTo(0,0)"); await pg.screenshot(path=str(pathlib.Path(tempfile.gettempdir()) / "pronote-2.png"), full_page=True)
            await pg.reload(); await pg.wait_for_timeout(400); ok("Page rouverte : toujours relié, sans nouvelle connexion, date de lecture dite", "Dernière lecture : " in await pg.inner_text("#info") and await pg.locator("#oui").is_visible() and len(appels()) == 3)
            for n in (1, 2):
                await pg.click("#re"); await pg.wait_for_timeout(500)
                ok(f"Relecture {n} : la clé précédente sert, la nouvelle est gardée", appels()[-1] == ["cle", f"cle{n}"] and coffre()["cle"]["password"] == f"cle{n + 1}", appels())
            ok("Connexion fermée après chaque lecture", (tmp / "appels.json.ferme").read_text() == "xxx")
            ok("Cinq connexions : c'est fini pour aujourd'hui", len(appels()) == 5 and await pg.locator("#re").is_disabled())
            await pg.click("#eff"); ok("Effacer demande confirmation", (maison / "pronote.bin").exists()); await pg.click("#eff"); await pg.wait_for_timeout(400)
            ok("Tout effacer : plus rien sur le PC", sorted(x.name for x in maison.iterdir()) == ["pronote-jour.txt", "pronote-lib"] and await pg.locator("#non").is_visible(), list(maison.iterdir()))
            await pg.reload(); await pg.wait_for_timeout(300); m = await relie("1234"); ok("Effacer ne remet pas le compteur à zéro", "limite de l'essai" in m and len(appels()) == 5, m)
            (maison / "pronote-jour.txt").write_text("2020-01-01 5"); m = await relie("1111"); ok("Double sécurité : explique la case facultative", "code de sécurité" in m, m)
            # compte de l'élève : deux accords, puis la même lecture
            (maison / "pronote-jour.txt").unlink(); n = len(appels()); el = capture("https://0750000x.index-education.net/pronote/eleve.html")
            ok("Case de l'élève cachée au départ", not await pg.locator("#accord_eleve").is_visible())
            await pg.check("#eleve"); m = await relie("1234", el); ok("Compte élève sans l'accord de l'élève : rien n'est tenté", "cocher lui-même" in m and len(appels()) == n, m)
            await pg.check("#accord_eleve"); m = await relie("1234", el, accord=False); ok("Compte élève sans l'accord du parent : rien n'est tenté", "parent doit" in m and len(appels()) == n, m)
            m = await relie("1234"); ok("Case élève avec un QR code parent : refusé", "compte élève" in m and len(appels()) == n, m)
            await pg.screenshot(path=str(pathlib.Path(tempfile.gettempdir()) / "pronote-3.png"), full_page=True)
            m = await relie("1234", el); ok("Compte élève, les deux accords : relié", "C'est fait" in m and "EXEMPLE Seul" in await pg.inner_text("#enf") and coffre()["eleve"] is True, m)
            t = await pg.inner_text("#enf"); ok("Plus de 8 devoirs : tous affichés", all(f"Anglais : Exercice {i}" in t for i in range(9)), t)
            await pg.click("#re"); await pg.wait_for_timeout(500); ok("Relecture : toujours en compte élève", appels()[-1] == ["eleve", "cle1"], appels()[-1])
            await pg.click("#eff"); await pg.click("#eff"); await pg.wait_for_timeout(300)
            await pg.set_viewport_size({"width": 390, "height": 800}); ok("Rien ne dépasse, aucune erreur", await pg.evaluate("document.documentElement.scrollWidth<=innerWidth") and not errs, errs)
            await b.close()

        # la synchro n'a pas le droit de lire pendant l'essai, et l'essai s'efface au bout de 30 jours
        os.environ["LOCALAPPDATA"] = str(tmp); sys.path.insert(0, str(RACINE / "scripts"))
        import pronote_fetch as pf
        pf._dpapi = lambda b, c: bytes(x ^ 90 for x in b)
        def refuse():
            try: pf.fetch("2027-01-04", "2027-01-18")
            except pf.PasRelie as e: return str(e)
        n = len(appels()); ok("Synchro : pas relié", "pas relié" in refuse())
        cle = dict(pronote_url="u", username="n", password="cle1", client_identifier="i", uuid="u")
        jour = lambda k: (datetime.date.today() - datetime.timedelta(days=k)).isoformat()
        pf.ecrire_coffre({"debut": jour(30), "mode": "essai", "cle": cle}); ok("Synchro pendant l'essai : refusée, sans connexion", "restent sur ce PC" in refuse() and len(appels()) == n)
        (maison / "pronote-essai.json").write_text("{}")
        pf.ecrire_coffre({"debut": jour(31), "mode": "essai", "cle": cle}); ok("31e jour : tout est effacé", pf.lire_coffre() == {} and not (maison / "pronote.bin").exists() and not (maison / "pronote-essai.json").exists())
    finally:
        p.terminate(); fin = p.communicate()
    ok("Fenêtre noire : ni nom, ni adresse, ni clé", not any(x in fin[0] + fin[1] for x in ("EXEMPLE", "index-education", "secret-nom", "cle1")), fin)
    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1

sys.exit(asyncio.run(run()))
