"""0.44.0 : la présentation à la première connexion. Démo (`?demo&neuve`), puis vraie base d'essai ; données fictives.

Usage : python3 tests/base_essai.py essai && python3 tests/recette_presentation.py essai [dossier du site]
"""
import asyncio
import functools
import http.server
import os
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
TITRES = ["Bienvenue à l’Académie", "Chaque soir, un chemin tout tracé", "Vous ajoutez, ça se range", "Les efforts se voient", "Vous suivez, sans être sur son dos"]
ECRAN = "[...document.querySelectorAll('.pz-s')].findIndex(s=>{const r=s.getBoundingClientRect(),b=document.querySelector('.pz-box').getBoundingClientRect();return Math.abs(r.left-b.left)<2})"
# rien de coupé : le texte ne touche ni les points ni le bouton, le dessin tient dans son cadre
COUPE = """(()=>{const s=document.querySelector('.pz-s.on'),p=s.querySelector('.pz-tx p').getBoundingClientRect(),d=document.querySelector('.pz-dots').getBoundingClientRect(),o=[];
 if(p.bottom>d.top)o.push('texte sous les points');const c=s.querySelector('.pz-sc');if(getComputedStyle(c).display!=='none'){const r=c.getBoundingClientRect();
 [...c.querySelectorAll('.pz-card,.pz-lg')].forEach(e=>{const x=e.getBoundingClientRect();if(x.top<r.top-1||x.bottom>r.bottom+1||x.left<r.left||x.right>r.right)o.push(e.className)})}
 const g=document.querySelector('.pz-go').getBoundingClientRect();if(g.bottom>innerHeight)o.push('bouton');if(document.documentElement.scrollWidth>innerWidth)o.push('largeur');return o})()"""


