/* Les textes juridiques de l'Académie KOTSU (0.45.0), affichés par app.js : #mentions, #cgu, #confidentialite (/eleve, /primaire).
   - Chaque phrase doit être vraie dans l'appli. Une règle change dans le code → la phrase change ici, et la version aussi.
   - « version » = date de mise en ligne. La changer redemande l'accord de chaque famille, avec le texte de « change ».
     « effet » = date d'application : au moins 30 jours plus tard pour un changement important (article 12 des conditions).
   - « contact » = l'adresse publique de l'Académie, {ECRIRE} ; une autre adresse donnée par la base passe devant. Jamais d'adresse personnelle.
   - Jamais de nom ici (dépôt public) : la base le donne, {QUI} (bloc SQL v0.45.0, table « editeur »). */
window.KOTSU_TEXTES = {
  version: "2026-12-28",
  effet: "2026-12-28",
  change: "Une phrase est ajoutée : la lecture de Pronote est à l’essai, avec les familles qui l’ont accepté par écrit. Rien ne change pour les autres.",
  contact: "contact@academie-kotsu.fr",

  mentions: ["Mentions légales", `
<h2>Éditeur</h2>
<p>Ce site est un projet personnel, gratuit et non commercial. Son auteur a choisi de ne pas publier son identité, comme la loi le permet à un éditeur non professionnel (article 1-1 de la loi du 21 juin 2004). L’hébergeur dispose des éléments qui permettent de l’identifier. Les familles inscrites savent qui il est.</p>
<h2>Hébergeur du site</h2>
<p>GitHub, Inc., 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis. Contact : <a href="https://support.github.com" target="_blank" rel="noopener">support.github.com</a></p>
<h2>Hébergement des données</h2>
<p>Supabase, dans une base de données située à Francfort, en Allemagne. Les détails sont dans la <a href="#confidentialite">politique de confidentialité</a>.</p>
<h2>Contact</h2>
<p>Une question, un contenu ou un problème à signaler ? Écrivez {ECRIRE}.</p>
<h2>Propriété</h2>
<p>Le site, son code, ses textes et ses visuels sont protégés. Toute reprise demande un accord écrit. KOTSU est une marque déposée. Les polices de caractères gardent leur propre licence.</p>
<p>EcoleDirecte, Pronote et les autres noms cités appartiennent à leurs propriétaires. KOTSU est un projet indépendant : ils ne l’ont ni édité ni approuvé.</p>`],

  cgu: ["Conditions d’utilisation", `
<p>Ces conditions expliquent comment utiliser KOTSU. En créant votre identifiant, vous les acceptez.</p>
<h2>1. Qui nous sommes</h2>
<p>KOTSU est un projet personnel et gratuit. Pour nous joindre, écrivez {ECRIRE}.</p>
<h2>2. Ce que fait KOTSU</h2>
<p>KOTSU aide un enfant ou un étudiant à répartir ses devoirs et ses révisions sur la semaine. Il propose un planning, un suivi des missions, un carnet de lecture et des conseils d’organisation.</p>
<p>C’est une aide. KOTSU ne remplace ni les consignes des professeurs, ni l’espace numérique de l’établissement, ni un accompagnement scolaire ou médical. <b>En cas de différence, la consigne du professeur et l’espace de l’établissement font foi.</b> Nous ne promettons pas de résultat scolaire.</p>
<h2>3. Qui peut l’utiliser</h2>
<ul><li>KOTSU s’ouvre sur invitation.</li><li>Un adulte qui a l’autorité parentale crée l’identifiant de la famille et accepte ces conditions.</li><li>L’enfant utilise KOTSU sous la responsabilité de cet adulte, qui lui lit ou lui explique les règles.</li><li>Un étudiant majeur peut créer son propre identifiant.</li></ul>
<h2>4. Votre compte</h2>
<ul><li>Choisissez un mot de passe que vous n’utilisez nulle part ailleurs.</li><li>Parents et enfants partagent le même compte. Le code parent garde les retours privés des professeurs hors de portée des enfants. Pour le reste, il cache des écrans : il ne remplace pas un mot de passe.</li><li>Prévenez-nous vite si vous pensez que quelqu’un d’autre utilise votre compte.</li><li>Sur un appareil partagé avec d’autres personnes que votre famille, déconnectez-vous après usage.</li></ul>
<h2>5. L’espace numérique de l’établissement</h2>
<p>KOTSU fonctionne avec ou sans lui, au choix de votre famille.</p>
<ul><li><b>Sans :</b> vous saisissez les devoirs à la main.</li><li><b>Avec :</b> KOTSU lit les devoirs, les évaluations et l’emploi du temps avec l’accès personnel de votre famille, comme vous le feriez vous-même. Il n’y modifie rien. Cette lecture se met en place avec vous et s’arrête quand vous le voulez. Aujourd’hui, elle existe pour EcoleDirecte. Pour Pronote, elle est à l’essai, avec les familles qui l’ont accepté par écrit.</li></ul>
<p>Vos identifiants restent chiffrés sur l’ordinateur qui fait cette lecture. Ils ne sont ni dans l’appli, ni dans notre base. <b>L’appli ne vous les demande jamais.</b> KOTSU est indépendant de ces services : leurs éditeurs ne l’ont pas approuvé.</p>
<h2>6. Les règles à respecter</h2>
<p>Vous vous engagez à ne pas :</p>
<ul><li>écrire le nom d’un autre élève ;</li><li>noter une information de santé ou une autre information très personnelle ;</li><li>écrire un contenu insultant, menaçant ou illégal ;</li><li>essayer d’accéder aux données d’une autre famille ;</li><li>copier, revendre ou perturber le service, ni en extraire les données par un programme.</li></ul>
<p>Pour un professeur, « Mme S. - Français » suffit.</p>
<h2>7. Vos contenus</h2>
<p>Ce que vous écrivez vous appartient. Vous nous autorisez seulement à l’enregistrer et à l’afficher pour faire fonctionner votre compte. Nous ne le vendons pas et ne l’utilisons pas pour de la publicité. Vous pouvez en télécharger une copie à tout moment : Paramètres, puis « Vos données ».</p>
<h2>8. Nos droits</h2>
<p>KOTSU, son code, ses textes, ses visuels et sa marque sont protégés. Vous pouvez l’utiliser pour votre famille tant que votre compte est ouvert, sans le céder ni le revendre.</p>
<h2>9. Disponibilité</h2>
<p>Nous faisons de notre mieux pour que KOTSU fonctionne tous les jours. Il peut toutefois s’interrompre : mise à jour, panne, problème chez un prestataire. Vérifiez toujours les échéances importantes dans l’espace de l’établissement ou dans l’agenda.</p>
<h2>10. Fermer un compte</h2>
<p><b>Vous</b> pouvez partir à tout moment : Paramètres, « Vos données », « Effacer notre famille ». Vous pouvez aussi écrire {ECRIRE}.</p>
<p><b>Nous</b> pouvons suspendre un compte qui ne respecte pas l’article 6. Nous vous en donnons la raison et vous pouvez répondre. Sauf danger ou obligation légale, nous vous laissons 15 jours pour corriger la situation. Si KOTSU devait s’arrêter, nous vous préviendrions au moins 30 jours avant, pour que vous puissiez télécharger vos données.</p>
<h2>11. Notre responsabilité</h2>
<p>Nous sommes responsables du service que nous fournissons, dans les conditions prévues par la loi. Nous ne sommes pas responsables d’une information fausse ou incomplète venant de l’établissement ou saisie par la famille, d’un devoir non fait ou d’une note, d’un usage contraire à ces conditions, ni d’un événement que nous ne pouvions ni prévoir ni empêcher.</p>
<p>Rien dans ce texte ne réduit les droits que la loi vous donne.</p>
<h2>12. Si ces conditions changent</h2>
<p>Un message dans l’espace Parents vous prévient au moins 30 jours avant tout changement important. Si vous n’êtes pas d’accord, vous pouvez fermer votre compte.</p>
<h2>13. Vos données</h2>
<p>La <a href="#confidentialite">politique de confidentialité</a> dit quelles données nous utilisons, pourquoi et pendant combien de temps. Deux versions sont écrites pour les enfants.</p>
<h2>14. En cas de désaccord</h2>
<p>Écrivez-nous d’abord : la plupart des problèmes se règlent ainsi. Le droit français s’applique. Le tribunal compétent est celui que désigne la loi.</p>`],

  confidentialite: ["Confidentialité", `
<h2>L’essentiel</h2>
<ul><li>KOTSU organise les devoirs de vos enfants. Vos données servent uniquement à cela.</li><li>Il n’y a ni publicité, ni revente, ni mesure d’audience.</li><li>KOTSU ne va chercher ni les absences, ni les messages de l’école, ni les photos.</li><li>Vous pouvez à tout moment télécharger vos données, les corriger ou tout effacer.</li></ul>
<h2>Qui est responsable de vos données</h2>
<p>Le projet KOTSU, tenu par {QUI}. Pour toute question, écrivez {ECRIRE}.</p>
<h2>Quelles données, pour quoi faire, combien de temps</h2>
<dl>
<dt>Votre compte : identifiant, mot de passe, conditions acceptées et date</dt><dd>Vous connecter. La base ne garde qu’une empreinte de votre mot de passe : personne ne peut le lire. <i>Jusqu’à votre départ.</i></dd>
<dt>La fiche de l’enfant : prénom, âge, classe, horaires, coucher, trajet, activités, corvées, couleur</dt><dd>Construire un planning adapté. <i>Jusqu’à votre départ.</i></dd>
<dt>Les devoirs, les évaluations, l’emploi du temps, les cours annulés</dt><dd>Savoir quoi faire, et quand. <i>L’année scolaire en cours et la précédente, puis effacement en août.</i></dd>
<dt>Le suivi : missions proposées ou cochées, date et heure, difficulté, méthode, minutes</dt><dd>Suivre l’avancée. <i>L’année scolaire en cours et la précédente, puis effacement en août.</i></dd>
<dt>Les retours de professeurs que vous recopiez</dt><dd>Aider l’enfant à progresser. <i>Jusqu’à votre départ ; vous pouvez en effacer un à tout moment.</i></dd>
<dt>Les lectures, idées, sceaux, messages et défis</dt><dd>Motiver, garder des souvenirs. <i>Jusqu’à votre départ.</i></dd>
<dt>Le lieu pour la météo, arrondi à environ 1 km</dt><dd>Afficher la météo du lendemain. <i>Facultatif : jusqu’à ce que vous le retiriez.</i></dd>
<dt>Les identifiants de l’espace numérique, si vous le reliez</dt><dd>Lire les devoirs à votre place. Ils sont chiffrés sur l’ordinateur qui fait la lecture, jamais dans l’appli ni dans notre base. <i>Jusqu’à ce que vous arrêtiez.</i></dd>
<dt>Le journal technique : passages de la synchro, erreurs</dt><dd>Repérer et réparer les pannes. <i>Trois mois.</i></dd>
</dl>
<h2>Ce que dit la loi</h2>
<p>Le compte, la fiche de l’enfant, les devoirs, le suivi et les souvenirs reposent sur les conditions que vous acceptez : sans eux, KOTSU ne peut pas fonctionner. La météo repose sur votre accord. Les retours de professeurs et le journal technique reposent sur notre intérêt légitime : garder un historique utile à l’élève, et un service qui marche.</p>
<h2>D’où viennent ces données</h2>
<p><b>De vous et de vos enfants</b>, quand vous remplissez l’appli. Si vous avez choisi de relier l’espace numérique de l’établissement, KOTSU y lit aussi les devoirs, les évaluations et l’emploi du temps, avec l’accès personnel de votre famille.</p>
<h2>Ce que nous vous demandons</h2>
<ul><li><b>Pas d’information de santé</b> dans les textes libres : trouble, traitement, aménagement, suivi médical.</li><li><b>Pas de nom d’un autre élève.</b></li></ul>
<p>Pour un professeur, « Mme S. - Français » suffit.</p>
<h2>Qui peut voir vos données</h2>
<ul><li><b>Votre famille.</b> Parents et enfants utilisent le même compte. Avec un code parent, les retours privés des professeurs ne sont donnés qu’aux appareils où ce code a été tapé. Pour le reste, le code cache des écrans : n’écrivez rien que votre enfant ne doive pas lire.</li><li><b>Le responsable de KOTSU.</b> Il a techniquement accès aux données. Il ne les consulte que pour réparer une panne ou répondre à votre demande.</li><li><b>Nos prestataires</b>, listés ci-dessous, pour faire fonctionner le service.</li><li><b>Personne d’autre.</b> Une famille ne voit pas les données d’une autre famille.</li></ul>
<h2>Les services que nous utilisons</h2>
<dl>
<dt>Supabase, base de données à Francfort (Allemagne)</dt><dd>Garde les données de votre famille.</dd>
<dt>GitHub, hébergeur du site (États-Unis)</dt><dd>Reçoit l’adresse internet (IP) de votre appareil quand l’appli s’ouvre. Aucune donnée de votre famille.</dd>
<dt>Open-Meteo, seulement si vous réglez la météo</dt><dd>Reçoit le lieu arrondi et l’adresse internet de votre appareil.</dd>
</dl>
<p>Vos données sont stockées dans l’Union européenne. Pour l’assistance et certaines tâches techniques, Supabase peut en traiter une partie limitée en dehors de l’Union ; son contrat prévoit alors les clauses types de la Commission européenne. Vous pouvez nous en demander une copie.</p>
<h2>Sur vos appareils</h2>
<p>KOTSU garde une copie de vos données sur chaque appareil connecté, pour s’afficher vite, même sans réseau, et vous garder connecté. C’est nécessaire au service. <b>Il n’y a aucun traceur publicitaire ni outil de statistiques, donc pas de bandeau de cookies.</b></p>
<p>La sauvegarde que vous téléchargez est protégée par un mot de passe. Le fichier « Mes données », lui, se lit sans mot de passe : rangez-le dans un endroit privé.</p>
<h2>Un planning calculé automatiquement</h2>
<p>KOTSU propose un planning à partir des devoirs, des horaires et des habitudes de l’enfant. C’est une aide : elle ne sert ni à le noter, ni à le comparer, et n’a aucun effet sur sa scolarité.</p>
<h2>Vos droits</h2>
<p>Pour vous et vos enfants, vous pouvez demander une copie des données, leur correction, leur effacement ou la limitation de leur utilisation. Vous pouvez vous opposer à une utilisation fondée sur notre intérêt légitime et retirer votre accord à tout moment. Dans l’appli : Paramètres, puis « Vos données ». Sinon, écrivez {ECRIRE} : nous répondons au plus tard dans le mois. Votre enfant peut écrire lui-même. Un professeur cité a les mêmes droits sur ce qui le concerne.</p>
<p>Si la réponse ne vous convient pas, vous pouvez adresser une réclamation à la <a href="https://www.cnil.fr/fr/plaintes" target="_blank" rel="noopener">CNIL</a>.</p>
<h2>Si vous partez</h2>
<p>« Effacer notre famille » efface tout, tout de suite, comptes de connexion compris. Si vous nous dites seulement que vous partez, tout est effacé trois mois après.</p>
<h2>L’accord de votre enfant</h2>
<p>Lisez avec lui la version écrite pour son âge, en haut de cette page. Pour ce qui repose sur un accord, comme la météo, un enfant de moins de 15 ans donne le sien avec vous. S’il refuse, l’option reste éteinte.</p>
<h2>En cas de problème de sécurité</h2>
<p>Si une fuite présente un risque pour vous, nous prévenons la CNIL dans les 72 heures. Si ce risque est élevé, nous vous prévenons aussi, dès que possible.</p>
<h2>Si ce texte change</h2>
<p>Un message dans l’espace Parents vous prévient avant tout changement important.</p>`],

  eleve: ["Ce que KOTSU sait de toi", `
<p>KOTSU t’aide à organiser tes devoirs. Pour cela, l’appli a besoin de savoir certaines choses sur toi.</p>
<h2>Ce que KOTSU sait</h2>
<p>Ton prénom, ton âge, ta classe, tes cours, tes devoirs, tes activités et l’heure à laquelle tu te couches. Il retient aussi les missions que tu proposes ou que tu coches, le temps que tu y passes, tes lectures et ce que tu écris.</p>
<h2>Ce que KOTSU ne va pas chercher</h2>
<p>Tes absences, les messages de l’école, tes photos et l’endroit où se trouve ton téléphone.</p>
<h2>Qui peut le voir</h2>
<p>Ta famille, car vous partagez le même compte. Tes parents peuvent donc lire ce que tu écris. La personne qui a créé KOTSU peut aussi y accéder, pour réparer une panne ou répondre à ta famille. Les autres familles ne voient rien.</p>
<h2>Ce que KOTSU ne fait pas</h2>
<p>Il ne vend pas tes données, n’affiche pas de publicité et ne te compare pas aux autres élèves.</p>
<h2>Combien de temps</h2>
<p>Tes devoirs et tes missions sont gardés l’année scolaire en cours et la précédente, puis effacés. Tes lectures et tes sceaux restent tant que ta famille utilise KOTSU.</p>
<h2>Ce que tu peux demander</h2>
<p>Voir ce que KOTSU sait de toi, corriger une erreur ou faire effacer quelque chose. Parles-en à tes parents ou écris {ECRIRE_TU}.</p>
<h2>Deux bons réflexes</h2>
<p>N’écris pas le nom d’un autre élève, et ne note rien sur ta santé.</p>
<p>Si quelque chose te gêne, dis-le. Tu as le droit de poser des questions et de ne pas être d’accord.</p>`],

  primaire: ["Ce que KOTSU sait de toi", `
<p>À lire avec un parent.</p>
<ul class="lg-gros"><li>KOTSU connaît ton prénom, ta classe et tes devoirs. C’est pour t’aider à t’organiser.</li><li>Ta famille peut voir ce que tu fais dans KOTSU.</li><li>La personne qui a créé KOTSU peut le voir aussi, pour réparer l’appli.</li><li>KOTSU ne montre pas de publicité et ne vend pas ce qu’il sait de toi.</li><li>Tu veux effacer ou changer quelque chose ? Demande à un parent.</li><li>Tu ne comprends pas ? Pose la question. C’est toujours permis.</li></ul>`]
};
