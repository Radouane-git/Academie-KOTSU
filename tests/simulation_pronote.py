"""Lecteur Pronote (NON PUBLIÉ) : titres d'évaluations, cours remplacés, doublons, puis trois semaines dans le vrai planificateur.
Objets fictifs de même forme que ceux de pronotepy. Aucun réseau, aucun compte. Usage : python3 tests/simulation_pronote.py"""
import copy
import os
import sys
from datetime import date, datetime, timedelta
from types import SimpleNamespace as O

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import demo_data
import planner
import pronote_fetch as pf

R = []


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond:
        print("ÉCHEC", nom, info)


def cours(j, h, mat, test=False, titre=None, desc=None, cat=None, statut=None, annule=False, num=0, salle="B12", memo=None, casse=False):
    d = datetime.fromisoformat(f"{j}T{h}")
    class C(O):
        @property
        def content(self):
            if casse:
                raise ConnectionError("contenu illisible")
            return O(title=titre, description=desc, category=cat)
    return C(start=d, end=d + timedelta(minutes=55), subject=O(name=mat), classroom=salle, canceled=annule, num=num, test=test, status=statut, memo=memo)


def devoir(j, mat, txt):
    return O(date=date.fromisoformat(j), subject=O(name=mat), description=txt)


MUS = "ED.MUSICALE"
S = [("Évaluation de Éducation musicale", MUS, ""), ("Évaluation", MUS, ""), ("Contrôle n°2", "MATHEMATIQUES", ""), ("", MUS, ""), ("Devoir surveillé de mathématiques", "MATHEMATIQUES", ""),
     ("Évaluation sur les fractions", "MATHEMATIQUES", "Les fractions"), ("Contrôle chapitre 4 : Thalès", "MATHEMATIQUES", "Chapitre 4 : Thalès"),
     ("Évaluation d'éducation musicale : les percussions", "EDUCATION MUSICALE", "Les percussions"), ("<div>Contrôle&nbsp;: la Révolution</div>", "HISTOIRE-GEO", "La Révolution"),
     ("Les fractions", "MATHEMATIQUES", "Les fractions"), ("Français langue étrangère", "FRANCAIS", "Français langue étrangère"), ("Évaluation\nLe présent de l'indicatif", "FRANCAIS", "Le présent de l'indicatif"),
     ("Interrogation de vocabulaire, unit 3", "ANGLAIS LV1", "Vocabulaire, unit 3"), ("Test d'effort", "ED.PHYSIQUE & SPORT.", "Effort")]


