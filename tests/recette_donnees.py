"""0.42.0 : « Vos données » (durées, télécharger, effacer). Démo, puis vrai PostgreSQL, vraies fonctions, vrai site, vraie synchro ; données fictives.

Usage : python3 tests/base_essai.py essai && python3 tests/recette_donnees.py essai [dossier du site]     (PGHOST, PGPORT, PGUSER comme pour psql)
"""
import asyncio
import functools
import http.server
import json
import os
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI, os.path.join(os.path.dirname(ICI), "scripts")]
from playwright.async_api import async_playwright  # noqa: E402
import mini_base  # noqa: E402
import recette_familles as rf  # noqa: E402   (sa synchro et son petit serveur)
from navigateur import CHROME, DOSSIER  # noqa: E402

BASE, SITE = rf.BASE, rf.SITE
U, API = f"http://127.0.0.1:{rf.P_SITE}/", f"http://127.0.0.1:{rf.P_BASE}"
ok, sql, R = rf.ok, rf.sql, rf.R
SANS_VISITE = "const g=Storage.prototype.getItem;Storage.prototype.getItem=function(k){return String(k).indexOf('kotsu-tour-')===0?'1':g.call(this,k);};"
KOTSU = "Object.keys(localStorage).filter(k=>/kotsu-/.test(k))"


async def telecharger(pg):
    async with pg.expect_download() as d:
        await pg.click("[data-act=data-dl]")
    v = await d.value
    f = os.path.join(DOSSIER, "kotsu-recette-donnees.html")
    await v.save_as(f)
    return v.suggested_filename, open(f, encoding="utf-8").read(), f


async def demo(b):
    for w, h in ((360, 740), (390, 844), (1366, 900)):
        ctx = await b.new_context(viewport={"width": w, "height": h}, service_workers="block", accept_downloads=True)
        await ctx.add_init_script(SANS_VISITE)
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(U + "?demo#parametres")
        await pg.wait_for_timeout(900)
        await pg.click("[data-rgo$='/donnees']")
        await pg.wait_for_timeout(300)
        t = await pg.inner_text("#root")
        ok(f"Démo {w} : les cinq durées", all(x in t for x in ("L’année scolaire en cours et celle d’avant", "Toute la scolarité", "des souvenirs", "Trois mois", "trois mois après")))
        ok(f"Démo {w} : l'effacement est replié", not await pg.locator("#er-pw").is_visible())
        await pg.screenshot(path=os.path.join(DOSSIER, f"donnees-{w}.png"), full_page=True)
        await pg.click("[data-more=erase]>summary")
        await pg.wait_for_timeout(200)
        await pg.screenshot(path=os.path.join(DOSSIER, f"donnees-{w}-ouvert.png"), full_page=True)
        ok(f"Démo {w} : rien ne dépasse, zones à toucher d'au moins 44 px", await pg.evaluate(
            "document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.settings button,.settings summary,.settings input')].filter(x=>x.offsetParent).every(x=>x.getBoundingClientRect().height>=43.5)"))
        nom, html, f = await telecharger(pg)
        ok(f"Démo {w} : fichier à lire, avec les enfants, les devoirs et les livres", nom.startswith("kotsu-mes-donnees-") and nom.endswith(".html") and all(x in html for x in ("Léo", "Inès", "Livres lus", "Retours de professeurs")) and "family_id" not in html, nom)
        p2 = await ctx.new_page()
        ext = []
        p2.on("request", lambda r: ext.append(r.url) if not r.url.startswith(("file:", "data:")) else None)
        await p2.goto("file://" + f)
        await p2.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
        await p2.wait_for_timeout(300)
        ok(f"Démo {w} : le fichier s'ouvre seul, sans internet, et tient dans l'écran", not ext and await p2.evaluate("document.documentElement.scrollWidth<=innerWidth"), (ext, await p2.evaluate("[document.documentElement.scrollWidth,innerWidth]")))
        await p2.evaluate("document.querySelectorAll('details').forEach((d,i)=>d.open=[0,4].includes(i))")
        await p2.screenshot(path=os.path.join(DOSSIER, f"donnees-{w}-fichier.png"))
        await p2.close()
        await pg.fill("#er-pw", "x")
        await pg.click("#er-go")
        await pg.wait_for_timeout(700)
        ok(f"Démo {w} : une dernière question, avec les prénoms", "Effacer toute votre famille" in await pg.inner_text("#conf") and "Léo" in await pg.inner_text("#conf"))
        await pg.screenshot(path=os.path.join(DOSSIER, f"donnees-{w}-question.png"))
        await pg.click("[data-conf=no]")
        await pg.wait_for_timeout(200)
        ok(f"Démo {w} : « Garder » ne change rien", "Combien de temps" in await pg.inner_text("#root"))
        await pg.click("#er-go")
        await pg.wait_for_timeout(700)
        await pg.click("[data-conf=yes]")
        await pg.wait_for_timeout(300)
        ok(f"Démo {w} : écran de fin, qui dit que rien n'est effacé", "Mode démo : rien n’a été effacé" in await pg.inner_text("#root") and not errs, errs)
        await pg.screenshot(path=os.path.join(DOSSIER, f"donnees-{w}-fin.png"))
        await pg.click("[data-act=gone-ok]")
        await pg.wait_for_timeout(900)
        ok(f"Démo {w} : retour à la démo", "Léo" in await pg.inner_text("#root"))
        await ctx.close()