async def main():
    errs = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)

        async def appareil(adresse, w=390, h=844, base=False, calme="reduce"):
            ctx = await b.new_context(viewport={"width": w, "height": h}, service_workers="block", reduced_motion=calme)
            if base:
                await ctx.add_init_script(mini_base.FAUX_CLIENT.replace("__URL__", API))
            await ctx.route("**/*", lambda r: r.continue_() if "127.0.0.1" in r.request.url and "/lib/supabase" not in r.request.url else r.abort())
            pg = await ctx.new_page()
            pg.set_default_timeout(6000)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(U + adresse)
            await pg.wait_for_timeout(700)
            return pg
        T = lambda pg: pg.inner_text("#root")

        for w, h in ((360, 640), (390, 844), (844, 390), (820, 1180), (1180, 820), (1366, 650), (1366, 900), (1920, 1080)):
            pg = await appareil("?demo&neuve", w, h)
            vus, coupes = [], []
            for i in range(5):
                await pg.wait_for_timeout(150)
                vus.append(await pg.evaluate(ECRAN) == i and TITRES[i] in await pg.inner_text(".pz-s.on"))
                coupes += [(i + 1, x) for x in await pg.evaluate(COUPE)]
                if i < 4:
                    await pg.click("#pz-go")
            ok(f"{w} × {h} : les cinq écrans, dans l'ordre", all(vus), vus)
            ok(f"{w} × {h} : rien de coupé", not coupes, coupes)
            place = await pg.evaluate("(()=>{const b=document.querySelector('.pz-box').getBoundingClientRect(),c=document.querySelector('.pz-s.on .pz-sc').getBoundingClientRect(),t=document.querySelector('.pz-s.on h2').getBoundingClientRect();return [b.width>=innerWidth-1&&b.height>=innerHeight-1,t.left>=c.right]})()")
            ok(f"{w} × {h} : plein écran, {'dessin à côté du texte' if w >= 900 else 'dessin au-dessus du texte'}", place[0] and (h < 561 or place[1] == (w >= 900)), place)   # téléphone couché : pas de dessin
            ok(f"{w} × {h} : dernier écran, plus de « Passer »", not await pg.is_visible("#pz-skip") and await pg.inner_text("#pz-go") == "Ajouter mon premier enfant")
            await pg.context.close()

        pg = await appareil("?demo&neuve", calme="no-preference")
        ok("Aucune mention d'EcoleDirecte", "ecoledirecte" not in (await pg.evaluate("document.getElementById('intro').textContent")).lower())
        ok("Le bouton a le clavier, l'écran est annoncé", await pg.evaluate("document.activeElement.id") == "pz-go")
        await pg.keyboard.press("ArrowRight")
        await pg.wait_for_timeout(900)
        ok("Flèche droite : écran suivant, dit aux lecteurs d'écran", await pg.evaluate(ECRAN) == 1 and "Écran 2 sur 5" in await pg.text_content("#pz-say"))
        await pg.evaluate("document.getElementById('pz-car').scrollTo({left:document.getElementById('pz-car').clientWidth*3,behavior:'auto'})")
        await pg.wait_for_timeout(300)
        ok("Glisser au doigt : le 4e écran, le renard se plie", "pli" in await pg.text_content("#pz-fn") and "Encore" in await pg.text_content("#pz-fn"), await pg.text_content("#pz-fn"))
        await pg.set_viewport_size({"width": 844, "height": 390})
        await pg.wait_for_timeout(400)
        ok("Téléphone tourné : même écran", await pg.evaluate(ECRAN) == 3)
        await pg.set_viewport_size({"width": 390, "height": 844})
        await pg.wait_for_timeout(400)
        await pg.evaluate("KZT.render()")
        ok("L'appli se redessine : on reste au même écran", await pg.evaluate(ECRAN) == 3)
        await pg.click("#pz-skip")
        await pg.wait_for_timeout(300)
        ok("« Passer » : l'accueil d'une famille neuve", "Commencez par votre enfant" in await T(pg) and await pg.locator("#intro").count() == 0)
        await pg.click("text=Revoir la présentation")
        await pg.wait_for_timeout(300)
        ok("« Revoir la présentation » : elle repart du début", await pg.evaluate(ECRAN) == 0)
        for _ in range(4):
            await pg.click("#pz-go")
            await pg.wait_for_timeout(900)
        await pg.click("#pz-go")
        await pg.wait_for_timeout(500)
        ok("Dernier bouton : l'étape 1 de l'ajout", await pg.evaluate("location.hash") == "#parametres/enfants/ajout" and "Étape 1" in await T(pg), (await T(pg))[:200])
        pg = await appareil("?demo")
        ok("Démo ordinaire (trois enfants) : jamais de présentation", await pg.locator("#intro").count() == 0)

        # vraie base
        pg = await appareil("", base=True)
        await pg.fill("#fid", "famille-un")
        await pg.fill("#pw", "mdp-un")
        await pg.click("#login button[type=submit]")
        await pg.wait_for_timeout(1200)
        ok("Famille déjà installée : jamais de présentation", await pg.locator("#intro").count() == 0 and "Léo" in await T(pg))
        code = sql("select public.invite('Famille 2')")
        pg = await appareil("#invitation=" + code, base=True)
        for k, v in (("#fid", "Dupré"), ("#np", "motdepasse-deux"), ("#np2", "motdepasse-deux")):
            await pg.fill(k, v)
        if await pg.locator("#sok").count():
            await pg.check("#sok")
        await pg.click("#signup [type=submit]")
        await pg.wait_for_timeout(1200)
        ok("Famille neuve : la présentation d'abord", await pg.locator("#intro").count() == 1)
        await pg.reload()
        await pg.wait_for_timeout(1000)
        ok("Pas finie, page rechargée : elle revient", await pg.locator("#intro").count() == 1)
        await pg.click("#pz-skip")
        await pg.reload()
        await pg.wait_for_timeout(1000)
        ok("Passée une fois : elle ne revient plus", await pg.locator("#intro").count() == 0 and "Commencez par votre enfant" in await T(pg))
        ok("Aucune erreur dans les pages", not errs, errs)
        await b.close()


if __name__ == "__main__":
    for s in (mini_base.servir(rf.BASE, rf.P_BASE, {rf.UN: "mdp-un"}),
              http.server.ThreadingHTTPServer(("127.0.0.1", rf.P_SITE), functools.partial(rf.Muet, directory=rf.SITE))):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    asyncio.run(main())
    print(f"{sum(R)} sur {len(R)} OK")
    sys.exit(0 if all(R) else 1)
