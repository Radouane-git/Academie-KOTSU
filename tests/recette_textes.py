"""0.45.0 : mentions légales, conditions, confidentialité ; accord gardé par la base. Démo, puis vraie base d'essai ; données fictives.

La base d'essai s'arrête juste avant le bloc : le site doit marcher sans lui, puis avec.
Usage : python3 tests/base_essai.py essai v0.43.0 && python3 tests/recette_textes.py essai [dossier du site]
"""
import asyncio
import functools
import http.server
import os
import re
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [ICI]
from playwright.async_api import async_playwright  # noqa: E402
import base_essai, mini_base  # noqa: E402,E401
import recette_familles as rf  # noqa: E402
from navigateur import CHROME, DOSSIER  # noqa: E402

U, API = f"http://127.0.0.1:{rf.P_SITE}/", f"http://127.0.0.1:{rf.P_BASE}"
ok, sql, R = rf.ok, rf.sql, rf.R
SANS_VISITE = "const g=Storage.prototype.getItem;Storage.prototype.getItem=function(k){return String(k).indexOf('kotsu-tour-')===0?'1':g.call(this,k);};"
PAGES = {"mentions": "Mentions légales", "cgu": "Conditions d’utilisation", "confidentialite": "Confidentialité",
         "confidentialite/eleve": "Ce que KOTSU sait de toi", "confidentialite/primaire": "Ce que KOTSU sait de toi"}
DEBORDE = "document.documentElement.scrollWidth>innerWidth"
PETITS = "[...document.querySelectorAll('.lg-links a,.lg-links button,.set-back,.lg-tabs button,.sg-ok label,.acc-card .btn')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<43.5).map(e=>e.textContent)"