async def reel(b):
    errs = []

    async def appareil():
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, service_workers="block", accept_downloads=True)
        await ctx.add_init_script(mini_base.FAUX_CLIENT.replace("__URL__", API) + SANS_VISITE)
        await ctx.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url and "/lib/supabase" not in r.request.url else r.abort())
        pg = await ctx.new_page()
        pg.set_default_timeout(6000)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(U)
        await pg.wait_for_timeout(600)
        return pg

    async def entrer(pg, i, m):
        await pg.fill("#fid", i)
        await pg.fill("#pw", m)
        await pg.click("#login button")
        await pg.wait_for_timeout(900)

    async def ouvrir(pg):
        await pg.evaluate("location.hash='parametres/donnees'")
        await pg.wait_for_timeout(300)
        if not await pg.locator("#er-pw").is_visible():
            await pg.click("[data-more=erase]>summary")
            await pg.wait_for_timeout(200)

    async def effacer(pg, m):
        await pg.fill("#er-pw", m)
        await pg.click("#er-go")
        await pg.wait_for_timeout(700)
        await pg.click("[data-conf=yes]")
        await pg.wait_for_timeout(1200)
        return await pg.inner_text("#root")
    f1 = sql("select id from families where name='Famille 1'")
    # famille 2 : deux comptes, trois appareils ; un quatrième appareil est partagé avec la famille 1
    for e in ("deux", "deux-bis"):
        sql(f"insert into auth.users(email,raw_user_meta_data) values('{e}@famille.com',jsonb_build_object('invitation',public.invite('Famille 2')))")
    f2 = sql("select id from families where name='Famille 2'")
    sql(f"insert into settings(family_id,key,value) values('{f2}','famille','{{\"children\":[{{\"id\":\"zoe\",\"name\":\"Zoé\",\"level\":\"college\",\"meta\":\"12 ans · 5e\",\"source\":\"aucun\"}}]}}')")
    sql(f"insert into extras(family_id,child,due,subject,text) values('{f2}','zoe',current_date+1,'Français','Lire <b>deux</b> pages')")
    sql(f"insert into teacher_notes(family_id,child,original,teacher) values('{f2}','zoe','Travail sérieux','Mme S. - Français')")
    avant = {t: sql(f"select count(*) from {t} where family_id='{f1}'") for t in ("checks", "extras", "settings", "plans")}
    rc = await asyncio.to_thread(rf.lancer_synchro)
    ok("Synchro avec le ménage : réussie, rien d'effacé", rc == 0 and sql(f"select count(*) from checks where family_id='{f1}'") == avant["checks"], rc)
    a, c, d = await appareil(), await appareil(), await appareil()
    partage = await appareil()
    for x, i, m in ((a, "deux", "mdp-deux"), (c, "deux", "mdp-deux"), (d, "deux-bis", "mdp-bis"), (partage, "deux", "mdp-deux")):
        await entrer(x, i, m)
    ok("Famille 2 : connectée partout", all(["Zoé" in await x.inner_text("#root") for x in (a, c, d, partage)]))
    await partage.evaluate("localStorage.setItem('kotsu-queue',JSON.stringify([{id:'zoe|attente',v:1}]))")
    await partage.locator("[data-act=logout]").first.click()
    await partage.wait_for_timeout(900)
    await entrer(partage, "famille-un", "mdp-un")
    ok("Appareil partagé : la famille 2 est mise de côté", await partage.evaluate("Object.keys(localStorage).some(k=>k.startsWith('@" + f2 + "|'))"))
    await c.evaluate("localStorage.setItem('kotsu-queue',JSON.stringify([{id:'zoe|attente',v:1}]));localStorage.setItem('kotsu-brouillons','{\"x\":1}')")
    await d.locator("[data-act=logout]").first.click()   # déconnecté avant l'effacement : il garde encore son identifiant
    await d.wait_for_timeout(900)
    # télécharger
    await a.evaluate("location.hash='parametres/donnees'")
    await a.wait_for_timeout(300)
    nom, html, _ = await telecharger(a)
    ok("Fichier : les données de la famille, texte protégé, sans code parent ni donnée d'une autre famille", all(x in html for x in ("Zoé", "Travail sérieux", "Mme S. - Français", "Famille « deux »", "&lt;b&gt;deux")) and "Lire <b>deux" not in html and not any(x in html for x in ("Sarah", "parent_lock", "family_id", f2, f1)))
    # refus
    await ouvrir(a)
    t = await effacer(a, "faux")
    ok("Mot de passe faux : rien n'est effacé", "Mot de passe incorrect" in t and sql(f"select count(*) from families where id='{f2}'") == "1", t[-300:])
    await a.evaluate("Object.defineProperty(navigator,'onLine',{value:false,configurable:true})")
    await a.fill("#er-pw", "mdp-deux")
    await a.click("#er-go")
    await a.wait_for_timeout(400)
    ok("Hors ligne : dit, rien n'est effacé", "Pas de réseau" in await a.inner_text("#root") and not await a.locator("#conf").count())
    await a.evaluate("delete navigator.onLine")
    sql("alter function public.effacer_ma_famille() rename to pas_encore")
    t = await effacer(a, "mdp-deux")
    ok("Bloc SQL pas lancé : message clair, rien n'est effacé", "bloc SQL « v0.42.0 »" in t and sql(f"select count(*) from families where id='{f2}'") == "1", t[-300:])
    sql("alter function public.pas_encore() rename to effacer_ma_famille")
    # le jeton seul ne suffit pas : sans mot de passe retapé, la base refuse
    uid = sql("select id from auth.users where email='deux@famille.com'")
    mini_base.CONNEXION[uid] = 1000
    e = await a.evaluate("supabase.createClient().rpc('effacer_ma_famille').then(r=>r.error&&r.error.message)")
    ok("Sans mot de passe retapé : la base elle-même refuse", "Mot de passe à retaper" in (e or ""), e)
    # effacer
    t = await effacer(a, "mdp-deux")
    ok("Effacée : écran de fin", "Votre famille est effacée" in t and "Zoé" not in t, t)
    await a.screenshot(path=os.path.join(DOSSIER, "donnees-reel-fin.png"))
    tables = sql("select string_agg(table_name,',') from information_schema.columns where table_schema='public' and column_name='family_id'").split(",")
    reste = {t: n for t in tables if (n := sql(f"select count(*) from {t} where family_id='{f2}'")) != "0"}
    ok(f"Base : plus rien dans les {len(tables)} tables", not reste and sql(f"select count(*) from families where id='{f2}'") == "0", reste)
    ok("Connexion : les deux comptes ont disparu", sql("select count(*) from auth.users where email like 'deux%'") == "0")
    ok("Appareil : plus rien de la famille", not await a.evaluate(KOTSU) and not await a.evaluate("localStorage.getItem('sb-essai')"), await a.evaluate(KOTSU))
    await a.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    await a.wait_for_timeout(7000)   # le temps des minuteurs de l'appli (messages, relecture)
    ok("Sept secondes après : l'écran de fin est toujours là, rien n'est revenu sur l'appareil", "Votre famille est effacée" in await a.inner_text("#root") and not await a.evaluate(KOTSU), (await a.inner_text("#root"))[:200])
    ok("Famille 1 : rien perdu", {t: sql(f"select count(*) from {t} where family_id='{f1}'") for t in avant} == {**avant, "plans": sql(f"select count(*) from plans where family_id='{f1}'")}, avant)
    await a.click("[data-act=gone-ok]")
    await a.wait_for_timeout(700)
    ok("« Fermer » ramène à la connexion, identifiant oublié", await a.input_value("#fid") == "")
    await entrer(a, "deux", "mdp-deux")
    ok("Le même identifiant ne marche plus", "incorrect" in await a.inner_text(".msg.err"))
    # les autres appareils
    await c.reload()
    await c.wait_for_timeout(1200)
    ok("Autre appareil encore connecté : vidé à l'ouverture", "Votre famille est effacée" in await c.inner_text("#root") and not await c.evaluate(KOTSU), (await c.inner_text("#root"), await c.evaluate(KOTSU)))
    await d.reload()
    await d.wait_for_timeout(1200)
    ok("Appareil déjà déconnecté : vidé aussi", "Votre famille est effacée" in await d.inner_text("#root") and not await d.evaluate(KOTSU), await d.evaluate(KOTSU))
    await partage.reload()
    await partage.wait_for_timeout(1200)
    ok("Appareil partagé : la famille 1 continue, ce qui était à la 2 est parti", "Sarah" in await partage.inner_text("#root") and not await partage.evaluate("Object.keys(localStorage).some(k=>k.startsWith('@" + f2 + "|'))"))
    # une famille bien vivante n'est jamais vidée : simple déconnexion, base injoignable, bloc SQL absent
    await partage.evaluate("localStorage.setItem('kotsu-queue',JSON.stringify([{id:'leo|attente',v:1}]))")
    await partage.locator("[data-act=logout]").first.click()
    await partage.wait_for_timeout(1200)
    n = await partage.evaluate(KOTSU)
    ok("Déconnexion ordinaire : les coches en attente restent", "kotsu-queue" in n and "Quelle famille" in await partage.inner_text("#root"), n)
    sql("alter function public.famille_existe(uuid) rename to pas_encore")
    await partage.reload()
    await partage.wait_for_timeout(900)
    ok("Bloc SQL absent : rien n'est vidé", "kotsu-queue" in await partage.evaluate(KOTSU))
    sql("alter function public.pas_encore(uuid) rename to famille_existe")
    # la synchro : si la famille du PC s'en va, ses identifiants ne servent pas à une autre
    sql("select public.invite('Famille 3')")
    f3 = sql("select id from families where name='Famille 3'")
    sql(f"insert into settings(family_id,key,value) values('{f3}','famille','{{\"children\":[{{\"id\":\"leo\",\"name\":\"Léo\",\"level\":\"college\",\"meta\":\"13 ans · 4e\"}}]}}')")
    sql("select public.effacer_famille('Famille 1')")
    lus = []
    vrai = rf.sf.fake_fetch
    rf.sf.fake_fetch = lambda *x, **k: (lus.append(1), vrai(*x, **k))[1]
    rc = await asyncio.to_thread(rf.lancer_synchro)
    rf.sf.fake_fetch = vrai
    ok("Synchro après le départ de la famille du PC : EcoleDirecte n'est pas ouvert pour une autre", rc == 0 and not lus and sql(f"select count(*) from plans where family_id='{f3}'") != "0", (rc, lus))
    ok("Aucune erreur dans les pages", not errs, errs)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)
        await demo(b)
        await reel(b)
        await b.close()


if __name__ == "__main__":
    for s in (mini_base.servir(BASE, rf.P_BASE, {rf.UN: "mdp-un", "deux@famille.com": "mdp-deux", "deux-bis@famille.com": "mdp-bis"}),
              http.server.ThreadingHTTPServer(("127.0.0.1", rf.P_SITE), functools.partial(rf.Muet, directory=SITE))):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    asyncio.run(main())
    print(f"{sum(R)} sur {len(R)} OK")
    sys.exit(0 if all(R) else 1)
