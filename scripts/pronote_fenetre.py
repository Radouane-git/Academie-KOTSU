"""La fenêtre « Relier Pronote » : une page ouverte par ce PC, pour ce PC seulement (0.48.0). Lancée par windows/pronote.ps1.

Le parent colle la capture de son QR code et tape le code à 4 chiffres. Rien ne passe par le site, ni par Supabase, ni par GitHub.
Serveur local : 127.0.0.1 seulement, clé au hasard dans l'adresse, exigée à chaque demande ; il s'arrête seul au bout de 30 minutes.
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import platform
import secrets
import sys
import threading
import time
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import planner  # noqa: E402
import pronote_fetch as pf  # noqa: E402
import pronote_kotsu as pk  # noqa: E402

POLICES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "fonts")
CLE, VERROU, VU = secrets.token_urlsafe(24), threading.Lock(), {"t": time.time()}
MAX = 12_000_000   # une capture d'écran


def lire_image(data_url: str) -> str:
    """Le texte du QR code d'une capture. L'image n'est jamais enregistrée."""
    pf._pronotepy() if os.path.isdir(pf._fichier("pronote-lib")) else None   # même dossier de bibliothèques
    import cv2
    import numpy as np
    try:
        im = cv2.imdecode(np.frombuffer(base64.b64decode(data_url.split(",", 1)[1], validate=True), np.uint8), cv2.IMREAD_GRAYSCALE)
    except (IndexError, binascii.Error, cv2.error):
        im = None
    if im is None:
        raise pf.Refus("Cette image ne s'ouvre pas. Refaites la capture.")
    for z in (1, 2, 3, .5):
        texte = cv2.QRCodeDetector().detectAndDecode(im if z == 1 else cv2.resize(im, None, fx=z, fy=z, interpolation=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC))[0]
        if texte:
            return texte
    raise pf.Refus("Aucun QR code lisible dans cette capture. Prenez-le en entier, avec un peu de blanc autour.")


def jour(d: str) -> str:
    return planner.jour_fr(date.fromisoformat(d)) + " " + planner.MOIS[int(d[5:7]) - 1]


def resume(d: dict) -> list[dict]:
    """Ce qui est montré à la famille : quelques nombres, tout le travail à venir et les prochains jours de cours."""
    ici, out = date.today().isoformat(), []
    for s in d["students"]:
        for h in s["homework"]:
            h["genre"] = planner.classify(h)
        cours = {}
        for c in s["schedule"]:
            if c["date"] >= ici:
                cours.setdefault(c["date"], []).append(c)
        futurs = [h for h in s["homework"] if h["due"] >= ici]
        out.append({"nom": s["name"], "cours": len(s["schedule"]), "annules": sum(1 for c in s["schedule"] if c.get("cancelled")),
                    "devoirs": sum(1 for h in s["homework"] if h["genre"] != "eval"), "evals": sum(1 for h in s["homework"] if h["genre"] == "eval"),
                    "lignes": [{"j": jour(h["due"]),
                                "t": ("Évaluation – " if h["genre"] == "eval" else "") + h["subject"] + " : " + planner.short_text(h["text"], 90)} for h in futurs],
                    "jours": [{"j": jour(k), "c": [c["start"] + (" – " + c["end"] if c.get("end") else "") + " · " + c["subject"] + (" · salle " + c["room"] if c.get("room") else "")
                                                   + (" · ANNULÉ" if c.get("cancelled") else "") for c in v]} for k, v in cours.items()]})
    return out


