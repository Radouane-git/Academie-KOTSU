# Recette de la 0.48.0 : l'appli écrit le nom de l'ENT de chaque enfant (EcoleDirecte, Pronote, les deux ou aucun).
# Site servi sur le port 8765 depuis site/. Démo recalculée au 15/12/2026, famille fictive ; Pronote est simulé, rien n'est lu nulle part.
import asyncio, copy, datetime, json, pathlib, re, sys, tempfile
from playwright.async_api import async_playwright
import demo_fixe
from navigateur import CHROME
U = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/?demo"
J, R, CFG = "2026-12-15", [], copy.deepcopy(demo_fixe.demo_data.CFG)
DOSSIER = pathlib.Path(tempfile.gettempdir())
VUES = ["leo", "leo/semaine", "leo/edt", "sarah", "sarah/semaine", "sarah/edt", "conseils/organisation", "parents", "parents/enfants", "parents/actions/mission", "parents/conseils",
        "parametres/enfants", "parametres/enfants/k/sarah", "parametres/enfants/k/sarah/devoirs", "parametres/enfants/k/sarah/prenom", "parametres/enfants/pret/sarah"]


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond: print("ÉCHEC", nom, "—", str(info)[:300])


def demo(sources, sync):
    """La démo avec la source voulue pour chaque enfant, repassée dans le vrai planificateur."""
    demo_fixe.demo_data.CFG = copy.deepcopy(CFG)
    for c in demo_fixe.demo_data.CFG["children"]:
        if sources.get(c["id"]):
            c["source"] = sources[c["id"]]
            c.pop("ed_same_as", None)
            if c["source"] == "aucun": c["school_fallback"] = {str(j): ["8h30", "16h30"] for j in range(1, 6)}
    d = json.loads(demo_fixe.demo_du(J))
    d["sync"] = dict({"status": "ok", "ran_at": J + "T07:02:00", "message": "Synchronisation réussie."}, **sync)
    return json.dumps(d, ensure_ascii=False)