async def main():
    errs = []
    brut = open(os.path.join(rf.SITE, "textes.js"), encoding="utf-8").read()
    ok("Textes : aucun crochet à compléter, aucune promesse marquée ◆", "◆" not in brut and "[" not in "".join(re.findall(r"`([^`]*)`", brut)))
    ok("Textes : une seule adresse e-mail, celle de l'Académie", re.findall(r"[\w.-]+@[\w-]+\.\w+", brut) == ["contact@academie-kotsu.fr"])
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)

        async def appareil(adresse, w=390, h=844, base=True):
            ctx = await b.new_context(viewport={"width": w, "height": h}, service_workers="block", accept_downloads=True)
            await ctx.add_init_script((mini_base.FAUX_CLIENT.replace("__URL__", API) if base else "") + SANS_VISITE)
            await ctx.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url and "/lib/supabase" not in r.request.url else r.abort())
            pg = await ctx.new_page()
            pg.set_default_timeout(6000)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(U + adresse)
            await pg.wait_for_timeout(900)
            return pg
        T = lambda pg: pg.inner_text("#root")

        async def aller(pg, h):
            await pg.evaluate("h=>{location.hash=h}", h)
            await pg.wait_for_timeout(350)

        # ---- démo
        for w, h in ((360, 640), (390, 844), (820, 1180), (1366, 900)):
            pg = await appareil("?demo", w, h, base=False)
            for k, t in PAGES.items():
                await aller(pg, k)
                x = await T(pg)
                ok(f"{w} px · {k} : titre, date, rien à compléter, rien qui déborde", t in x and "Version du" in x and not re.search(r"\{\w+\}|◆|undefined|\bnull\b", x) and not await pg.evaluate(DEBORDE), x[:200])
                ok(f"{w} px · {k} : boutons d'au moins 44 px", not await pg.evaluate(PETITS), await pg.evaluate(PETITS))
            await pg.context.close()
        pg = await appareil("?demo", base=False)
        await aller(pg, "leo/parcours")
        await pg.evaluate("scrollTo(0,400)")
        y = await pg.evaluate("scrollY")
        await pg.click(".foot >> text=Ce que KOTSU sait de toi")
        await pg.wait_for_timeout(400)
        ok("Espace d'un collégien : sa version", "ton prénom" in (await T(pg)).lower() and await pg.evaluate("location.hash") == "#confidentialite/eleve" and await pg.evaluate("scrollY") == 0)
        await pg.click(".lg-tabs >> text=Primaire")
        await pg.wait_for_timeout(300)
        ok("Onglet Primaire", "À lire avec un parent" in await T(pg))
        await pg.click("[data-legback]")
        await pg.wait_for_timeout(500)
        ok("Retour : la page d'avant, à la même hauteur", await pg.evaluate("location.hash") == "#leo/parcours" and abs(await pg.evaluate("scrollY") - y) < 60, await pg.evaluate("[location.hash,scrollY]"))
        await aller(pg, "accueil")
        ok("Bas de page : les trois liens", await pg.locator(".foot .lg-links a").all_inner_texts() == ["Confidentialité", "Conditions d’utilisation", "Mentions légales"])
        await aller(pg, "parents")
        ok("Démo ordinaire : pas de demande d'accord", await pg.locator(".acc-card").count() == 0)
        pg = await appareil("?demo#mentions", base=False)
        await pg.click("[data-legback]")
        await pg.wait_for_timeout(400)
        ok("Arrivé directement sur un texte : « Retour » mène à l'accueil", "Qui ouvre l’Académie" in await T(pg))
        pg = await appareil("?demo&primaire#malo", base=False)
        for s in ("", "/semaine", "/collection"):
            await aller(pg, "malo" + s)
            ok(f"Primaire{s or '/jour'} : le lien vers sa version", await pg.locator(".lg-links a[href='#confidentialite/primaire']").count() == 1 and not await pg.evaluate(DEBORDE))
        await pg.screenshot(path=os.path.join(DOSSIER, "textes-primaire.png"), full_page=True)
        pg = await appareil("?demo&conditions#parents", base=False)
        await pg.screenshot(path=os.path.join(DOSSIER, "textes-accord.png"))
        await pg.click("[data-act=acc-ok]")
        await pg.wait_for_timeout(300)
        ok("Démo : l'accord se donne en un toucher", await pg.locator(".acc-card").count() == 0 and "c’est noté" in await T(pg))

        # ---- vraie base, bloc SQL pas encore lancé
        pg = await appareil("#cgu")
        ok("Sans compte : le texte s'ouvre par son adresse", "Nous ne promettons pas de résultat" in await T(pg))
        ok("Bloc pas lancé : l'adresse de l'Académie est déjà là", await pg.locator("a[href='mailto:contact@academie-kotsu.fr']").count() > 0)
        an = await appareil("#confidentialite")
        ok("Bloc pas lancé : une phrase qui reste vraie à la place du nom", "la personne qui vous a donné votre code d’invitation" in await T(an))
        await pg.click("[data-legback]")
        await pg.wait_for_timeout(300)
        ok("« Retour » mène à la connexion", await pg.locator("#login").count() == 1)
        await pg.click(".lg-links >> text=Mentions légales")
        await pg.wait_for_timeout(300)
        await pg.click("[data-legback]")
        await pg.wait_for_timeout(300)
        ok("Connexion → texte → connexion", await pg.locator("#login").count() == 1)

        async def entrer(pg, i, m):
            await pg.fill("#fid", i)
            await pg.fill("#pw", m)
            await pg.click("#login button[type=submit]")
            await pg.wait_for_timeout(1000)
        await entrer(pg, "famille-un", "mdp-un")
        await aller(pg, "parents")
        ok("Bloc pas lancé : l'appli marche, aucune demande", "Léo" in await T(pg) and await pg.locator(".acc-card").count() == 0, (await T(pg))[:300])

        # ---- le bloc
        bloc = dict(base_essai.blocs())["v0.45.0"]
        base_essai.psql(rf.BASE, bloc)
        base_essai.psql(rf.BASE, bloc)
        ok("Bloc lancé deux fois sans erreur", True)
        try:
            sql("select public.editeur_regler('Alex Exemple','pas-une-adresse')")
            ok("Adresse de contact fausse : refusée", False)
        except RuntimeError as e:
            ok("Adresse de contact fausse : refusée", "semble fausse" in str(e), e)
        sql("select public.editeur_regler('Alex Exemple','contact@exemple.fr')")
        an = await appareil("#cgu")
        x = await T(an)
        ok("Visiteur : l'adresse de contact, jamais le nom", "contact@exemple.fr" in x and "Alex" not in x, x[:300])

        await pg.reload()
        await pg.wait_for_timeout(1000)
        ok("Famille déjà là : l'accord est demandé dans Parents", await pg.locator(".acc-card").count() == 1)
        await aller(pg, "leo")
        ok("… et jamais dans l'espace d'un enfant", await pg.locator(".acc-card").count() == 0)
        await aller(pg, "confidentialite")
        ok("Famille connectée : elle voit le nom", "Alex Exemple, un particulier" in await T(pg))
        await aller(pg, "cgu")
        ok("Conditions : KOTSU suffit, pas de nom, même pour une famille", "contact@exemple.fr" in await T(pg) and "Alex" not in await T(pg))
        await aller(pg, "parents")
        await pg.click("[data-act=acc-ok]")
        await pg.wait_for_timeout(700)
        f1 = sql("select id from families where name='Famille 1'")
        ok("Accord gardé par la base, avec la version", sql(f"select version||'|'||(at>now()-interval '1 minute') from acceptations where family_id='{f1}'").endswith("|true"))
        await pg.reload()
        await pg.wait_for_timeout(1000)
        ok("Une seule fois : plus rien à la réouverture", await pg.locator(".acc-card").count() == 0)
        await aller(pg, "parametres/donnees")
        ok("Vos données : la date de l'accord", "Conditions acceptées le" in await T(pg))
        async with pg.expect_download() as dl:
            await pg.click("[data-act=data-dl]")
        ok("« Mes données » : l'accord y est", "Conditions acceptées" in open(await (await dl.value).path(), encoding="utf-8").read())

        # triche : autre famille, autre date, effacement
        r = await pg.evaluate("""async()=>{const s=window.supabase.createClient(),o={};
          o.date=(await s.from('acceptations').insert({version:'2020-01-01',at:'2020-01-01'})).error;
          o.editeur=(await s.from('editeur').select('*')).error;
          o.regler=(await s.rpc('editeur_regler',{p_nom:'x',p_contact:''})).error;
          o.del=(await s.from('acceptations').delete().eq('version','2026-12-27')).error;return o;}""")
        ok("La base refuse : date choisie, table « editeur », réglage depuis le site, effacement", all(r.values()), r)

        # ---- nouvelle famille
        code = sql("select public.invite('Famille 2')")
        n = await appareil("#invitation=" + code)
        for k, v in (("#fid", "Dupré"), ("#np", "motdepasse-deux"), ("#np2", "motdepasse-deux")):
            await n.fill(k, v)
        await n.screenshot(path=os.path.join(DOSSIER, "textes-creation.png"), full_page=True)
        ok("Création : rien ne déborde, boutons de 44 px", not await n.evaluate(DEBORDE) and not await n.evaluate(PETITS), await n.evaluate(PETITS))
        await n.click("#signup [type=submit]")
        await n.wait_for_timeout(500)
        ok("Case pas cochée : aucun compte créé", sql("select count(*) from auth.users where email like 'dupr%'") == "0")
        await n.click("[data-legal=confidentialite]")
        await n.wait_for_timeout(500)
        x = await n.inner_text("#legov")
        ok("Le texte s'ouvre par-dessus, avec le nom (code d'invitation valable)", "Alex Exemple" in x and "Vos droits" in x, x[:200])
        await n.click("#legov a[href='#confidentialite']") if await n.locator("#legov a[href='#confidentialite']").count() else None
        await n.keyboard.press("Escape")
        ok("Fermé : tout ce qui est tapé est encore là", await n.locator("#legov").count() == 0 and await n.input_value("#np2") == "motdepasse-deux" and await n.input_value("#fid") == "Dupré" and await n.evaluate("document.activeElement.dataset.legal") == "confidentialite")
        await n.check("#sok")
        await n.fill("#np2", "autre-chose")
        await n.click("#signup [type=submit]")
        await n.wait_for_timeout(300)
        ok("Après une erreur, la case reste cochée", await n.is_checked("#sok"))
        await n.fill("#np", "motdepasse-deux")
        await n.fill("#np2", "motdepasse-deux")
        await n.click("#signup [type=submit]")
        await n.wait_for_timeout(1200)
        f2 = sql("select id from families where name='Famille 2'")
        await n.click("#pz-skip")
        await n.wait_for_timeout(300)
        ok("Compte créé, accord gardé avec lui", "Ajouter mon premier enfant" in await T(n) and sql(f"select count(*) from acceptations where family_id='{f2}'") == "1", (await T(n))[:200])
        ok("Cloison : chaque famille ne voit que son accord", await n.evaluate("async()=>(await window.supabase.createClient().from('acceptations').select('*')).data.length") == 1)
        code3 = sql("select public.invite('Famille 3')")
        sql("insert into auth.users(email,raw_user_meta_data) values('vieux@famille.com',jsonb_build_object('invitation','" + code3 + "'))")
        code4 = sql("select public.invite('Famille 4')")
        sql("insert into auth.users(email,raw_user_meta_data) values('faux@famille.com',jsonb_build_object('invitation','" + code4 + "','conditions','n''importe quoi'))")
        ok("Appli pas à jour, ou version illisible : le compte se crée, l'accord sera demandé", sql("select count(*) from family_members") == "4" and sql("select count(*) from acceptations") == "2")
        sql("select public.effacer_famille('Famille 2')")
        ok("Famille effacée : son accord aussi", sql(f"select count(*) from acceptations where family_id='{f2}'") == "0")
        ok("Aucune erreur dans les pages", not errs, errs)
        await b.close()


if __name__ == "__main__":
    for s in (mini_base.servir(rf.BASE, rf.P_BASE, {rf.UN: "mdp-un"}),
              http.server.ThreadingHTTPServer(("127.0.0.1", rf.P_SITE), functools.partial(rf.Muet, directory=rf.SITE))):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    asyncio.run(main())
    print(f"{sum(R)} sur {len(R)} OK")
    sys.exit(0 if all(R) else 1)
