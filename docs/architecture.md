# Dossier d'architecture

## 1. Vue d'ensemble

```
            ┌──────────────────────────┐
            │  ENT (EcoleDirecte)      │  pas d'API officielle
            └────────────┬─────────────┘
                         │ HTTPS (client maison, compte parent)
                         │ 7h et 18h + double-clic « Synchro planning »
            ┌────────────▼─────────────┐
            │  PC Windows de la maison │  Python : ed_fetch → planner → sync
            │  identifiants chiffrés   │  (DPAPI, session Windows)
            └────────────┬─────────────┘
                         │ HTTPS REST, clé secrète Supabase
            ┌────────────▼─────────────┐
            │  Supabase (Postgres)     │  RLS, une cloison par famille
            └────────────┬─────────────┘
                         │ HTTPS, clé publique + session du compte famille
            ┌────────────▼─────────────┐
            │  Site statique           │  GitHub Pages, appli installable
            │  (téléphones, PC)        │  HTML + JS sans framework
            └──────────────────────────┘
```

Principes :
- **Le dépôt est public** : il ne contient que du code. Aucune donnée de la famille, aucun secret.
- **Le site est statique** : il lit et écrit dans Supabase directement depuis le navigateur.
- **La synchro tourne sur le PC de la maison** : l'ENT bloque les connexions venant des serveurs
  (adresses de centres de données), voir [decisions.md](decisions.md).

## 2. Composants