def main():
    for t, mat, attendu in S:
        ok(f"Sujet de « {t} »", pf.sujet(t, mat, pf.pretty_subject(mat)) == attendu, repr(pf.sujet(t, mat, pf.pretty_subject(mat))))

    J = "2027-01-14"
    def ev(lecons, dev=()):
        return [d for d in pf.normaliser(lecons, list(dev))["homework"]]
    def un(*a, dev=(), **k):
        x = ev([cours(J, "08:00", MUS, True, *a, **k)], dev)
        return x[0]["text"] if len(x) == 1 and x[0]["eval"] else x
    V = pf.SANS_SUJET
    ok("Repère seul : sujet pas encore indiqué", un() == V, un())
    ok("Sujet pris dans le titre du cours", un("Évaluation : les percussions") == "Les percussions", un("Évaluation : les percussions"))
    ok("Titre vide de sens : description du cours", un("Évaluation", "Les instruments à vent") == "Les instruments à vent")
    ok("Statut « Cours modifié » : pas pris pour un sujet", un(statut="Cours modifié", cat="Cours") == V)
    ok("DS : dit, donc une séance de plus", un("Les fonctions", statut="Devoir Surveillé") == "DS : Les fonctions" and un(cat="Devoir surveillé") == "DS : " + V, un(cat="Devoir surveillé"))
    ok("Contenu illisible : la lecture continue", un(casse=True) == V)
    ok("Deux heures de suite : une seule évaluation", len(ev([cours(J, "08:00", MUS, True), cours(J, "09:00", MUS, True)])) == 1)
    ok("Cours annulé : pas d'évaluation", ev([cours(J, "08:00", MUS, True, annule=True)]) == [])
    ok("Déjà dans les devoirs : comptée une fois, sans répéter « Évaluation »", un(dev=[devoir(J, MUS, "Évaluation sur les percussions")]) == "Les percussions")
    ok("Devoir sans sujet, contenu du cours avec : complété", un("Les percussions", dev=[devoir(J, MUS, "Évaluation de Éducation musicale")]) == "Les percussions")
    ok("« Réviser le chapitre 3 » : c'est le sujet, pas un devoir de plus", un(dev=[devoir(J, MUS, "Réviser le chapitre 3")]) == "Réviser le chapitre 3", un(dev=[devoir(J, MUS, "Réviser le chapitre 3")]))
    x = ev([cours(J, "08:00", MUS, True, "Les percussions")], [devoir(J, MUS, "Apprendre la chanson"), devoir(J, "MATHEMATIQUES", "Ex 3 p. 20")])
    ok("Autres devoirs du jour : rien de perdu", len(x) == 3 and {d["text"] for d in x} == {"Les percussions", "Apprendre la chanson", "Ex 3 p. 20"}, x)
    # défauts vus au premier essai réel (28/12), textes inventés
    seul = lambda *t: [(d["subject"], d["text"], d["eval"]) for d in ev([], [devoir(J, "SES", x) for x in t])]
    ok("« Contrôle » en tête et « ch. 2 »", seul("Contrôle Connaître le I) du ch. 2 et les définitions. Prendre sa calculatrice") == [("SES", "Connaître le I) du chapitre 2 et les définitions. Prendre sa calculatrice", True)], seul("Contrôle Connaître le I) du ch. 2 et les définitions. Prendre sa calculatrice"))
    ok("« Evaluation : » devant un titre entre guillemets", seul('Evaluation : "Le marché" et "Les prix"') == [("SES", '"Le marché" et "Les prix"', True)], seul('Evaluation : "Le marché" et "Les prix"'))
    ok("Deux lignes pour un contrôle, dont une sans sujet : une seule", seul("Evaluation", "Contrôle Connaître le marché") == [("SES", "Connaître le marché", True)] == seul("Contrôle Connaître le marché", "Evaluation"), seul("Evaluation", "Contrôle Connaître le marché"))
    x = seul("Refaire les exercices en vue d'une interrogation écrite", "Relire le cours en vue de l'interrogation")
    ok("« Interrogation » : une évaluation ; le deuxième travail du jour reste un devoir", x == [("SES", "Refaire les exercices en vue d'une interrogation écrite", True), ("SES", "Relire le cours en vue de l'interrogation", False)], x)
    x = [(d["due"], d["text"], d["eval"]) for d in ev([cours("2027-01-19", "08:00", "SES", True)], [devoir(J, "SES", "Apprendre la leçon : interrogation mardi")])]
    ok("Interrogation annoncée pour un autre cours, marqué lui aussi : une seule évaluation", x == [(J, "Apprendre la leçon : interrogation mardi", False), ("2027-01-19", "Apprendre la leçon : interrogation mardi", True)], x)
    ok("DS en tête : dit, et le sujet gardé", seul("DS sur le marché\nApporter une copie") == [("SES", "DS : Le marché\nApporter une copie", True)], seul("DS sur le marché\nApporter une copie"))
    ok("Devoirs ordinaires du même jour : jamais regroupés", len(seul("Ex 1 p. 20", "Ex 2 p. 21")) == 2)
    h = ev([], [devoir(J, MUS, "Évaluation de Éducation musicale")])[0]
    ok("Même défaut dans un simple devoir : corrigé", h["text"] == V and h["eval"], h)
    s = pf.normaliser([cours(J, "08:00", "MATHEMATIQUES", num=1, annule=True), cours(J, "08:00", "SVT", num=2)], [])["schedule"]
    ok("Cours remplacé : seul le nouveau est montré", [c["subject"] for c in s] == ["SVT"], s)
    s = pf.normaliser([cours(J, "08:00", "MATHEMATIQUES", annule=True)], [])["schedule"][0]
    ok("Cours annulé : dit « sur Pronote »", s == {"date": J, "start": "8h00", "end": "8h55", "subject": "Maths", "room": "B12", "cancelled": "Annulé sur Pronote"}, s)
    ok("« Salle musculation » : pas « salle Salle »", pf.normaliser([cours(J, "08:00", "EPS", salle="Salle musculation")], [])["schedule"][0]["room"] == "musculation")
    try:
        pf.fetch("2027-01-01", "2027-01-08"); ok("Sans client : refus", False)
    except pf.PasRelie:
        ok("Sans client : refus", True)

    # trois semaines, une synchro par jour, dans le vrai planificateur
    cfg = copy.deepcopy(demo_data.CFG)
    cfg["children"] = [dict(cfg["children"][0], source="pronote", recurring=[]), cfg["children"][2]]
    lecons, devs = [], []
    for k in range(28):
        d = date(2027, 1, 4) + timedelta(days=k)
        for a, _, mat in demo_data.COLLEGE.get(d.isoweekday(), []):
            t = (d.isoformat(), mat) in {("2027-01-12", "EDUCATION MUSICALE"), ("2027-01-21", "SVT")}
            lecons.append(cours(d.isoformat(), a.replace("h", ":").zfill(5), mat, t, "Contrôle : la cellule" if mat == "SVT" and t else None))
            if d.isoweekday() in (1, 4) and mat == "FRANCAIS":
                devs.append(devoir(d.isoformat(), mat, "Rédiger la suite du récit (une page)"))
    client = O(info=O(name="EXEMPLE Léo"), lessons=lambda a, b: [c for c in lecons if a <= c.start.date() <= b], homework=lambda a, b: [h for h in devs if a <= h.date <= b])
    plans, today, titres, evs, tard, textes = {}, date(2027, 1, 4), set(), set(), [], ""
    while today <= date(2027, 1, 24):
        mon = today - timedelta(days=today.weekday())
        lu = pf.fetch(mon.isoformat(), (mon + timedelta(days=16)).isoformat(), client=client)["students"][0]
        for w in (mon, mon + timedelta(days=7)):
            plans[w] = planner.build_week(cfg, w, {"leo": lu}, [], prev_week=plans.get(w - timedelta(days=7)), today=today, frozen=plans.get(w), cancellations=[], off={})
            ch = plans[w]["children"]["leo"]
            evs |= {tuple(e) for e in ch["evals"]}
            textes += str(ch) + str(plans[w]["notes"])
            for d, bl in ch["blocks"].items():
                titres |= {(d, b["l"]) for b in bl if b["k"] == "rev"}
                lec = [(planner.m(c["s"]), planner.m(c["e"])) for c in ch["lessons"].get(d, [])]
                tard += [(d, b) for b in bl if b["k"] in ("dev", "rev", "app") and (planner.m(b["t"]) >= 21 * 60 + 30 or any(a <= planner.m(b["t"]) < z for a, z in lec))]
        today += timedelta(days=1)
    ok("Épreuves : matière et sujet, sans répétition", evs == {("2027-01-12", f"Éducation musicale : {V}"), ("2027-01-21", "SVT : La cellule")}, evs)
    for d, mat in ((date(2027, 1, 12), "Éducation musicale"), (date(2027, 1, 21), "SVT")):
        n = sorted({x for x, l in titres if l.startswith(mat)})
        ok(f"{mat} : préparée 3 jours et relue le matin", len(n) >= 3 and n[-1] == d.isoformat(), n)
    ok("Aucun devoir trop tard ni pendant un cours", not tard, tard[:3])
    ok("« Évaluation de Éducation musicale » n'apparaît plus, EcoleDirecte non plus", "Évaluation de" not in textes and "EcoleDirecte" not in textes and "genda Pronote" in textes)
    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1


if __name__ == "__main__":
    raise SystemExit(main())
