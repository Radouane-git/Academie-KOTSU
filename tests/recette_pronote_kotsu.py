"""Pronote dans KOTSU (0.50.0) : la fenêtre branche un enfant, la vraie synchro écrit son planning, l'arrêt retire tout. Autres familles intactes.
Base d'essai locale et faux Pronote, aucun vrai compte. Usage : python3 tests/base_essai.py essai, puis python3 tests/recette_pronote_kotsu.py essai"""
import asyncio, datetime, http.server, json, os, pathlib, re, sys, tempfile, threading
from playwright.async_api import async_playwright
import mini_base
from navigateur import CHROME

BASE, PORT, R = sys.argv[1], 8797, []
RACINE = pathlib.Path(__file__).resolve().parent.parent
tmp = pathlib.Path(tempfile.mkdtemp()); maison = tmp / "KidzHomeworks"; (maison / "pronote-lib").mkdir(parents=True)
(maison / "pronote-lib" / "pronotepy.py").write_text(re.search(r"FAUX = '''(.*?)'''", (RACINE / "tests/recette_pronote.py").read_text(encoding="utf-8"), re.S)[1], encoding="utf-8")
os.environ.update(LOCALAPPDATA=str(tmp), SUPABASE_URL=f"http://127.0.0.1:{PORT}", SUPABASE_SERVICE_KEY="secret", ED_USERNAME="u", ED_PASSWORD="p", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
sys.path.insert(0, str(RACINE / "scripts"))
import calendrier, ed_fetch, pronote_fetch as pf, pronote_fenetre as w, sync
calendrier.vacances_avec_cache = lambda zone, since, cache, acad=None: ([], None, "ok")
pf._dpapi = lambda b, c: bytes(x ^ 90 for x in b)
sync._console_visible = lambda: False
sql = lambda q: mini_base.psql(BASE, q)


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond: print("ÉCHEC", nom, "—", str(info)[:400])


async def ed(*a, **k): return {"students": [], "device_state": {}, "qcm_state": {}, "shapes": {}, "answered": None}
ed_fetch.fetch = ed


def famille(nom, enfants):
    v = json.dumps({"children": enfants, "chores": ["Mettre la table"]}, ensure_ascii=False).replace("'", "''")
    return sql(f"with f as (insert into families(name) values('{nom}') returning id), s as (insert into settings(key,value,family_id) select 'famille','{v}'::jsonb,id from f) select id from f")


def enfant(i, nom, **k): return dict({"id": i, "name": nom, "meta": "Élève · 2nde", "level": "lycee", "bedtime": "22h00", "bedtime_sport": "22h00", "commute_min": 30, "activities": [], "source": "aucun",
                                      "school_fallback": {str(j): ["8h00", "17h00"] for j in range(1, 6)}}, **k)


async def main():
    threading.Thread(target=mini_base.servir(BASE, PORT, {}).serve_forever, daemon=True).start()
    amie = famille("Famille amie", [enfant("zoe", "Zoé"), enfant("petit", "Tom", level="primaire", meta="Élève · CM2")])
    autre = famille("Famille autre", [enfant("max", "Max")])
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), w.Page); threading.Thread(target=s.serve_forever, daemon=True).start()
    plan = lambda f, c: json.loads(sql(f"select coalesce(json_agg(data->'children'->'{c}'),'[]') from plans where family_id='{f}'") or "[]")
    src = lambda: sql(f"select value->'children'->0->>'source' from settings where key='famille' and family_id='{amie}'")
    pf.ecrire_coffre({"debut": datetime.date.today().isoformat(), "mode": "essai", "eleve": False, "cle": dict(pronote_url="u", username="secret-nom", password="cle1", client_identifier="i", uuid="u")})
    await asyncio.to_thread(sync.main); ok("Avant le branchement : la synchro ne lit pas Pronote", not (tmp / "appels.json").exists() and "Maths" not in str(plan(amie, "zoe")))
    d = pf.lire(pf.rouvrir(), datetime.date.today(), datetime.date.today() + datetime.timedelta(days=20)); (maison / "pronote-essai.json").write_text(json.dumps(d), encoding="utf-8")
    avant = str(plan(autre, "max"))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"]); pg = await b.new_page(viewport={"width": 900, "height": 1000}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(f"http://127.0.0.1:{s.server_address[1]}/{w.CLE}"); await pg.wait_for_timeout(500)
        ok("La fenêtre dit que tout reste sur le PC", "rien n'est envoyé" in await pg.inner_text("#ou"))
        await pg.click("#ch"); await pg.wait_for_timeout(700); t = await pg.inner_text("#cx")
        ok("Seul l'enfant du même prénom est proposé, au collège ou au lycée", t.strip() == "Envoyer vers Zoé (Famille amie)", t)
        await pg.click("#cx button"); await pg.wait_for_timeout(600); ok("Sans la case de l'accord signé : refusé", "signé" in await pg.inner_text("#msg") and src() == "aucun")
        await pg.click("#ch"); await pg.wait_for_timeout(600); await pg.check("#signe"); await pg.click("#cx button"); await pg.wait_for_timeout(800)
        ok("Branché : la fenêtre le dit", "vont dans l'espace KOTSU" in await pg.inner_text("#ou") and not await pg.locator("#bk").is_visible() and src() == "pronote", await pg.inner_text("#msg"))
        await pg.screenshot(path=str(pathlib.Path(tempfile.gettempdir()) / "pronote-kotsu.png"))
        rc = await asyncio.to_thread(sync.main); t = str(plan(amie, "zoe"))
        ok("Synchro : devoirs, évaluations et emploi du temps dans KOTSU", all(x in t for x in ("Les fractions", "Lire", "Éducation musicale", "Annulé sur Pronote")), (rc, t[:300]))
        ok("Synchro : journal de la famille", "pronote" in sql(f"select details->>'ents' from sync_log where family_id='{amie}' order by id desc limit 1"), sql(f"select message from sync_log where family_id='{amie}' order by id desc limit 1"))
        ok("Aucune autre famille touchée", str(plan(autre, "max")) == avant and "fractions" not in str(plan(autre, "max")) and "Zoé" not in sql(f"select data from plans where family_id='{autre}' limit 1"))
        ok("Clé, adresse et nom de famille jamais dans la base", not any(x in sql("select string_agg(x,' ') from (select data::text x from plans union all select value::text from private_kv union all select details::text||message from sync_log union all select value::text from settings) t") for x in ("secret-nom", "EXEMPLE", "index-education")))
        sql(f"insert into extras(child,due,subject,text,kind,family_id) values('zoe','{datetime.date.today() + datetime.timedelta(days=2)}','','Ranger le bureau','dev','{amie}')")
        await pg.click("#eff"); await pg.click("#eff"); await pg.wait_for_timeout(900)
        ok("Arrêt : plus rien de Pronote dans la base ni sur le PC", src() == "aucun" and "fractions" not in sql(f"select string_agg(x,' ') from (select data::text x from plans where family_id='{amie}' union all select value::text from private_kv where family_id='{amie}') t") and not (maison / "pronote.bin").exists() and not (maison / "pronote-essai.json").exists(), await pg.inner_text("#msg"))
        n = len(json.loads((tmp / "appels.json").read_text())); await asyncio.to_thread(sync.main); t = str(plan(amie, "zoe"))
        ok("Synchro suivante : missions à la main, Pronote plus ouvert", "Ranger le bureau" in t and "fractions" not in t and len(json.loads((tmp / "appels.json").read_text())) == n, t[:300])
        ok("Aucune erreur dans la page", not errs, errs); await b.close()
    # fin des 30 jours : la synchro retire tout, sans personne devant le PC
    import pronote_kotsu as pk
    j = lambda k: (datetime.date.today() - datetime.timedelta(days=k)).isoformat(); (maison / "pronote-jour.txt").unlink(missing_ok=True)
    cle = dict(pronote_url="u", username="n", password="cle1", client_identifier="i", uuid="u")
    pf.ecrire_coffre({"debut": j(5), "mode": "essai", "eleve": False, "cle": cle}); pk.brancher(w.base(), amie, "zoe", "Zoé"); await asyncio.to_thread(sync.main)
    ok("Rebranché : les devoirs reviennent", "fractions" in str(plan(amie, "zoe")))
    c = pf.lire_coffre(); pf.ecrire_coffre(dict(c, debut=j(31)))
    ok("31e jour : la clé n'est plus utilisable", pf.lire_coffre()["cle"] is None and pf.lire_coffre()["fini"])
    n = len(json.loads((tmp / "appels.json").read_text())); await asyncio.to_thread(sync.main)
    ok("31e jour : la synchro retire tout, sans ouvrir Pronote", src() == "aucun" and "fractions" not in str(plan(amie, "zoe")) and not (maison / "pronote.bin").exists() and len(json.loads((tmp / "appels.json").read_text())) == n)
    print(f"{sum(R)} vérifications réussies sur {len(R)}"); return 0 if all(R) else 1

sys.exit(asyncio.run(main()))
