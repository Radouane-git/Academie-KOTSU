# Trajet de l'école à la maison et tuiles des Actions (0.51), en mode démo, sur 3 largeurs.
# Site servi sur le port 8765 depuis site/. Préversion : python3 tests/recette_trajet.py "http://localhost:8765/preview/?demo"
import asyncio, sys
from navigateur import CHROME, DOSSIER
from playwright.async_api import async_playwright
U = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/?demo"
R = []
def ok(t, c, d=""):
    R.append(bool(c)); print("OK   " if c else "ÉCHEC", t, "" if c else str(d)[:300])

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--disable-background-networking"])
        for w, hh in ((360, 740), (390, 844), (1366, 900)):
            pg = await b.new_page(viewport={"width": w, "height": hh}); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.add_init_script("for(const k of ['parents','parents-enfants','parents-retours','parents-actions','parametres','enfants','accueil'])localStorage.setItem('kotsu-tour-'+k,'1')")
            await pg.goto(U + "#parametres/enfants"); await pg.wait_for_selector("#root h1")
            async def go(h): await pg.evaluate("h=>{location.hash=h}", h); await pg.wait_for_timeout(250)
            async def deborde(): return await pg.evaluate("document.documentElement.scrollWidth>innerWidth")
            # fiche d'un enfant
            await go("parametres/enfants/k/leo"); t = await pg.inner_text("#root")
            ok(f"{w} fiche : trajet affiché", "Trajet de l’école à la maison" in t and "30 min" in t, t[:300])
            if w == 390: await pg.screenshot(path=f"{DOSSIER}/trajet-fiche.png")
            await go("parametres/enfants/k/leo/trajet"); await pg.select_option("#kt", "60"); await pg.wait_for_timeout(250)
            ok(f"{w} trajet changé, curseur gardé", await pg.input_value("#kt") == "60" and await pg.evaluate("document.activeElement.id") == "kt")
            h = await pg.evaluate("document.querySelector('#kt').getBoundingClientRect().height"); ok(f"{w} zone de 44 px", h >= 44, h)
            ok(f"{w} rien ne déborde", not await deborde())
            if w == 390: await pg.screenshot(path=f"{DOSSIER}/trajet-page.png")
            await go("parametres/enfants/k/leo"); ok(f"{w} fiche à jour", "1 h" in await pg.inner_text("[data-rgo='#parametres/enfants/k/leo/trajet']"))
            # ajout : collège puis primaire
            for nom, k, att in (("Zoé", "5e", "45"), ("Tom", "CE1", "0")):
                await go("parametres/enfants/ajout"); await pg.fill("#kd-name", nom); await pg.click(f"[data-kd='k|{k}']"); await pg.click("#next1"); await pg.wait_for_timeout(500)
                await pg.click("#next2"); await pg.wait_for_timeout(500)
                ok(f"{w} ajout {k} : 30 min proposées", await pg.input_value("#kt") == "30")
                await pg.select_option("#kt", att); await pg.wait_for_timeout(250)
                t = await pg.inner_text(".kok"); ok(f"{w} ajout {k} : résumé", ("45 min" if att == "45" else "Aucun trajet") in t, t)
                ok(f"{w} ajout {k} : rien ne déborde", not await deborde())
                if w == 390: await pg.screenshot(path=f"{DOSSIER}/trajet-ajout-{k}.png", full_page=True)
                await pg.click("#add"); await pg.wait_for_timeout(500)
                await go(f"parametres/enfants/k/{'zoe' if nom == 'Zoé' else 'tom'}/trajet"); ok(f"{w} ajout {k} : trajet gardé", await pg.input_value("#kt") == att)
            # A11 : l'écran se redessine juste après le toucher, avant l'événement « toggle »
            await go("parents/actions"); await pg.wait_for_selector("[data-fold=missionf]")
            r = await pg.evaluate("""async()=>{var f=()=>document.querySelector('[data-fold=missionf]'),redessine=()=>window.dispatchEvent(new HashChangeEvent('hashchange')),pause=()=>new Promise(r=>setTimeout(r,200));
              f().querySelector('summary').click();redessine();await pause();var a=f().open;f().querySelector('summary').click();redessine();await pause();return [a,f().open];}""")
            ok(f"{w} tuile : reste ouverte, puis se referme quand on le demande", r == [True, False], r)
            r = await pg.evaluate("""async()=>{var q=x=>document.querySelector('[data-fold='+x+']'),pause=()=>new Promise(r=>setTimeout(r,200));q('missionf').querySelector('summary').click();await pause();
              q('senseif').querySelector('summary').click();window.dispatchEvent(new HashChangeEvent('hashchange'));await pause();return [q('missionf').open,q('senseif').open];}""")
            ok(f"{w} tuiles : une seule ouverte à la fois", r == [False, True], r)
            ok(f"{w} aucune erreur", not errs, errs); await pg.close()
        await b.close()
    print(f"{sum(R)} vérifications réussies sur {len(R)}"); sys.exit(0 if all(R) else 1)
asyncio.run(main())
