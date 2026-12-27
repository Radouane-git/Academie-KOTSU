# Recette de la 0.41.0 : rien n'est demandé à Google ni à jsDelivr (E24), consignes sous les champs libres (E26), sauvegarde protégée (E27).
# Site servi sur le port 8765 depuis site/. Préversion : python3 tests/recette_protections.py "http://localhost:8765/preview/?demo"
# Journal de la synchro : tests/simulation_journal.py. Remise d'une sauvegarde dans une base : tests/recette_secondaires.py.
import asyncio, base64, hashlib, json, pathlib, re, sys, tempfile
from playwright.async_api import async_playwright
from navigateur import CHROME, DOSSIER
U = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/?demo"
RACINE = pathlib.Path(__file__).resolve().parent.parent / "site"
SITE = RACINE / ("preview" if "/preview/" in U else "")
R = []


def ok(nom, cond, info=""):
    R.append(("OK " if cond else "ÉCHEC ") + nom + (" — " + str(info) if info != "" else ""))


async def run():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        async def page(h, taille=(390, 844), url=U):
            c = await b.new_context(viewport={"width": taille[0], "height": taille[1]}, has_touch=taille[0] < 800, accept_downloads=True)
            await c.add_init_script("for(const k of ['accueil','jour','semaine','livres','parcours','equipe','parents','parents-enfants','parents-retours','parents-actions','conseils','parametres','enfants','ori-jour','ori-semaine'])localStorage.setItem('kotsu-tour-'+k,'1')")
            pg = await c.new_page(); pg.set_default_timeout(5000); pg.errs = []; pg.ext = set()
            pg.on("pageerror", lambda e: pg.errs.append(str(e)))
            pg.on("request", lambda r: pg.ext.add(r.url.split("/")[2]) if r.url.startswith("http") and "localhost" not in r.url else None)
            await pg.goto(url + "#" + h); await pg.wait_for_timeout(900)
            return pg

        # --- E24
        html = (SITE / "index.html").read_text(encoding="utf-8")
        ok("E24 · plus aucune adresse Google ni jsDelivr dans la page", not re.search(r"googleapis|gstatic|jsdelivr", html))
        m = re.search(r'src="([^"]*supabase[^"]*)" integrity="sha384-([^"]+)"', html)
        lib = (SITE / m.group(1).split("?")[0]) if m and not m.group(1).startswith("http") else None
        ok("E24 · la bibliothèque est sur le site, avec la bonne empreinte", bool(lib and lib.exists() and base64.b64encode(hashlib.sha384(lib.read_bytes()).digest()).decode() == m.group(2)))
        for f in ["atkinsonhyperlegible", "unbounded", "delagothicone"]:
            ok(f"E24 · licence jointe : {f}", "SIL OPEN FONT LICENSE" in (RACINE / "fonts" / f"OFL-{f}.txt").read_text(encoding="utf-8"))
        pg = await page("leo")
        for h in ["leo/semaine", "leo/parcours", "leo/livres", "parents", "conseils", "accueil"]:
            await pg.evaluate("h=>{location.hash=h}", h); await pg.wait_for_timeout(350)
        ok("E24 · en se promenant dans l'appli, aucune demande à Google ni jsDelivr", not any(re.search("google|gstatic|jsdelivr", x) for x in pg.ext), sorted(pg.ext))
        etat = await pg.evaluate("document.fonts.ready.then(()=>[...document.fonts].map(f=>f.family.replace(/\"/g,'')+' '+f.weight+' '+f.style+' '+f.status))")
        ok("E24 · aucune police en erreur", not [x for x in etat if x.endswith("error")], etat)
        for f in ["Atkinson Hyperlegible 400 normal", "Atkinson Hyperlegible 700 normal", "Unbounded 800 normal", "Dela Gothic One 400 normal"]:
            ok(f"E24 · vraie police chargée : {f}", f + " loaded" in etat)
        # chaque kanji ou kana écrit dans l'appli existe dans Dela Gothic One : sinon, relancer scripts/polices.py
        txt = "".join((SITE / f).read_text(encoding="utf-8") for f in ["app.js", "index.html"]) + (RACINE / "origami.js").read_text(encoding="utf-8")
        cjk = sorted(set(re.findall(r"[\u3041-\u30ff\u4e00-\u9fff]", txt)))
        manque = await pg.evaluate("""async l=>{await document.fonts.load('40px "Dela Gothic One"','絆');const c=document.createElement('canvas');c.width=c.height=60;const x=c.getContext('2d',{willReadFrequently:true});
          const d=(ch,f)=>{x.clearRect(0,0,60,60);x.font='40px '+f;x.fillText(ch,5,45);return x.getImageData(0,0,60,60).data.join()};
          return l.filter(ch=>d(ch,'"Dela Gothic One",serif')===d(ch,'serif')&&d(ch,'"Dela Gothic One",monospace')===d(ch,'monospace'))}""", cjk)
        ok(f"E24 · les {len(cjk)} kanji et kana de l'appli sont dans la police", not manque, manque)
        ok("E24 · zéro erreur JavaScript", not pg.errs, pg.errs[:2])
        # sans la démo : la bibliothèque se charge vraiment, l'écran de connexion s'ouvre (fausse adresse de base, aucun envoi)
        c = await b.new_context(); pg = await c.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        await pg.route("**/config.js*", lambda r: r.fulfill(body="window.PLANNING_CONFIG={SUPABASE_URL:'https://exemple.supabase.co',SUPABASE_ANON_KEY:'x'};", content_type="application/javascript"))
        await pg.route("**/*supabase.co/**", lambda r: r.abort()); await pg.goto(U.split("?")[0]); await pg.wait_for_timeout(1200)
        ok("E24 · la bibliothèque du site fonctionne, la connexion s'affiche", await pg.evaluate("typeof (window.supabase||{}).createClient") == "function" and await pg.locator("#login").count() == 1 and not pg.errs, pg.errs[:2])
        # hors ligne (le service worker est celui du site, commun à la préversion)
        pg = await page("leo", url=U + "&sw=1"); await pg.evaluate("navigator.serviceWorker.ready"); await pg.wait_for_timeout(1500); await pg.reload(); await pg.wait_for_timeout(1500)
        await pg.context.set_offline(True); await pg.reload(); await pg.wait_for_timeout(1500)
        ok("E24 · hors ligne : l'appli s'ouvre", await pg.locator(".pathcard").count() == 1)
        ok("E24 · hors ligne : les vraies polices sont là", await pg.evaluate("document.fonts.ready.then(()=>['Atkinson Hyperlegible','Unbounded','Dela Gothic One'].every(n=>[...document.fonts].some(f=>f.family.replace(/\"/g,'')===n&&f.status==='loaded')))"))

        # --- E26
        for t in [(390, 844), (360, 740), (1366, 900)]:
            pg = await page("parents/actions", t); n = f"{t[0]} px"
            for k, prof in [("missionf", False), ("stampf", False), ("senseif", False), ("notef", True), ("tipf", True), ("idea", False)]:
                await pg.reload(); await pg.wait_for_timeout(500); await pg.locator(f"[data-fold={k}]>summary").click(); await pg.wait_for_timeout(300)
                l = pg.locator(f"#{k} .consigne:visible"); x = " ".join(await l.all_inner_texts())
                ok(f"E26 · {n} · {k} : consigne visible", await l.count() == 1 and "santé" in x and "autre élève" in x and ("Mme S. - Français" in x) == prof, x[:60] if await l.count() != 1 else "")
                large = await pg.evaluate("document.documentElement.scrollWidth>innerWidth"); ok(f"E26 · {n} · {k} : rien ne dépasse", not large)
                if k == "missionf":
                    await pg.locator("[data-mtab=list]").click(); await pg.wait_for_timeout(250); ok(f"E26 · {n} · liste collée : consigne visible", "Mme S. - Français" in " ".join(await pg.locator("#bulk .consigne:visible").all_inner_texts()))
            await pg.evaluate("location.hash='leo/semaine'"); await pg.wait_for_timeout(400)
            await pg.locator("[data-act=mis-open]").click(); await pg.wait_for_timeout(250)
            x = await pg.locator("#misf .consigne").inner_text(); ok(f"E26 · {n} · l'enfant est tutoyé, et renvoyé vers ses parents", x.startswith("N’écris pas") and "tes parents" in x)
            await pg.locator("[data-mistab=list]").click(); await pg.wait_for_timeout(200); ok(f"E26 · {n} · liste de l'enfant : consigne", await pg.locator("#misl .consigne").count() == 1)
            o = pg.locator("[data-act=kidea-open]")
            if await o.count(): await o.first.click(); await pg.wait_for_timeout(200); ok(f"E26 · {n} · idée de l'enfant : consigne", await pg.locator("#kidideaf .consigne").count() == 1)
            ok(f"E26 · {n} · zéro erreur JavaScript", not pg.errs, pg.errs[:2])
        demo = json.loads((RACINE / "demo.json").read_text(encoding="utf-8")); noms = [x.get("teacher") for x in demo["teacher_notes"]] + [x.get("source") for x in demo["tips"] if x.get("source_type") == "prof"]
        ok("E26 · démo : professeurs aux initiales", all(re.fullmatch(r"(M\.|Mme) [A-Z]\.", x) for x in noms if x), noms)

        # --- E27
        pg = await page("parametres/sauvegarde"); f1 = pathlib.Path(DOSSIER) / "kotsu-recette-protegee.json"
        await pg.fill("#bk-pw", "court"); await pg.fill("#bk-pw2", "court"); await pg.evaluate("document.getElementById('backupf').noValidate=true"); await pg.locator("#bk-go").click(); await pg.wait_for_timeout(300)
        ok("E27 · mot de passe trop court : refusé, c'est dit", "12 caractères" in await pg.locator(".msg.err").first.inner_text())
        await pg.fill("#bk-pw", "trois mots au hasard"); await pg.fill("#bk-pw2", "trois mots au hazard"); await pg.locator("#bk-go").click(); await pg.wait_for_timeout(300)
        ok("E27 · deux mots de passe différents : refusé, le premier reste tapé", "différents" in await pg.locator(".msg.err").first.inner_text() and await pg.input_value("#bk-pw") == "trois mots au hasard" and await pg.input_value("#bk-pw2") == "")
        await pg.fill("#bk-pw2", "trois mots au hasard"); await pg.evaluate("document.activeElement.blur()"); await pg.wait_for_timeout(6500)
        ok("E27 · l'écran se redessine : la saisie n'est pas perdue", await pg.input_value("#bk-pw2") == "trois mots au hasard")
        async with pg.expect_download() as d: await pg.locator("#bk-go").click()
        await (await d.value).save_as(f1); await pg.wait_for_timeout(400); brut = f1.read_text(); j = json.loads(brut)
        ok("E27 · fichier illisible sans le mot de passe", j["version"] == 2 and set(j) == {"format", "version", "at", "protege", "data"} and not re.search("famille|children|week_start|Français", brut))
        ok("E27 · mot de passe oublié par l'appli : champs vides, rien sur l'appareil", await pg.input_value("#bk-pw") == "" and "hasard" not in await pg.evaluate("JSON.stringify(localStorage)+JSON.stringify(sessionStorage)"))
        await pg.locator("[data-more='bk-imp']>summary").click(); await pg.set_input_files("#imp-file", str(f1)); await pg.wait_for_timeout(300)
        ok("E27 · remettre : le mot de passe est demandé, curseur dessus", await pg.evaluate("document.activeElement.id") == "imp-pw")
        await pg.fill("#imp-pw", "faux mot de passe"); await pg.keyboard.press("Enter"); await pg.wait_for_selector(".msg.err")
        ok("E27 · mot de passe faux : c'est dit, on peut réessayer", "Mot de passe faux" in await pg.locator(".msg.err").inner_text() and await pg.locator("#imp-pw").count() == 1)
        await pg.fill("#imp-pw", "trois mots au hasard"); await pg.keyboard.press("Enter"); await pg.wait_for_selector("[data-imp=yes]")
        ok("E27 · bon mot de passe : le résumé s'affiche", "Rien ne sera supprimé" in await pg.locator(".impsum").inner_text())
        await pg.locator("[data-imp=no]").click(); await pg.wait_for_timeout(200); f1.write_text(json.dumps({**j, "data": j["data"][:-8] + "AAAAAAA="})); await pg.set_input_files("#imp-file", str(f1)); await pg.wait_for_timeout(300)
        await pg.fill("#imp-pw", "trois mots au hasard"); await pg.keyboard.press("Enter"); await pg.wait_for_selector(".msg.err"); ok("E27 · fichier modifié : refusé", "abîmé" in await pg.locator(".msg.err").inner_text())
        await pg.locator("[data-imp=no]").click(); f1.write_text(json.dumps({"format": "kotsu-sauvegarde", "version": 1, "at": "2026-12-01T10:00:00Z", "settings": {}, "plans": [{"week_start": "2026-11-30", "data": {}}], "checks": {}, "tables": {}}))
        await pg.set_input_files("#imp-file", str(f1)); await pg.wait_for_timeout(400); ok("E27 · une ancienne sauvegarde, sans mot de passe, se remet toujours", "1 semaine" in await pg.locator(".impsum").inner_text()); f1.unlink()
        ok("E27 · zéro erreur JavaScript", not pg.errs, pg.errs[:2])
        await b.close()
    print("\n".join(R)); e = sum(x.startswith("ÉCHEC") for x in R); print(f"\n{len(R) - e} vérifications réussies sur {len(R)}"); return e


sys.exit(1 if asyncio.run(run()) else 0)