async def run():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        async def page(sources, sync, taille=(390, 844)):
            c = await b.new_context(viewport={"width": taille[0], "height": taille[1]}, has_touch=taille[0] < 800)
            await c.add_init_script("if(!sessionStorage.getItem('init')){sessionStorage.setItem('init','1');localStorage.clear();for(const k of ['accueil','jour','semaine','edt','livres','parcours','equipe','parents','parents-enfants','parents-retours','parents-actions','bilan','conseils','parametres','enfants'])localStorage.setItem('kotsu-tour-'+k,'1');}")
            await c.clock.set_fixed_time(datetime.datetime.fromisoformat(J + "T17:45:00"))
            corps = demo(sources, sync)
            async def rend(route): await route.fulfill(status=200, content_type="application/json", body=corps)
            await c.route("**/demo.json*", rend)
            pg = await c.new_page(); pg.set_default_timeout(4000); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
            await pg.goto(U + "#leo"); await pg.wait_for_timeout(900)
            return pg

        async def va(pg, h):
            await pg.evaluate("h=>{location.hash=h}", h); await pg.wait_for_timeout(250)
            await pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
            return re.sub(r"\s+", " ", await pg.evaluate("document.body.textContent.replace(/\\u00a0/g,' ')"))
        async def tout(pg): return {h: await va(pg, h) for h in VUES}
        def ou(t, mot): return [h for h, x in t.items() if mot in x]
        # la liste des sources (EcoleDirecte, Pronote, Aucun) et l'aide de cette liste citent les deux : c'est normal
        CHOIX = {"parametres/enfants/k/sarah/devoirs"}

        for taille in ((390, 844), (1366, 900)):
            t_ = f"{taille[0]} px · "
            # 1) tout en EcoleDirecte : rien ne change
            pg = await page({}, {}, taille); t = await tout(pg)
            ok(t_ + "EcoleDirecte : Pronote nommé seulement dans le choix de la source", set(ou(t, "Pronote")) <= CHOIX, ou(t, "Pronote"))
            ok(t_ + "EcoleDirecte : les textes d'avant", "EcoleDirecte à jour" in t["parents"] and "emploi du temps d’EcoleDirecte" in t["leo/edt"] and "absent d’EcoleDirecte." in t["parents/actions/mission"] and "comme dans EcoleDirecte" in t["parametres/enfants/k/sarah/prenom"],
               [t["parents"][-160:], t["parents/actions/mission"][:0]])
            ok(t_ + "EcoleDirecte : Pronote pas encore au choix", await va(pg, "parametres/enfants/k/sarah/devoirs") and await pg.locator('input[value="pronote"]').is_disabled())
            ok(t_ + "EcoleDirecte : aucune erreur", not pg.errs, pg.errs); await pg.context.close()

            # 2) Sarah en Pronote : chacun le sien
            pg = await page({"sarah": "pronote"}, {"details": {"ents": ["pronote", "ed"]}}, taille); t = await tout(pg)
            ok(t_ + "Deux ENT : pied de page", "EcoleDirecte et Pronote à jour" in t["parents"], t["parents"][-160:])
            ok(t_ + "Deux ENT : emploi du temps de chacun", "emploi du temps de Pronote" in t["sarah/edt"] and "emploi du temps d’EcoleDirecte" in t["leo/edt"] and "Pronote (cours" not in t["leo/edt"])
            ok(t_ + "Deux ENT : ajout d'une mission", "absent d’EcoleDirecte et de Pronote." in t["parents/actions/mission"])
            k = {h: x.split("EcoleDirecte et Pronote à jour")[0] for h, x in t.items() if h.startswith("parametres/enfants/k/sarah") or h.endswith("pret/sarah")}
            ok(t_ + "Réglages de Sarah : Pronote seulement", all("EcoleDirecte" not in x for h, x in k.items() if h not in CHOIX)
               and all("Pronote" in k[h] for h in ("parametres/enfants/k/sarah", "parametres/enfants/k/sarah/prenom")), [h for h, x in k.items() if "EcoleDirecte" in x])
            ok(t_ + "Liste des enfants : la source de chacun", "2nde · Pronote" in t["parametres/enfants"] and "4e · EcoleDirecte" in t["parametres/enfants"])
            if taille[0] < 800:
                await va(pg, "parametres/enfants"); await pg.screenshot(path=str(DOSSIER / "deux-ent-enfants.png"))
            # modifier un réglage d'un enfant Pronote ne le fait pas passer en EcoleDirecte
            await va(pg, "parametres/enfants/k/sarah/devoirs")
            ok(t_ + "Sarah : Pronote est coché", await pg.locator('input[value="pronote"]').is_checked())
            await pg.locator('input[value="aucun"]').check(force=True); await pg.wait_for_timeout(300)
            x = await va(pg, "parametres/enfants"); ok(t_ + "Passer à « Aucun » marche", "2nde · missions à la main" in x)
            ok(t_ + "Deux ENT : aucune erreur", not pg.errs, pg.errs); await pg.context.close()

            # 3) Pronote en panne, EcoleDirecte lu
            pg = await page({"sarah": "pronote"}, {"details": {"ed": "panne", "ed_erreur": "ConnectionError", "ent_pannes": ["pronote"], "ents": ["ed"], "devoirs_lus_le": "2026-12-13"}}, taille)
            x = await va(pg, "parents"); al = await pg.locator(".a-sync").text_content()
            ok(t_ + "Panne de Pronote : lui seul est nommé", "Pronote n’a pas répondu" in al and "l’appli Pronote" in al and "13 décembre" in al and "EcoleDirecte" not in al, al)
            ok(t_ + "Panne de Pronote : pied de page", "Pronote n’a pas répondu ·" in x and "à jour" not in x[-200:], x[-200:])
            await pg.screenshot(path=str(DOSSIER / f"deux-ent-panne-{taille[0]}.png"))
            await va(pg, "leo"); ok(t_ + "Panne : rien dans la journée des enfants", await pg.locator(".a-sync").count() == 0)
            ok(t_ + "Panne : rien ne dépasse", await pg.evaluate("document.documentElement.scrollWidth<=innerWidth")); await pg.context.close()
            pg = await page({"sarah": "pronote"}, {"details": {"ed_erreur": "x", "ent_pannes": ["pronote", "ed"], "ents": []}}, taille); await va(pg, "parents")
            ok(t_ + "Deux pannes : au pluriel", "EcoleDirecte et Pronote n’ont pas répondu" in (await pg.locator(".a-sync").text_content())); await pg.context.close()
            pg = await page({"sarah": "pronote"}, {"status": "error", "message": "Connexion impossible"}, taille); x = await va(pg, "parents")
            ok(t_ + "Échec complet : les deux applis à regarder", "dans l’appli EcoleDirecte et Pronote" in x); await pg.context.close()

            # 4) famille tout en Pronote, puis famille sans ENT
            tous = {"leo": "pronote", "ines": "pronote", "sarah": "pronote"}
            pg = await page(tous, {"details": {"ents": ["pronote"]}}, taille); t = await tout(pg)
            ok(t_ + "Tout en Pronote : EcoleDirecte seulement dans le choix de la source", set(ou(t, "EcoleDirecte")) <= CHOIX, ou(t, "EcoleDirecte"))
            ok(t_ + "Tout en Pronote : aucune erreur", not pg.errs, pg.errs); await pg.context.close()
            pg = await page({k: "aucun" for k in tous}, {"details": {"ed": "aucun"}}, taille); t = await tout(pg)
            ok(t_ + "Sans ENT : aucun nom d'ENT", not set(ou(t, "EcoleDirecte") + ou(t, "Pronote")) - CHOIX, ou(t, "EcoleDirecte") + ou(t, "Pronote"))
            ok(t_ + "Sans ENT : phrases entières", "Pour un devoir ponctuel. Placé" in t["parents/actions/mission"] and "heures indiquées dans Paramètres" in t["leo/edt"] and "Planning à jour" in t["parents"])
            ok(t_ + "Sans ENT : aucune erreur", not pg.errs, pg.errs); await pg.context.close()
        await b.close()
    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1

sys.exit(asyncio.run(run()))
