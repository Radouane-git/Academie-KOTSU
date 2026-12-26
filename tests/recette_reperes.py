# Recette de la 0.40.0 : savoir où l'on est, comment revenir, et choisir sa couleur (A15 à A22, 1.1, E20, E34).
# Site servi sur le port 8765 depuis site/. Préversion : python3 tests/recette_reperes.py "http://localhost:8765/preview/?demo"
# Rejoue un mardi d'école (15/12/2026), à l'heure voulue, avec la démo recalculée pour ce jour-là : le résultat ne dépend pas de la date du test.
import asyncio, datetime, json, pathlib, re, sys
from playwright.async_api import async_playwright
from navigateur import CHROME
U = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/?demo"
SITE = pathlib.Path(__file__).resolve().parent.parent / "site" / ("preview" if "/preview/" in U else "")
KEYS = ["accueil", "jour", "semaine", "edt", "livres", "parcours", "equipe", "parents", "parents-enfants", "parents-retours", "parents-actions", "bilan",
        "conseils", "parametres", "enfants", "ori-jour", "ori-semaine", "ori-collection"]
J = "2026-12-15"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import demo_data  # noqa: E402
DEMO = json.dumps(demo_data.demo(datetime.date.fromisoformat(J)), ensure_ascii=False)
R = []


def ok(nom, cond, info=""):
    R.append(("OK " if cond else "ÉCHEC ") + nom + (" — " + str(info) if info != "" else ""))