def rapport(d: dict | None, erreur: str = "") -> str:
    """À envoyer pour la mise au point : des nombres, jamais un nom, une matière, un texte ni une adresse."""
    try:
        pf._pronotepy()   # le dossier des programmes doit être connu, même si rien n'a encore été relu
        from importlib.metadata import version
        v = version("pronotepy")
    except Exception:  # noqa: BLE001
        v = "?"
    l = [f"Essai Pronote · {date.today().isoformat()} · pronotepy {v} · Python {platform.python_version()}"]
    if erreur:
        l.append("Erreur : " + erreur)
    for i, s in enumerate((d or {}).get("students", []), 1):
        ev = [h for h in s["homework"] if planner.classify(h) == "eval"]
        l.append(f"Enfant {i} : {len(s['schedule'])} cours, {sum(1 for c in s['schedule'] if c.get('cancelled'))} annulés, {len(s['homework']) - len(ev)} devoirs, "
                 f"{len(ev)} évaluations dont {sum(1 for h in ev if h['text'].endswith(pf.SANS_SUJET))} sans sujet")
    return "\n".join(l)


def expliquer(e: Exception) -> str:
    """La phrase montrée au parent."""
    if isinstance(e, (pf.Refus, pf.PasRelie)):
        return str(e)
    n = type(e).__name__
    if n == "MFAError":
        return "Pronote demande le code de sécurité de votre compte. Tapez-le dans la case facultative, avec un nouveau QR code."
    if n in ("ConnectionError", "Timeout", "ReadTimeout", "ConnectTimeout", "SSLError"):
        return "Pronote est injoignable. Vérifiez la connexion internet, puis recommencez."
    if isinstance(e, ModuleNotFoundError):
        return "Il manque une pièce de l'installation. Fermez tout, puis relancez la commande d'installation."
    return "Pronote n'a pas accepté la connexion, ou sa réponse a changé. Si vous recevez un message de Pronote ou de l'établissement, arrêtez l'essai aujourd'hui."


