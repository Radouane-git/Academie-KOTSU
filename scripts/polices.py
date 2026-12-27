"""Prépare les trois polices de l'Académie pour le site (0.41.0) : site/fonts/*.woff2 et leurs licences.

À relancer seulement si un kanji nouveau apparaît dans l'appli (tests/recette_protections.py le signale) :
    git clone --depth 1 --filter=blob:none --sparse https://github.com/google/fonts /tmp/gf
    git -C /tmp/gf sparse-checkout set ofl/unbounded ofl/delagothicone ofl/atkinsonhyperlegible
    python3 -m pip install fonttools brotli
    python3 scripts/polices.py /tmp/gf/ofl

Le fichier d'origine de Dela Gothic One pèse 2,5 Mo : on ne garde que l'alphabet latin, les kana et les kanji écrits
dans l'appli. Les trois polices sont sous licence libre SIL OFL 1.1, sans nom réservé : les alléger est permis,
à condition de garder leur licence à côté.
"""
from __future__ import annotations

import io
import os
import re
import shutil
import sys

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(ROOT, "site", "fonts")
SOURCES = ["site/app.js", "site/index.html", "site/origami.js", "site/demo.json", "scripts/planner.py", "scripts/demo_data.py"]

# latin, latin étendu (prénoms de toute l'Europe), ponctuation, flèches et signes courants
LATIN = [*range(0x20, 0x250), *range(0x2BB, 0x2BD), *range(0x2C6, 0x2DE), *range(0x300, 0x30D), *range(0x1E00, 0x1F00),
         *range(0x2000, 0x2070), *range(0x20A0, 0x20C0), *range(0x2113, 0x2123), *range(0x2190, 0x2200), 0x2212, 0x2215, 0xFEFF, 0xFFFD]
KANA = [*range(0x3000, 0x3100), *range(0x30A0, 0x3100)]

POLICES = [  # dossier d'origine, fichier, nom sur le site, graisses à garder, signes
    ("atkinsonhyperlegible", "AtkinsonHyperlegible-Regular.ttf", "atkinson-400", None, LATIN),
    ("atkinsonhyperlegible", "AtkinsonHyperlegible-Bold.ttf", "atkinson-700", None, LATIN),
    ("atkinsonhyperlegible", "AtkinsonHyperlegible-Italic.ttf", "atkinson-400i", None, LATIN),
    ("unbounded", "Unbounded[wght].ttf", "unbounded", (500, 900), LATIN),
    ("delagothicone", "DelaGothicOne-Regular.ttf", "dela-gothic-one", None, LATIN + KANA),
]


def signes_de_l_appli() -> set[int]:
    txt = "".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in SOURCES)
    txt += "".join(chr(int(x, 16)) for x in re.findall(r"\\u([0-9a-fA-F]{4})", txt) if not 0xD800 <= int(x, 16) <= 0xDFFF)
    return {ord(c) for c in txt if ord(c) > 0x7F}


def main(ofl: str) -> None:
    os.makedirs(SORTIE, exist_ok=True)
    appli = signes_de_l_appli()
    for dossier, fichier, nom, graisses, signes in POLICES:
        f = TTFont(os.path.join(ofl, dossier, fichier))
        if graisses:
            tampon = io.BytesIO()   # enregistrée puis relue : l'allègement a besoin d'un fichier complet
            instancer.instantiateVariableFont(f, {"wght": graisses}).save(tampon)
            f = TTFont(io.BytesIO(tampon.getvalue()))
        o = subset.Options()
        o.flavor, o.notdef_outline, o.name_IDs = "woff2", True, ["*"]
        s = subset.Subsetter(o)
        s.populate(unicodes=set(signes) | appli)
        s.subset(f)
        f.flavor = "woff2"
        out = os.path.join(SORTIE, nom + ".woff2")
        f.save(out)
        shutil.copyfile(os.path.join(ofl, dossier, "OFL.txt"), os.path.join(SORTIE, f"OFL-{dossier}.txt"))
        print(f"{nom}.woff2 : {os.path.getsize(out) // 1024} Ko, {len(f.getBestCmap())} signes")


if __name__ == "__main__":
    main(sys.argv[1])
