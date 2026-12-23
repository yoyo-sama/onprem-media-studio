# Vidéo longue : repartir d'une feuille blanche

État : proposition (2026-11-19). Rien n'est encore implémenté.

## Objectif

L'objectif du propriétaire pour les vidéos longues, inchangé :

- des vidéos d'une minute ou plus, faites de segments H3 de 10 s ;
- les sujets référencés restent les mêmes du début à la fin (visage, cheveux, coupe,
  carrure, anatomie, vêtements), avec ou sans image de référence, et la scène aussi ;
- le moins d'interaction possible : brief → durée → un clic ; aucune étape de validation, tous
  les contrôles tournent dans la chaîne ;
- un code simple : pas d'empilement de cas particuliers.

## Ce qui a été essayé (GB10 promaxgb10-95c7, du 2026-11-14 au 19)

Tous les chiffres viennent de rendus réels (images et son inspectés).

| Méthode | Raccords | Identité sur 50 s | Cadrage / mouvement | Coût pour 50 s |
|---|---|---|---|---|
| **A. Chaîne simple** : plan Qwen tiré de la planche, puis 5 × `h3-i2v` depuis la dernière image du clip précédent (PR #39, « relay50 ») | propres | le visage dérive après 5 à 9 s (yeux plus clairs à 9 s) : l'i2v ne voit jamais la planche | naturel, H3 décide | 50 min |
| **B. Ref2VA + image de départ + planches** (PR #41) | **7 clips sur 11 lâchent leur image de départ** (1 à 2 images dessus, puis une coupe) ; déterministe selon la graine | tenue | recomposé quand l'image du lieu cadre autrement | ~55 min |
| **C. Images clés + FL2VA** (PR #43, 6 rendus) : Qwen dessine l'instant final de chaque segment à partir des planches, `h3-i2v` va d'une clé à l'autre | 24 sur 24 exacts (2,9 à 4,4 ; un raccord cassé dépasse 25) | tenue : chaque clé repart de la planche | **va-et-vient et coupes** dès que le cadrage d'une clé diffère de ce que demande le texte | 61 à 67 min |

Ce que C a appris, en détail :

- Qwen dessine le sujet deux fois quand les poses de la planche passent dans la scène (2 rendus
  sur 3) ou quand il retouche la clé précédente (1 retouche sur 2). Le comptage des personnages
  par la vision de Gemma le détecte à chaque fois (36 sur 36 au banc) : un redessin corrige.
- Qwen garde le cadrage de l'image donnée comme référence de lieu. Il a ignoré « medium shot »,
  « waist-up », « framed from the waist up », « bottom edge of the frame at the waist » (0 sur
  8). Seul un plan serré nommé avec « the camera close to her face » l'a fait bouger (6 sur 6).
  La même clé « plan moyen » est sortie en pied à un rendu et aux genoux au suivant.
- Chaque défaut visible de C venait d'un désaccord entre la clé et le texte vidéo : un
  rapprochement écrit vers une clé sortie en pied faisait avancer H3, puis revenir en arrière ou
  couper net à 9 s. Gemma jugeant les valeurs de plan d'après les images faisait pire que le
  plan prévu (12 mouvements justes sur 20, contre 9 sur 10).
- Le résultat changeait d'un rendu à l'autre avec le même code, parce que le découpage, les
  clés et le texte réécrit sont trois paris enchaînés. Chaque correction déplaçait la panne.
- Son : sans musique, H3 rend une ambiance faible (−25 à −52 LUFS, très inégale) ; ramener
  chaque clip à −18 LUFS sous un limiteur de crête vraie marche (−18,3 LUFS, −0,5 à −0,7 dBTP).
- Coût : H3 décharge Qwen, chaque clé le recharge (environ 85 s chacune).

## Leçons pour la nouvelle conception

1. **Une seule image de départ ne suffit pas comme contexte.** Un clip i2v repart d'une image :
   il ne voit ni où le sujet allait, ni la planche ; le mouvement saute aux raccords (vitesse,
   direction) et l'identité dérive.
2. **Ne jamais laisser deux consignes se contredire.** C a échoué là où une image et un texte
   donnaient à H3 deux cadrages différents. La nouvelle conception donne à H3 une seule source
   cohérente par décision.
3. **Moins de paris de modèles enchaînés.** Chaque étape qui dépend de Gemma ou de Qwen pour
   atteindre une cible (valeur de plan, nombre de personnages, action réécrite) multiplie le
   taux d'échec sur plusieurs minutes.
4. **L'identité a besoin de la planche en vue tout du long**, pas seulement au début d'un clip.
5. **Ce qui marche reste** : des raccords exacts sont possibles (lignes FL2VA à l'image 0), le
   comptage des personnages est fiable, le relèvement du niveau de la prise marche, et le
   correctif de l'image de départ (`h3_start_frame.py`) prouve qu'on sait placer des lignes de
   conditionnement où l'on veut dans la disposition de FastVideo.

## Méthodes candidates

### 1. Continuation latente (recommandée en premier)

La méthode habituelle des vidéos longues, et celle vers laquelle la communauté H3 a convergé en
2026 : au lieu d'une image décodée, le clip suivant reçoit **les dernières images latentes du
clip précédent, vidéo et son**, comme ses premières images, puis ces images en recouvrement sont
retirées de la sortie. H3 voit le mouvement déjà en cours : vitesse, direction, mouvement de
caméra et son passent le raccord ; pas d'aller-retour par le VAE, donc pas de perte de qualité à
chaque maillon. L'identité vient des planches des sujets, données en références Ref2VA à chaque
clip.

Ce que rapportent les implémentations de la communauté (lues pour leur mécanique seulement ;
leur code n'est pas copié, plusieurs sont sous GPL-3.0) :

- une queue de 5 images latentes ancrée à l'image 0 comme image clé native de H3, retirée après
  décodage ; continuité au raccord 0,96, mais en Ref2VA pur le cadrage dérive vers
  `<Picture 1>` après 1 à 2 s quand l'image cadre autrement ([mark9009/ComfyUI-H3-LongTake](https://github.com/mark9009/ComfyUI-H3-LongTake), MIT) ;
- 22 ou 39 images latentes de vidéo et de son comme guide à l'image 0, consignes découpées par
  horodatage ([palealloy2999-prog/ComfyUI-MiniMax-H3-Long-Video](https://github.com/palealloy2999-prog/ComfyUI-MiniMax-H3-Long-Video), GPL-3.0) ;
- un « contexte de mouvement » tiré des clips validés, avec des références par clip
  ([tritant/ComfyUI_MiniMax_H3_Extender](https://github.com/tritant/ComfyUI_MiniMax_H3_Extender), Apache-2.0) ;
- 22 images de contexte, un pont de 2 images, un fondu vidéo de 4 images, un fondu son de 15 ms,
  7 clips ≈ 61 s sans retouche, en FL2VA, avec la remarque que H3 « atteint souvent la dernière
  image trop tôt et se fige » ([comfyui-wiki, Infinite Continuation Suite](https://comfyui-wiki.com/en/news/2026-08-11-h3-infinite-continuation-suite)).

Ce que ça retire du Relay actuel : les images clés, le rechargement de Qwen à chaque segment,
le plan des valeurs de plan, la réécriture du mouvement, le contrôle des raccords. Ce qui reste :
le découpage en actions minutées (un texte par 10 s, sans cible de valeur de plan), les
planches, le comptage des personnages sur la première image, le niveau de la prise.

Questions à trancher sur le GB10 avant toute interface :

- FastVideo expose les dispositions Ref2VA et FL2VA ; notre correctif de disposition peut-il
  placer N images latentes de vidéo **et de son** aux premières images de la cible (le même
  mécanisme que `h3_start_frame`, étendu d'une ligne d'image à une queue latente) ?
- Quel checkpoint : OmniRef a tenu l'identité avec le correctif de l'image de départ, V2 a
  dessiné un second sujet à partir d'une planche (2026-11-16).
- Combien d'images : 5 contre 22 (mouvement transmis contre liberté laissée à la nouvelle
  action).
- La planche tire-t-elle encore le cadrage vers elle (la dérive rapportée plus haut) ? Si oui,
  une planche neutre en cadrage (la planche à cinq vues de la PR #38) ou un poids de référence
  plus faible.

### 2. Chaîne simple, visage réancré

La méthode A, appréciée du propriétaire, plus une correction d'identité : à chaque segment (ou
tous les N), l'image de transition reçoit une petite retouche Qwen au même cadrage, qui ne
rétablit que le visage et les cheveux d'après la planche. Peu coûteux et proche de l'existant,
mais le raccord reste sur une seule image (le mouvement peut sauter) et on ajoute un pari Qwen
par segment.

### 3. RefMods pour l'identité

Un RefMod est la planche encodée une fois par le VAE de H3 en un petit adaptateur latent
(~1 Mo), injecté par le même chemin de jetons de référence que les images Ref2VA. Plus léger
que des images brutes et réutilisable d'un clip à l'autre ; pas plus fidèle en soi (leurs
auteurs mettent encore une LoRA en premier pour la ressemblance). Un complément de la méthode 1
(des références plus légères par clip), pas une méthode de vidéo longue à lui seul. Voir
[Luisacaotica/ComfyUI-MiniMaxH3Mod](https://github.com/Luisacaotica/ComfyUI-MiniMaxH3Mod),
[RefMods contre images de référence](https://huggingface.co/datasets/malcolmrey/various/blob/main/h3-center/docs/MINIMAX_REFMODS_VS_REFERENCE_IMAGES.md).

### 4. LoRA de personnage (plus tard, en option)

Le levier d'identité le plus fort selon toutes les sources, mais il faut un court entraînement
par personnage : contraire à la règle du « un clic », sauf s'il tourne dans la chaîne. Gardé
comme option ultérieure.

## Plan

Chaque étape a un critère d'arrêt fixé avant de commencer ; une étape qui le manque est
abandonnée, pas rafistolée.

1. **Faisabilité, par script, sans interface** (GB10, appels d'API seulement) : deux clips de
   10 s enchaînés avec une queue latente de 5 puis de 22 images, planche en référence Ref2VA.
   Arrêt si le raccord n'est pas exact (écart au-dessus de 10) ou si le second clip perd le
   mouvement du premier.
2. **Cinq clips, 50 s**, le scénario et la planche de relay50 : un seul sujet du début à la fin,
   le visage de la planche à 0, 25 et 50 s, le même jardin, aucune coupe, aucun va-et-vient.
   Arrêt si l'identité ou la scène dérive plus qu'avec la méthode A.
3. **Interface** : le plan-séquence devient brief → durée → un clic sur ce pipeline ; les
   chemins de l'ancien Relay qu'il remplace sont retirés dans la même PR.
4. **Plusieurs minutes** : une prise de 2 minutes pour mesurer la dérive sur 12 clips et le
   coût en temps.

Si l'étape 1 échoue, on essaie la méthode 2 avec les mêmes critères ; les RefMods sont essayés
dans la méthode qui passe, pour alléger les références.

## Intégration (PR #44, 2026-11-20)

Le remplacement annoncé par le plan, avec la seule queue vidéo (étape 2b). Le parcours reste
brief → durée → un clic.

- **Serveur.** Chaque clip H3 (`h3-t2v`, `h3-i2v`, `h3-r2v` sauf son aperçu) garde ses latents
  vidéo finaux à côté de son MP4 : `<nom>.latents.safetensors`, normalisés pour le DiT, en
  float16, avec dans leurs métadonnées la taille du cadre, le nombre de latents et le clip qu'il
  continue (environ 25 Mo pour 10 s). `h3-r2v` prend `continue_from`, la référence du clip qu'il
  continue, au lieu d'`image` : le cadre est celui de ce clip, l'upscaler vise sa taille, et la
  préparation des latents de FastVideo est enveloppée (`studio/pipelines/h3_continue.py`) pour
  ajouter ses 7 derniers latents vidéo comme une référence vidéo muette dont les lignes prennent
  le temps des 7 premières images latentes de la cible. Aucun son n'est repris.
  `h3_start_frame.py` reste pour le premier segment d'un plan-séquence (une image de départ avec
  les planches). Un nouveau job GPU, `video-stitch`, assemble une prise : les clips rendus chacun
  avec `continue_from` le clip qui les précède dans la liste sont mis bout à bout en latents
  (chacun sans ses 7 premiers) et décodés d'un seul tenant par le VAE vidéo d'OmniRef dans un
  tampon adossé à un fichier, si bien que les images d'une longue prise vont sur le disque plutôt
  qu'en mémoire ; tout autre clip est une coupe, pris tel qu'en son MP4. Le son est celui de
  chaque clip, coupé là où l'est son image (22 images après le début d'un clip qui continue),
  porté à -18 LUFS, avec un fondu de 25 ms à chaque raccord et un limiteur de crête vraie à
  -2 dBFS (`montage.assemble`, le nivellement de la PR #43, sa limite baissée de 1 dB parce que
  les prises mesuraient +0,2 puis -0,9 dBTP après l'AAC).
- **Interface.** Un segment continu qui a les planches des sujets envoie `continue_from` (le
  clip du segment précédent) et aucune image de départ ; il ne fait extraire aucune image de
  transition pour lui, et sa carte n'en propose aucune. Le contrôle des raccords (`joinGap`,
  « raccord cassé ») disparaît. Un segment continu sans planche, ou avec une image de fin
  (FL2VA), part toujours de l'image de transition du segment précédent (i2v) ; les coupes ne
  changent pas et n'extraient les images du segment précédent que lorsqu'il leur en faut une
  comme décor. La chaîne, et « Assembler », se terminent par `video-stitch`.
- **Tests.** `tests/test_h3_continue.py` : l'arithmétique des latents, les métadonnées, les
  paramètres d'un clip qui en continue un autre, le son de la prise assemblée en phase avec son
  image (vrai ffmpeg, décodage remplacé), et le correctif de la préparation des latents sur des
  modules FastVideo de substitution. `tools/relay-ui.js` vérifie la chaîne de jobs. Un rendu de
  50 s depuis l'interface sur le GB10 la qualifie.

## Fichiers de scénario, départ sur texte et assistant (2026-11-20)

Trois ajouts demandés par le propriétaire le 2026-11-20, tous sur le même parcours (brief →
durée → un clic), pas encore rendus sur le GB10.

- **Fichier de scénario.** Un scénario au format H3 que le propriétaire utilisait déjà à la main
  pour relay50 (`subject_definitions:`, `summary:`, `retention_analysis:`, `camera_direction:`,
  `lighting:`, `detailed_description:` qui contient des lignes `[Shot N]` et des lignes
  `Segment N (00:00.000–00:10.000) – Titre` suivies chacune de son action,
  `overall_soundscape:`, `non_diegetic_music:`) est lu tel qu'il est écrit par
  `parseScreenplay` (`web/js/prompts.js`) : sans Gemma. Une carte par segment, sa durée tirée des
  horodatages (ramenée entre 5 et 15 s ; sans horodatage : le maximum par segment), le premier
  segment d'un plan suivant en coupe, la ligne du plan après l'action de son premier segment ;
  camera_direction → Cadrage, lighting → Lumière, overall_soundscape → Ambiance sonore,
  non_diegetic_music → Musique (N/A, None : pas de musique). Deux champs communs ont été ajoutés
  pour cela : **Sujets** (`subject_definitions`) et **Identité à garder**
  (`retention_analysis`), écrits mot pour mot après les lignes que l'app écrit à partir des
  références (sans référence, ce sont le champ entier). Vides, chaque prompt est celui envoyé
  avant. Horodatages et lignes de champ sont facultatifs : un fichier fait des seules lignes
  `[Shot N]` donne un segment par plan. Un fichier en prose libre est le scénario que Gemma
  découpe, comme avant. L'import est dans le formulaire (📄 Importer un scénario met le fichier
  dans le brief ; l'enrichissement automatique ne réécrit jamais un tel brief) et dans le Relay
  (📄 Importer, ou ✨ Découper sur un scénario collé). Le résumé et la ligne du premier plan
  décrivent la prise pour l'image de plan composée à partir d'une planche de départ.
- **Une scène décrite plutôt qu'un sujet.** Un scénario à ce format qui ne nomme aucun
  `<Subject N>` décrit une scène : son image de départ (ou, sans image, la dernière image du
  segment 1) est envoyée comme référence du lieu (`<Subject 1> is the location as defined by
  <Picture 1>`), pas comme personnage principal. La règle du propriétaire (2026-11-20) : sans
  image de référence, une image de départ est la première image, et la scène part d'elle et la
  respecte ; sans aucune image, le modèle vidéo crée la scène de départ. Le segment 1 d'une scène
  décrite démarre donc sur son image en image vers vidéo H3 (`h3-i2v`, l'image en `<Picture 1>`
  et comme lieu), et les segments suivants le continuent avec l'image comme référence de lieu.
  Le Ref2VA avec image de départ, essayé d'abord, gardait un jardin vide 2 images, puis coupait
  vers un autre cadrage où la femme décrite par le scénario était déjà là. Une planche contient
  toujours un sujet, et un scénario en prose libre garde l'image de départ comme personnage
  principal, comme avant.
- **Sans image de départ.** Le segment 1 est du texte vers vidéo H3 (`h3-t2v`) avec le même bloc
  à six champs sans référence (`buildRelayTextPrompt` : pas de `<Picture N>`, pas d'étiquette de
  tâche), au format que montre sa carte. H3 garde sa dernière image et ses latents comme pour
  tout clip : la dernière image devient l'image de départ du plan-séquence pour les segments
  suivants, qui le continuent avec `continue_from` comme le fait un plan-séquence à partir d'une
  photo. Régénérer le segment 1 remplace cette image.
- **L'assistant.** Sa carte `image_sequence` rendait des paires d'images clés une à une et les
  joignait avec `video-concat` : elle n'utilisait jamais le plan-séquence. Elle est remplacée par
  `long_take` (scénario au format ci-dessus, une première image facultative et des références avec leur rôle) : « 🎞 Ouvrir le plan-séquence »
  passe dans le Studio et ouvre le Relay sur ses segments, sans rien générer ; la chaîne se lance
  de là. Le Canvas l'aura plus tard.

Rendus sur le GB10 (promaxgb10-95c7, 2026-11-20) :
- Le fichier jardin du propriétaire sans image, 5 × 10 s : segment 1 à partir du texte 617 s,
  continuations 441/300/305/310 s, assemblage 245 s ; 47 s en 1280×736, -18,4 LUFS. Une seule
  femme, même visage, mêmes cheveux et même tenue du début à la fin, les cinq actions dans
  l'ordre, aucune coupe trouvée (détection de scène ffmpeg à 0,15).
- Une scène décrite (une femme décrite en mots, un jardin vide de Krea 2 comme image de
  départ), 4 × 10 s, segment 1 démarré sur l'image : 37,8 s, -18,1 LUFS, le jardin et la femme
  tiennent aux trois raccords, mais une coupe à 0,08 s (voir plus haut ; la fontaine change
  aussi de forme au segment 3). Le segment 1 démarre désormais sur l'image en i2v.
- Segment 1 seul, démarré sur une première image en i2v (10 s chacun, même texte et même graine
  pour b, c, d) : a) le jardin vide : 647 s, l'image 0 est l'image de départ, aucune coupe, la
  femme entre vraiment par la gauche et le jardin tient ; b) sans image, texte vers vidéo H3 (la
  prise ci-dessus) : propre, visage stable, peu de marche ; c) une image MOSS-Image (77 s) puis
  i2v (693 s) : image tenue, mais le visage vieillit en 2 s et le fond change ; d) une image Qwen
  Image 2.1 (108 s, 1344×768 : Qwen exige des multiples de 32) puis i2v (470 s) : l'image la plus
  naturelle et le visage le plus stable. Un rendu par cas : une tendance, pas une qualification.
  Retenu : le texte vers vidéo quand il n'y a pas d'image (aucune étape de plus) ; qui veut voir
  l'ouverture d'abord peut la faire avec Qwen et partir d'elle.
- Reste à rendre : le même fichier avec une image de départ.

## Première image et références (2026-11-20, soir)

Le propriétaire a trouvé confuse la liste d'images du plan-séquence (« 0 à 6 images » : image
de départ, images de fin, avec une devinette planche ou photo sur la première). Le formulaire
demande maintenant chaque sorte d'image dans son propre champ, toutes deux facultatives :

- **Première image**, une seule : la vidéo part exactement d'elle et la respecte (le segment 1
  est `h3-i2v` sur elle ; avec des références, `h3-r2v` qui part d'elle depuis le 2026-11-22,
  voir § Première image avec références). Une planche de personnage n'est pas une première
  image.
- **Références**, jusqu'à 7 (comme en référence vers vidéo, puisque H3 Ref2VA les prend
  directement ; le plafond de 3 venait des deux sujets par image de plan du réalisateur), chacune
  avec son rôle : personnage, lieu ou objet. Qui ou quoi doit rester identique ; jamais montrée
  comme une image du film. Sans première image, le segment 1 est un `h3-r2v` fait à partir
  d'elles. Une référence de lieu est le décor de chaque segment. Un segment qui nomme des
  personnages (`<Subject N>`) n'envoie que leurs planches, avec les objets et le lieu (LESSONS
  n° 61). Chaque référence allonge un peu
  le rendu de chaque segment.
- **Ni l'une ni l'autre** : le segment 1 naît du texte avec H3, comme avant.

Les images de fin quittent le formulaire : chaque carte de segment prend la sienne (🎯 Image de
fin). La devinette planche ou photo et le plan Qwen composé à partir d'une planche (LESSONS
n°51) disparaissent : l'utilisateur dit ce qu'est chaque image. Une scène décrite (un scénario
qui ne nomme aucun `<Subject N>`) fait toujours de la première image son lieu quand aucune
référence n'est donnée. La carte `long_take` de l'assistant prend `first_frame`, `references`
et `kinds` de la même façon. Pas encore rendu sur le GB10.

## Une seule carte de vidéo narrative : coupes et planches (2026-11-20, nuit)

Le propriétaire a trouvé redondantes la carte « Bande-annonce narrative » (le storyboard) et la
carte « Vidéo longue », et a choisi de les regrouper selon ce plan :

1. Une seule carte, **« Vidéo narrative (plan-séquence) »**, ouvre le plan-séquence. Un scénario
   écrit en prose qui passe à un autre lieu, un autre moment ou un autre plan reçoit là une
   coupe 🎞 : le découpage de Gemma (`H3_SCENARIO_SYSTEM`) répond maintenant `"cuts"`, les
   numéros (à partir de 1) des segments qui ouvrent un nouveau plan ; `composeScenario` garde les
   nombres entiers de 2 au nombre de segments et le Relay passe ces segments en `cut` (un job
   `h3-r2v` sur les planches, comme toute coupe). Un fichier de scénario garde sa propre mise en
   forme, lue sans Gemma.
2. **Des planches en un clic** sous Références : « ✨ Planche personnage depuis le brief » (champs
   personnage de Gemma, puis un job Krea 2 avec le prompt de planche personnage), « ✨ Planche
   décor depuis le brief » (champs de lieu, un job Krea 2), et « ✨ Planche » sur une photo de
   personnage (un appel de vision pour ses champs, puis un job Qwen Image 2.1 sur la photo avec
   le prompt à cinq vues ; la planche remplace la photo). Chaque planche rejoint les références
   avec son rôle. Aucune étape de validation : on redessine une planche d'un nouveau clic, on la
   retire avec ✕.
3. Les images fixes par plan et l'animatique du storyboard quittent la carte : l'histoire est
   rendue directement en segments enchaînés ou coupés.
4. Une histoire en trois scènes avec coupes rendue sur le GB10, ses images inspectées (ci-dessous).
5. Ce rendu étant bon, le pipeline storyboard est parti (ci-dessous, § Storyboard retiré).

**Rendu GB10, 2026-11-21** (`tools/qualify/narrative_take.js` pilote le vrai Studio avec
Playwright : carte, planche du sujet depuis le brief, Générer, 40 s, découpage, chaîne). Un
brief en français : une femme quitte son immeuble à l'aube par une rue pavée, plus tard lit une
lettre dans un train, le soir marche pieds nus sur une plage au coucher du soleil, bottines à la
main. 28,7 min : planche 148 s, segments 451/336/334/321 s, assemblage 91 s ; 39,58 s en
1280×736, -17,8 LUFS. Gemma a placé les deux coupes là où la scène change (segments 2 et 3 ;
segment 4 continu). L'identité a tenu sur les quatre segments (visage, cheveux, manteau,
bottines, personne d'autre) ; les deux coupes sont franches, sur une image ; le raccord continu
ne se voit pas. Trois défauts (LESSONS n°53) : chaque coupe prenait la dernière image du segment
précédent comme lieu (la mer au bout de la rue, la ville par la fenêtre du train, un clocher sur
la plage) ; la lumière et le son communs couvraient toute la journée, si bien que le segment 1
marchait jusqu'à la mer ; « pieds nus » s'est perdu dans le découpage. Corrigé : une coupe que le
découpage marque comme nouvelle scène (`scene`) ne prend que les références des sujets,
n'extrait aucune image de transition et affiche « 🎞 Nouvelle scène » ; la lumière et le son
communs ne gardent que ce que partagent toutes les scènes, un nouveau plan nomme son propre lieu,
sa lumière et ses sons, et un changement d'apparence est écrit partout où il vaut. À rendre de
nouveau avec le même brief.

**Second rendu, PR #51, 2026-11-21** (même brief, 26,6 min, aucun job d'images de transition).
Gemma a marqué les deux mêmes nouvelles scènes ; « pieds nus » a tenu sur les segments 3 et 4
(raté la première fois) ; les coupes n'ont pris que la planche et aucune image précédente n'a
débordé ; le segment 1 est resté dans la rue. Mais la lumière commune de Gemma (« étalonnage
doré, lueurs du matin et du soir ») et ses sons (ville, train, vagues) couvraient encore les
trois lieux malgré la règle : la mer au bout de la rue et à l'horizon depuis le train, des rails
le long de la rue, des poteaux caténaires sur la plage. Corrigé dans le code plutôt qu'en
redemandant à Gemma : quand le découpage trouve de nouvelles scènes, les champs communs Lumière
et Ambiance sonore ne sont pas remplis (le segment de chaque scène nomme les siens) ; ce que
l'utilisateur y a écrit reste. Encore vu dans les deux rendus : la tête hors cadre quelques
secondes autour du raccord continu sur la plage (le travelling latéral bascule vers les pieds),
dépendant de la graine.

**Troisième rendu, 2026-11-21** (b61f593, 26,5 min, même brief). Plus aucun lieu ne déborde :
une rue de maisons en brique à l'aube bleue avec les fenêtres allumées, des champs verts sous
une lumière grise par la fenêtre du train, une plage dans les lueurs du couchant, rien d'un lieu
dans un autre ; pieds nus tenu, les deux coupes franches, le raccord continu invisible,
l'identité tenue, -18,1 LUFS. Avec la lumière et le son communs vides, Gemma n'a cette fois nommé
aucun son, si bien que chaque segment a reçu la ligne d'ambiance générique. Défaut restant : la
tête hors cadre environ 11 s sur la plage, demandée par le segment 4 de Gemma lui-même (« zoom
lent sur les pieds nus »). Le découpage demande maintenant un mouvement de caméra qui garde le
visage du sujet principal dans le cadre, un gros plan sur les pieds, les mains ou un objet
seulement là où le scénario le demande (non rendu).

**Storyboard retiré, 2026-11-21.** Sur l'accord du propriétaire après le troisième rendu, le
pipeline storyboard du Studio est parti : liste de plans, images des plans, cuts depuis les
images des plans, animatique, onglets de sujets et planches passées par l'assistant. Le
réalisateur garde la référence vers vidéo (planches, validation, vidéo) et le plan-séquence ; un
projet storyboard enregistré avant n'est plus proposé à la reprise. La carte storyboard de
l'assistant est partie aussi : le rôle Réalisateur mène une histoire en plusieurs scènes à une
carte `long_take`, les planches de la conversation allant dans ses `references`. Dans un scénario
au format H3 (un fichier ou la carte de l'assistant), le premier segment d'un `[Shot N]` suivant
est désormais une nouvelle scène, comme celles du découpage : à partir des références, sans
image du lieu précédent (c'était une coupe qui prenait la dernière image du segment précédent
comme décor faute de planche décor). Le Canvas garde sa carte storyboard.

## Première image avec références (2026-11-22)

Le rendu de contrôle C3 (PR #55, GB10 2026-11-21) démarrait une prise au café sur une première
image Krea 2 avec une planche du sujet dans les Références : le segment 1 était un `h3-i2v` sur
l'image et ne voyait jamais la planche, si bien que la femme de toute la prise était celle de
l'image, pas celle de la planche (lunettes, chemise, sac), les continuations la reprenant.
Le segment 1 d'un plan-séquence avec une première image et des références est maintenant un
`h3-r2v` avec `image` (la première image) et les références que l'utilisateur a données pour
qui ou quoi reste identique : personnages et objets, jamais un lieu (l'image est le lieu ; une
image de lieu cadrée autrement l'emporte sur elle, LESSONS n°51), jamais l'image elle-même. Avec
une seule référence de lieu, sans référence, dans une scène décrite ou avec une image de fin, le
segment 1 reste un `h3-i2v`.

L'image de départ elle-même a changé (`h3_start_frame.py`) : une seule ligne d'image au temps de
l'image 0 de la cible était lâchée dans 7 clips sur 11 (méthode B plus haut). L'image est
maintenant tenue immobile 22 images, comme un clip muet dont les lignes prennent le temps des 7
premières images latentes de la cible : la disposition de la continuation latente (étape 2b),
qui n'a jamais lâché sa queue. Le clip part de l'image, la tient environ 0,9 s, puis bouge.

Un segment qui envoie moins de références que la légende du découpage (aucun lieu dans un
plan-séquence à plusieurs scènes, aucun sur une première image) renumérote les `<Subject N>`
qu'il envoie et écrit celui qu'il laisse de côté par sa description : le port et la maison
restaient cités sans image.

Rendus de contrôle sur le GB10 (promaxgb10-95c7, 2026-11-22, f3608f4, rapport
`control-tests/inspection-pr56.md` sur la machine) :
- **C4**, la prise au café de C3 (une terrasse vide comme première image, la planche de la femme
  comme référence), 30 s : segment 1 `h3-r2v` avec l'image et la planche seulement. L'image 0 est
  la terrasse, tenue environ 0,92 s, aucune coupe dans les 2 premières secondes ; la femme
  ressemble à sa planche (lunettes rondes écaille, marinière, trench beige, sac rouge) de sa
  première apparition à la fin, sans métamorphose aux raccords. −18,0 LUFS, aucun creux aux
  raccords. Le segment 1 a pris 491 s avec le chargement de H3 (la tenue ajoute environ 60 à
  70 s). Reste faux : un saut de luminosité à la fin de la tenue (luma −11, même plan) ; H3 a
  coupé vers une autre place 1,2 s après le début du segment 3 (mêmes paramètres que C3, qui
  tenait : pas ce changement).
- **A6**, le pêcheur depuis l'assistant (Réalisateur → quatre planches → carte plan-séquence →
  découpage → chaîne), jamais rendu avec les corrections de la PR #55 : la carte portait les
  quatre planches avec leurs rôles, le segment 1 était un `h3-r2v` depuis la planche du sujet, les
  deux changements de scène étaient des coupes, chaque segment n'a reçu que la planche du sujet.
  Aucune fuite de lieu, pas de pêcheur en double, aucune coupe dans un clip, le même homme que sa
  planche dans les trois scènes, −18,0 LUFS ; 1410 s en tout, le passage le plus rapide. Reste
  faux : les prompts citaient les planches de lieu retirées (corrigé ci-dessus, pas re-rendu) ; la
  planche a dessiné un chapeau feutre au lieu du bonnet de l'histoire, disparu à l'intérieur sans
  geste ; il tourne le dos à la caméra environ 4 s au port ; la barque n'est pas la même au port
  et en mer.

## Résultats

### Étape 1, continuation latente (GB10, 2026-11-19)

Comment FastVideo dispose une requête H3 : une seule séquence [texte | lignes de condition |
son cible | vidéo cible] sur une horloge commune à la vidéo et au son. Ref2VA donne à chaque
référence une place d'horloge avant la cible ; les lignes de condition sont bruitées une fois à
0,999 et jamais débruitées : la cible se débruite face à elles telles quelles. 243 images font
72 latents vidéo (un latent couvre 1 ou 4 images selon un cycle 1, 4, 4, 4, 4) ; le son compte
40 latents par seconde.

Test : clip 1 = le `h3-i2v` actuel depuis une image de plan, ses latents finaux gardés. Clip 2
= `h3-r2v` sur OmniRef avec la planche, plus les 7 derniers latents vidéo du clip 1 (22 images)
et 37 latents son (0,93 s) ajoutés comme une condition de plus dont les positions sont
réécrites sur les premiers latents de la cible (un correctif de la préparation des latents,
comme `h3_start_frame.py`) ; le recouvrement est retiré après décodage.

- Le clip 2 a continué le clip 1 : même marche, même caméra qui suit, aucun gel, texte du
  segment 2 suivi, une seule femme avec l'identité de la planche, le même jardin, aucun clic.
  Le clip 2 a pris 304 s (deux passes).
- Décodés séparément, le raccord mesurait 15,2 (critère d'arrêt : 10) : le VAE de H3 est causal
  dans le temps, et les mêmes latents se décodent autrement sans l'historique du clip précédent.
- Recollés en latents (72 + 65 latents vidéo, toujours sur la grille ; latents son de même) et
  décodés d'un seul tenant (96,6 s pour 464 images, pic de 57 Gio) : le raccord mesurait 7,3
  (critère : 7), sans pic nulle part, contre des pas d'image à image de 2,8 en médiane et 8,2 au
  plus dans le clip 1. Continu à l'œil ; le léger pas vient sans doute du texte du nouveau
  segment qui s'applique d'un coup (l'expression change).
- L'ambiance du clip 2 est environ 12 LU plus faible : générée ainsi, pas une couture de
  décodage ; le passage de niveau de la prise s'en charge.

### Étape 2, une prise de 47 s (GB10, 2026-11-19)

Cinq clips du scénario relay50 : clip 1 en `h3-i2v`, clips 2 à 5 en `h3-r2v` sur OmniRef avec
la planche et une queue de 7 latents du clip précédent (vidéo et son), tous les latents recollés
(72 + 4 × 65 = 332, sur la grille) et décodés d'un seul tenant : 1127 images, 46,96 s (cinq
clips de 10,1 s moins quatre recouvrements de 0,92 s). Environ 35 min en tout, contre 50 min
pour les 50 s de relay50.

- Raccords : 7,3, 10,1, 6,3, 10,6 (critère d'arrêt : 10), contre une médiane de 3,1 et un
  maximum de 9,6 à l'intérieur des clips. Les deux plus grands tombent là où le nouveau texte
  lance un geste (un demi-tour, une main levée). Ni coupe ni fantôme : un seul plan continu à
  l'œil.
- Identité : une seule femme du début à la fin, visage, cheveux et tenue de la planche à 0, 25
  et 47 s, gros plan final compris. relay50, aux mêmes instants, avait changé la tenue et
  montrait une partie d'un second visage au bord du cadre.
- Scène : un seul jardin, qui évolue avec les textes (allée d'arbustes, chemin de lupins, un
  cerisier) ; il ne dérive pas plus que celui de relay50.
- Son : il s'éteint de clip en clip (−32, −43, −46, −58, −59 LUFS) ; chaque clip reprend la fin
  sonore du précédent, en plus faible. Remède non testé : ne transmettre que la queue vidéo,
  laisser le son de chaque clip repartir à neuf, lisser les raccords sonores au montage.

### Étape 2b, la queue vidéo seule (GB10, 2026-11-20)

La même prise avec les clips 2 à 5 refaits, les 7 latents vidéo du clip précédent comme seule
queue (aucune ligne de son), 33 min en tout :

- Raccords 7,7, 8,2, 7,3, 3,7, tous sous 10 et sous le 99e centile des pas d'image à image
  dans les clips (10,2). Une seule femme, l'identité de la planche jusqu'au gros plan final, le
  même jardin.
- Le son de chaque clip repart à neuf et suit l'action (pas à cadence de marche quand elle
  marche, presque rien quand elle s'arrête, des oiseaux à la fin), sans s'éteindre d'un clip à
  l'autre. Mais l'ambiance Ref2VA de H3 reste très faible sur 3 clips sur 5 (−49, −53, −51 LUFS ;
  critère d'arrêt −45), comme mesuré le 2026-11-16. Le son propre de chaque clip ramené à
  −18 LUFS au montage (`smooth_audio`) donne une prise égale à −18,1 LUFS sans clic ; le
  relèvement fait monter le bruit de fond des clips faibles. Un seul décodage du son recollé
  restait inégal et plus faible.

### Étape 3, l'application elle-même (GB10, 2026-11-20)

La PR #44 (ac35711) construite sur promaxgb10-95c7, la même prise envoyée par l'API HTTP comme
le Relay l'envoie : le segment 1 en `h3-r2v` avec son image de départ et la planche (celui de
take50a était en i2v), les segments 2 à 5 en `continue_from` du clip précédent, puis
`video-stitch`. 31,4 min en tout : 290 à 320 s environ par clip, 224 s pour l'assemblage
(1127 images, 332 latents décodés d'un seul tenant en 214 s). Chaque clip a gardé 12,7 Mo de
latents.

- Aucune erreur de job, liens `[true, true, true, true]`, 1127 images (243 + 4 × 221), 46,98 s.
- Raccords à 6,7, 13,2, 14,0 et 11,4 : trois au-dessus du critère d'arrêt de 10. Cette prise
  bouge plus que take50a à l'intérieur même de ses clips (écarts d'une image à l'autre :
  médiane 3,4, 99e centile 11,2, maximum 18,3, contre 3,1, 10,2 et 13,9), et les raccords élevés
  tombent là où l'image bouge vite aussi après le raccord (5 à 11 sur les images suivantes). À
  l'œil chaque raccord est continu : ni coupe, ni fantôme, ni arrêt sur image, le geste continue.
- Une seule femme sur les 24 images prises toutes les 2 s, l'identité de la planche jusqu'au
  gros plan final ; un seul jardin qui avance avec les textes, aucun saut de lieu à un raccord.
- Son à -18,1 LUFS (clips entre -50 et -57 LUFS avant nivellement), aucun clic aux raccords,
  crête vraie à -0,9 dBTP : 0,1 dB au-dessus du critère. Le limiteur passe à -2 dBFS.
- Avis du propriétaire sur la prise (2026-11-20) : « ce n'est pas parfait mais le résultat est
  satisfaisant ». Le critère absolu de 10 pour un raccord ne convient pas à une prise qui bouge
  autant ; les raccords ont été jugés à l'œil.

## La chaîne tourne sur le serveur ; durées des vidéos (2026-11-24)

Deux signalements du propriétaire sur promaxgb10-95c7 (main 756bc78) :

- **Un plan-séquence de 5 segments n'en a rendu qu'un.** Le segment 1 (10 s, quatre références)
  s'est terminé sans erreur, puis plus rien : la page qui menait la chaîne a envoyé sa dernière
  requête pendant ce rendu (onglet fermé, ordinateur en veille ou onglet gelé par le navigateur),
  le segment 2 n'a donc jamais été soumis, et le projet repris ne connaissait même pas le
  segment 1. Désormais le clic sur « Générer la chaîne » met toute la chaîne en file d'un coup :
  le job de chaque segment, puis `video-stitch`. Un fichier qu'un segment prend au précédent (son
  clip pour `continue_from`, sa dernière image comme image de départ, comme lieu ou, après un
  départ texte, comme référence du sujet) s'écrit `{"job": "<id>", "output": ".mp4" | ".png"}` ;
  le serveur y met le fichier quand vient le tour du job (ARCHITECTURE.md § Cycle de vie d'un job). Un segment en
  échec fait échouer la suite de la chaîne (la page retire ces jobs de la file) ; « Arrêter après
  ce segment » annule les segments pas encore commencés et l'assemblage (une chaîne arrêtée
  pendant son dernier segment est quand même assemblée). La page ne fait que suivre les jobs :
  chaque segment garde l'identifiant de son job (`job`, et `stitchJob` pour l'assemblage), et un
  projet repris les suit de nouveau, sans rien soumettre. Les images de transition sont encore
  extraites quand la page est ouverte, pour un choix ultérieur ; la chaîne elle-même prend la
  dernière image, le choix par défaut. Une image de transition n'est extraite que pour un segment
  qui part d'une image (une coupe qui a son propre lieu n'en prend pas).
- **30 s demandées, 15 s rendues (Text2Video et Image2Video).** Un clip H3 dure de 5 à 15 s
  (FastVideo) : le formulaire ramenait toute durée dans cet intervalle sans rien dire et envoyait
  15 s. Idem dans Vidéo à partir de références, la campagne et toutes les cartes de l'assistant.
  Une vidéo Text2Video, Image2Video ou Vidéo à partir de références plus longue est maintenant un
  plan-séquence : « Générer » l'ouvre à la durée demandée (jusqu'à 150 s), le brief découpé en
  segments par Gemma, et « Générer la chaîne » la rend. Le formulaire du plan-séquence prend aussi
  cette durée (il ouvrait tout plan-séquence comme une carte de 10 s contenant tout le brief) ; un
  plan-séquence d'un seul segment garde le brief mot pour mot. Le teaser de la campagne reste un
  clip : au-delà de 15 s, c'est refusé, comme toute durée hors limites.
- La phrase d'alignement d'un prompt Image2Video apparaissait deux fois quand le brief commençait
  déjà par elle (un prompt réutilisé depuis la galerie) : elle est retirée du brief avant d'être
  écrite (`stripH3Alignment`), dans le Studio comme sur le Canvas.

**Rendu GB10, 2026-11-25** (`tools/qualify/closed_page_take.js`, promaxgb10-95c7 sur ebffb48) : un
Text2Video de 30 s, navigateur fermé quelques secondes après « Générer la chaîne », pendant le segment 1. Le
serveur a rendu seul les trois segments et l'assemblage (592 + 432 + 302 + 136 s), −17,9 LUFS, sans
silence, sans saut aux raccords, le marché couvert gardé. Trois défauts, corrigés depuis :

- **28,5 s pour 30 s, la page annonçant 30,4 s.** Un segment qui continue le clip précédent dans
  l'espace latent refait les 22 dernières images de ce clip, et l'assemblage les retire : 243 + 221
  + 221 images. La durée d'une carte est maintenant ce que le segment ajoute au plan-séquence : une
  continuation latente demande à H3 ces 22 images en plus, sa partie neuve sur le pas le plus proche
  de la grille de 17 images (une carte de 10 s : un clip de 260 images, 238 neuves, 9,9 s), dans la
  limite de 15 s par clip. Le plan, les horaires des cartes et le tableau comptent pareil : 30 s
  donne 30,0 s.
- **La veste a changé au segment 3.** Sans référence, l'apparence du sujet n'était que dans le
  brief, et le découpage n'écrit aucune apparence dans un segment : le segment 1 est parti avec « une
  femme aux cheveux roux courts », sans tenue. Sans référence de sujet, le découpage écrit maintenant
  aussi une fois l'apparence des sujets (`"subjects"`, le champ partagé Sujets, recopiée du
  scénario, rien d'ajouté), envoyée dans le subject_definitions de chaque segment.
- **Rouverte, la page ne montrait pas le plan-séquence.** « Reprendre le projet » n'apparaissait que
  sous la carte du plan-séquence, pas sous Text2Video où il avait été demandé. Il apparaît sous les
  deux, et une page ouverte alors qu'une chaîne enregistrée a encore des jobs à suivre revient
  d'elle-même sur ce plan-séquence et les suit (sans rien soumettre).

Rendu de nouveau sur 928b7fc (même brief, page fermée pendant le segment 1) : clips de 243 + 260 +
260 images, plan-séquence de 29,96 s (719 images), −18,1 LUFS, sans silence ; la même femme rousse
en veste en jean sur pull vert sur toutes les images, le marché gardé, aucun saut aux raccords ; la
page rouverte est revenue d'elle-même sur le plan-séquence, sans mettre de job en file.

## Dérives d'une vidéo de 3 minutes (2026-11-26)

Un animé original de 3 minutes (trois plans-séquences de 60 s à partir de scénarios, puis
`video-concat`, sur promaxgb10-95c7) a gardé le style 2D et les trois personnages, mais a montré
des dérives que le brief ne demandait pas : un personnage dessiné deux fois dans une scène
chargée, une troisième main restée sur le guidon pendant que la conductrice saluait, un petit
robot devenu aussi grand qu'une jeune fille, des coupes franches et un fondu fantôme dans des
raccords marqués continus, et des accessoires (un œuf, un scooter, un dirigeable) dont le design
changeait d'un plan à l'autre. Elles viennent du prompt, pas de la graine : refaire avec d'autres
graines gardait le double. Ce qui change, pour toute vidéo H3 (LESSONS n°60) :

- **Des garde-fous de cohérence dans chaque prompt H3.** `capH3Prompt`, la seule fonction par où
  passe tout prompt H3 (Text2Video, Image2Video, Vidéo à partir de références, chaque segment de
  plan-séquence, le Canvas, les cartes de l'assistant, le teaser de campagne), termine
  `retention_analysis` par une ligne d'anatomie et d'échelle (chaque personnage une seule fois
  dans l'image, son propre nombre de têtes, bras, mains et jambes, une main qui se lève quittant
  sa place, les tailles relatives gardées) et `detailed_description` par une phrase de plan unique
  (aucune quand un clip sert de référence de mouvement de caméra) ; la prose simple reçoit les
  deux à la fin. Écrites une seule fois, rendues à l'identique par `stripH3Guards`, jamais rognées.
- **Une planche de référence est décrite une seule fois.** La vision de Gemma écrivait « shown
  from four different angles », « against a pale off-white background » : H3 dessinait le sujet
  deux fois. La consigne demande maintenant le sujet unique et chaque accessoire distinctif,
  jamais ses vues, poses ou fond, ni une taille (une planche ne donne aucune échelle) ;
  `stripSheetLayout` retire ce qui passe quand même.
- **Un raccord continu s'ouvre sur le clip précédent.** Un segment qui continue le clip précédent
  dans l'espace latent ouvre son texte sur ce raccord (`H3_CONTINUES`) : même lieu, même cadrage,
  même lumière.
- **Les accessoires écrits une fois, envoyés là où ils sont nommés.** Le découpage écrit aussi
  les objets, véhicules et animaux récurrents sans référence dans le champ partagé Sujets (sans
  référence, aussi les sujets eux-mêmes, avec leur taille, dans chaque segment). Un accessoire
  est une ligne `[egg, eggs] A giant white egg…` : elle va dans le `subject_definitions` des
  segments dont le texte le nomme (en entier ou par son dernier mot : « hover-scooter » par
  « scooter »), et de ceux-là seulement (`scopeSubjectDefs` ; une ligne sans
  `[noms]`, tapée par l'utilisateur ou non, va partout, telle qu'écrite). Un scénario est lu tel
  qu'écrit ; un appel à Gemma à l'import (`describeScreenplayProps`) écrit ses accessoires de la
  même façon quand il ne définit aucun sujet, sans toucher aux segments.
- **Un segment qui commence ailleurs est une coupe.** Le même appel dit, raccord par raccord, ce
  que montre la dernière image du segment précédent, ce que montre la première image du suivant,
  et si l'une peut être l'autre (une simple liste de numéros revenait différente à chaque appel).
  Un segment dont la première image n'a jamais été atteinte par le précédent devient une coupe (🎞, affichée, l'utilisateur peut la
  remettre en raccord) au lieu d'un raccord continu qui sautait ou coupait de lui-même. Un
  découpage le décide lui-même (`new_shot`).

**Banc sur le GB10** (`tools/qualify/anime_take/drift_bench.py`, même graine et même requête,
seul le prompt change ; coupe = score scdet au-dessus de 0,3) :

| Cas | Avant | Après |
|---|---|---|
| Descriptions de planche avec des mots de mise en page (3 planches × 3 essais) | 8 sur 9 | 0 sur 9 |
| Éclosion de l'œuf (job-28 → 36) : Riko par image, 9 images | 2 Riko dans 7 images, une coupe à 1,75 s | 1 Riko dans les 9, aucune coupe |
| Arrivée à la montagne (job-9 → 37) | coupes à 1,0 s et 7,25 s | coupe à 1,0 s seulement, un travelling avant continu |
| La griffe (job-13 → 38) | coupe à 1,42 s | pareil |
| Saut vers l'échelle (job-16 → 39) | coupe à 1,0 s | pareil |

La phrase de plan unique a supprimé la coupe à l'intérieur du clip ; la coupe juste après la
seconde de contexte est restée : le texte du segment commençait dans un autre cadrage ou un autre
lieu que la fin du clip précédent. C'est ce que vise la phrase de raccord (pas encore passée au
banc). La première version de la nouvelle consigne de vision a oublié le monocle du Baron, et le
monocle a quitté le clip après 2,5 s : la consigne nomme maintenant les accessoires distinctifs.
Le dirigeable est resté un bateau volant rouge et blanc : le banc refaisait des segments de
scénario qui ne le définissaient jamais.

**Rendu de contrôle, prise 1 refaite** (promaxgb10-95c7 sur la PR #60 810ae00, `ONLY=take1
anime_take.js`, même scénario et mêmes planches, 49 min pour 6 × 10 s + assemblage ; prise
`video-stitch/20261126-102011-job-b16f6d-7.mp4`, 59,92 s, −18,0 LUFS) : aucune coupe au-dessus
de 0,3 dans les six clips, ni aux raccords ni à l'intérieur (au plus 0,25) ; dans la prise, seule
la coupe prévue à 29,96 s, là où la prise de la veille en avait deux de plus (50,08 et 56,33 s) ;
aucun fondu fantôme ; aucun personnage en double sur 24 images ; le segment 6 est un seul
travelling avant continu. Restent : la troisième main pendant le salut de Riko (4,2 à 9 s),
malgré la ligne d'anatomie envoyée ; le scooter et l'œuf changent de design à la nouvelle scène
(le scénario ne définissait aucun accessoire : d'où l'appel à l'import ci-dessus) ; la taille
estimée par la vision était fausse (Riko « environ quatre ans », Kettle « un tout-petit ») et
Kettle paraissait plus grand que Riko au premier plan du segment 6 : le champ de taille est
retiré. Au raccord de 10 s, le décor saute de la rue au mur de la poste sans coupe : le texte du
segment 2 commence devant la poste, un lieu que le clip précédent n'avait pas atteint.

**Deuxième et troisième rendus de contrôle** (même commande). Sur 64ce08a (prise
`video-stitch/20261126-115117-job-75fbd6-7.mp4`), l'appel des accessoires n'a jamais atteint la
prise : la chaîne avait été lancée pendant qu'il tournait, et le rendu H3 a arrêté Gemma en
plein appel. La chaîne l'attend maintenant (d95540b) ; un essai à blanc (`DRY=1`, arrêt avant
la chaîne) a montré l'appel remplissant le champ Sujets par « a small round orange hover-scooter
with one headlight and stubby fins, and a giant white egg with big orange spots that is as tall
as `<Subject 1>` ». Sur 32f0435 (prise `video-stitch/20261126-144119-job-7cc67e-7.mp4`,
59,92 s, −18,1 LUFS, 50 min), avec cette définition dans les six prompts : l'œuf a gardé un seul
design sur la prise (il devenait beige à taches brunes à la nouvelle scène avant) ; le scooter
est resté orange et rond mais a encore pris trois formes ; Kettle est resté à la hauteur de Riko
ou en dessous, segment 6 compris ; aucun personnage en double ; la troisième main a disparu
(2,5 à 9 s, vérifié sur des agrandissements à 2,5, 4, 6 et 8 s), après être restée dans les deux
rendus précédents avec la même ligne d'anatomie. Nouveau : l'œuf apparaît aux segments 1 et 2,
avant que le postier ne l'apporte au segment 3 (un accessoire défini pour toute la prise apparaît
là où son texte ne l'a pas encore), et une coupe à 51,0 s, 1,1 s après le contexte du segment 6,
dont le texte commence devant la montagne là où le segment 5 finissait dans les dunes. Le saut de
10 s est resté. D'où les deux derniers points de la liste ci-dessus : un accessoire ne va que
là où son segment le nomme, et un segment qui commence ailleurs est une coupe.

**Vérification au-delà de l'animé** (promaxgb10-95c7, `control-tests/pr60-global.md`). Prise 1
refaite sur 445eb95 (`video-stitch/20261126-171251-job-d0835e-7.mp4`) : l'œuf seulement à partir
du postier, un seul design ; deux mains pendant le salut de Riko ; aucun double ; Kettle à la
hauteur de Riko ou en dessous ; la montagne en coupe prévue. La ligne du scooter n'avait atteint
aucun prompt (son nom était « hover-scooter » dans le champ, la recherche portait sur le nom
entier : un nom se reconnaît maintenant aussi par son dernier mot) et le scooter changeait de
design ; H3 a coupé de lui-même à 10,25 s, à un raccord que Gemma juge continu. Trois essais à
blanc sur 47a4866 ont donné les mêmes accessoires et les mêmes coupes à chaque fois, mais le
scooter prenait le bec du robot-théière dans les trois : la vérification ne voyait que des
marqueurs nus, elle reçoit maintenant la légende des sujets (04f1963, essai à blanc seulement).
Sur 47a4866, les chemins sans scénario : un plan-séquence réaliste de 30 s depuis un brief simple
(`closed_page_take.js`, `video-stitch/20261126-174013-job-1f77ee-4.mp4`) : aucune coupe, la pomme
seulement à partir du segment où elle la prend, deux mains, la tenue gardée sur 30 s ; des clips
seuls de 10 s par le formulaire (`single_clips.js`) : une cycliste en Text2Video qui salue (main
droite levée, gauche sur le guidon, pas de troisième main, aucune coupe), Vidéo à partir de
références sur la planche animée (une seule Riko, pas de collage) et sur une planche réaliste
multi-vues (une seule femme, fidèle à la planche, aucune vue collée). Chaque prompt portait les
deux gardes. Les clips seuls sortent faibles en son (−33,6 et −49 LUFS, contre −18 pour une prise
assemblée) : ce n'est pas une dérive, laissé pour plus tard.

## Plus de second décodage (2026-12-23)

`video-stitch` décodait de nouveau toute la prise alors que chaque segment avait déjà été décodé
pour son propre MP4 : 245 s pour une prise de 47 s rendue en 2 000 s environ. Le décodeur vidéo de
H3 a la mémoire courte : il travaille par blocs de 7 latents pris tous les 5, chacun donnant
17 images dont les 5 premières sont fondues avec le bloc précédent. Un segment continu est
maintenant décodé avec les 7 derniers latents du segment précédent à la place de ses 7 premiers,
qui ne font que les refaire : à partir de son deuxième bloc (image 17), ses images sont celles que
donne le décodage de la prise d'un seul tenant. La prise est coupée dans les MP4 des segments :
chaque segment sauf le dernier sans ses 5 dernières images, chaque segment continu sans ses 17
premières. Vérifié sur la classe du décodeur de FastVideo elle-même avec de petits poids
aléatoires, sur CPU : les mêmes pixels au bit près, avec et sans tuiles spatiales. Les segments
rendus avant ce changement sont encore décodés une fois de plus.

Ce qui change en dehors du temps : le clip d'un segment continu s'ouvre sur la fin du précédent au
lieu de sa version refaite, et le premier segment d'une prise, quand il vient de FastH3 V2 (texte
ou première image), garde les pixels du décodeur de V2 là où le décodeur NVFP4 d'OmniRef le
redessinait.

Rendu sur GB10 (promaxgb10-95c7, 2026-12-23, `tools/qualify/stitch_check/stitch_check.sh`) : un
segment de 5 s depuis un texte (V2) et deux qui le continuent, 1280×736, 328 images, assemblés des
deux façons.

| | Coupé dans les clips | Décodé d'un seul tenant |
|---|---|---|
| `video-stitch` | 3,3 s | 56,5 s |
| Écart entre images au raccord 1, après le segment V2 (images autour) | 6,09 (5,69) | 5,89 (5,76) |
| Écart au raccord 2 (images autour) | 4,60 (4,46) | 4,58 (4,48) |

Le plus grand écart à l'intérieur de la prise est de 10,0. Sur les images voisines de chaque raccord,
rien ne saute et les deux prises se ressemblent. Ce ne sont pas les mêmes fichiers : l'écart moyen est
de 2,0 sur 255 sur les segments continus, chaque prise étant passée par deux encodages avec perte à
elle (part non mesurée séparément), et de 2,8 sur le segment V2, dont le décodeur diffère. Écrire les
clips presque sans perte coûte moins de 1 s chacun ; ils pèsent 8 à 10 Mo pour 5 s. Jugé sur des images
fixes, pas en mouvement.