def base():
    """La base de KOTSU, avec la clé que le lanceur a déchiffrée pour cette fenêtre."""
    if not os.environ.get("SUPABASE_URL") or not os.environ.get("SUPABASE_SERVICE_KEY"):
        raise pf.Refus("Ce PC ne peut pas écrire dans KOTSU : relancez « Relier Pronote » depuis le bureau.")
    import sync
    return sync.Supa(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def lus() -> dict | None:
    if not os.path.exists(pf._fichier("pronote-essai.json")):
        return None
    with open(pf._fichier("pronote-essai.json"), encoding="utf-8") as f:
        return json.load(f)


def agir(chemin: str, q: dict) -> dict:
    if chemin == "/etat":
        c = pf.lire_coffre()
        return etat(c, lus() if c.get("cle") else None)
    if chemin in ("/chercher", "/brancher"):
        d = lus()
        choix = pk.candidats(base(), [s["name"] for s in d["students"]]) if d else []
        if not choix:
            raise pf.Refus("Aucun enfant de ce prénom dans KOTSU. La famille doit d'abord créer son compte et ajouter l'enfant, avec le même prénom que dans Pronote.")
        if chemin == "/chercher":
            return dict(etat(pf.lire_coffre(), d), choix=choix)
        if q.get("signe") is not True:
            raise pf.Refus("Cochez d'abord la case : l'accord écrit doit être signé par vous trois.")
        x = next((x for x in choix if x["famille"] == q.get("famille") and x["enfant"] == q.get("enfant")), None)
        if not x:
            raise pf.Refus("Choisissez l'enfant dans la liste.")
        pk.brancher(base(), x["famille"], x["enfant"], x["prenom"])
        return dict(etat(pf.lire_coffre(), d), dit="C'est branché. Lancez « Synchro planning » : les devoirs et l'emploi du temps arrivent dans KOTSU.")
    if chemin == "/effacer":
        if pf.lire_coffre().get("mode") == "kotsu" and not pk.arreter(base()):
            return dict(etat({}, None), dit="Pronote n'est plus lu : la clé est détruite. KOTSU n'a pas répondu : lancez « Synchro planning » pour finir d'effacer.")
        pf.effacer()
        return dict(etat({}, None), dit="Tout est effacé de ce PC : la clé de Pronote et ce qui a été lu. Dans Pronote, changez aussi votre mot de passe, comme prévu dans l'accord.")
    if chemin == "/relier":
        if q.get("accord") is not True:
            raise pf.Refus("Le parent doit d'abord cocher la case de son accord.")
        eleve = q.get("eleve") is True
        if eleve and q.get("accord_eleve") is not True:
            raise pf.Refus("C'est le compte de l'élève : il doit cocher lui-même sa case. Sans son accord, on ne fait pas l'essai.")
        client = pf.relier(lire_image(str(q.get("image") or "")), str(q.get("code") or "").strip(), str(q.get("compte") or "").strip(), eleve)
    elif chemin == "/relire":
        client = pf.rouvrir(str(q.get("compte") or "").strip())
    else:
        raise KeyError(chemin)
    try:
        d = pf.lire(client, date.today() - timedelta(days=14), date.today() + timedelta(days=21))
    finally:
        pf.fermer(client)   # jamais connecté en dehors d'une lecture
    with open(pf._fichier("pronote-essai.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    return etat(pf.lire_coffre(), d)


def etat(c: dict, d: dict | None) -> dict:
    ok = bool(c.get("cle"))
    fin = date.fromisoformat(c["debut"]) + timedelta(days=pf.DUREE) if ok else None
    return {"relie": ok, "kotsu": c.get("mode") == "kotsu", "prenom": c.get("prenom", ""), "reste": pf.PAR_JOUR - pf.connexions(), "lu": time.strftime("%d/%m à %Hh%M", time.localtime(os.path.getmtime(pf._fichier("pronote-essai.json")))) if d else "", "fin": f"{fin.day} {planner.MOIS[fin.month - 1]}" if fin else "",
            "enfants": resume(d) if d else [], "rapport": rapport(d) if d else ""}


PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Relier Pronote · KOTSU</title><style>
@font-face{font-family:A;src:url(/p/atkinson-400.woff2)}@font-face{font-family:A;font-weight:700;src:url(/p/atkinson-700.woff2)}@font-face{font-family:U;font-weight:500 900;src:url(/p/unbounded.woff2)}@font-face{font-family:D;src:url(/p/dela-gothic-one.woff2)}
*{box-sizing:border-box}body{margin:0;background:#F6F8F8;color:#0D3B45;font:17px/1.5 A,system-ui,sans-serif}header{background:#fff;border-bottom:2px solid #DCE7E6;padding:12px 20px;font:24px D,sans-serif}
main{max-width:680px;margin:auto;padding:24px 16px 48px}h1{font:800 28px/1.2 U,sans-serif;margin:0 0 8px}h2{font:700 18px/1.3 U,sans-serif;margin:0 0 6px}section{background:#fff;border:2px solid #DCE7E6;border-radius:18px;padding:18px;margin:14px 0}
p{margin:6px 0}button{font:700 17px A,sans-serif;min-height:48px;padding:10px 20px;border-radius:14px;border:2px solid #0D3B45;background:#0D3B45;color:#fff;cursor:pointer}button.s{background:#fff;color:#0D3B45}button:disabled{opacity:.5;cursor:default}
:focus-visible{outline:3px solid #B83E25;outline-offset:2px}#zone{display:block;width:100%;border:2px dashed #0E5E6F;border-radius:14px;padding:18px;text-align:center;min-height:90px;background:#F6F8F8;color:#0D3B45}#zone img{max-width:180px;max-height:180px;display:block;margin:8px auto 0}
label{display:block;margin:10px 0}input[type=text],input[type=password]{font:700 20px A;min-height:48px;width:170px;padding:8px 12px;border:2px solid #0D3B45;border-radius:12px;display:block;margin-top:4px}label.c{display:flex;gap:12px;align-items:flex-start}label.c input{width:24px;height:24px;flex:none;margin:2px 0}
#msg{border-left:6px solid #B83E25;background:#FFF3F0;border-radius:12px;padding:12px 16px}#msg.ok{border-color:#0E5E6F;background:#E8F3F3}#msg:empty{display:none}.n{color:#48656B}ul{padding-left:20px;margin:8px 0}li{margin:4px 0}h3{font:700 16px A;margin:16px 0 4px}.x{color:#B83E25}summary{cursor:pointer;min-height:44px;padding:10px 0;font-weight:700}.b{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}[hidden]{display:none!important}
</style></head><body><header>KOTSU</header><main><h1>Relier Pronote</h1><p id="ou">Un essai de 30 jours. Tout reste sur cet ordinateur : rien n'est envoyé dans KOTSU.</p><p id="msg" role="alert"></p>
<div id="non" hidden>
<section><h2>1. Affichez votre QR code</h2><p>Dans un autre onglet, ouvrez Pronote comme d'habitude, par l'ENT. En haut, à côté de votre nom, cliquez sur le petit QR code. Choisissez un code à 4 chiffres : un grand QR code s'affiche.</p></section>
<section><h2>2. Collez-le ici</h2><p>Appuyez sur <b>Windows + Maj + S</b> et entourez le QR code. Revenez sur cette page, puis appuyez sur <b>Ctrl + V</b>.</p><button type="button" id="zone" class="s">La capture apparaîtra ici.<br>Vous pouvez aussi cliquer pour choisir une image.</button><input type="file" id="f" accept="image/*" hidden></section>
<section><h2>3. Reliez</h2><label>Les 4 chiffres choisis dans Pronote<input type="text" id="code" inputmode="numeric" maxlength="4" autocomplete="off"></label>
<label>Code de sécurité du compte <span class="n">(seulement si Pronote vous en a déjà fait créer un)</span><input type="password" id="compte" autocomplete="off"></label>
<label class="c"><input type="checkbox" id="eleve"><span>C'est le compte de l'élève, en attendant l'accès parent.</span></label>
<label class="c" id="lae" hidden><input type="checkbox" id="accord_eleve"><span><b>L'élève :</b> je suis d'accord, je me suis connecté moi-même et je peux arrêter à tout moment.</span></label>
<label class="c"><input type="checkbox" id="accord"><span><b>Le parent :</b> j'accepte cet essai. Je sais que cet accès n'est pas officiel et que Pronote le déconseille.</span></label><div class="b"><button type="button" id="go">Relier Pronote</button></div></section></div>
<div id="oui" hidden><section><h2>Pronote est relié</h2><p id="info"></p><div class="b"><button type="button" id="re">Relire maintenant</button><button type="button" class="s" id="eff">Arrêter et tout effacer</button></div></section><section id="bk"><h2>Afficher dans KOTSU</h2><p>Les devoirs, les évaluations et l'emploi du temps iront dans l'espace de la famille, à chaque synchro.</p><label class="c"><input type="checkbox" id="signe"><span>L'accord écrit est signé par le créateur, le parent et l'élève.</span></label><div class="b"><button type="button" class="s" id="ch">Chercher l'enfant dans KOTSU</button></div><div id="cx" class="b"></div></section><div id="enf"></div>
<section><h2>Compte rendu pour la mise au point</h2><p class="n">Seulement des nombres : aucun nom, aucune matière, aucun texte.</p><p id="rap" style="white-space:pre-line"></p><div class="b"><button type="button" class="s" id="cop">Copier le compte rendu</button></div></section></div>
<p class="n">Vous pouvez fermer cette page à la fin. Le programme s'arrête seul au bout de 30 minutes.</p>
</main><script>
const K="__CLE__",$=i=>document.getElementById(i);let img="",sur=0;
const dit=(t,ok)=>{$("msg").textContent=t||"";$("msg").className=ok?"ok":"";if(t)$("msg").scrollIntoView({block:"center"})};
const s_=(n,a,b)=>n+" "+(n>1?b:a);
const el=(t,x)=>{const e=document.createElement(t);e.textContent=x;return e};
function montre(d){$("ou").textContent=d.kotsu?"Un essai de 30 jours. Les devoirs et l'emploi du temps de "+d.prenom+" vont dans l'espace KOTSU de sa famille.":"Un essai de 30 jours. Tout reste sur cet ordinateur : rien n'est envoyé dans KOTSU.";$("bk").hidden=d.kotsu;$("cx").replaceChildren(...(d.choix||[]).map(x=>{const b=el("button","Envoyer vers "+x.prenom+" ("+x.nom_famille+")");b.type="button";b.onclick=()=>va("/brancher",{famille:x.famille,enfant:x.enfant,signe:$("signe").checked},b);return b}));$("non").hidden=d.relie;$("oui").hidden=!d.relie;$("info").textContent=(d.lu?"Dernière lecture : "+d.lu+". ":"")+"Essai jusqu'au "+d.fin+". Connexions encore possibles aujourd'hui : "+d.reste+".";$("re").disabled=d.reste<1;$("rap").textContent=d.rapport;$("enf").replaceChildren(...d.enfants.map(e=>{const s=document.createElement("section"),u=document.createElement("ul");s.append(el("h2",e.nom),el("p",s_(e.cours,"cours lu","cours lus")+(e.annules?" (annulés : "+e.annules+")":"")+" · "+s_(e.devoirs,"devoir","devoirs")+" · "+s_(e.evals,"évaluation","évaluations")));e.lignes.forEach(l=>{const li=el("li","");li.append(el("b",l.j),document.createTextNode(" · "+l.t));u.append(li)});s.append(el("h3","À rendre"),e.lignes.length?u:el("p","Aucun devoir à venir pour l'instant."),el("h3","Emploi du temps"));const js=e.jours.map(j=>{const b=el("div",""),l=el("ul","");b.append(el("b",j.j));j.c.forEach(c=>{const li=el("li",c);if(/ANNULÉ$/.test(c))li.className="x";l.append(li)});b.append(l);return b});s.append(...(js.length?js.slice(0,5):[el("p","Aucun cours à venir.")]));if(js.length>5){const p=document.createElement("details");p.append(el("summary","Voir les jours suivants ("+(js.length-5)+")"),...js.slice(5));s.append(p)}return s}));if(d.dit)dit(d.dit,true)}
async function va(p,q,b){if(b){b.disabled=true;b.dataset.t=b.textContent;b.textContent="Un instant…"}dit("");try{const r=await fetch(p,{method:"POST",headers:{"Content-Type":"application/json","X-Kotsu":K},body:JSON.stringify(q||{})}),d=await r.json();if(b){b.disabled=false;b.textContent=b.dataset.t}if(d.erreur){if(d.etat)montre(d.etat);dit(d.erreur)}else montre(d);return !d.erreur}catch(e){if(b){b.disabled=false;b.textContent=b.dataset.t}dit("Le programme est arrêté. Relancez « Relier Pronote » depuis le bureau.")}}
function image(f){if(!f||!/^image\\//.test(f.type))return;const r=new FileReader;r.onload=()=>{img=r.result;const i=new Image;i.src=img;i.alt="Votre capture";$("zone").replaceChildren("Capture reçue",i)};r.readAsDataURL(f)}
addEventListener("paste",e=>{const x=[...e.clipboardData.items].find(i=>i.type.startsWith("image/"));if(x){e.preventDefault();image(x.getAsFile())}});
$("zone").onclick=()=>$("f").click();$("f").onchange=e=>image(e.target.files[0]);
$("go").onclick=async()=>{if(!img)return dit("Collez d'abord la capture du QR code.");const ok=await va("/relier",{image:img,code:$("code").value,compte:$("compte").value,accord:$("accord").checked,eleve:$("eleve").checked,accord_eleve:$("accord_eleve").checked},$("go"));$("code").value=$("compte").value="";if(ok){img="";$("zone").textContent="La capture apparaîtra ici.";dit("C'est fait : Pronote est relié sur ce PC.",true)}};
$("eleve").onchange=()=>{$("lae").hidden=!$("eleve").checked;$("accord_eleve").checked=false};
$("ch").onclick=()=>va("/chercher",{},$("ch"));
$("re").onclick=()=>va("/relire",{},$("re"));
$("eff").onclick=()=>{if(!sur){sur=1;$("eff").textContent="Oui, tout effacer";setTimeout(()=>{sur=0;$("eff").textContent="Arrêter et tout effacer"},6000);return}sur=0;va("/effacer").then(()=>$("eff").textContent="Arrêter et tout effacer")};
$("cop").onclick=()=>navigator.clipboard.writeText($("rap").textContent).then(()=>dit("Compte rendu copié.",true),()=>dit("Sélectionnez le texte, puis Ctrl + C."));
va("/etat");
</script></body></html>"""


class Page(BaseHTTPRequestHandler):
    def log_message(self, *a):   # rien dans la fenêtre noire : l'adresse contient la clé
        pass

    def _rend(self, code: int, corps: bytes, genre: str) -> None:
        self.send_response(code)
        for k, v in (("Content-Type", genre), ("Content-Length", str(len(corps))), ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
                     ("Content-Security-Policy", "default-src 'none'; img-src data:; font-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corps)

    def _chez_nous(self) -> bool:
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_address[1]}"

    def do_GET(self):
        nom = self.path[3:] if self.path.startswith("/p/") else ""
        if self._chez_nous() and nom in ("atkinson-400.woff2", "atkinson-700.woff2", "unbounded.woff2", "dela-gothic-one.woff2"):
            with open(os.path.join(POLICES, nom), "rb") as f:
                return self._rend(200, f.read(), "font/woff2")
        if not self._chez_nous() or not secrets.compare_digest(self.path, "/" + CLE):
            return self._rend(404, b"", "text/plain")
        self._rend(200, PAGE.replace("__CLE__", CLE).encode(), "text/html; charset=utf-8")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not self._chez_nous() or not secrets.compare_digest(self.headers.get("X-Kotsu") or "", CLE) or n > MAX:
            return self._rend(403, b"{}", "application/json")
        q = self.rfile.read(n)
        with VERROU:   # une seule connexion à la fois
            VU["t"] = time.time()
            try:
                r = agir(self.path, json.loads(q or b"{}"))
            except Exception as e:  # noqa: BLE001 : le parent voit une phrase, la fenêtre noire seulement le type d'erreur
                code = getattr(e, "pronote_error_code", None)
                nom = type(e).__name__ + (f" (code {code})" if code is not None else "")
                print("Échec :", nom)
                r = {"erreur": expliquer(e)}
                if not isinstance(e, pf.Refus):
                    r["erreur"] += f" [{nom}]"
                try:
                    r["etat"] = agir("/etat", {})
                except Exception:  # noqa: BLE001
                    pass
        self._rend(200, json.dumps(r, ensure_ascii=False).encode(), "application/json; charset=utf-8")


def main() -> int:
    s = ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("KOTSU_PORT") or 0)), Page)
    adresse = f"http://127.0.0.1:{s.server_address[1]}/{CLE}"

    def arret():
        while time.time() - VU["t"] < 1800:
            time.sleep(5)
        s.shutdown()
    threading.Thread(target=arret, daemon=True).start()
    if os.environ.get("KOTSU_ESSAI"):   # tests
        print(adresse, flush=True)
    else:
        print("La page « Relier Pronote » s'ouvre dans votre navigateur. Laissez cette fenêtre ouverte, puis fermez-la à la fin.")
        webbrowser.open(adresse)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