### 2.1 Site (`site/`)
| Fichier | Rôle |
|---|---|
| `index.html` | page unique : styles, chargement des polices et des scripts avec `?v=<version>` pour vider le cache |
| `origami.js` | dessins des 20 pliages et de leurs étapes (0.36), écrits par `scripts/origami.py` : ne pas modifier à la main |
| `app.js` | toute l'application (rendu, navigation par `#adresse`, formulaires, temps réel) |
| `config.js` | adresse Supabase, clé **publique** (`sb_publishable_…`), domaine des comptes (`FAMILY_DOMAIN`) |
| `manifest.webmanifest`, `icons/` | installation comme une appli |
| `fonts/` | les trois polices, allégées par `scripts/polices.py`, et leurs licences (SIL OFL 1.1) (0.41) |
| `lib/` | `supabase-js` 2.45.4 (fichier UMD d'origine) et sa licence (MIT) (0.41) |
| `demo.json` | données fictives du mode démo (`?demo`), générées par `scripts/demo_data.py` ; clé `primaire` montrée avec `?demo&primaire` |
| `preview/` | préversions à valider ; renvoie vers l'accueil quand il n'y en a pas |

- Bibliothèque : `supabase-js` (UMD), servie par le site (`lib/`, 0.41). Aucun outil de build. Seuls services appelés par l'appli : Supabase et, si la météo est réglée, Open-Meteo.
- Connexion (0.37) : l'identifiant tapé devient l'adresse du compte (`identifiant@FAMILY_DOMAIN`, voir `famMail`) ; `signInWithPassword` ;
  session gardée dans le navigateur. Création de compte : `signUp` avec le code d'invitation, vérifié par la base.
- Stockage de l'appareil (0.37) : `kotsu-chez` = la famille à qui appartiennent la copie hors ligne, les coches en attente, les
  brouillons… Une autre famille se connecte : `famOwn()` met ces clés de côté (`@<famille>|<clé>`) et ressort les siennes.
- **Renommage (0.39)** : au premier lancement, `renomme()` recopie les anciennes clés `kizuna-…` de l'appareil sous `kotsu-…`, les relit, puis
  les efface (coches en attente réunies ; en préversion, simple copie). Les sauvegardes `kizuna-sauvegarde-*.json` se remettent toujours.
  `sw.js` renvoie une appli installée à l'ancienne adresse vers la nouvelle quand l'ancienne n'existe plus.
- Démo : `?demo&connexion` montre la connexion, puis une famille vide, sans aucune base.
- Temps réel : abonnement aux changements de la table `checks` ; relecture toutes les 60 s et au retour sur l'onglet.
  Seuls les ajouts et modifications sont diffusés (0.37) : Supabase n'applique pas la RLS aux effacements, qui iraient à toutes les familles.
- **Lecture par paquets (0.28.1)** : la base ne rend que 1 000 lignes par demande. Les tables lues en entier (`checks`, `extras`, sauvegarde) passent par `selectAll()` (paquets triés par `id`, jusqu'au paquet vide). Une coche faite sur l'appareil pendant une relecture n'est jamais écrasée par elle (`TOUCHED`). Test : `tests/recette_coches.py`.
- Publication : workflow `.github/workflows/pages.yml` à chaque push touchant `site/`.

- **Hors ligne (0.17)** : `site/sw.js` (service worker) garde une copie des pages, scripts, icônes, de la bibliothèque
  Supabase et des polices ; réseau d'abord pour le site (les mises à jour passent toujours), jamais pour les données.
  L'appli enregistre une copie des données après chaque chargement (`localStorage`, clé `kotsu-snap`) et l'utilise
  si Supabase est injoignable ; les coches hors ligne vont dans `kotsu-queue`, envoyées à l'événement `online`.
  Depuis la 0.33.0 : saisie du carnet et de la fiche pas encore envoyée dans `kotsu-lecture-<id>` (avec la dernière version
  connue de la base, pour réunir les deux ; chaque note du carnet porte un repère `k`), et brouillons des formulaires dans
  `kotsu-brouillons` (14 jours, effacés à la déconnexion).
- **Sauvegarde protégée (0.41)** : fichier `kotsu-sauvegarde-<date>.json` = `{format, version: 2, at, protege: {methode, cle, tours, sel, iv}, data}`.
  `data` (base64) est le contenu ci-dessous chiffré en AES-256-GCM (étiquette de 16 octets à la fin) ; clé = PBKDF2-SHA256 du mot de passe
  (UTF-8, forme NFC, sans espaces autour), `sel` et `iv` en base64, 600 000 tours. De quoi rouvrir un fichier même sans l'appli.
- **Contenu d'une sauvegarde (0.17 ; fichier entier avant la 0.41)** : `{format, version, at, settings, plans, checks,
  tables:{checks, extras, ideas, stamps, sensei_messages, books, cancellations, teacher_notes, tips}}` ; l'import
  accepte ce format et l'ancien format d'historique.

### 2.2 Synchronisation (`scripts/`, `windows/`)
| Fichier | Rôle |
|---|---|
| `scripts/ed_fetch.py` | client ENT : poignée de main GTK, connexion, double authentification (question de sécurité), devoirs, emploi du temps ; normalise vers un format commun |
| `scripts/planner.py` | calcule les semaines : répartit les tâches dans les créneaux, applique les règles de [fonctionnel.md](fonctionnel.md) § 5 |
| `scripts/calendrier.py` | jours fériés (calculés) et vacances scolaires (API officielle, copie de secours `calendrier_scolaire` dans `private_kv`) (0.25) |
| `scripts/sync.py` | orchestre : lit réglages et ajouts dans Supabase, appelle chaque ENT à part (`lire_ent`, 0.48), calcule, écrit les semaines et le journal |
| `scripts/demo_data.py` | famille fictive : génère `site/demo.json`, et remplit la famille 0 de la base (0.37) |
| `windows/installer.ps1` | installe Python si besoin, demande les identifiants, les chiffre, crée la tâche planifiée et le raccourci |
| `windows/sync-windows.ps1` | lanceur : télécharge le code à jour du dépôt, déchiffre les identifiants en variables d'environnement, lance `sync.py` |

Variables d'environnement lues par `sync.py` : `ED_USERNAME`, `ED_PASSWORD`, `SUPABASE_URL`,
`SUPABASE_SERVICE_KEY`, `ED_INTERACTIVE` (1 = console ouverte : la question de sécurité peut être posée),
`PLAN_TODAY` (tests), `ED_FAMILY` (facultatif, voir ci-dessous), `PRONOTE_FAMILY` (0.48, sans effet tant qu'aucun lecteur Pronote n'est installé).

Deux ENT (0.48) : les enfants sont groupés par `source`, chaque groupe est lu dans son propre essai, EcoleDirecte en dernier (il peut poser une
question). Un échec va dans `pannes` ; ses enfants gardent la copie `ed_cache`, qui porte maintenant la date de lecture de chacun (`lu_le`).
Journal : `details.ents` (ENT lus) et `details.ent_pannes` (ENT muets). Erreur seulement si aucun n'a répondu un jour d'école.
Un lecteur rend le format d'`ed_fetch` : `{"students": [{"name", "homework", "schedule"}]}`.

Pronote (0.48, essai) : `scripts/pronote_fetch.py` (connexion par QR code avec `pronotepy`, clé renouvelée à chaque connexion, chiffrée par DPAPI dans
`pronote.bin`, normalisation), `scripts/pronote_fenetre.py` (page servie sur 127.0.0.1, clé au hasard exigée à chaque demande), `windows/pronote.ps1`
(installe `requirements-pronote.txt` dans un dossier à part). `fetch()` refuse tant que le coffre est en mode `essai`. Mode `kotsu` (0.50, `scripts/pronote_kotsu.py`) : la fenêtre note la famille et l'enfant dans le coffre
et met `source: "pronote"` ; la synchro lit alors cette famille. Arrêt ou 31e jour : clé détruite, enfant remis en saisie à la main, semaines et copie nettoyées.

Plusieurs familles (0.37) : `main()` appelle `synchro_famille()` pour chacune. La clé secrète passe outre la RLS : c'est la classe `Supa`
qui limite chaque lecture à la famille et lui rattache chaque écriture. Les identifiants ENT du PC servent à une seule famille
(`ED_FAMILY`, sinon la plus ancienne hors démo), traitée en dernier ; les autres sont planifiées avec leurs missions ajoutées.

Semaines calculées : semaine en cours + suivante (+ une troisième le week-end).

### 2.3 Base Supabase (`supabase/schema.sql`)

Modèle (0.37) :
```
auth.users 1 ── 1 family_members * ── 1 families 1 ──< * toutes les tables de données (family_id)
                                       families 1 ──< * invitations
```
| Table | Contenu | Écrit par |
|---|---|---|
| `families` | une ligne par famille : `name` (repère interne), `demo` (famille fictive), `ent` (celle dont le PC a les identifiants EcoleDirecte, 0.42), `depart` (jour du départ : tout est effacé trois mois après, 0.42) | SQL (`invite`, `depart`) |
| `family_members` | un compte = une seule famille ; une famille peut avoir plusieurs comptes | création de compte |
| `invitations` | empreinte du code, famille, date limite, date d'utilisation | SQL (`invite`), création de compte |

- Chaque table de données a `family_id` : obligatoire, clé étrangère vers `families`, remplie toute seule par la base
  (`current_family()`) : le site n'en parle jamais. Effacer une famille efface toutes ses données.
- Clés primaires `(family_id, …)` pour `settings`, `plans`, `checks`, `mfa_answers`, `private_kv` : deux familles peuvent avoir le même
  identifiant d'enfant ou de semaine. Les autres tables gardent leur `uuid`, avec un index qui commence par `family_id`.
- **Toute nouvelle table** doit avoir `family_id` et la règle « cloison famille » ; `tests/cloison_familles.sql` échoue si on l'oublie.
- **Durées et départ (0.42)**, fonctions de `schema.sql` : `menage()` (synchro seulement, à chaque passage, toutes les familles) ; `effacer_ma_famille()`
  (site ; exige une connexion par mot de passe de moins de 10 minutes, lue dans le champ `amr` du jeton) ; `famille_existe(id)` (site, même déconnecté ;
  oui ou non) ; `effacer_famille(nom)` et `depart(nom, date)` (SQL Editor seulement). Une coche est datée par son identifiant, pas par `updated_at` :
  **un nouveau type d'identifiant de coche doit être ajouté à `menage()`** s'il porte une date ou s'il est un souvenir (`tests/menage.sql`).
- Appareil d'une famille effacée : `famGone()` vide ses clés `kotsu-…` (ou `@famille|…`) seulement si la base répond clairement « non ».
- À faire plus tard : une vraie table des enfants (aujourd'hui une liste JSON dans `settings`), reliée par clés étrangères.

| Table | Contenu | Écrit par |
|---|---|---|
| `reading` | livres en cours : carnet (`notes` jsonb : epoque, narrateur, persos, lieux, chapitres, passages), fiche (`sheet` jsonb), `status` en_cours / fini, `book_id` vers `books` | site (Bibliothèque) |
| `vocab` | carnet de vocabulaire (0.52) : `word`, `definition` (peut être vide), `source`, `page`, `sentence`, un par enfant et par mot | site (Bibliothèque) |
| `challenges` | défis d'équipe (0.23) : `title`, `detail`, `due`, `reward`, `status`, `created_at` ; la part de chaque enfant est une ligne de `checks` (`chal|<id>|<enfant>`) | site (Parents → Actions) |
| `settings` | clé `famille` : enfants, activités, coucher, corvées, couleurs, réglages ; clé `parent_lock` : empreinte du code parent avant la 0.43 (`{h, s, at}`), depuis un simple repère sans valeur ; clé `derniere_sauvegarde` : date de la dernière sauvegarde téléchargée (`{at}`, 0.34) | site (Paramètres), import |
| `plans` | une ligne par semaine (`week_start`, `data` JSON, `source` : `auto` ou verrouillée) | synchro, import |
| `checks` | une ligne par case cochée (`id` de la tâche, `difficulty` 1 à 5, `method` liste, `minutes` — facultatifs) | site |
| `extras` | missions ajoutées à la main | site |
| `ideas` | missions proposées par un enfant (0.38.0 : `kind` = `mission-dev`, `-app`, `-lec` ou `-rev` ; `title` consigne, `detail` matière, `date` jour ; copiées dans `extras` à l'acceptation) et idées de loisirs (`status` : ok / proposee / non ; `proposed_by` : enfant qui propose ; 0.28.0 : `original`, l'idée telle que proposée quand le parent l'a modifiée, `{title, detail, date}` ; `mentor_note`, mot facultatif du parent) | site |
| `stamps` | tampons de l'Académie | site |
| `sensei_messages` | mots du sensei | site |
| `books` | livres lus | site |
| `cancellations` | cours annulés depuis le site | site |
| `tips` | conseils de la famille (titre, texte, source, matière, moments, enfant) | site |
| `teacher_notes` | retours des professeurs : original privé, version pour l'enfant, objectif, partage | site, seulement par `parents_lire`, `retours_ecrire` et `retours_effacer` (0.43) |
| `parent_codes` | code parent d'une famille : empreinte, essais ratés, attente (0.43) ; aucun accès depuis le site | `code_changer`, `code_ouvrir` |
| `acceptations` | version des conditions acceptée, par compte, avec la date de la base (0.45) ; ni modifiable ni effaçable depuis le site | `new_account` à la création du compte, sinon le site |
| `editeur` | une ligne : nom et contact de la personne qui tient l'Académie (0.45) ; sans contact, celui de `site/textes.js` ; aucun accès direct depuis le site | `editeur_regler` (SQL Editor) ; lu par `editeur()`, le nom pour les familles seulement |
| `parent_cles` | empreinte de la clé de chaque appareil déverrouillé, valable un jour ou un an (0.43) ; aucun accès depuis le site | `code_ouvrir`, `code_changer` |
| `sync_log` | résultat de chaque synchro (état, message court, détails techniques sans donnée personnelle) | synchro |
| `mfa_answers` | réponse à la question de sécurité de l'ENT, le temps que l'appareil soit reconnu ; aucun accès depuis le site (0.41.1) | synchro |
| `private_kv` | clés techniques privées (appareil reconnu par l'ENT) | synchro |

Identifiants de tâches (stables d'une synchro à l'autre, servent de clé aux coches) :
`<enfant>|<date>|<type>|<texte-simplifié>` ; pastilles de relecture `<…>|r|t|<matière>` et `<…>|r|d|<matière>` ;
idées `idea|<uuid>` ; objectif tenu dans la semaine `goal|<id du retour>|<lundi>` ; alerte « À vérifier » traitée
`alerte|<empreinte du titre et du texte>` (0.28.0 : la même alerte garde la même empreinte d'une synchro à l'autre).

Évolution du schéma : chaque version qui ajoute une table ajoute un bloc à la fin de `schema.sql`
(idempotent : `create table if not exists`, `drop policy if exists`) à exécuter dans le SQL Editor.

Un enfant dans `settings.famille.children` (0.35) : `id` (créé d'après le prénom, ne change plus), `name`, `meta` (« 13 ans · 4e »),
`level` (`primaire` / `college` / `lycee`), `bedtime`, `bedtime_sport`, `commute_min` (trajet de l'école à la maison en minutes, 30 si absent, réglé dans l'appli depuis la 0.51), `theme`, `activities`, `ed_same_as` (même classe qu'un autre enfant), et :
`source` (`"aucun"` = pas d'ENT ; `"pronote"`, pas encore proposé ; absente = EcoleDirecte), `school_fallback` (heures d'école sans ENT, `{"1": ["8h30", "16h30"]}`,
1 = lundi), `added` (date d'ajout), `archived` (date d'archivage), `away` (périodes d'archivage passées, pour les défis d'équipe).
Primaire (0.36) : `max_min` (minutes de devoirs au plus par soir), `coche` (`seul` / `parent`), `paper` (couleur du papier),
`univers` (`"grands"` = écran des grands, dès le CM1 ; absent = atelier d'origami). Un pliage gagné est une ligne de `checks` :
`ori|<enfant>|<date>|<modèle>|<papier>`. Une mission des parents a l'identifiant `<enfant>|<date>|x|<id de extras>`, calculé pareil par
le site (tout de suite) et par le planificateur (à la synchro) : la coche est gardée.
Aucun enfant n'est jamais retiré de la liste par le site : sa place sert aux couleurs par défaut et aux corvées.

### 2.4 Format commun d'une semaine (`plans.data`)
```json
{
  "week_start": "2026-11-23", "title": "Du lundi 23 au dimanche 29 novembre 2026",
  "days": [{"date": "…", "wd": 1, "short": "Lun", "num": 23, "long": "Lundi 23 novembre"}],
  "children": {
    "<enfant>": {
      "blocks":  {"<date>": [{"t": "17h25", "k": "rev", "l": "…", "d": "…", "id": "…"}]},
                 // mission ajoutée à la main : "x": 1, "xid": id dans extras, "xdue": sa date de rendu (0.22.4) ;
                 // le site masque le bloc si la mission est supprimée ou si sa date a changé
      "due":     {"<date>": ["…"]},  "evals": [["<date>", "…"]],
      "school":  {"<date>": "Collège 8h00 – 16h25"},
      "lessons": {"<date>": [{"s": "8h00", "e": "8h55", "m": "Maths", "r": "B12", "x": "motif d'annulation"}]}
    }
  },
  "notes": [["titre", "texte"]],
  // 0.25 : jours sans cours de la semaine, semaine neutre pour le grade, état du calendrier
  "off": {"<date>": {"k": "vac", "l": "Vacances de Noël", "rentree": "<date>", "ferie": "Noël"}},
  "neutral": true, "vac": "Vacances de Noël",
  "calendrier": {"zone": "C", "etat": "api | cache | absent", "next": {"l": "…", "start": "<date>", "end": "<date de reprise>"}}
}
```
Types de blocs (`k`) : `dev` devoir, `app` apprendre, `rev` révision, `lec` lecture, `rel` relire les leçons,
`cor` corvée, `ran` rangement, `org` sac, `loi` loisir, `rep`/`repas`/`act`/`dodo` repères non cochables.
Primaire : `min` (durée en minutes) sur les missions. Marqueurs : `x` (mission ajoutée à la main), `over` (pas de place avant le coucher).

## 3. Sécurité et vie privée

| Secret | Où il vit | Jamais |
|---|---|---|
| Mot de passe familial | dans la tête des membres de la famille ; vérifié par Supabase Auth | dans le dépôt |
| Clé publique Supabase | `site/config.js` (publique par nature) | — |
| Clé secrète Supabase | PC de la maison, chiffrée (DPAPI) | dans le dépôt, sur le site, dans une conversation |
| Identifiants ENT | PC de la maison, chiffrés (DPAPI) | idem |

- **RLS** sur toutes les tables, avec une règle **restrictive** « cloison famille » : un compte ne lit et n'écrit que les lignes de sa
  famille, même si une autre règle plus large était ajoutée par erreur. Droits accordés explicitement (`grant`).
- **Inscriptions** : ouvertes dans Supabase, mais refusées par la base sans code d'invitation valable (déclencheur `new_account` sur
  `auth.users`). **Ne jamais les ouvrir avant d'avoir lancé le bloc v0.37.0.** Seule l'empreinte du code est gardée.
- La clé secrète ouvre toutes les familles : jamais sur le PC d'une autre famille.
- La clé secrète contourne la RLS : elle ne sert qu'à la synchro.
- Les journaux ne contiennent que des comptages et des messages courts ; les identifiants sont masqués dans les erreurs.
- **Code parent** (0.14, vérifié par la base depuis la 0.43) : `code_ouvrir` compte les essais ratés de la famille et impose l'attente ; bon code, elle remet
  à l'appareil une clé au hasard (`kotsu-cle` : session un jour, « Rester déverrouillé » un an), dont la base ne garde que l'empreinte. `parents_lire(clé)` rend les
  retours de professeurs : tous si la clé est valable ou s'il n'y a pas de code, sinon les retours montrés, sans `original`. Le site n'a plus aucun accès
  direct à `teacher_notes`, `parent_codes` ni `parent_cles` ; l'appareil ne garde jamais de texte privé (`pubNotes`).
  Pour tout le reste (plannings, réglages, sceaux…), le code reste une protection d'usage : le compte de la famille peut le lire.
- Tant que le bloc v0.43.0 n'est pas lancé (`S.srv` faux), l'appli marche comme avant. Base en panne : l'espace Parents reste fermé.
- Dépôt public : pas de prénoms, horaires d'activités ou fichiers d'historique (l'historique s'importe depuis le site).

## 4. Limites connues

- L'ENT n'a pas d'API officielle : un changement de son site peut casser la synchro (le planning reste utilisable,
  les ajouts à la main aussi).
- La synchro dépend du PC de la maison (allumé au moins une fois par jour ; la tâche est rattrapée au démarrage).
- Supabase gratuit met en pause un projet inactif 7 jours : la synchro quotidienne l'en empêche.
- Hors ligne (0.17) : lecture des données de la dernière ouverture (copie `kotsu-snap` dans le navigateur) et coches mises en file (`kotsu-queue`) ; les formulaires demandent le réseau.
- Bibliothèque Supabase : servie par le site (`lib/`, 0.41) avec une empreinte `integrity` (SHA-384) et
  `crossorigin="anonymous"`. Changer de version de Supabase = recalculer l'empreinte
  (`openssl dgst -sha384 -binary <fichier> | openssl base64 -A`), **donner un nouveau nom au fichier** (`lib/` et `fonts/` sont lus dans la
  copie de l'appareil d'abord) et le changer aussi dans `sw.js` ; sinon le script est refusé et l'appli ne démarre plus.
- Polices (0.41) : un kanji absent du fichier allégé s'affiche dans une autre police ; `tests/recette_protections.py` le signale, relancer alors `scripts/polices.py`.
- Journal (0.41) : `masquer()` dans `sync.py` retire identifiants, clé secrète et dossier du PC du message **et** des détails, avant tout raccourci.

## 5. Évolution prévue

Connecteurs interchangeables (EcoleDirecte, Pronote) et ajout d'enfants depuis le site :
voir [feuille-de-route.md](feuille-de-route.md).