async def run():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        async def page(h="leo", heure="17:45", taille=(390, 844), url=U, jour=J):
            c = await b.new_context(viewport={"width": taille[0], "height": taille[1]}, has_touch=taille[0] < 800)
            await c.add_init_script("if(!sessionStorage.getItem('init')){sessionStorage.setItem('init','1');localStorage.clear();for(const k of %s)localStorage.setItem('kotsu-tour-'+k,'1');localStorage.setItem('kotsu-hint-check','1')}" % json.dumps(KEYS))
            await c.clock.set_fixed_time(datetime.datetime.fromisoformat(f"{jour}T{heure}:00"))
            await c.route("**/demo.json*", lambda route: route.fulfill(status=200, content_type="application/json", body=DEMO))
            pg = await c.new_page(); pg.set_default_timeout(4000); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
            await pg.goto(url + "#" + h); await pg.wait_for_timeout(900)
            return pg

        async def T(pg, s): return re.sub(r"\s+", " ", (await pg.locator(s).first.text_content())).strip() if await pg.locator(s).count() else ""
        async def H(pg): return await pg.evaluate("location.hash")
        async def pause(pg, n=350): await pg.wait_for_timeout(n)

        async def bloc(nom, f):   # une version sans la nouveauté note ÉCHEC et passe à la suite
            try: await f()
            except Exception as e: ok(nom + " : parcours interrompu", False, str(e).split("\n")[0][:140])

        async def a15():
            pg = await page()
            now = await T(pg, ".step.now"); ok("A15 · 17h45 : la mission mise en avant est du soir", re.search(r"· (1[7-9]|2\d)h", now), now[:60])
            ok("A15 · la révision du matin reste à sa place", "7h20 · Pas cochée ce matin" in await T(pg, ".path"))
            ok("A15 · et « Commencer » reste visible sans défiler", await pg.evaluate("document.querySelector('.step-go').getBoundingClientRect().bottom<=document.querySelector('.secnav').getBoundingClientRect().top"))
            pg = await page(heure="07:10"); ok("A15 · à 7h10, c'est elle qu'il faut faire", "À faire maintenant · 7h20" in await T(pg, ".step.now"), await T(pg, ".step.now .st-t"))
            pg = await page(heure="13:00"); ok("A15 · à 13h, celle du soir est annoncée comme la prochaine, sans fausse urgence", "Prochaine mission · 18h00" in await T(pg, ".step.now"), await T(pg, ".step.now .st-t"))
            pg = await page(heure="20:30")
            for _ in range(20):   # tout cocher sauf le matin : il reste la mission à rattraper
                l = pg.locator(".path .step:not(.done) .chk:not(:checked)")
                ids = await l.evaluate_all("l=>l.map(x=>x.dataset.id).filter(i=>!/relire-la-fiche/.test(i))")
                if not ids: break
                await pg.locator(f'.chk[data-id="{ids[0]}"]').click(); await pause(pg, 60)
            while await pg.locator('.rel .chip[aria-pressed="false"]').count(): await pg.locator('.rel .chip[aria-pressed="false"]').first.click(); await pause(pg, 40)
            ok("A15 · le soir, s'il ne reste qu'elle : « À rattraper »", "À rattraper · prévue à 7h20" in await T(pg, ".step.now"), await T(pg, ".step.now .st-t"))
            await pg.locator(".step.now .chk").click(); await pause(pg); ok("A15 · puis la journée est bouclée", "JOURNÉE BOUCLÉE" in await T(pg, ".pathcard"))
            ok("A15 · sans erreur", not pg.errs, pg.errs[:1])

        async def a16():
            pg = await page("leo/semaine")
            await pg.click('[data-wstep="-1"]'); await pause(pg); await pg.click('.secnav a[href="#leo"]'); await pause(pg)
            ok("A16 · semaine d'avant dans Ma semaine, puis « Aujourd'hui » : le jour même", await pg.locator(".dchip.is-today[aria-pressed=true]").count() == 1, await T(pg, ".kid-hero h1"))
            await pg.locator(".dchip").first.click(); await pause(pg)
            ok("A16 · un autre jour montre « Revenir à aujourd'hui »", await pg.locator(".today-back").is_visible())
            await pg.click(".today-back"); await pause(pg); ok("A16 · qui ramène au jour même, et disparaît", await pg.locator(".dchip.is-today[aria-pressed=true]").count() == 1 and await pg.locator(".today-back").count() == 0)
            await pg.locator(".dchip").first.click(); await pause(pg); await pg.click('.secnav a[href="#leo"]'); await pause(pg)
            ok("A16 · toucher « Aujourd'hui » en y étant déjà ramène au jour même", await pg.locator(".dchip.is-today[aria-pressed=true]").count() == 1)
            await pg.evaluate("document.querySelector('.prof[data-view=parents]').click()"); await pause(pg); await pg.click('[data-wstep="-1"]'); await pause(pg); t = await T(pg, ".weekbar h1")
            await pg.evaluate("location.hash='#leo'"); await pause(pg); ok("A16 · changer de semaine dans Parents ne change pas Aujourd'hui", await pg.locator(".dchip.is-today[aria-pressed=true]").count() == 1)
            await pg.go_back(); await pause(pg); ok("A16 · et Parents garde sa semaine au retour", t != "" and await T(pg, ".weekbar h1") == t, t)
            await pg.evaluate("document.querySelectorAll('.ov .cell')[2].click()"); await pause(pg); ok("A16 · une case du tableau ouvre bien ce jour-là", await pg.locator(".today-back").count() == 1, await T(pg, ".kid-hero h1"))
            ok("A16 · sans erreur", not pg.errs, pg.errs[:1])

        async def a17():
            for ta in ((390, 844), (360, 740), (360, 640)):
                pg = await page(taille=ta); n = f"A17 · {ta[0]}×{ta[1]}"
                await pg.click(".step-go"); await pause(pg)
                ok(n + " : « C'est fait » visible, conseil affiché avant", await pg.evaluate("(()=>{const r=document.querySelector('[data-fdone]').getBoundingClientRect();return r.bottom<=innerHeight&&!!document.querySelector('.focus .tipbox')})()"))
                await pg.click("[data-fdone]"); await pause(pg)
                hors = await pg.evaluate("""[...document.querySelectorAll('.focus footer button')].filter(b=>{const r=b.getBoundingClientRect();return r.bottom>innerHeight+1||r.right>innerWidth+1||r.top<0||b.scrollWidth>b.clientWidth+1}).map(b=>b.textContent)""")
                ok(n + " : les cinq niveaux, « Passer » et « Plus tard » sont à l'écran", await pg.locator(".focus .rr").count() == 5 and not hors, hors)
                ok(n + " : conseils masqués une fois la mission faite", await pg.locator(".focus .tipbox").count() == 0)
                await pg.locator(".focus .rr").nth(2).click(); await pause(pg)
                if await pg.locator(".focus .methrow").count():
                    hors = await pg.evaluate("(()=>{const f=document.querySelector('.focus').getBoundingClientRect(),g=document.querySelector('.focus footer');return f.bottom<=innerHeight+1&&g.scrollHeight-g.clientHeight})()")
                    ok(n + " : « Comment as-tu travaillé ? » tient aussi", hors is not False and hors <= 1, hors)
                ok(n + " : sans erreur", not pg.errs, pg.errs[:1])

        async def a18():
            pg = await page("parents/enfants"); await pg.evaluate("scrollTo(0,1200)"); await pause(pg, 100); y = await pg.evaluate("scrollY")
            await pg.evaluate("document.querySelector('.ptab[href=\"#parents/actions\"]').click()"); await pause(pg)
            ok("A18 · un nouvel écran s'ouvre en haut", await pg.evaluate("scrollY") == 0)
            await pg.go_back(); await pause(pg); ok("A18 · le retour du téléphone retrouve l'endroit quitté", y > 800 and abs(await pg.evaluate("scrollY") - y) <= 2, f"{y} → {await pg.evaluate('scrollY')}")
            await pg.evaluate("document.querySelector('.ptab[href=\"#parents/retours\"]').click()"); await pause(pg); await pg.evaluate("document.querySelector('.ptab[href=\"#parents/enfants\"]').click()"); await pause(pg)
            ok("A18 · mais toucher l'onglet ouvre en haut", await pg.evaluate("scrollY") == 0)

        async def a19():
            pg = await page("parents/enfants")
            vis = "(s=>{const e=document.querySelector(s);if(!e)return false;const r=e.getBoundingClientRect();return r.height>0&&r.top>=0&&r.bottom<=innerHeight})"
            for quoi, ed, form, champ in (("sceau", "data-editstamp", "#stampf", "#s-note"), ("message", "data-editmsg", "#senseif", "#m-text")):
                li = pg.locator(f"details.lo:has([{ed}])").first; k = await li.get_attribute("data-more"); await li.evaluate("d=>d.open=true"); await li.locator(f"[{ed}]").click(); await pause(pg)
                ok(f"A19 · {quoi} : « Modifier » ouvre le formulaire", await pg.locator(form).is_visible() and await H(pg) == "#parents/actions")
                await pg.fill(champ, "Texte corrigé"); await pg.locator(form + " [type=submit]").click(); await pause(pg, 500)
                ok(f"A19 · {quoi} : on revient à la ligne modifiée, visible et ouverte", await H(pg) == "#parents/enfants" and await pg.evaluate(vis + f"('[data-more=\"{k}\"]')") and "Texte corrigé" in await T(pg, f'[data-more="{k}"]'), await H(pg))
                ok(f"A19 · {quoi} : confirmation visible en haut", "modifié" in await T(pg, "#okbar") and await pg.evaluate(vis + "('#okbar')"))
            li = pg.locator("details.lo:has([data-editstamp])").first; k = await li.get_attribute("data-more"); await li.evaluate("d=>d.open=true"); await li.locator("[data-editstamp]").click(); await pause(pg)
            await pg.click('[data-act="stamp-cancel"]'); await pause(pg, 500); ok("A19 · « Annuler » ramène aussi à la ligne", await H(pg) == "#parents/enfants" and await pg.evaluate(vis + f"('[data-more=\"{k}\"]')"))
            await pg.evaluate("location.hash='#parents/retours'"); await pause(pg); li = pg.locator("details.lo:has([data-editnote])").first; k = await li.get_attribute("data-more"); await li.evaluate("d=>d.open=true"); await li.locator("[data-editnote]").click(); await pause(pg)
            await pg.fill("#n-good", "Très bonne participation"); await pg.locator("#notef [type=submit]").click(); await pause(pg, 500); ok("A19 · retour de professeur : on revient à sa ligne dans Retours", await H(pg) == "#parents/retours" and await pg.evaluate(vis + f"('[data-more=\"{k}\"]')"))
            await pg.evaluate("location.hash='#parents/actions'"); await pause(pg); await pg.locator("[data-fold=missionf]>summary").click(); await pause(pg)
            await pg.select_option("#x-child", "ines"); await pg.fill("#x-due", "2026-12-17"); await pg.fill("#x-subj", "Maths"); await pg.fill("#x-text", "Exercice 12"); await pg.locator("#addhw [type=submit]").click(); await pause(pg)
            bar = await T(pg, "#okbar"); ok("A19 · mission ajoutée : confirmation à l'écran, avec les deux boutons", "Ajouter une autre" in bar and "Voir la journée" in bar and await pg.evaluate(vis + "('#okbar')"), bar[:150])
            await pg.click("[data-okagain]"); await pause(pg)
            ok("A19 · « Ajouter une autre » : formulaire vide, même enfant, même jour", [await pg.input_value(i) for i in ("#x-child", "#x-due", "#x-text")] == ["ines", "2026-12-17", ""] and await pg.evaluate("document.activeElement.id") == "x-text")
            await pg.fill("#x-text", "Exercice 13"); await pg.locator("#addhw [type=submit]").click(); await pause(pg); await pg.click("#okbar [data-go]"); await pause(pg)
            ok("A19 · « Voir la journée » ouvre le bon enfant, le bon jour", await H(pg) == "#ines" and "17" in await T(pg, ".dchip[aria-pressed=true]") and "Exercice 13" in await T(pg, ".today"), await T(pg, ".kid-hero h1"))
            ok("A19 · la confirmation ne suit pas chez l'enfant", await pg.locator("#okbar").count() == 0); ok("A19 · sans erreur", not pg.errs, pg.errs[:1])

        async def a20():
            pg = await page("parents", taille=(1366, 900))
            for k in ("leo", "ines", "sarah"):
                await pg.evaluate("location.hash='#parents'"); await pause(pg)
                tab = await pg.evaluate(f"document.querySelector('.ov .cell[data-go={k}][data-day=\"{J}\"] small').textContent"); carte = await T(pg, f".kidline[data-go={k}]")
                await pg.evaluate(f"location.hash='#{k}'"); await pause(pg); n, t = map(int, tab.split("/"))
                vus = [await T(pg, ".hero-ring .ring"), await T(pg, ".pc-head span"), await T(pg, ".kid-hero .hsub")]
                await pg.evaluate("location.hash='#accueil'"); await pause(pg); acc = await T(pg, f'.home-card[href="#{k}"]')
                ok(f"A20 · {k} : même compte dans le tableau, la carte, l'anneau, le chemin et l'accueil", vus[0] == tab and vus[1] == f"{n} sur {t}" and f"{t-n} restante" in vus[2] and f"{t-n} à faire" in carte and f"{t-n} mission" in acc, [tab, *vus, carte[:40], acc[:40]])
            await pg.evaluate("location.hash='#leo'"); await pause(pg); await pg.click("[data-point]"); await pause(pg)
            for i in range(await pg.locator("[data-pt]").count()): await pg.locator("[data-pt]").nth(i).check()
            v = await T(pg, "[data-ptok]"); await pg.click("[data-ptok]"); await pause(pg); u = await T(pg, "#undo span")
            ok("A20 · « Je fais le point » compte pareil sur le bouton et dans « Annuler »", re.findall(r"\d+", v)[:1] == re.findall(r"\d+", u)[:1] != [], [v, u])

        async def a21():
            for ta in ((360, 740), (390, 844)):
                for j in (J, "2026-12-17"):
                    pg = await page("leo/edt", taille=ta, jour=j)
                    d = await pg.evaluate("(()=>{const c=document.querySelector('.tt-corner').getBoundingClientRect(),t=document.querySelector('#tt-today').getBoundingClientRect(),w=document.querySelector('#ttw').getBoundingClientRect();return [t.left-c.right,w.right-t.right]})()")
                    ok(f"A21 · {ta[0]} px, {j[-2:]} : la colonne du jour n'est pas cachée", d[0] >= -1 and d[1] >= -1, [round(x) for x in d])
                l = await pg.evaluate("(()=>{const f=document.querySelector('.ttw').closest('.card').getBoundingClientRect();return [...document.querySelectorAll('.tt-legend span,.tt-sum b')].every(s=>{const r=s.getBoundingClientRect();return r.right<=f.right&&r.left>=f.left&&s.scrollWidth<=s.clientWidth+1})})()"); ok(f"A21 · {ta[0]} px : légende entière", l)
            await pg.evaluate("document.querySelector('#ttw').scrollLeft=0"); await pause(pg, 100); await pg.evaluate("KZT.render()"); ok("A21 · la place choisie au doigt est gardée quand l'écran se redessine", await pg.evaluate("document.querySelector('#ttw').scrollLeft") == 0)

        async def a22():
            pg = await page("leo/semaine"); await pg.click("[data-wmode=horaires]"); await pause(pg)
            ok("A22 · l'emploi du temps a son adresse", await H(pg) == "#leo/edt" and await pg.locator(".ttw").count() == 1, await H(pg))
            await pg.go_back(); await pause(pg); ok("A22 · le retour du téléphone ramène à la vue d'ensemble", await pg.locator(".glance").count() == 1)
            await pg.click("[data-wmode=horaires]"); await pause(pg); await pg.click('.secnav a[href="#leo/semaine"]'); await pause(pg); ok("A22 · toucher « Semaine » aussi", await pg.locator(".glance").count() == 1)
            await pg.click("[data-wmode=horaires]"); await pause(pg); await pg.click('.secnav a[href="#leo"]'); await pause(pg); await pg.click('.secnav a[href="#leo/semaine"]'); await pause(pg); ok("A22 · et en revenant d'Aujourd'hui", await pg.locator(".glance").count() == 1)
            await pg.click('[data-wstep="-1"]'); await pause(pg); await pg.click("[data-wmode=horaires]"); await pause(pg); s = await T(pg, ".wstep"); await pg.click("[data-wmode=planning]"); await pause(pg)
            ok("A22 · la semaine choisie est gardée d'une vue à l'autre", "dernière" in s and "dernière" in await T(pg, ".wstep"), s)
            ok("A22 · le choix touché garde le clavier", await pg.evaluate("document.activeElement.getAttribute('data-wmode')") == "planning")
            pg = await page("sarah"); await pg.evaluate("KZT.S.fam.children[2].activities=[{wd:2,start:'14h00',end:'16h00',label:'Partiel (Gymnase)'},{wd:2,start:'18h00',end:'19h00',label:'Gym'}];location.hash='#sarah/edt'"); await pause(pg)
            g = await pg.evaluate("[...document.querySelectorAll('.tt-b')].filter(b=>/Gym/.test(b.title)).map(b=>[b.textContent.slice(0,7),getComputedStyle(b).getPropertyValue('--b').trim()])"); ok("Emploi du temps · « Gymnase » (un lieu) n'est pas du sport, « Gym » oui", len(g) == 2 and g[0][1] != g[1][1], g)
            await pg.evaluate("location.hash='#leo/semaine'"); await pause(pg)
            ok("1.1 · « Emploi du temps » remplace « Horaires »", "Emploi du temps" in await T(pg, ".wtoggle") and "Horaires" not in await T(pg, ".wtoggle"))

        async def e34():
            v = re.search(r'src="app\.js\?v=([\d.]+)', (SITE / "index.html").read_text(encoding="utf-8")).group(1)
            for ta in ((360, 740), (1366, 900)):
                pg = await page("leo", taille=ta); ok(f"E34 · {ta[0]} px : « Version {v} » en bas de page", f"Version {v}" in await T(pg, ".foot") and await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), await T(pg, ".foot"))
            if "/preview/" not in U:
                ch = re.search(r"## \[([\d.]+)\]", (SITE.parent / "CHANGELOG.md").read_text(encoding="utf-8")).group(1); ok("E34 · c'est aussi la version en tête du CHANGELOG", ch == v, [ch, v])

        async def e20():
            for ta in ((360, 740), (390, 844), (1366, 900)):
                pg = await page("leo/parcours", taille=ta); n = f"E20 · {ta[0]} px"
                await pg.click("[data-col]"); await pause(pg)
                m = await pg.evaluate("[...document.querySelectorAll('.mycol .sw')].map(s=>{const r=s.getBoundingClientRect(),t=s.querySelector('span');return [t.textContent,r.width>=44&&r.height>=44,t.scrollWidth<=s.clientWidth+1]})")
                ok(n + " : 19 couleurs, assez grandes, noms entiers", len(m) == 19 and all(x[1] and x[2] for x in m), [x for x in m if not (x[1] and x[2])])
                ok(n + " : rien ne déborde", await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
            for ta in ((360, 740), (390, 844), (768, 1024), (1366, 900), (1920, 1000)):   # sous le prénom, au même endroit pour tous, ouvert ou fermé
                pg = await page("leo/parcours", taille=ta); pos = []
                for k in ("leo", "ines", "sarah"):
                    await pg.evaluate(f"location.hash='#{k}/parcours'"); await pause(pg)
                    for _ in range(2): pos.append(await pg.evaluate("(()=>{const h=document.querySelector('.dossier-hero h1').getBoundingClientRect(),b=document.querySelector('.col-btn').getBoundingClientRect(),p=document.querySelector('.dossier-hero').getBoundingClientRect();return [Math.round(b.left-h.left),Math.round(b.top-h.bottom),Math.round(b.left-p.left)]})()")); await pg.click("[data-col]"); await pause(pg, 150)
                ok(f"E20 · {ta[0]} px : « Changer ma couleur » sous le prénom, à la même place pour les trois", all(x == pos[0] for x in pos) and pos[0][0] == 0 and 0 <= pos[0][1] <= 12, pos)
            pg = await page("leo/parcours"); fam = "JSON.stringify(KZT.S.fam.children.map(c=>c.theme||''))"; av = json.loads(await pg.evaluate(fam)); fond = "getComputedStyle(document.querySelector('.dossier-hero')).backgroundColor"
            await pg.click("[data-col]"); await pause(pg); f0 = await pg.evaluate(fond); await pg.click('[data-mycol="Cobalt"]'); await pause(pg); ap = json.loads(await pg.evaluate(fam))
            ok("E20 · un toucher change toute la page", await pg.evaluate(fond) == "rgb(35, 88, 204)")
            ok("E20 · seulement la sienne", ap[0] == "Cobalt" and ap[1:] == av[1:], ap); ok("E20 · « Annuler » proposé", "Couleur Cobalt" in await T(pg, "#undo"))
            await pg.click("[data-undo]"); await pause(pg); ok("E20 · qui remet la couleur d'avant", await pg.evaluate(fond) == f0 and json.loads(await pg.evaluate(fam)) == av)
            aut = await pg.evaluate("(()=>{const c=KZT.S.fam.children[1];return c.theme||'Sakura'})()"); await pg.click(f'[data-mycol="{aut}"]'); await pause(pg); ok("E20 · la couleur d'un autre enfant est permise", (json.loads(await pg.evaluate(fam)))[0] == aut, aut)
            await pg.click('.secnav a[href="#leo"]'); await pause(pg); await pg.click('.secnav a[href="#leo/parcours"]'); await pause(pg); ok("E20 · les pastilles se referment en changeant d'écran", await pg.locator(".mycol").count() == 0)
            await pg.evaluate("location.hash='#parametres/couleurs'"); await pause(pg); ok("E20 · Paramètres : les mêmes 19 pour chacun", await pg.locator(".thcard").first.locator(".sw").count() == 19)
            ok("E20 · sans erreur", not pg.errs, pg.errs[:1])

        for nom, f in (("A15", a15), ("A16", a16), ("A17", a17), ("A18", a18), ("A19", a19), ("A20", a20), ("A21", a21), ("A22", a22), ("E34", e34), ("E20", e20)): await bloc(nom, f)
        await b.close()


asyncio.run(run())
print("\n".join(R)); k = sum(r.startswith("ÉCHEC") for r in R); print(f"{len(R)-k} OK, {k} échec(s)"); sys.exit(1 if k else 0)
