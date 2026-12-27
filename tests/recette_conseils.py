# 0.46.0 : Conseils simples à parcourir, et le bon conseil sur l'écran de chaque mission. Mode démo, démo recalculée au 15/12/2026.
# Site servi sur le port 8765 depuis site/. Préversion : python3 tests/recette_conseils.py "http://localhost:8765/preview/?demo"
import sys, asyncio, datetime, re, pathlib
from playwright.async_api import async_playwright
from navigateur import CHROME
from demo_fixe import sert_demo
U = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:8765/?demo")
KEYS = ["accueil","jour","semaine","edt","livres","parcours","equipe","parents","parents-enfants","parents-retours","parents-actions","parents-conseils","bilan","conseils","parametres","enfants","ori-jour","ori-semaine","ori-collection"]
TH = ["controle", "lecon", "devoirs", "lecture", "organisation"]
R = []
def ok(n, c, i=""): R.append(("OK " if c else "ÉCHEC ") + n + ("" if c or i == "" else " — " + str(i)))
BAS = "document.querySelector('.conseils').getBoundingClientRect().bottom+scrollY"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME); errs = []
        async def page(h="conseils", taille=(390, 844), q="", j="2026-12-15", visite=False):
            c = await b.new_context(viewport={"width": taille[0], "height": taille[1]}, service_workers="block")
            if not visite: await c.add_init_script("try{for(const k of %r)localStorage.setItem('kotsu-tour-'+k,'1')}catch(e){}" % KEYS)
            await sert_demo(c); await c.clock.set_fixed_time(datetime.datetime.fromisoformat(j + "T17:00:00"))
            pg = await c.new_page(); pg.set_default_timeout(6000); pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(U + q + "#" + h); await pg.wait_for_timeout(1100); return pg
        pause = lambda pg, ms=250: pg.wait_for_timeout(ms)

        # ---- 1. l'écran : tout tient sans défiler, un contrôle en 2 touchers
        for ta in ((390, 844), (360, 740), (1366, 900)):
            pg = await page(taille=ta); n = f"{ta[0]}×{ta[1]} · "
            ok(n + "un seul conseil à lire, puis cinq lignes", await pg.locator(".tip-day").count() == 1 and await pg.locator(".tips-th button").count() == 5)
            ok(n + "tout tient sans défiler", await pg.evaluate(BAS) <= ta[1], await pg.evaluate(BAS))
            ok(n + "rien ne dépasse, zones de 44 px", await pg.evaluate("document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.conseils button')].every(b=>b.getBoundingClientRect().height>=44)"))
            for k in TH:
                await pg.evaluate("k=>{location.hash='#conseils/'+k}", k); await pause(pg, 150)
                nb = await pg.locator(".tl").count()
                ok(n + k + " : des titres seulement, six au plus (hors famille), tout tient", 1 <= nb <= 8 and await pg.locator(".tl[open]").count() == 0 and await pg.evaluate(BAS) <= ta[1], [nb, await pg.evaluate(BAS)])
        pg = await page()
        await pg.click(".tips-th button >> nth=0"); await pause(pg); await pg.locator(".tl summary").nth(1).click(); await pause(pg)
        ok("Un conseil pour un contrôle en 2 touchers", await pg.locator(".tl[open] .tip-b").is_visible())
        await pg.locator(".tl summary").nth(3).click(); await pause(pg)
        ok("Un seul conseil ouvert à la fois", await pg.locator(".tl[open]").count() == 1 and "quelqu’un" in await pg.inner_text(".tl[open] summary"))
        await pg.evaluate("KZT.render()"); ok("L'écran redessiné garde le conseil ouvert", await pg.locator(".tl[open]").count() == 1)
        await pg.click(".set-back"); await pause(pg); ok("« ← Conseils » revient aux cinq lignes", await pg.locator(".tips-th").count() == 1)
        await pg.click(".tips-th button >> nth=0"); await pause(pg); ok("Un thème rouvert repart des titres", await pg.locator(".tl[open]").count() == 0)
        await pg.go_back(); await pause(pg); ok("Le retour du téléphone aussi", await pg.locator(".tips-th").count() == 1)
        await pg.click(".tips-th button >> nth=1"); await pause(pg); await pg.locator(".tl", has_text="4 temps").locator("summary").click(); await pause(pg)
        ok("Leçon en 4 temps : une ligne par temps", (await pg.inner_text(".tl[open] .tip-b")).count("\n") == 3)

        # ---- 2. les textes : un seul thème chacun, rien en double, niveau respecté
        vus = []
        for k in TH:
            await pg.evaluate("k=>{location.hash='#conseils/'+k}", k); await pause(pg, 150); vus += await pg.evaluate("[...document.querySelectorAll('.tl summary b')].map(x=>x.innerText)")
        ok("Chaque conseil dans un seul thème", len(vus) == len(set(vus)), [v for v in vus if vus.count(v) > 1])
        ok("Les textes d'E8 y sont, pas celui du primaire", all(x in vus for x in ["Cherche avant de relire", "Encore un tour", "Ta leçon en 4 temps", "Récite tout haut", "Dis-le, épelle-le, écris-le", "Écoute ton texte", "Comme le jour J", "Change la forme du cours", "Explique-le à quelqu’un", "Cinq mots à la fois", "Trois idées en chemin", "Un peu, plusieurs fois"]) and "Raconte ta leçon" not in vus, vus)
        ok("Les doublons sont partis", not [v for v in vus if v in ("Se tester plutôt que relire", "Expliquer à quelqu’un", "Revoir plusieurs fois, en petits morceaux", "Travailler en binôme")])
        pm = await page("conseils/lecon", q="&primaire"); ok("Famille avec un enfant du primaire : le conseil du primaire, marqué", "Pour le primaire" in await pm.inner_text(".tips-one"))
        for j, t in [("2026-12-19", None), ("2026-12-20", "Le rituel du dimanche"), ("2026-12-24", None)]:
            await pg.evaluate("j=>{KZT.today(j);location.hash='#conseils';KZT.render()}", j); await pause(pg)
            ok("Conseil du jour, " + j, await pg.locator(".tip-day h2").count() == 1 and (t is None or await pg.inner_text(".tip-day h2") == t))

        # ---- 3. le bon conseil selon la mission
        pg = await page("leo")
        essai = await pg.evaluate("""()=>{const S=KZT.S,c=S.fam.children[0],p={id:'zz',name:'Z',level:'primaire'};S.fam.children.push(p);const sv=S.tips;S.tips=[];S.day='2026-12-15';
          const t=(c,k,l,d)=>{const o=new Set();for(let i=0;i<60;i++){const x=KZT.tip(c,{k,l,d:d||'',id:'m'+i});o.add(x?x.title:'-')}return [...o].sort().join(' / ')};
          const r={fiche:t(c,'rev','Maths : faire la fiche de révision'),plan:t(c,'rev','SES : préparer le DS (plan + fiche)'),entr:t(c,'rev','Maths : s’entraîner (exercices)','Éval jeudi. Refaire des exercices sans la correction'),
           inter:t(c,'rev','Maths : se faire interroger','10 questions sur la fiche.'),matin:t(c,'rev','Maths : relire la fiche (10 min)'),lecon:t(c,'app','Histoire-Géo : Apprendre le vocabulaire du chapitre 4','cacher, redire à voix haute'),
           voc:t(c,'app','Anglais : Apprendre le vocabulaire de la leçon 5'),reciter:t(c,'app','Réciter : Français, la leçon'),dictee:t(c,'dev','Français : Préparer la dictée'),redac:t(c,'dev','Anglais : Rédiger 10 lignes sur un voyage'),
           exo:t(c,'dev','Maths : Exercices 4 à 7 page 52'),relire:t(c,'rel','Relire les leçons'),lire:t(c,'lec','Lire le chapitre 3'),corvee:t(c,'cor','Mettre la table'),
           pleçon:t(p,'app','Apprendre la poésie'),pentr:t(p,'rev','Maths : je m’entraîne'),pinter:t(p,'rev','Maths : on m’interroge')};
          S.tips=sv;let f=0;const c2=S.fam.children[0];for(let i=0;i<300;i++){const x=KZT.tip(c2,{k:'rev',l:'Maths : s’entraîner (exercices)',id:'q'+i});if(x.fam)f++}r.fam=f;
          const u=KZT.tip(c,{k:'rev',l:'Maths : faire la fiche de révision',id:'un'}).title;r.stable=[...Array(5)].every(()=>KZT.tip(c,{k:'rev',l:'Maths : faire la fiche de révision',id:'un'}).title===u);S.fam.children.pop();return r}""")
        att = dict(fiche="Change la forme du cours / Cherche avant de relire", plan="Cherche avant de relire", entr="Comme le jour J", inter="Encore un tour / Explique-le à quelqu’un", matin="Récite tout haut",
                   lecon="Cherche avant de relire / Récite tout haut / Ta leçon en 4 temps", voc="Cinq mots à la fois", reciter="Récite tout haut", dictee="Dis-le, épelle-le, écris-le", redac="Écoute ton texte",
                   exo="25 minutes de travail, 5 minutes de pause / Commencer par le plus difficile", relire="Cherche avant de relire / Récite tout haut / Ta leçon en 4 temps", lire="Avant de lire, faire un repérage / Lire avec un crayon", corvee="-",
                   pentr="Encore un tour / Un peu, plusieurs fois", pinter="Encore un tour / Explique-le à quelqu’un")
        att["pleçon"] = "Raconte ta leçon / Récite tout haut"
        for k, v in att.items(): ok("Mission « " + k + " » : le bon conseil", essai[k] == v, essai[k])
        ok("Conseils de la famille : environ une mission sur trois", 60 <= essai["fam"] <= 140, essai["fam"]); ok("Une mission garde le même conseil", essai["stable"])

        # ---- 4. depuis la mission : les autres conseils, puis retour à la mission
        async def ouvre(pg, t): await pg.evaluate("t=>{[...document.querySelectorAll('[data-focus]')].find(x=>x.innerText.includes(t)).click()}", t); await pause(pg)
        for ta in ((390, 844), (360, 640)):
            pg = await page("leo", ta); n = f"{ta[0]}×{ta[1]} · "; await ouvre(pg, "faire la fiche"); titre = await pg.inner_text("#f-title")
            ok(n + "lien « D'autres conseils pour un contrôle »", "pour un contrôle" in await pg.inner_text(".tip-more") and await pg.evaluate("document.querySelector('.tip-more').getBoundingClientRect().height>=44"))
            await pg.click(".tip-more"); await pause(pg); ok(n + "il ouvre le bon thème", (await pg.evaluate("location.hash")) == "#conseils/controle")
            await pg.click(".set-back"); await pause(pg); ok(n + "« ← Ma mission » ramène à la même mission", await pg.locator("#f-title").count() == 1 and await pg.inner_text("#f-title") == titre)
            await pg.click(".tip-more"); await pause(pg); await pg.click(".tip-all"); await pause(pg); await pg.click(".tips-th button >> nth=1"); await pause(pg); await pg.click(".set-back"); await pause(pg)
            ok(n + "même après avoir changé de thème", await pg.locator("#f-title").count() == 1 and await pg.inner_text("#f-title") == titre)
            await pg.click(".tip-more"); await pause(pg); await pg.go_back(); await pause(pg); ok(n + "le retour du téléphone aussi", await pg.locator("#f-title").count() == 1)
            await pg.click(".tip-more"); await pause(pg); await pg.evaluate("location.hash='#ines'"); await pause(pg); await pg.evaluate("location.hash='#conseils'"); await pause(pg)
            ok(n + "partie ailleurs, l'appli oublie la mission", "Ma mission" not in await pg.inner_text(".conseils"))
        # ---- 5. primaire : une astuce seulement quand elle est précise
        pg = await page("malo", (360, 640), "&primaire"); await ouvre(pg, "poésie")
        ok("Primaire : « Une astuce » pour une leçon, sans lien", await pg.locator(".otip").count() == 1 and await pg.locator(".tip-more").count() == 0)
        ok("Primaire : « C'est fait » reste à l'écran", await pg.evaluate("document.querySelector('[data-fdone0]').getBoundingClientRect().bottom<=innerHeight"))
        await pg.click(".obk"); await pause(pg); await ouvre(pg, "table"); ok("Primaire : rien pour mettre la table", await pg.locator(".otip").count() == 0)
        # ---- 6. parents, visite guidée
        for ta in ((390, 844), (360, 740), (1366, 900)):
            pg = await page("parents/conseils", ta); n = f"Parents {ta[0]}×{ta[1]} · "
            ok(n + "un conseil de la semaine, puis quatre lignes, sans défiler", await pg.locator(".tip-day").count() == 1 and await pg.locator(".tips-th button").count() == 4 and await pg.evaluate(BAS) <= ta[1], await pg.evaluate(BAS))
            ok(n + "rien ne dépasse, zones de 44 px", await pg.evaluate("document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.conseils button')].every(b=>b.getBoundingClientRect().height>=44)"))
        tous = []
        for k in ("bloque", "reviser", "parler", "maison"):
            await pg.evaluate("k=>{location.hash='#parents/conseils/'+k}", k); await pause(pg, 150); l = await pg.evaluate("[...document.querySelectorAll('.tl summary b')].map(x=>x.innerText)"); tous += l
            ok("Parents : " + k + ", des titres seulement", 2 <= len(l) <= 4 and await pg.locator(".tl[open]").count() == 0, l)
        ok("Parents : les 11 conseils, un seul endroit chacun", len(tous) == 11 and len(set(tous)) == 11, len(tous))
        pg = await page("parents/retours"); ok("Parents : une seule entrée, en haut de l'onglet", await pg.locator(".ptips-go").count() == 1 and await pg.evaluate("document.querySelector('.ptips-go').getBoundingClientRect().bottom<innerHeight/2"))
        await pg.click(".ptips-go"); await pause(pg); await pg.click(".tips-th button >> nth=0"); await pause(pg)
        for i in (0, 2): await pg.locator(".tl summary").nth(i).click(); await pause(pg)
        ok("Parents : un seul conseil ouvert, avec son livre", await pg.locator(".tl[open]").count() == 1 and "D’après" in await pg.inner_text(".tl[open] .tip-livre"))
        await pg.click(".set-back"); await pause(pg); await pg.click(".set-back"); await pause(pg); ok("Parents : retour à la page, puis à l'onglet", await pg.evaluate("location.hash") == "#parents/retours")
        pg = await page(); await pg.click(".tip-all"); await pause(pg); ok("Depuis Conseils : la page des parents, avec « ← Conseils »", "← Conseils" in await pg.inner_text(".set-back") and await pg.evaluate("location.hash") == "#parents/conseils")
        await pg.click(".set-back"); await pause(pg); ok("et le retour aux conseils des enfants", await pg.locator(".tips-th button").count() == 5)
        await pg.evaluate("()=>{KZT.S.lock={h:'x',s:'y'};KZT.render();location.hash='#parents/conseils'}"); await pause(pg)
        ok("Code parent actif : le code est demandé avant", await pg.locator("#unlockf").count() == 1 and await pg.locator(".par-tips").count() == 0)
        await pg.evaluate("location.hash='#leo'"); await pause(pg); ok("Aucun conseil de parent chez l'enfant", not [x for x in tous if x in await pg.inner_text("#root")])
        pg = await page(visite=True); await pause(pg, 900); ok("La visite guidée montre le conseil du jour", "conseil du jour" in (await pg.inner_text("body")).lower() and await pg.locator(".tour-pop, #tour, .tour").count() > 0)
        ok("Aucune erreur JavaScript", not errs, errs[:3])
        await b.close()
    print("\n".join(R)); k = sum(r.startswith("OK") for r in R); print(f"\n{k} / {len(R)}"); sys.exit(k != len(R))
asyncio.run(main())
