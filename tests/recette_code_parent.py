"""0.43.0 : les retours privés ne quittent la base que contre le code parent. Vrai PostgreSQL, vraies fonctions, vrai site ; données fictives.

La base d'essai s'arrête juste avant le bloc : le site doit marcher sans lui, puis avec.
Usage : python3 tests/base_essai.py essai v0.42.0 && python3 tests/recette_code_parent.py essai [dossier du site]
"""
import asyncio
import functools
import hashlib
import http.server
import json
import os
import re
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI]
from playwright.async_api import async_playwright  # noqa: E402
import mini_base  # noqa: E402
import recette_familles as rf  # noqa: E402
from navigateur import CHROME, DOSSIER  # noqa: E402

U, API = f"http://127.0.0.1:{rf.P_SITE}/", f"http://127.0.0.1:{rf.P_BASE}"
ok, sql, R = rf.ok, rf.sql, rf.R
SANS_VISITE = "const g=Storage.prototype.getItem;Storage.prototype.getItem=function(k){return String(k).indexOf('kotsu-tour-')===0?'1':g.call(this,k);};"
GARDE = "JSON.stringify(localStorage)+JSON.stringify(sessionStorage)"
CODE = "4821"


async def main():
    f1 = sql("select id from families where name='Famille 1'")
    sql(f"insert into settings(family_id,key,value) values('{f1}','parent_lock','" + json.dumps({"h": hashlib.sha256(f"sel0:{CODE}".encode()).hexdigest(), "s": "sel0", "at": "2026-11-25"}) + "')")
    sql(f"insert into teacher_notes(family_id,child,original,kid_expect,subject,teacher,shared,date) values('{f1}','leo','PRIVE-1','brouillon parent','Français','Mme S. - Français',false,'2026-12-10'),"
        f"('{f1}','leo','PRIVE-2','Participer davantage','Histoire','M. V. - Histoire',true,'2026-12-11')")
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)

        async def appareil(w=390, h=844):
            ctx = await b.new_context(viewport={"width": w, "height": h}, service_workers="block", accept_downloads=True)
            await ctx.add_init_script(mini_base.FAUX_CLIENT.replace("__URL__", API) + SANS_VISITE)
            await ctx.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url and "/lib/supabase" not in r.request.url else r.abort())
            pg = await ctx.new_page()
            pg.set_default_timeout(6000)
            pg.recu = []

            async def lire(r):
                if API in r.url:
                    try:
                        pg.recu.append(await r.text())
                    except Exception:  # noqa: BLE001 : page rechargée entre-temps
                        pass
            pg.on("response", lire)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(U)
            await pg.wait_for_timeout(500)
            await pg.fill("#fid", "famille-un")
            await pg.fill("#pw", "mdp-un")
            await pg.click("#login button")
            await pg.wait_for_timeout(900)
            return pg

        async def aller(pg, h):
            await pg.evaluate("h=>{location.hash=h}", h)
            await pg.wait_for_timeout(350)

        async def recharger(pg):
            pg.recu.clear()
            await pg.reload()
            await pg.wait_for_timeout(1000)

        async def taper(pg, code, garder=False):
            await aller(pg, "parents/enfants")
            await pg.fill("#u-code", code)
            if garder:
                await pg.check("#u-keep")
            await pg.click("#unlockf button[type=submit]")
            await pg.wait_for_timeout(700)
        txt = lambda pg: pg.inner_text("#root")
        ferme = lambda pg: pg.locator("#unlockf").count()

        async def retours(pg):
            """Le contenu de Retours des professeurs, tout ouvert."""
            await aller(pg, "parents/retours")
            await pg.evaluate("document.querySelectorAll('#root details').forEach(d=>d.open=true)")
            await pg.wait_for_timeout(200)
            return await txt(pg)

        # --- 1. le bloc SQL n'est pas encore lancé : comme avant
        enfant, parent, pc = await appareil(), await appareil(), await appareil(1366, 900)
        await aller(parent, "parents/enfants")
        ok("Avant le bloc : l'espace Parents demande le code", await ferme(parent))
        await taper(parent, "0000")
        ok("Avant le bloc : mauvais code refusé", "Code incorrect" in await txt(parent))
        await taper(parent, CODE, True)
        ok("Avant le bloc : bon code, les retours sont là", "PRIVE-1" in await retours(parent))
        ok("Dès maintenant, l'appareil ne garde plus rien de privé", "PRIVE" not in await enfant.evaluate(GARDE) and "Participer davantage" in await enfant.evaluate(GARDE))

        # --- 2. le bloc est lancé
        bloc = re.split(r"(?m)^(?=-- =+ v0\.43\.0)", open(os.path.join(os.path.dirname(ICI), "supabase", "schema.sql"), encoding="utf-8").read())[1]
        sql(bloc)
        for x in (enfant, parent, pc):
            await recharger(x)
        ok("Téléphone d'enfant : rien de privé n'est reçu", not any("PRIVE" in x for x in enfant.recu) and any("Participer davantage" in x for x in enfant.recu))
        await aller(enfant, "leo/parcours")
        await enfant.evaluate("document.querySelectorAll('#root details').forEach(d=>d.open=true)")
        ok("L'enfant voit toujours le retour qu'on lui montre", "Participer davantage" in await txt(enfant), (await txt(enfant))[:400])
        await aller(parent, "parents/enfants")
        ok("Le code est à retaper une fois, même là où l'espace restait ouvert", await ferme(parent))
        await taper(parent, CODE, True)
        t = await retours(parent)
        ok("Même code : les retours privés et les messages d'origine arrivent", "PRIVE-1" in t and "PRIVE-2" in t, t[:300])
        await parent.locator(".notes-card").screenshot(path=os.path.join(DOSSIER, "code-parent-retours.png"))
        ok("Même sur l'appareil du parent, rien de privé n'est gardé", "PRIVE" not in await parent.evaluate(GARDE))
        await recharger(parent)
        ok("« Rester déverrouillé » tient après une fermeture", "PRIVE-1" in await retours(parent) and not await ferme(parent))
        await taper(pc, CODE)
        ok("PC partagé : ouvert le temps de la visite, la clé n'est pas gardée", "PRIVE-1" in await retours(pc) and await pc.evaluate("localStorage.getItem('kotsu-cle')") is None)

        # --- 3. écrire
        await retours(parent)
        n1 = sql("select id from teacher_notes where original='PRIVE-1'")
        await parent.click(f"[data-editnote='{n1}']")
        await parent.wait_for_timeout(500)
        ok("Modifier : le message d'origine est dans le formulaire", await parent.input_value("#n-orig") == "PRIVE-1")
        await parent.fill("#n-goal", "Relire chaque soir")
        await parent.evaluate("document.getElementById('notef').requestSubmit()")
        await parent.wait_for_timeout(700)
        ok("Modifier : gardé dans la base", sql(f"select goal||'/'||original||'/'||shared from teacher_notes where id='{n1}'") == "Relire chaque soir/PRIVE-1/false")

        async def ajouter(pg, texte):
            await aller(pg, "parents/actions")
            await pg.evaluate("document.querySelector('#notef').closest('details').open=true")
            await pg.select_option("#n-child", "leo")
            await pg.fill("#n-orig", texte)
            await pg.wait_for_timeout(150)
            await pg.evaluate("document.getElementById('notef').requestSubmit()")
            await pg.wait_for_timeout(700)
        await ajouter(parent, "PRIVE-4")
        ok("Ajouter : gardé, privé d'office", sql("select shared from teacher_notes where original='PRIVE-4'") == "f", await txt(parent))
        t = await retours(parent)
        n4 = sql("select id from teacher_notes where original='PRIVE-4'")
        await parent.click(f"[data-delnote='{n4}']")
        await parent.wait_for_timeout(700)
        await parent.click("[data-conf=yes]")
        await parent.wait_for_timeout(600)
        ok("Supprimer : effacé de la base", sql(f"select count(*) from teacher_notes where id='{n4}'") == "0")

        # --- 4. sauvegarde et fichier à lire : complets sur un appareil déverrouillé
        await aller(parent, "parametres/donnees")
        async with parent.expect_download() as d:
            await parent.click("[data-act=data-dl]")
        html = open(await (await d.value).path(), encoding="utf-8").read()
        ok("Fichier « Mes données » : retours privés compris", "PRIVE-1" in html and "PRIVE-2" in html)
        await aller(parent, "parametres/sauvegarde")
        for i in ("#bk-pw", "#bk-pw2"):
            await parent.fill(i, "trois mots au hasard")
        async with parent.expect_download() as d:
            await parent.click("#bk-go")
        f = os.path.join(DOSSIER, "kotsu-recette-code.json")
        await (await d.value).save_as(f)
        sql(f"delete from teacher_notes where id='{n1}'")
        await parent.wait_for_timeout(400)
        await parent.evaluate("document.querySelector('[data-more=bk-imp]').open=true")
        await parent.set_input_files("#imp-file", f)
        await parent.wait_for_timeout(400)
        await parent.fill("#imp-pw", "trois mots au hasard")
        await parent.keyboard.press("Enter")
        await parent.wait_for_timeout(2500)
        await parent.click("[data-imp=yes]")
        await parent.wait_for_timeout(2500)
        ok("Sauvegarde remise : le retour privé effacé est revenu, entier", sql(f"select original||'/'||goal from teacher_notes where id='{n1}'") == "PRIVE-1/Relire chaque soir", await txt(parent))

        # --- 5. changer le code sur un appareil ferme les autres ; la saisie en cours n'est pas perdue
        await aller(pc, "parents/actions")
        await pc.evaluate("document.querySelector('#notef').closest('details').open=true")
        await pc.select_option("#n-child", "leo")
        await pc.fill("#n-orig", "PRIVE-5 en cours")
        await aller(parent, "parametres/code")
        await parent.fill("#l-code", "907300")
        await parent.fill("#l-code2", "907300")
        await parent.click("#lockf button[type=submit]")
        await parent.wait_for_timeout(700)
        ok("Code changé, cet appareil reste ouvert", "Code changé" in await txt(parent) and "PRIVE-1" in await retours(parent), await txt(parent))
        await pc.evaluate("document.getElementById('notef').requestSubmit()")
        await pc.wait_for_timeout(700)
        ok("Autre appareil : le code est redemandé, rien n'est enregistré", await ferme(pc) and "gardé" in await txt(pc) and sql("select count(*) from teacher_notes where original like 'PRIVE-5%'") == "0", await txt(pc))
        await taper(pc, CODE)
        ok("L'ancien code ne marche plus", "Code incorrect" in await txt(pc))
        await pc.fill("#u-code", "907300")
        await pc.click("#unlockf button[type=submit]")
        await pc.wait_for_timeout(700)
        await aller(pc, "parents/actions")
        ok("Nouveau code : le texte en cours est toujours là", await pc.input_value("#n-orig") == "PRIVE-5 en cours")
        await pc.evaluate("document.querySelector('[data-act=lock-now]')||(location.hash='parents')")
        await pc.wait_for_timeout(300)
        await pc.click("[data-act=lock-now]")
        await pc.wait_for_timeout(400)
        await aller(pc, "parents/enfants")
        ok("« Verrouiller » : fermé, la clé ne vaut plus rien dans la base", await ferme(pc) and sql("select count(*) from parent_cles where expire<now()+interval '2 days'") == "0")

        # --- 6. deviner le code
        await aller(enfant, "parents")
        for i in range(5):
            await enfant.fill("#u-code", f"000{i}")
            await enfant.click("#unlockf button[type=submit]")
            await enfant.wait_for_timeout(500)
        ok("Cinq essais ratés : attente annoncée, bouton fermé", re.search(r"Réessayez dans \d+ seconde", await txt(enfant)) and await enfant.locator("#unlockf button[type=submit]").is_disabled(), await txt(enfant))
        await enfant.screenshot(path=os.path.join(DOSSIER, "code-parent-attente.png"))
        await recharger(enfant)
        await taper(enfant, "907300")
        ok("Recharger la page ne remet pas le compteur à zéro, même avec le bon code", await ferme(enfant) and "Réessayez dans" in await txt(enfant), await txt(enfant))
        ok("Un appareil déjà ouvert n'est pas gêné", "PRIVE-1" in await retours(parent))
        sql("update parent_codes set attendre=now()+interval '290 seconds'")
        await recharger(enfant)
        await taper(enfant, "1111")
        ok("Attente longue : dite en minutes", "Réessayez dans 5 minutes" in await txt(enfant), await txt(enfant))
        sql("update parent_codes set attendre=null, essais=0")

        # --- 7. sans réseau, base en panne
        await recharger(enfant)
        await aller(enfant, "parents")
        await enfant.evaluate("Object.defineProperty(navigator,'onLine',{value:false,configurable:true})")
        await enfant.fill("#u-code", "907300")
        await enfant.click("#unlockf button[type=submit]")
        await enfant.wait_for_timeout(300)
        ok("Hors ligne : le code se vérifie avec internet, c'est dit", "se vérifie avec internet" in await txt(enfant))
        await parent.context.route(API + "/**", lambda r: r.abort())
        await recharger(parent)
        t = await retours(parent)
        ok("Parent hors ligne : espace ouvert, retours montrés seulement, et c'est dit", "Hors ligne" in t and "Participer davantage" in t and "PRIVE" not in t, t[:500])
        await parent.context.unroute(API + "/**")
        await parent.context.route(API + "/rest/v1/rpc/parents_lire", lambda r: r.fulfill(status=500, content_type="application/json", body='{"message":"panne"}'))
        pc.recu.clear()
        await pc.context.route(API + "/rest/v1/rpc/parents_lire", lambda r: r.fulfill(status=500, content_type="application/json", body='{"message":"panne"}'))
        await recharger(pc)
        await aller(pc, "parents")
        ok("Base en panne : l'espace Parents reste fermé, jamais ouvert par erreur", await ferme(pc))
        await pc.context.unroute(API + "/rest/v1/rpc/parents_lire")
        await parent.context.unroute(API + "/rest/v1/rpc/parents_lire")

        # --- 8. retirer le code, code oublié
        await recharger(parent)
        await aller(parent, "parametres/code")
        await parent.click("[data-act=lock-off]")
        await parent.wait_for_timeout(700)
        await parent.click("[data-conf=yes]")
        await parent.wait_for_timeout(700)
        ok("Code retiré : dit clairement, et l'écran propose d'en créer un", "Code retiré" in await txt(parent) and "Créer un code parent" in await retours(parent), await txt(parent))
        await recharger(enfant)
        ok("Sans code parent : tout est ouvert, comme avant", "PRIVE-1" in await retours(enfant))
        await aller(enfant, "parametres/code")
        await enfant.fill("#l-code", "5555")
        await enfant.fill("#l-code2", "5555")
        await enfant.click("#lockf button[type=submit]")
        await enfant.wait_for_timeout(600)
        ok("Créer un code : activé", "Code activé" in await txt(enfant))
        await recharger(parent)
        await aller(parent, "parents")
        ok("… et demandé sur les autres appareils", await ferme(parent))
        sql("select public.code_oublie('Famille 1')")
        await recharger(parent)
        await aller(parent, "parents")
        ok("Code oublié : retiré, l'espace s'ouvre", not await ferme(parent))

        ok("Aucune erreur dans les pages", not errs, errs)
        await b.close()


if __name__ == "__main__":
    for s in (mini_base.servir(rf.BASE, rf.P_BASE, {rf.UN: "mdp-un"}),
              http.server.ThreadingHTTPServer(("127.0.0.1", rf.P_SITE), functools.partial(rf.Muet, directory=rf.SITE))):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    asyncio.run(main())
    print(f"{sum(R)} sur {len(R)} OK")
    sys.exit(0 if all(R) else 1)
