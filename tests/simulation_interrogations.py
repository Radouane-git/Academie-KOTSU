"""« Interrogation » écrite dans un devoir, case non cochée par le professeur (0.49.0) : préparée comme une évaluation, au bon jour, une seule fois.
Famille fictive, vrai planificateur, aucun réseau. Usage : python3 tests/simulation_interrogations.py"""
import copy
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import demo_data
import planner

R = []


def ok(nom, cond, info=""):
    R.append(bool(cond))
    if not cond:
        print("ÉCHEC", nom, str(info)[:400])


def h(due, text, subj="Maths", ev=False):
    return {"due": due, "subject": subj, "text": text, "eval": ev}


def evals(*hw):
    return [(x["due"], x["text"]) for x in planner.interrogations(list(hw)) if planner.classify(x) == "eval"]


def semaines(hw, debut=date(2027, 1, 4), n=3):
    """Une synchro par jour pendant trois semaines ; rend les missions de Léo par jour, et les règles violées."""
    cfg = copy.deepcopy(demo_data.CFG)
    cfg["children"] = [dict(cfg["children"][0], recurring=[])]
    plans, tard, out = {}, [], {}
    for k in range(7 * n):
        today = debut + timedelta(days=k)
        mon = today - timedelta(days=today.weekday())
        for w in (mon, mon + timedelta(days=7)):
            lu = {"leo": {"homework": copy.deepcopy(hw), "schedule": demo_data.schedule(demo_data.COLLEGE, w)}}
            plans[w] = planner.build_week(cfg, w, lu, [], prev_week=plans.get(w - timedelta(days=7)), today=today, frozen=plans.get(w), cancellations=[], off={})
    for w, p in plans.items():
        for d, bl in p["children"]["leo"]["blocks"].items():
            for b in bl:
                if b["k"] in ("dev", "app", "rev", "lec"):
                    out.setdefault(d, []).append((b["t"], b["k"], b["l"]))
                    if planner.m(b["t"]) >= 21 * 60 + 30:
                        tard.append((d, b))
    return out, tard


J = "2027-01-12"   # mardi


def main():
    for t in ("Réviser le chapitre 7 pour l'interrogation écrite", "Interrogation de vocabulaire", "Bien apprendre la leçon en vue d'une interrogation", "Revoir la correction des exercices avant l'interrogation",
              "Apprendre ses notes de cours pour l'interrogation", "INTERROGATIONS orales sur les verbes"):
        ok(f"Comptée : {t}", evals(h(J, t)) == [(J, t)], evals(h(J, t)))
    for t in ("Faire la correction de l'interrogation", "Faire signer l'interrogation", "Refaire l'interrogation au propre", "Corriger votre dernière interrogation", "Pas d'interrogation mais relire la leçon",
              "Ex 3 p. 20. Interrogation reportée", "Placer les points d'interrogation : ex 4", "Mettre un point d’interrogation"):
        ok(f"Pas comptée : {t}", evals(h(J, t)) == [], evals(h(J, t)))
    for t, d in (("Apprendre la leçon. Interrogation vendredi", "2027-01-15"), ("Interrogation le 18 janvier sur Thalès", "2027-01-18"), ("Interrogation le 18/01", "2027-01-18"), ("Revoir le cours, interrogation mardi", J),
                 ("Interrogation sur la leçon du 5 janvier", J), ("Ex 3/4 et interrogation", J), ("Relire vendredi. Interrogation sur Thalès", J)):
        x = planner.interrogations([h(J, t)])
        ok(f"Au bon jour : {t}", evals(h(J, t)) == [(d, t)] and x[0]["due"] == J and len(x) == (1 if d == J else 2), x)
    ok("Fin décembre : l'année d'après", evals(h("2026-12-18", "Interrogation le 5 janvier")) == [("2027-01-05", "Interrogation le 5 janvier")])
    a, b = h(J, "Retravailler le chapitre 7 en vue d'une interrogation"), h(J, "Refaire les ex 1 à 12 en vue d'une interrogation")
    ok("Deux devoirs pour la même : une préparation, le deuxième reste un devoir", evals(a, b) == [(J, a["text"])] and len(planner.interrogations([a, b])) == 2)
    ok("Case déjà cochée : rien de plus", evals(h(J, "Contrôle", ev=True), a) == [(J, "Contrôle")])
    ok("Annoncée mardi, puis donnée pour vendredi : une seule, avec le texte de vendredi",
       evals(h(J, "Interrogation vendredi"), h("2027-01-15", "Réviser pour l'interrogation")) == [("2027-01-15", "Réviser pour l'interrogation")])
    s = [h(J, "Ex 3 p. 20"), h(J, "Évaluation sur les fractions", ev=True)]
    ok("Sans ce mot : rien ne change, et l'entrée n'est pas modifiée", planner.interrogations(s) == s and planner.interrogations([a]) != [a] and a["eval"] is False)

    # dans le vrai planning
    out, tard = semaines([h("2027-01-15", "Réviser le chapitre 7 pour l'interrogation écrite")])
    rev = sorted((d, l) for d, v in out.items() for _, k, l in v if k == "rev")
    coche, _ = semaines([h("2027-01-15", "Réviser le chapitre 7", ev=True)])
    ok("Planning : exactement comme si le professeur avait coché la case", out == coche, (rev, coche))
    ok("Planning : des révisions les trois jours d'avant et le matin même", sorted({d for d, _ in rev}) == ["2027-01-12", "2027-01-13", "2027-01-14", "2027-01-15"], rev)
    ok("Planning : plus de simple leçon en double", not [l for v in out.values() for _, k, l in v if k == "app"], out)
    ok("Planning : rien après 21h30", not tard, tard[:2])
    for x in rev:
        print("   ", *x)
    print(f"{sum(R)} vérifications réussies sur {len(R)}")
    return 0 if all(R) else 1


if __name__ == "__main__":
    raise SystemExit(main())
