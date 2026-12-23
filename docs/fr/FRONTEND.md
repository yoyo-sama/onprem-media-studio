# Interface : Studio et Canvas

Version anglaise (de référence) : [../FRONTEND.md](../FRONTEND.md).

Deux pages statiques servies depuis `web/`, sans étape de build : `index.html` (l'Assistant et le
Studio : le chat, les formulaires, le réalisateur du plan-séquence, la galerie) et `canvas.html`
(le Canvas : des cartes reliées sur un graphe). Le rail propose trois modes dans cet ordre :
**Assistant** (le premier, un chat dans la zone principale), **Studio** et **Canvas**. Assistant
et Studio sont deux modes d'`index.html` (`body[data-mode]`, adresse `#assistant` ou `#studio`,
dernier mode retenu sous `mode`) ; la bibliothèque (file de jobs et galerie) suit le mode affiché. Les deux sont des portages d'AI Content Studio 1.4 sur l'API 2.0
([ARCHITECTURE.md](ARCHITECTURE.md)). Seul code tiers : litegraph.js 0.7.18 pour le Canvas,
inclus avec sa licence MIT dans `web/js/vendor/`.

## Fichiers

| Fichier | Rôle |
|---|---|
| `web/js/prompts.js` | Compilateurs de prompts et consignes Gemma de la 1.4, une seule copie pour les deux pages (`window.Prompts`) ; chargeable aussi depuis Node pour les tests |
| `web/js/api.js` | Appels REST, socket d'événements `/api/ws`, `waitJob`, appel du LLM (`llmJSON`) |
| `web/js/i18n.js`, `i18n-dict.js` | Traduction : le texte anglais est la clé, français, espagnol et allemand dans `DICT` |
| `web/js/ui.js` | Cadre du Studio : journal, file de jobs et `runJob`, bandeau d'annulation, éditeur de prompt, thème |
| `web/js/form.js` | Le manifest de la 1.4 sous forme de tables (workflows, pipelines, contrôles), valeurs du formulaire, tailles, envois, références supplémentaires, piles de LoRA du formulaire (une par dossier ; le `loras` d'un workflow nomme le dossier que lit son moteur, absent = pas de contrôle LoRA) |
| `web/js/lora-stack.js` | Sélecteur de pile de LoRA partagé par le formulaire du Studio et le panneau du Canvas : jusqu'à 4 lignes fichier et force (-2 à 2) pour un dossier, chaque fichier une fois ; modifie la pile en place et ne soumet rien |
| `web/js/studio.js` | Page Studio : modes (`setMode`), cartes d'objectif, menus, entrées, enrichissement, gestionnaires de génération du formulaire, cartes de l'assistant reprises par le formulaire (`openCardInForm`, `launchDirector`), vidéo à partir de références (`generateR2V`), modèles, LoRA, mise à jour |
| `web/js/generate.js` | Les générations simples comme fonctions de leurs réglages (texte/image vers image ou vidéo, marchés, campagne), appelées par le formulaire et par les cartes de l'assistant |
| `web/js/chat.js` | Mode Assistant : conversations, réponses en flux, choix du rôle, pièces jointes, volet Bibliothèque, cartes (Générer, ✨, Ouvrir dans le Studio, Ouvrir le plan-séquence), éditeur de rôles du panneau Modèles : [ASSISTANT.md](ASSISTANT.md) |
| `web/js/mascot.js` | Le personnage animé de l'assistant (SVG en ligne, humeurs en CSS) : pure décoration |
| `web/js/director.js` | Réalisateur du plan-séquence (Relay), et les planches en un clic des références du formulaire (`referenceSheet`) |
| `web/js/gallery.js` | Galerie du Studio sur `/api/gallery` (filtres, visionneuse, tags, corbeille, résolution ×2) |
| `web/js/canvas.js` | Page Canvas : dessin, médias superposés, panneau Propriétés, cas d'usage, sauvegarde, thème, langue |
| `web/js/canvas-nodes.js` | Cartes du Canvas : entrées, propriétés, champs du panneau et ce que Générer soumet |
| `web/js/canvas-gallery.js` | Tiroir de galerie du Canvas (glisser une image sur une carte Import d'image) |
| `web/js/model-notice.js` | Avertissement au-dessus de Générer (Studio) et dans le panneau Propriétés (Canvas) qui nomme les modèles que le moteur choisi doit encore télécharger (`/api/pipelines`, `/api/models`, tenu à jour par les événements `model` et la fin de chaque job) ; avec la taille restant à télécharger quand Hugging Face la donne (`/api/models/{id}/size`) ; le serveur les télécharge dans le premier job |

## Règles

Les règles de la 1.4 restent valables ; [LESSONS.md](LESSONS.md) en donne les raisons.

- **Rien ne part en rendu sans un clic.** Choisir une carte d'objectif, un pipeline, un moteur,
  une langue, ajouter ou relier des cartes ne soumet rien. Seuls les boutons Générer (et ceux du
  Relay et des planches) postent sur `/api/jobs`, ainsi que « ⇱ Doubler la résolution »
  dans la visionneuse de la galerie, un job par clic ([IMAGE-ENGINES.md](IMAGE-ENGINES.md#résolution-2)).
  Un clic peut lancer, à la suite, les jobs que son bouton annonce : « Générer la chaîne » rend
  les segments du Relay et, quand tous sont prêts, assemble la séquence (deux segments ou plus ;
  une chaîne arrêtée ou cassée n'est pas assemblée).
- **Une carte d'objectif qui a son propre pipeline n'affiche pas le menu Pipeline**
  (2026-11-20). « Vidéo narrative (plan-séquence) » et « Pub courte / campagne » ouvrent leur
  pipeline seul (`sequence`, `campaign` : `own` dans `PIPELINES`), sans menu à choisir ; les
  autres cartes partagent les pipelines généraux (Text2Image, Image2Image, Text2Video,
  Image2Video, vidéo à partir de références) dans le menu. « → Utiliser en entrée » depuis une telle
  carte ouvre la carte générale (`usePipeline`).
- **Une seule carte pour raconter une histoire en vidéo** (2026-11-20). La carte « Bande-annonce
  narrative » (le storyboard : planches, images des plans, animatique) et la carte « Vidéo
  longue » faisaient le même travail ; le propriétaire les a fait regrouper en « Vidéo narrative
  (plan-séquence) », qui ouvre le plan-séquence. Une nouvelle scène dans un scénario en prose
  devient une coupe 🎞 : le découpage de Gemma liste les segments qui ouvrent un nouveau plan
  (`cuts` dans `H3_SCENARIO_SYSTEM`, numéros vérifiés par `composeScenario`). Sous Références,
  « ✨ Planche personnage depuis le brief » et « ✨ Planche décor depuis le brief » dessinent une
  planche chacun (champs de Gemma, puis un job Krea 2) et l'ajoutent avec son rôle ; « ✨ Planche »
  sur une photo de personnage dessine sa planche à cinq vues (un job Qwen Image 2.1) à la place
  de la photo. Aucune étape de validation. Après un rendu à 3 scènes réussi sur le GB10
  (2026-11-21), le pipeline storyboard a été retiré du Studio (liste de plans, images des plans,
  animatique) avec la carte storyboard de l'assistant ; un storyboard enregistré avant n'est plus
  proposé à la reprise. Le Canvas garde sa carte storyboard. Un scénario au format H3 marque une
  nouvelle scène par une ligne `[Shot N]` suivante, qui ouvre une nouvelle scène 🎞 comme celles
  du découpage.
- **Une action principale par étape, toujours visible, et le reste replié** (2026-11-16). Le
  formulaire se lit de haut en bas : le brief sur toute la largeur, les réglages propres au
  pipeline, ce qu'il prend en plus du brief (image d'entrée ou première image,
  références), les « Options avancées » (seed, enrichissement), puis Générer : rien à
  remplir ne se trouve sous le bouton. Le menu Moteur ne s'affiche que si le pipeline a plus
  d'un moteur (Text2Image). Le menu du réalisateur est une liste d'étapes : ✓ une fois le
  plan-séquence assemblé. Les boutons de chaîne du Relay restent au pied du panneau pendant que
  les cartes défilent. Replier ne change jamais ce qui est envoyé : un champ replié garde sa valeur.
- **La vidéo à partir de références tient en un formulaire et un clic** (2026-11-21, demandé par
  le propriétaire). Le pipeline « Vidéo à partir de références (MiniMax H3) » (`reference2video`,
  workflow `h3_r2v`) remplace « Personnage + décor cohérents », dont le réalisateur faisait
  générer et valider une planche du sujet et une planche du décor avant la vidéo (« Ignorer les
  planches » le court-circuitait). Le formulaire prend le brief, la durée, le ratio, la pile de
  LoRA H3 et une seule liste de Références (9 images, 3 vidéos, 3 sons, 12 en tout : les limites
  de FastH3 OmniRef), chaque élément avec son rôle : une image est un personnage (la première),
  un décor ou un objet ; une vidéo un mouvement de caméra ou un sujet ; un son une voix, une
  musique ou une ambiance. Générer (`generateR2V`) fait décrire les images par la vision de
  Gemma, puis soumet un seul job `h3-r2v` ; sans image ni vidéo, il est refusé sous le bouton.
  Sans image, les boutons de planche du plan-séquence sont là aussi (« ✨ Planche du sujet depuis
  le brief », « ✨ Planche du décor depuis le brief », « ✨ Planche » sur une photo de
  personnage), un job chacun, sans validation. Le prompt est construit par `F.r2vPrompt`, la même
  fonction que la carte de l'assistant. Le sélecteur de gabarit de planche et le menu Style, qui
  ne servaient qu'aux planches retirées, ont disparu ; le Canvas garde sa carte Reference2Video
  sur deux planches. Son menu « Vitesse » est sur Exacte par défaut ; « Rapide (FP4) » envoie
  `fast` ([H3.md](H3.md#précision)), y compris à chaque segment fait à partir des références quand la
  vidéo dépasse 15 s. Aucun autre pipeline, carte ou nœud du Canvas ne le propose.
- **Le brief n'appartient qu'à l'utilisateur.** Les exemples sont des placeholders, jamais des
  valeurs ; un brief vide ne lance rien.
- **« → Utiliser en entrée » suit le pipeline affiché** (images et vidéos, carte de la galerie
  ou visionneuse). Pipeline à image d'entrée (Image2Image, Image2Video) : elle devient
  l'entrée. Là où le formulaire prend à la fois une image d'entrée et des références (le
  plan-séquence, Image2Image sur Qwen Image 2.1), une carte d'image et la visionneuse proposent
  le choix : « → Première image » (le nom de l'image d'entrée du plan-séquence, qui y remplace
  « → Utiliser en entrée ») ou « → Utiliser en entrée », et « → Référence », qui ajoute l'image à
  la liste des références (CSS sur `body[data-gallery-use]`, posé par `updateModelLabel` ; masqué
  en mode assistant). Vidéo depuis des références : l'image ou la
  vidéo rejoint la liste des références. Text2Video ouvre
  Image2Video avec l'image, tout autre pipeline Image2Image. Une vidéo que le pipeline ne prend
  pas est refusée avec un message. Le formulaire ne quitte jamais un pipeline qui peut prendre
  l'élément, et aucun job ne part.
- **Le prompt de l'utilisateur part tel quel** ; les blocs d'ancrage et squelettes de planche
  sont remis par le code, jamais envoyés à Gemma.
- **Une consigne Gemma par modèle.** `Prompts.briefEnrichSystem(workflow)` route les boutons ✨
  des deux pages : Krea 2 → `KREA2_ENRICH_SYSTEM`, MiniMax H3 texte/image vers vidéo et la
  plan-séquence à partir d'images → `H3_VIDEO_ENRICH_SYSTEM`, vidéo à partir de références →
  `R2V_BRIEF_ENRICH_SYSTEM`, briefs du storyboard et des planches du Canvas → `SHEET_BRIEF_ENRICH_SYSTEM`,
  Qwen Image 2.1 et MOSS-Image → la consigne générique `ENRICH_SYSTEM`. Les jetons `<Subject N>` et `<imageN>`
  traversent Gemma sous forme de substituts et sont vérifiés au retour.
- **Ces cinq consignes peuvent être remplacées** dans le panneau Modèles du Studio (« Consignes
  Gemma ») : le serveur garde les textes dans `STUDIO_DATA_DIR/instructions.json`
  (`/api/instructions`), les deux pages les relisent avant chaque enrichissement, et « Rétablir la
  consigne d'origine » retire le remplacement. Un texte remplacé ne fait que prendre la place de
  celui par défaut : la clé de réponse et les vérifications de jetons restent dans le code, et le
  panneau prévient quand le texte ne nomme plus la clé (ou SUBJECTREF, pour la vidéo à partir
  de références). Les consignes par défaut restent celles de la 1.4.
- **L'assistant suit les mêmes règles** : ses cartes ne tournent que sur un clic, par `generate.js`
  (les jobs soumis sont ceux du formulaire, octet pour octet) ; une carte plan-séquence ne lance
  le réalisateur que par son bouton « Ouvrir le plan-séquence », qui passe au Studio, remplit le
  formulaire et fait ce que fait Générer là-bas ; « Ouvrir dans le Studio » écrit le brief sur le
  clic (les identifiants d'une carte vidéo à partir de références y deviennent leurs repères
  `<Subject N>`), avec Annuler, et ne lance rien.
- **Le texte d'interface est traduit, le journal aussi** ; noms de fichiers, prompts et données
  du serveur sont marqués `data-raw` et jamais traduits.

## Cartes du Canvas

| Carte | Entrées | Job(s) |
|---|---|---|
| Fiche personnage | — | Gemma (champs de la planche ; un type de sujet choisi sur la carte est imposé), puis `krea2-t2i` 1920×1088 |
| Fiche décor | — | Gemma, puis `krea2-t2i` 1920×1088 |
| Storyboard | fiche personnage, fiche décor, une troisième fiche facultative | liste de plans par Gemma, une image `qwen-image-2.1` par plan (sujets + décor), `image-grid` |
| Génération vidéo | storyboard | un cut `h3-i2v` par plan (depuis l'image du plan), ou `h3-r2v` (planches + image du plan en références) |
| Vidéo finale | génération vidéo | `video-concat` des cuts |
| Reference2Video | fiche personnage, fiche décor, jusqu'à 7 images, 3 vidéos et 3 sons en plus | un job `h3-r2v` |
| Création d'image | — | `krea2-t2i` ou `qwen-image-2.1` |
| Édition d'image | image, jusqu'à 9 références en plus | `qwen-image-2.1` (l'image est `<image1>`, les références `<image2>`…) |
| Vidéo | image | `h3-i2v` |
| Import d'image | — | envoi (`/api/inputs`), ou image glissée depuis le tiroir de galerie |

Une carte qui a produit quelque chose garde la référence du fichier dans `properties.outFile` ;
les cartes en aval la lisent. Le graphe est enregistré dans le navigateur (`localStorage`, clé
`canvasGraphState`) ; les fichiers restent sur le serveur. Le « + » d'une entrée image libre
ajoute une carte Import d'image reliée à elle.

## Différences avec la 1.4

- Ni ComfyUI ni LTX 2.5 : toute vidéo est MiniMax H3, de 5 à 15 secondes par clip (grille de
  17n+5 images, la durée réelle est affichée). Plus longue, jusqu'à 150 s, une vidéo Text2Video,
  Image2Video ou Vidéo à partir de références est un plan-séquence : « Générer » l'ouvre à cette
  durée, le brief découpé en segments (son image est la première image, son image de fin celle du
  dernier segment, ses images de référence restent des références) ; une durée hors limites est
  refusée sous « Générer », jamais ramenée dans les limites (le champ envoyait 15 s pour 30,
  2026-11-24). Le formulaire du plan-séquence a le même champ, sa durée totale (30 s par défaut,
  gardée à part des 5 s d'un clip).
- Qwen-Image-Edit 2509 est retiré (2026-10-29) : édition d'image et images des plans du Canvas
  passent par Qwen Image 2.1, dont les tailles sont des multiples de 32 (`QWEN21_RATIOS` :
  1344×768, 768×1344, 1024², 896×1120).
- Plus de storyboard dans le Studio (2026-11-21) : une histoire racontée en vidéo est un
  plan-séquence, dont les nouvelles scènes sont des coupes rendues à partir des références
  (LONG-VIDEO.md).
- Nouveau en 2.0 : MOSS-Image en Text2Image (Studio, carte « Création d'image » du Canvas, carte
  image de l'assistant), avec un menu Mode affiché pour ce moteur seulement : Aperçu (4 étapes),
  Standard (8, par défaut) ou Qualité (25). Il prend la table de ratios de Krea 2 (multiples de 16).
- Plus de génération cloud (OpenAI, Gemini).
- Ni mégapixels, ni turbo/steps ; les LoRA sont des fichiers envoyés, un dossier par famille de
  moteurs (H3, Krea 2, Qwen Image 2.1, MOSS-Image). Un rendu prend une pile de 4 LoRA au plus,
  chacune avec sa force (1.4 : un fichier à pleine force, Krea 2 et H3 seulement) ; un Canvas
  enregistré avec l'ancienne propriété `lora` revient avec une pile d'une ligne. Text2Image et
  Image2Image montrent la pile du moteur choisi (chacun garde la sienne) ; la carte Canvas
  « Création d'image » garde une pile par moteur et « Édition d'image » une pile Qwen. Un job
  d'image n'envoie `loras` que si sa pile a des lignes.
  Un fichier envoyé dont le nom commence par `H3_`, `Qwen_2.1`, `Krea_2` ou `Moss_` (casse
  indifférente) va dans le dossier de ce moteur : le panneau Modèles choisit et verrouille le
  dossier, et le serveur refuse un tel fichier envoyé dans un autre dossier (422).
- La vidéo à partir de références prend jusqu'à 9 images, 3 vidéos et 3 sons, 12 en tout, dans
  une seule liste (`F.r2vPlan` ; la 1.4 prenait 7 images à côté de ses deux planches). Chaque
  élément a un rôle, affiché avec son repère : une image ou une vidéo comme sujet est le
  `<Subject N>` suivant, une vidéo gardée pour son mouvement de caméra est `<Video N>`, un son
  `<Audio N>` (voix d'un personnage, musique, ambiance et bruitages). Ils partent dans l'ordre de
  la liste, avec le prompt de `buildH3RefPrompt` ([H3.md](H3.md)) ; une vidéo part muette.
- Un refus de Générer (brief vide, image manquante…) s'affiche sous le bouton, pas seulement
  dans le journal ; le clic suivant l'efface.
- La séquence multi-images de la 1.4 est devenue le plan-séquence (pipeline `sequence`,
  workflow `h3_sequence`). Depuis le 2026-11-20 (soir), son formulaire demande deux sortes
  d'images, chacune dans son champ, toutes deux facultatives : **Première image** (le champ
  d'image d'entrée, une image : la vidéo part exactement d'elle et la respecte, une planche n'y
  va donc jamais) et **Références** (la liste de références, jusqu'à 7, chacune avec son rôle :
  personnage, lieu ou objet ; qui ou quoi doit rester identique ; une photo ou une planche,
  jamais montrée comme une image du film). Sans l'une ni l'autre, le segment 1 naît du texte.
  « Ouvrir le plan-séquence » ouvre le réalisateur sur le Relay seul, sans planche ni
  validation, et ne soumet rien ; la vision de Gemma décrit les images (la première image et
  chaque référence), sans plus deviner planche ou photo. Le segment 1 est alors `h3-i2v` sur la
  première image s'il y en a une, sinon `h3-r2v` sur les références (sans image de départ, au
  format qu'affiche sa carte), sinon `h3-t2v` ; les segments suivants le prolongent
  (`continue_from`) avec les références (ou, sans elles, la première image ou la dernière image
  du segment 1 comme sujet). Une référence de lieu est le décor de chaque segment. Les images de
  fin ne sont plus dans le formulaire : chaque carte de segment prend la sienne (🎯 Image de fin,
  FL2VA). Dans la galerie, « → Première image » et « → Référence » envoient une image dans l'un ou l'autre champ. Le brief est le
  scénario et le premier texte de chaque segment (découper ce scénario ne demande rien : une
  carte qui ne contient que le scénario ne perd rien). La carte d'objectif « Vidéo longue
  (plan-séquence) » ouvre ce pipeline en un clic. À partir du segment 2, un lien peut être
  « 🎞 Coupe (nouveau plan à partir des références) », comme dans le Relay du réalisateur
  (ci-dessous) ; la pile de LoRA H3 du formulaire va à chaque segment ; le projet
  est enregistré et repris (un projet à la fois), sous son propre pipeline.
  La carte `long_take` de l'assistant ouvre ce plan-séquence (elle ne rend rien elle-même), avec
  sa `first_frame`, ses `references` et leurs `kinds`, à sa durée `total`, et découpe son
  scénario en prose comme « ✨ Découper le scénario » (`splitLongTake`). ✨ utilise la consigne vidéo H3, comme la
  séquence de la 1.4 avec LTX.
- Depuis le 2026-11-20, un plan-séquence part aussi **sans image**, importe un **fichier de
  scénario**, et s'ouvre depuis l'assistant (docs/fr/LONG-VIDEO.md § Fichiers de scénario,
  départ sur texte et assistant). Sans image, le segment 1 est du texte vers vidéo H3 (`h3-t2v`,
  `buildRelayTextPrompt`, au format que montre sa carte) et sa dernière image devient la
  référence des segments suivants, qui le continuent comme d'habitude. Un scénario au format H3
  (`P.parseScreenplay` : lignes de champ, lignes `[Shot N]`, lignes `Segment N
  (00:00.000–00:10.000) – Titre`) est lu tel qu'il est écrit, dans le formulaire (📄 Importer un
  scénario le met dans le brief ; l'enrichissement automatique n'y touche pas) ou dans le Relay
  (📄 Importer, ou ✨ Découper sur un scénario collé : sans Gemma) : une carte par segment avec
  sa durée, le premier segment d'un plan suivant en coupe, et les champs communs qu'il donne,
  dont deux nouveaux, Sujets (`subject_definitions`) et Identité à garder
  (`retention_analysis`), ajoutés mot pour mot après les lignes que l'app écrit à partir des
  références (vides : prompts inchangés). Un scénario à ce format qui ne nomme aucun
  `<Subject N>` décrit une scène : son image de départ (ou la dernière image du segment 1) est
  alors la référence du lieu, pas le personnage principal.
- Une coupe du Relay (🎞, à partir du segment 2, dans le Relay du réalisateur comme dans un
  plan-séquence) est un seul clip H3 Ref2VA (`h3-r2v`) sans image de départ : les références
  sont les planches des deux premiers sujets qui en ont une (le premier est le personnage
  principal, un autre humain un personnage, un non-humain une référence), puis le décor : sa
  planche, ou à défaut l'image de transition choisie du segment précédent, sa dernière image par
  défaut (un plan-séquence n'a pas de planche décor ; les images sont d'abord extraites si le
  segment précédent était le dernier). Un sujet encore visible sur cette image a déjà dérivé et
  l'emporte sur sa planche : l'info-bulle du bouton de coupe demande donc une image où personne
  n'est dans le champ. H3
  garde les références sous les yeux pendant tout le clip, si bien qu'un sujet sorti du
  champ revient identique ; le prompt est le bloc à six champs (`buildRelayCutPrompt`) avec
  l'ambiance commune. Une coupe ne prend pas d'image de fin (son bouton est masqué). Un segment
  continu (🔗) qui a une planche à suivre passe lui aussi en H3 Ref2VA, dans la continuité du
  clip précédent : `h3-r2v` reçoit les mêmes planches des sujets, la planche décor dans le Relay
  du réalisateur seulement, et `continue_from` (le clip du segment précédent), dont la dernière
  seconde devient son contexte (docs/fr/LONG-VIDEO.md) ; il n'a pas d'image de départ, ne fait
  extraire aucune image de transition pour lui et n'en propose aucune. Le segment 1 d'un
  plan-séquence avec des références et sans première image est `h3-r2v` sur elles, sans image
  de départ. Un segment continu sans planche, ou avec une image de
  fin (FL2VA), reste en `h3-i2v` sur l'image de transition du segment précédent, qui ne prend pas
  de références. La chaîne se termine par `video-stitch`, qui coupe là où ils se rejoignent les clips
  qui se continuent et porte le son de la prise à -18 LUFS. LESSONS n°51 et 52.
- Un segment ajouté après la fin d'une chaîne rendue fait d'abord extraire les images de
  transition du segment précédent (le dernier segment d'une chaîne n'en a pas).
- La légende du Relay nomme tous les sujets du plan (la 1.4 perdait le personnage principal).
- Le Relay se règle par une durée totale et un maximum par segment (10 s par défaut, le plus long
  rendu H3 qualifié sur le GB10 ; sous les « Options avancées » du scénario, chaque carte ayant
  sa propre durée) : le studio découpe le total en aussi peu de segments que
  possible, aussi égaux que possible, et montre la place de chaque segment dans la séquence
  (`00:10.1–00:20.3`, d'après les durées que H3 rend vraiment). Les cartes sont le plan : une
  nouvelle durée totale ou un nouveau maximum ajoute les cartes manquantes, vides (la chaîne
  attend qu'elles soient écrites), et retire les cartes vides en trop, jamais une carte écrite ou
  rendue ; la durée totale est la somme des cartes et la ligne du plan les décrit (LESSONS n°51).
  Gemma écrit, en plus d'une action
  par segment, l'ambiance commune à toute la séquence (cadrage, lumière, ambiance sonore,
  musique) ; il ne remplit que les champs communs laissés vides. Le cadrage commun ne porte que
  la valeur de plan et la hauteur de caméra : chaque segment donne son propre mouvement de
  caméra, un seul par segment. Le prompt de chaque segment
  reprend cette ambiance une fois, et rien d'autre : la 1.4 ajoutait à chaque segment une lumière
  « golden hour » et un « steady framing », quoi qu'il dise (LESSONS n°50). Les quatre champs communs sont repliés tant qu'ils sont
  tous vides et s'ouvrent dès que l'un est écrit, par l'utilisateur ou par le découpage.
- Le Relay a un tableau de production : une tuile par segment, aussi large que sa durée, avec son
  image de départ, sa place dans la séquence, son état et l'avancement du job en cours pour lui
  (vidéo, images de transition, d'après les événements des jobs) ; un clic mène au
  segment et ne lance rien. Le résumé donne les segments prêts, les secondes rendues et, dès
  qu'un segment a été chronométré, le temps restant estimé. « Générer la chaîne » part du premier
  segment qui n'est pas prêt (« Continuer la chaîne au segment n ») et marque les suivants « à
  régénérer » ; quand tous sont prêts, il les refait tous avec de nouvelles seeds, après
  confirmation. « Arrêter après ce segment » arrête la chaîne une fois le segment en cours
  terminé. Une chaîne qui se termine avec tous ses segments prêts assemble aussitôt la séquence,
  qui se lit sous le tableau ; « Assembler la séquence » reste pour une chaîne dont un segment a
  été régénéré depuis. L'image de fin d'un segment, le choix de la transition et la suppression
  sont dans ses « Options avancées » ; le premier segment n'affiche pas de lien, et « Régénérer »
  n'apparaît qu'une fois le segment rendu. Un segment n'est prêt qu'une fois ses images de
  transition faites.
- Canvas : ✨ suit le routage du Studio (la 1.4 avait sa propre copie de la consigne générique),
  la vidéo finale n'a pas d'interrupteur audio (les clips gardent leur son), les imports sont
  des images seulement.

## Tests

| Commande | Ce qu'elle vérifie | Il faut |
|---|---|---|
| `python -m pytest` | Serveur, paramètres des moteurs, galerie, et `tests/test_i18n.py` : chaque texte d'interface des deux pages a sa traduction française, espagnole et allemande avec les mêmes `{paramètres}`, et aucune entrée n'est inutilisée | Python, Node |
| `node tools/parity-prompts.js` | Chaque compilateur de prompt et consigne donne, au caractère près, ce que donne la 1.4 (`234f37c`, lue dans `../dellaicontent`), avec des réponses de Gemma scriptées | Node, la copie de la 1.4 |
| `node tools/prompt-systems.js` | Lance les deux pages sans affichage avec `/api` bouchonné : pour chaque moteur et bouton ✨ (et l'enrichissement automatique), la consigne reçue par Gemma a le sha256 de la 1.4 (ou est la consigne remplacée, pour son seul moteur), le nombre d'appels et le contenu sont justes, le texte revient dans le champ | Node, Playwright et son Chromium (`NODE_PATH=$(npm root -g)`) |
| `node tools/assistant-ui.js` | Le mode Assistant sans affichage, avec `/api` bouchonné et une réponse scriptée : la page s'ouvre sur l'assistant ; aucun job au changement de mode, à la Bibliothèque, à la saisie, à l'envoi ni à la modification d'une carte ; un job par clic sur Générer, avec les réglages de la carte, son avancement affiché sur la carte d'après les événements du job, signalé au serveur ; « Ouvrir dans le Studio » passe au Studio, remplit le formulaire et ne soumet rien ; une carte vidéo à partir de références n'a pas de bouton de réalisateur ; les pastilles LoRA d'une carte ne soumettent rien et son Générer envoie celles qui sont activées ; dans le Studio, la vidéo à partir de références refuse Générer sans image et ne soumet rien, son bouton de planche du sujet soumet un job Krea 2 et ajoute la planche comme personnage, Générer soumet ensuite un job `h3-r2v` dessus sans ouvrir le réalisateur, « ✨ Planche » sur une photo de personnage soumet un job Qwen Image 2.1, et la carte ouverte dans le formulaire garde les rôles de ses références et les nomme par leurs repères dans le brief | Node, Playwright et son Chromium |
| `node tools/lora-ui.js` | La pile de LoRA sans affichage, avec `/api` bouchonné : dans le Studio elle n'apparaît que pour les workflows qui prennent des LoRA, accepte jusqu'à 4 fichiers (chacun une fois) avec des forces ramenées à -2…2, ne soumet rien pendant qu'on la modifie, Générer envoie les lignes affichées, un autre moteur n'en envoie aucune et le retour retrouve la pile ; le panneau Modèles téléverse dans le dossier choisi ; un Canvas enregistré avec l'ancienne propriété `lora` revient avec une pile d'une ligne et son Générer envoie la pile ; un pipeline à un seul moteur n'affiche pas de menu Moteur, et la seed est sous les options avancées | Node, Playwright et son Chromium |
| `node tools/relay-ui.js` | Le Relay du réalisateur sans affichage, avec `/api` bouchonné, sur un plan-séquence restauré dont les références sont une planche sujet et une planche décor : la durée totale et le maximum par segment donnent le découpage (25 s à 10 s → 8 + 8 + 9), le découpage du scénario remplit les segments et seulement les champs communs restés vides sans rien soumettre, les en-têtes de segment montrent leur place dans la séquence, et la chaîne envoie un clip H3 par segment, le premier à partir des références, dont le prompt porte l'ambiance commune une seule fois, sans lumière ni caméra par défaut ; le tableau de production montre l'état de chaque segment et l'avancement envoyé par les événements des jobs, un clic sur une tuile mène à son segment sans job, la chaîne reprend au premier segment pas prêt, et « Arrêter après ce segment » l'arrête là ; le formulaire du plan-séquence montre un champ Première image et une liste Références avec un rôle par image ; un plan-séquence à partir d'une première image ouvre le Relay seul sans job (un appel de vision), sans format vidéo à choisir, et rend première image → image de fin du segment en un clip FL2VA, un segment ajouté après la fin continue le clip du segment 1 (`continue_from`), et le projet se reprend sous son pipeline ; les cartes suivent le plan (cartes vides ajoutées et retirées, cartes écrites gardées, la chaîne attend les cartes vides) ; un plan-séquence à partir de deux références (personnage, objet) rend le segment 1 en un `h3-r2v` sur les deux au format qu'affiche sa carte, une référence de lieu est le décor de chaque segment, tout segment qui a une planche est un job `h3-r2v` avec les planches (la planche décor comme lieu), les segments continus avec `continue_from` le clip précédent et sans image de transition, la prise est un job `video-stitch`, une coupe dans un plan-séquence est un seul job `h3-r2v` sur les planches et le décor (planche, ou image de transition du segment précédent, extraite d'abord quand il n'y a pas de planche décor) sans image de départ, une autre image de transition choisie devient son décor, et changer son départ, un lien ou une image de transition ne soumet rien ; les champs communs vides sont repliés et s'ouvrent une fois remplis, une chaîne qui se termine avec tous ses segments prêts assemble la séquence (pas une chaîne arrêtée), la carte d'objectif « Vidéo narrative » ouvre le plan-séquence sans menu Pipeline et reprend un plan-séquence enregistré mais pas un ancien storyboard, il n'y a plus de carte bande-annonce, un segment que le découpage de Gemma marque comme nouveau plan s'ouvre sur une coupe (🎞, numéros hors limites écartés) rendue à partir des seules références, sans image de transition extraite ni proposée avant elle, et avec de nouvelles scènes la lumière et le son communs restent vides, et découper un plan-séquence qui ne contient que son scénario ne demande rien ; les deux boutons de planche sous Références soumettent chacun un job Krea 2 et ajoutent la planche avec son rôle (personnage, décor), « ✨ Planche » sur une photo de personnage soumet un job Qwen Image 2.1 sur elle et sa planche prend la place de la photo, et écrire le brief ou ajouter une photo ne soumet rien ; un fichier de scénario importé dans le formulaire s'ouvre sans image de départ sur ses segments, durées et champs communs sans job ni appel à Gemma, et sa chaîne est `h3-t2v` puis des clips `h3-r2v` qui le continuent sur la dernière image du segment 1 ; un scénario qui ne nomme aucun sujet fait de l'image de départ le lieu ; l'import du Relay découpe un fichier sans Gemma, un `[Shot N]` suivant ouvrant une nouvelle scène ; le prompt de chaque segment porte une seule fois les garde-fous de cohérence (anatomie et échelle à la fin de retention_analysis, plan unique à la fin de detailed_description, LESSONS n°60), celui d'Image2Video aussi, rendus à l'identique, et un découpage avec des références de sujets demande à Gemma les accessoires récurrents qui n'en ont pas, et un scénario qui ne définit aucun sujet les reçoit dans le champ commun Sujets par un appel à Gemma à l'import, ses segments tels qu'écrits | Node, Playwright et son Chromium |

Modifier un compilateur de prompt ou une consigne fait échouer `parity-prompts.js` et `prompt-systems.js` ; si le
changement est voulu, mettre à jour la référence dans le même commit et dire pourquoi.
