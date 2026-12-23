# Leçons reprises d'AI Content Studio 1.4

Chaque règle ci-dessous vient d'un échec réel en 1.4 (époque ComfyUI + Ollama), validé par un rendu
GPU. Les numéros entre crochets renvoient à l'entrée d'origine de `docs/LESSONS.md` dans le
[dépôt 1.4](https://github.com/yoyo-sama/dellaicontent), qui raconte l'histoire complète. Les
règles qui ne portaient que sur la plomberie des graphes ComfyUI ont été retirées ; restent celles
qui concernent les modèles, les prompts et le produit, qui ne changent pas avec le moteur
d'exécution.

Version anglaise (de référence) : [../LESSONS.md](../LESSONS.md).

## 1. Vérification

1. **Un job réussi ne prouve rien.** La 1.4 a livré plusieurs pipelines qui rendaient du bruit ou
   le mauvais modèle avec un statut `success` (poids renommés, mauvais encodeur, LLM câblé comme
   encodeur de texte). Chaque moteur est validé par un vrai rendu réduit dont on *regarde* les
   images et écoute l'audio. Une entrée du catalogue reste `"qualified": false` tant que ce n'est
   pas fait sur le matériel cible. [#14]
2. **Regarder les bords du cadre, les dégradés du ciel et la saturation**, pas seulement « est-ce
   la bonne scène » : un modèle distillé sous-échantillonné garde la composition et casse d'abord
   la couleur (LoRA turbo H3 à 4 étapes : aplats clippés, dominante cyan, bande arc-en-ciel en bas
   du r2v). [#12]
3. **Inspecter au moins une image de part et d'autre du milieu** d'un clip première/dernière
   image, sinon une coupe franche au milieu passe inaperçue. Les transitions se jugent à durée
   nominale. [#13]
4. **Avant d'accuser un changement d'interface, rejouer le même job par l'ancien chemin** et
   comparer les erreurs : cela sépare les problèmes de packaging des régressions de code. [#14]

## 2. Règles produit (conservées telles quelles)

5. **Rien ne part en rendu sans un clic.** Ajouter un sujet, éditer un champ, choisir un moteur ou
   une langue ne soumet aucun job. Le backend ne crée un job que si un client le poste.
6. **Le prompt de l'utilisateur part verbatim.** Dès qu'un prompt est montré et modifié, c'est ce
   texte qui part au modèle : jamais de recompilation par-dessus, jamais de retour silencieux à la
   version compilée.
7. **Le verbatim porte sur les mots de l'utilisateur, pas sur les invariants du graphe.** Le bloc
   d'ancrage des références d'une keyframe est ré-apposé sur tous les chemins, y compris un prompt
   tapé à la main ; sans lui, le modèle d'édition colle les planches en collage. [#31]
8. **Le brief n'appartient qu'à l'utilisateur.** Les exemples sont des placeholders, jamais des
   valeurs ; un brief vide ne lance rien.
9. **Ne jamais demander au LLM de décrire un sujet absent du brief :** il en invente un, et par
   défaut c'est un humain. Un nouvel emplacement de sujet démarre vide. [#25]

## 3. Prompter le LLM (Gemma 4)

10. **Amputer, puis recomposer.** Ce qui ne doit pas changer (blocs d'ancrage, squelettes de
    planche, structure des champs H3) est retiré avant d'envoyer le texte au LLM et remis par le
    code ensuite. Une consigne de ne pas y toucher ne suffit pas. [#21, #29]
11. **Les jetons ne survivent pas au LLM.** `<Subject N>` revient abîmé : le remplacer par un mot
    nu (`SUBJECTREF1`) avant l'appel, le restituer après, ne réparer que la sortie du LLM, et
    écarter une sortie qui a perdu ou inventé un jeton. [#26, #36]
12. **Un substitut doit être explicitement autorisé par la consigne qui le reçoit**, sinon le
    modèle le range dans la « syntaxe interdite » et le supprime. [#35]
13. **Une consigne qui ne dit pas « enrichis » fait recopier ou raccourcir.** [#36]
14. **Les détails de fin de phrase se perdent** (mouvements de caméra après un « ; »). Les remettre
    par le code à partir d'une table fermée, pas par une consigne plus forte. [#37]
15. **Une consigne par modèle, routée en un seul endroit, prouvée par ce que le modèle a
    réellement reçu** (test d'empreinte), jamais par la lecture du code de routage. [#34]
16. **Le JSON de Gemma peut contenir des objets là où on attend des chaînes :** toujours
    normaliser. Le modèle ajoute aussi du remplissage (« ultra-detailed, 8k ») : le retirer après
    l'appel. [Application]
17. **Sonder la capacité de vision au premier usage** plutôt que la supposer ; une description
    d'image qui échoue devient une chaîne vide et ne bloque jamais un rendu. [Grammaire H3]

## 4. Krea 2

18. **Le prompt négatif n'est jamais encodé.** Krea 2 tourne à cfg 1 avec un négatif mis à zéro :
    toute contrainte doit être formulée positivement dans le prompt. [#16]
19. **Sa propre consigne d'enrichissement** (sujet → style → lumière → optique → composition →
    couleur → matière → atmosphère, 40 à 100 mots, aucun négatif).

## 5. Qwen Image Edit (2509 et 2.1)

20. **Aucun vocabulaire « storyboard / keyframe / planche »** dans un prompt d'édition : le modèle
    dessine une planche annotée. Dire positivement « une seule image de film plein cadre ». [#7]
21. **En 2509, l'image 1 fixe le latent de départ, l'image 2 n'est que du conditioning.** La
    planche du sujet doit être l'image 1 ; le décor va dans les entrées suivantes. La 2.1 a des
    références symétriques. La 2.0 ne garde que la 2.1 (2509 retiré le 2026-10-29) ;
    diffusers calcule par défaut la taille d'une retouche d'après la *dernière* image, le moteur
    la calcule donc depuis l'image 1 (IMAGE-ENGINES.md). [#10]
22. **Nommer le décor en toutes lettres**, deux fois (phrase de rôle et après l'action) : une image
    de référence qui ne nourrit que le conditioning ne suffit pas à cfg 1. [#28]
23. **Les angles de caméra forts sont ignorés** (plongée zénithale, contre-plongée extrême) :
    l'édition garde la pose de la référence. Gros plans et plans larges fonctionnent. [#8]
24. **Deux sujets par plan au maximum**, quel que soit le moteur : au-delà, les sujets se
    dupliquent ou le décor se perd. À deux sujets, nommer chacun selon sa nature et exiger un
    exemplaire entier et visible. [#17, #32]
25. **Le gabarit de planche suit la nature du sujet** (humain ou autre) ; un gabarit humain
    transforme un lion en bipède costumé. [#17]

## 6. MiniMax H3 / FastH3

26. **La longueur suit la grille 17n+5 à 24 i/s**, pas la durée demandée (1 s → 39 images,
    1,625 s). Largeur et hauteur sont arrondies au multiple de 32 inférieur. Modulo à la Python
    en portant la formule. En 2.0, FastVideo limite aussi H3 à 5–15 s : un cut plus court est
    refusé, pas allongé en silence (H3.md). [#11, #20]
27. **La grammaire de prompt structurée est obligatoire** (6 champs Ref2VA). `<Picture N>` est
    l'entrée physique (à partir de 1), `<Subject N>` l'identité logique, liées une fois dans
    `subject_definitions` ; la prose n'emploie que `<Subject N>`. Plafond dur de 7 000 caractères,
    rogné uniquement dans `detailed_description`. [#19]
28. **I2VA/FL2VA demandent une phrase d'alignement temporel** dont le repère de fin est la durée
    *réellement rendue*. [#20]
29. **Les checkpoints FL2VA et Ref2VA sont deux modèles différents**, non interchangeables.
30. **FastH3 OmniRef (validé sur GB10 le 2026-10-28) :** 8 étapes, guidance 1, shift vidéo 12,
    shift audio 3, attention creuse VSA obligatoire, deux passes (≈0,3 Mpx, 0,6 Mpx en 2.0 depuis le n°63, puis upscale latent à
    ≈0,9 Mpx et 3 étapes de raffinement à denoise 0,4), `ref_image_size = max`. Identité 0,838 en
    1280×736, 5 s, 260 s. Pas de LoRA d'accélération (déjà distillé). Les LoRA de style
    s'appliquent en branche exacte ; fusionner une LoRA dans un checkpoint quantifié en détruit
    l'essentiel.
31. **Un prompt de cut n'est jamais un mouvement de caméra seul :** l'ancrer sur scène + sujet +
    décor, sinon la vidéo dérive vers un contenu sans rapport. [#9]
32. **La continuité exacte entre segments passe par la dernière image réutilisée telle quelle** ;
    la faire repasser par une édition d'image crée une coupure visible. [#22]

## 7. Plateforme

33. **Le GB10 a une mémoire unifiée :** la « VRAM libre » exclut le cache de pages récupérable.
    Mesurer la mémoire système disponible quand la VRAM totale ≈ la RAM totale.
34. **Un conteneur qui écrit dans un dépôt monté tourne avec l'UID du propriétaire**, jamais en
    root. [#33]
35. **Un modèle n'est référencé qu'après avoir vérifié sa présence sur disque** ; les fichiers
    sont renommés ou déplacés d'une version à l'autre. [#14]
36. **Brider et conserver les compilations JIT de FlashInfer.** Le premier job H3 en NVFP4 compile
    le `fp4_gemm_cutlass_sm120` de FlashInfer au moment du rendu. Sans `MAX_JOBS`, environ 22
    processus nvcc tournaient en parallèle (~130 Go) : le GB10 a manqué de mémoire et aucun clip
    n'est sorti. Avec `MAX_JOBS=4`, la compilation prend 2 min 50 et laisse plus de 91 Go
    disponibles. Le cache doit vivre sur le volume de données
    (`FLASHINFER_WORKSPACE_BASE=/data/cache`) ; sinon chaque nouveau conteneur recompile. L'image
    règle les deux. (GB10, 2026-10-30)
37. **Pas de torch.compile sur le VAE H3 dans un serveur qui dure.** La recette V2 de FastVideo
    compile les tuiles du VAE en mode `reduce-overhead` (graphes CUDA). L'état des graphes CUDA est
    propre à chaque thread, et FastVideo lance chaque requête dans un nouveau thread. Le deuxième
    job sur le même générateur échouait donc au bout de 6 s (`assert torch._C._is_key_in_tls`
    dans `cudagraph_trees.py`). Sans compilation, trois jobs d'affilée passent, et le premier job
    ne paie plus 3 min 30 de compilation. Un test unitaire ne peut pas le voir : seul un deuxième
    vrai job sur le GPU le montre. (GB10, 2026-10-30)
38. **Dimensionner les références image H3 comme ComfyUI, pas comme FastVideo.** FastVideo agrandit
    chaque référence image à 2048 px de petit côté et garde les références image denses dans son
    attention creuse : le r2v avec deux planches 1920×1088 prenait 680 s, 2,6 fois ComfyUI. Le
    `ref_image_size` « max » de ComfyUI ne fait que réduire à ce côté : environ 247 s, sans perte
    visible. Envoyer des références plus petites n'y change rien, FastVideo les ré-agrandit.
    (GB10, 2026-10-30)
42. **Ne jamais laisser projeter en mémoire un fichier de poids sur le GB10.** Projeté, Krea 2
    chargeait en 253 s ; lu d'un bloc, 82 s, alors que son disque lit à 4,3 Go/s. Lire d'abord le
    dossier dans le cache disque n'a rien changé (236 s) : c'est la projection qui coûte, pas le
    disque. Le `disable_mmap` de diffusers ne touche que ses propres modèles, donc
    `common.from_pretrained` charge lui-même les encodeurs de texte transformers avec le leur, et
    l'itérateur de poids de FastVideo reçoit un lecteur de fichier entier (`h3_runtime.WholeFile`)
    à la place de `safe_open` : FastH3 OmniRef se charge alors en 147 s au lieu d'environ 285 s.
    (GB10, 2026-11-05) Chaque chargeur qui ouvre son propre fichier demande le même soin : l'export
    NVFP4 compacté de H3 a son propre chargeur, encore projeté, qui lisait 11,9 Go en 68 s, près de la
    moitié d'un chargement H3 ; il reçoit maintenant un lecteur par plages
    (`h3_runtime.RangeFile`) pour ce seul appel. (GB10, 2026-11-08)
43. **Pas de FP8 torchao sur le GB10 ; torch.compile seulement là où il est rentable.** Des poids
    et activations dynamiques FP8 (échelles par ligne) prenaient 1 800 s par étape de Krea 2 au
    lieu de 5,7. `torch.compile` du transformer, en mode par défaut, a fait gagner 22 % par étape
    sur Qwen Image 2.1 en 1920×1088 (16 s par image) pour environ 15 s de compilation au premier
    rendu de chaque taille dans un processus : gardé jusqu'au passage de Qwen à 4 étapes (n°46),
    où il ne ferait gagner qu'environ 1 s par image. Sur Krea 2, il faisait gagner 12 % (6 s par
    image de 8 étapes) pour environ 33 s par nouvelle taille ou nombre d'images : écarté. (GB10,
    2026-11-05)
44. **Les upscalers de NVIDIA ne tournent pas sur le GB10.** DLSS 5 demande les buffers qu'un
    moteur de jeu produit à chaque image, et Windows (Streamline, D3D12/Vulkan) ; ses ponts
    ComfyUI chargent les DLL NGX Windows, au mieux sous Wine en Linux x86-64 ; le RTX Video SDK
    est réservé à Windows et `nvidia-vfx` n'a pas de roue ARM64. L'agrandissement passe par un
    réseau ouvert exécuté en PyTorch (SPAN par spandrel,
    [IMAGE-ENGINES.md](IMAGE-ENGINES.md#résolution-2)). (2026-11-06)
45. **Un `docker compose` lancé depuis un conteneur doit voir le projet à son chemin sur l'hôte.**
    Compose résout `./data` par rapport au dossier du projet et transmet le chemin absolu au démon
    de l'hôte : lancé depuis `/repo`, il monterait un `/repo/data` vide de l'hôte et
    retéléchargerait tous les modèles. Le service updater relie le dossier de l'hôte (sa propre
    étiquette `com.docker.compose.project.working_dir`) à `/repo` et reprend nom de projet et
    fichiers compose de ses étiquettes ; compose garde le lien tel quel. Son git tourne sous
    l'identité du propriétaire du dépôt, jamais en root (leçon de la 1.4).
    [GALLERY.md](GALLERY.md#docker-docker-compose) (2026-11-07)
46. **Qwen Image 2.1 tourne avec un transformer distillé, 4 étapes au lieu de 25.**
    lightx2v/Qwen-Image-2.1-Lightning-v2-RL remplace le transformer de Qwen (encodeur de texte,
    VAE et processeur inchangés) : 2,9 à 3,6 fois plus rapide sur les cinq cas de qualification
    Qwen, trois seeds chacun, avec l'identité des deux sujets des planches gardée dans chaque image
    de plan. Ses 4 sigmas sont déjà décalés : le planificateur du dépôt de base (décalage
    exponentiel dynamique, terminal 0,02) les décalerait une seconde fois, donc un simple
    `FlowMatchEulerDiscreteScheduler(shift=1)` le remplace. Le fichier est en FP32 (28,5 Go),
    chargé en BF16 (14 Go) en 26 à 41 s. Contreparties : plus de contraste et de saturation, des
    structures parasites en texte vers image (2 seeds sur 3) ; la dérive de « garder le reste »
    sur une retouche qui demande des rochers absents de l'image venait de la consigne (la base
    dérivait aussi, 3/3). Le Turbo officiel de Qwen à 8 étapes n'allait que 2 fois plus vite,
    plus sombre et plus terne. `tools/qualify/qwen_fast_bench.sh` (promaxgb10-95c7, 2026-11-07)
47. **Un état gardé pendant un appel lent ne doit pas être réécrit en entier.** Les jobs vivent en
    mémoire et une page redemande après un redémarrage les jobs qu'elle attendait : des
    identifiants repartant à `job-1` pouvaient lui donner un autre job, ils portent donc un
    préfixe propre à chaque démarrage (`job-<6 hex>-<n>`). Un tour de l'assistant garde sa
    conversation pendant toute la réponse de Gemma, alors que le navigateur signale le rendu
    d'une carte : réécrite en entier, la conversation remettait la carte « en cours » sans ses
    sorties. Les cartes portent l'heure de leur dernier changement, l'enregistrement du tour garde
    l'état plus récent du disque, et le signalement d'une carte se fait en une seule lecture,
    modification et écriture sous verrou. (2026-11-08)
48. **Attendre une file vide ne suffit pas avant un redémarrage.** L'updater Docker regardait la
    file toutes les 10 s, puis recréait le conteneur : un clic entre les deux était accepté, puis
    tué. Il met désormais la file en attente (nouveaux jobs refusés en 503 avec un message,
    attente renouvelée à chaque contrôle et qui tombe d'elle-même) de l'attente jusqu'au
    redémarrage, et compte les téléchargements de modèles comme du travail. (2026-11-08)
49. **Épingler ce qui a été qualifié, et mesurer la mémoire avant de se fier à un budget.** Seul
    MOSS épinglait son commit Hugging Face et la plupart des dépendances Python de l'image étaient
    des intervalles ouverts, alors que la mise à jour intégrée reconstruit l'image : une nouvelle
    installation ou une reconstruction pouvait faire tourner d'autres poids ou un autre
    transformers que ceux qualifiés. Chaque modèle qualifié épingle désormais le commit relevé
    dans les marqueurs `.complete` de promaxgb10-95c7, et `docker/constraints.txt` reprend les
    versions exactes du `pip freeze` de cette image. Mesuré là-bas le même jour (121,6 Gio) : un
    `h3-r2v` en deux passes (5 s, deux références) avec Gemma chargé a fait passer MemAvailable de
    95,4 à 10,9 Gio et envoyé 5,6 Go en swap, sans OOM ; `h3-t2v` gardait 19,4 Gio. Gemma (17 Go)
    est désormais arrêté avant chaque rendu r2v. Mesuré aussi : H3 se charge en 161 à 180 s ;
    Krea 2 libère H3 pour se charger (71 s) ; l'Upscale ×2 d'un clip de 124 images prend 22 s,
    dont 80 % dans le réseau (NVENC est présent mais l'encodage n'est pas le goulot) ;
    llama-server b11982+ n'a plus `--no-mmap` (`-lm`), et un cache KV quantifié n'économisait
    rien au repos. (2026-11-08)
50. **Le prompt d'un segment enchaîné ne porte aucune ambiance par défaut.** Le Relay de la 1.4
    construisait chaque segment comme un pseudo-plan à caméra et lumière fixes : chaque segment
    finissait par une phrase « golden hour » et « steady framing with subtle natural movement »
    quoi que dise son texte, et chacun inventait ses propres sons. L'ambiance d'un plan-séquence
    est désormais écrite une seule fois (cadrage, lumière, ambiance sonore, musique : par
    l'utilisateur, ou par Gemma là où le champ est vide) et ajoutée à chaque segment ; un champ
    vide n'ajoute rien. Une musique repart toujours à chaque raccord, puisque chaque segment rend
    son propre son, et l'ambiance de deux segments rendus séparément sortait à 7 dB d'écart :
    l'assemblage d'un Relay ou d'une séquence ramène désormais chaque segment au niveau médian
    (`smooth_audio`). Un vrai fondu enchaîné est impossible sans décaler le son par rapport à
    l'image, puisqu'un clip n'a pas de son au-delà de sa fin. Le champ commun ne porte que le cadrage : un mouvement de caméra commun
    (« tracking qui suit le sujet ») à côté de celui du segment (« slow push-in ») faisait sauter
    le cadrage du deuxième segment au premier rendu sur le GB10. L'action d'un segment doit aussi
    rester dans ce que montre son image de départ : « s'arrête près d'un muret », sans muret dans
    l'image, faisait pousser à H3 des formes fondues et des taches flottantes sur tout le fond ;
    refait depuis la même image et le même seed avec « s'arrête sur l'allée de gravier », le
    jardin tenait 10 s. Le découpage de Gemma le demande. (2026-11-14)
51. **Un plan-séquence rend ses cartes, et une planche de référence n'est jamais une première
    image.** Sur le GB10, un plan-séquence « 5 × 10 s » a rendu trois clips puis s'est arrêté,
    sans erreur : la ligne du plan était calculée à partir de la durée totale et du maximum par
    segment, mais la chaîne rend les cartes de segment, et changer la durée totale n'en ajoutait
    aucune (le plan-séquence ouvert depuis une image avait une carte, deux autres avaient été
    ajoutées à la main). Les cartes sont désormais le plan : une nouvelle durée totale ou un
    nouveau maximum ajoute les cartes manquantes (vides, la chaîne attend donc qu'elles soient
    écrites), retire les cartes vides en trop, jamais une carte écrite ou rendue, et la durée
    totale est la somme des cartes ; la ligne du plan décrit les cartes. Dans le même rendu,
    l'image de départ était une planche de personnage (quatre vues en pied et cinq gros plans) :
    un plan-séquence part de sa première image telle quelle, H3 a donc animé toute la planche, sa
    dernière image montrait trois copies de la femme côte à côte, et les segments suivants sont
    repartis de là. La vision de Gemma dit désormais si l'image de départ est une planche
    (`START_IMAGE_SYSTEM`, qui décrit aussi une seule instance du sujet) ; une planche donne un
    premier segment qui part d'une image de plan Qwen Image 2.1 composée à partir d'elle, dans le
    style de la planche, au format choisi sur la carte, et la carte bascule entre « l'image telle
    quelle » et « un plan composé à partir de la planche » (sans rien lancer). Un plan-séquence
    n'enchaîne que sur la dernière image : un personnage qui sort du champ ne peut donc pas
    revenir identique, le segment suivant part d'une image vide et H3 n'a que le texte pour le
    redessiner. Une coupe qui recomposait une image de plan puis passait en i2v ne tenait pas
    non plus le visage (il dérivait pendant un travelling avant), et les coupes du Relay
    recomposaient sur l'image précédente, ce qui faisait traverser la dérive. Sur le GB10, la
    meilleure coupe a été H3 Ref2VA sur la planche du personnage plus une image du lieu : le
    visage est resté celui de la planche pendant tout le clip, et la lumière et le jardin
    raccordaient avec le segment précédent. Les coupes du Relay sont désormais en Ref2VA sur les
    planches des sujets et le décor (sa planche, ou l'image de transition du segment précédent).
    Les segments continus ne voient toujours que leur image de départ, et c'est là que la dérive
    naît. Deux rendus de suite ont écarté les correctifs évidents : le Ref2VA à qui l'on donne la
    dernière image dérivée « à 0,00 seconde » plus la planche n'a pas prolongé le plan (le Ref2VA
    prend toute image comme une référence, jamais comme première image : le plan a été recomposé,
    écart moyen de 60 par canal contre 6 pour un vrai raccord), et l'image dérivée l'a emporté sur
    la planche (les cheveux violets sont restés). L'image de décor d'une coupe ne doit donc montrer
    personne : la seule image d'un sujet est sa planche. Le même segment sans la LoRA de style a
    gardé la poitrine plus forte que sur la planche : c'est un biais de H3, pas de la LoRA.
    (2026-11-15) La solution a été de donner à un segment continu son image de départ ET la
    planche : FastVideo refuse ce mélange, mais les deux pipelines conditionnent par les mêmes
    lignes d'image et ne diffèrent que par leur temps (le FL2VA place son image à l'image 0 de la
    cible, le Ref2VA donne à chaque référence une case avant la cible), et les deux transformers
    ont les mêmes poids à leur tête de sortie près. Patché pour placer l'image de départ à
    l'image 0 dans une disposition Ref2VA, le checkpoint OmniRef a raccordé au clip précédent
    (écart de 6 à 9) et le personnage est revenu vers sa planche sur trois segments enchaînés,
    une seule femme et une seule tenue du début à la fin, là où la chaîne i2v avait fait pousser
    une deuxième femme et changé ses vêtements. Le checkpoint V2, à qui l'on donnait la planche
    de la même façon, a dessiné une deuxième femme : il n'a jamais appris à lire une planche. Une
    image du lieu en deuxième référence a tenu le jardin mais l'a emporté sur une image de départ
    en plan serré (le plan a sauté au cadrage de l'image du lieu) : un segment continu ne prend
    donc que la planche décor. Le son du Ref2VA sort 10 à 20 dB sous celui de l'i2v dès sa
    première passe, avec ou sans image de départ : l'assemblage remonte une prise trop faible.
    (2026-11-16) Par l'interface, sur cinq segments, OmniRef a encore lâché son image de départ
    une fois sur trois segments continus (première image à 60 de l'image, contre 5 à 7 pour un
    vrai raccord) : la carte mesure l'écart entre l'image de départ et la première image du clip
    et affiche « raccord cassé, régénère » ; rien ne se relance tout seul. (2026-11-16) La
    devinette planche ou photo et le plan Qwen composé à partir d'une planche ont ensuite été
    retirés : le formulaire du plan-séquence demande la première image et les références dans
    deux champs, chaque référence avec son rôle, si bien que l'utilisateur dit ce qu'est une
    image et qu'une planche va dans les références (docs/fr/LONG-VIDEO.md § Première image et
    références). (2026-11-20)
52. **Un plan-séquence continue ses latents, il ne repart pas d'une image.** Toutes les façons
    de faire partir un segment d'une image ont cassé quelque part : une image de départ en
    Ref2VA a été lâchée 7 fois sur 11, les images clés prévues par Qwen ont manqué leur valeur de
    plan environ une fois sur 5 et une image clé différente de son texte faisait balancer ou
    couper H3. Reprendre les 7 derniers latents vidéo du clip précédent (22 images) comme lignes
    de condition au temps des premières images de la cible, avec les planches en références, a
    tenu le mouvement, l'identité, le décor et la lumière ; décodé à part, chaque clip
    redémarrait le VAE causal sans historique et le raccord sautait (écart 15,2), recollé en
    latents et décodé d'un seul tenant il était à 7,3, comme à l'intérieur d'un clip. Reprendre
    aussi les latents du son l'éteignait clip après clip (-32 à -59 LUFS) : seule la vidéo est
    reprise, et le son propre à chaque clip est porté à -18 LUFS. Sur 47 s, l'identité a mieux
    tenu que la chaîne i2v, en moins de temps (33 min contre 50 min pour 50 s).
    docs/fr/LONG-VIDEO.md. (2026-11-20)
53. **Une coupe vers une nouvelle scène n'emporte rien du lieu précédent, et l'ambiance commune ne
    garde que ce que toutes les scènes partagent.** Dans une histoire en trois scènes (rue, train,
    plage), une coupe qui prenait la dernière image du segment précédent comme lieu gardait ce
    lieu : la ville se voyait par la fenêtre du train, un clocher sur la plage. Une lumière
    commune « de l'aube à l'heure dorée » et un son de ville, de train et de vagues faisaient
    marcher le segment 1 jusqu'à la mer à lui seul. Une coupe que le découpage de Gemma marque
    comme nouvelle scène ne prend plus que les références des sujets et nomme son propre lieu, sa
    lumière et ses sons ; une coupe manuelle garde l'image précédente (un autre angle sur le même
    lieu). Le découpage reprend aussi chaque changement d'apparence que fait le scénario (pieds
    nus) : omis, H3 gardait les bottines de la planche. Prié de ne garder que ce que toutes les
    scènes partagent, Gemma écrivait encore une lumière et des sons couvrant tous les lieux :
    avec de nouvelles scènes, le code laisse plutôt ces deux champs communs vides.
    docs/fr/LONG-VIDEO.md. (2026-11-21)
54. **Les références partent telles quelles vers Ref2VA ; une étape de validation ne vaut que ce
    qu'elle rattrape.** La référence vers vidéo de la 1.4 faisait écrire, générer et valider une
    planche du sujet et une planche du décor avant la vidéo, puis les envoyait comme deux ancres
    fixes plus 7 images en plus. H3 OmniRef lit ses références directement (la vision de Gemma
    décrit chacune, depuis la PR #11), et la carte de l'assistant rendait déjà à partir d'elles en
    un clic. Le pipeline du Studio fait maintenant de même : une liste avec un rôle par élément
    (9 images, 3 vidéos, 3 sons), un job, et une planche seulement quand l'utilisateur en demande
    une (un clic, sans validation). docs/fr/FRONTEND.md. (2026-11-21)

55. **Une mise en page structurée dans un argument d'outil n'est pas fiable avec Gemma ; la prose
    l'est.** Prié d'écrire le scénario d'un plan-séquence au format H3 dans l'argument de la carte
    `long_take`, Gemma 26B-A4B a collé les champs, mis les segments sous `lighting:`, omis
    `detailed_description:` et nommé les sujets par leur id de référence (C2#1). Le Studio ne
    pouvait pas le lire, et la carte ne portait pas de durée : le plan-séquence s'ouvrait sur 10 s,
    un segment, et rien n'était rendu (test de contrôle sur le GB10, 2026-11-21). La carte prend
    maintenant l'histoire en prose, un paragraphe par scène, et une durée `total` ; son ouverture
    découpe la prose par le même appel à Gemma que « ✨ Découper le scénario », qui a donné des
    coupes nettes aux tests narratifs. Le format reste pour les fichiers qu'importe l'utilisateur.
    (2026-11-21)

56. **Un indicateur à côté de l'élément vaut mieux qu'une liste de numéros à part, et la règle du
    visage ne souffre pas d'exception.** Le découpage de Gemma listait les segments qui ouvrent
    un nouveau plan dans un tableau `cuts` séparé : sur les trois scènes du pêcheur, il n'a listé
    que le segment 2, si bien que la maison au crépuscule a été enchaînée en continu et que H3 a
    coupé de lui-même 1 s plus tard ; sur la prise du café, un segment continu a sauté vers une
    autre place. Chaque segment est maintenant `{"new_shot", "text"}`, et le scénario d'une carte,
    un paragraphe par scène, donne au découpage le nombre de scènes (un segment par scène :
    chacun après le premier est un nouveau plan, par le code). La règle de cadrage permettait « un
    plan serré des pieds, des mains ou d'un objet quand le scénario le demande » : Gemma a lu
    « pose son sac » et « une tasse à la main » comme une demande, et le visage est sorti du cadre
    la moitié de la prise. La caméra ne peut plus s'approcher que du visage, visible dès le
    premier instant. (2026-11-21)

57. **Un plan-séquence à plusieurs scènes n'envoie aucune référence de décor.** Casting a fait
    quatre planches pour l'histoire du pêcheur (lui, la barque, le port, la maison) ; chaque
    segment les recevait toutes, et le prompt Ref2VA ancre le personnage dans le premier décor
    (« <Subject 1> is in <Subject 3> », la maison) : en mer, une maison sur un ponton avec le mur
    du port derrière, le pêcheur en double, et 9 min par segment au lieu de 5. Avec des scènes
    découpées, les segments ne prennent plus que les personnages et les objets ; chaque lieu est
    dans le texte de sa scène. Un plan-séquence en un seul lieu garde son décor. La règle a besoin
    du rôle de chaque référence : quand la carte de Gemma ne donne pas de `kinds`, une planche
    garde le rôle de la carte qui l'a faite (une planche de décor est un décor) ; sinon chaque
    image devenait un personnage et les décors repartaient. Et quand la carte ne nomme aucune
    référence (Gemma a une fois omis les quatre planches qu'il venait de faire, et la prise a
    oublié le pêcheur), elle prend les planches de la conversation faites avant elle, les sujets
    d'abord. Quatre rendus, quatre trous différents dans la carte de Gemma : ce que l'application
    peut remplir, elle le remplit. (2026-11-21)

58. **Une image de départ se tient, elle ne se montre pas une fois.** Une seule ligne d'image
    au temps de l'image 0 de la cible en Ref2VA était lâchée dans 7 clips sur 11 (1 ou 2 images,
    puis une coupe) ; la queue de 22 images de la continuation latente, au temps des 7 premières
    images latentes de la cible, ne l'a jamais été. La première image d'un plan-séquence avec
    références est maintenant cette queue faite de l'image tenue immobile (environ 0,9 s), et le
    segment 1 voit les planches : en i2v il ne voyait que l'image, et la prise gardait la
    personne de l'image plutôt que celle de la planche. Sur le GB10 la terrasse a tenu 0,92 s, sans
    coupe, et la femme était celle de sa planche dès sa première apparition (C4). Et un segment
    qui envoie moins de références que le découpage n'en a numéroté doit renuméroter ses
    `<Subject N>` : les planches de lieu retirées restaient citées sans image (A6). (2026-11-22)
59. **Une chaîne demandée en un clic tourne sur le serveur, pas dans la page.** Un plan-séquence de
    5 × 10 s prend environ une heure ; la page qui soumettait ses segments un par un s'est arrêtée
    après le segment 1 quand l'ordinateur s'est mis en veille, et rien ne l'a dit. Le clic met
    maintenant tous les jobs en file d'un coup, chaque job nommant la sortie à venir du précédent ;
    la page ne fait que suivre. Et un champ de formulaire ne ramène jamais une valeur dans les
    limites sans le dire : une demande de 30 s a envoyé 15 s pendant des semaines. Refuser, ou
    faire ce qui est demandé autrement (au-delà de 15 s, un plan-séquence). (2026-11-24) Le rendu
    de contrôle (page fermée) a tenu, et a montré ce qu'une durée doit compter : une continuation
    latente refait 22 images que l'assemblage retire, si bien qu'un plan de 30 s a donné 28,5 s
    quand la page annonçait 30,4 s. Une durée montrée à l'utilisateur est celle qu'aura le fichier.
    (2026-11-25)
60. **Ce qui doit tenir dans chaque clip est écrit par le code dans chaque prompt H3, pas laissé
    au brief.** Une vidéo de 3 minutes (trois plans-séquences de 60 s, 2026-11-26) a dessiné un
    personnage deux fois, laissé une troisième main sur le guidon pendant que la conductrice
    saluait, fait grandir un petit robot jusqu'à la taille d'une jeune fille, et coupé ou fondu
    à l'intérieur de clips prévus comme un seul plan. Rien de cela n'était dans le brief, et une
    correction dans un seul pipeline aurait laissé les autres dériver. `capH3Prompt`, par où
    passe tout prompt H3 (texte, image ou références vers vidéo, plan-séquence, Canvas,
    assistant), termine maintenant retention_analysis par une ligne d'anatomie et d'échelle
    (chaque personnage une seule fois, son propre nombre de têtes, bras, mains et jambes, les
    tailles relatives gardées) et detailed_description par une phrase de plan unique (omise quand
    un clip sert de référence de mouvement de caméra, qui apporte ses propres coupes) ; en prose
    simple, les deux terminent le texte. Elles sont écrites une seule fois et rendues à
    l'identique (`stripH3Guards`), hors de la place que prend le rognage. Et la description d'une
    planche doit décrire son sujet une seule fois : la vision de Gemma écrivait « shown in four
    poses, against a pale background », et H3 dessinait le sujet deux fois dans une scène
    chargée. La consigne de vision interdit maintenant vues, poses et fond et demande chaque
    accessoire distinctif (une première version oubliait le monocle du Baron), et
    `stripSheetLayout` retire ce qui passe quand même : sur le GB10, des mots de mise en page dans
    0 description sur 9 (8 sur 9 avant). Elle ne demande pas de taille : une planche dessinée seule
    ne donne aucune échelle, et l'estimation était fausse (une fille de 12 ans « d'environ quatre
    ans », un petit robot « de la taille d'un tout-petit », presque sa hauteur). Un accessoire
    récurrent sans référence (un œuf, un scooter, un dirigeable) est écrit une fois dans le champ
    partagé Sujets, par le découpage ou, pour un scénario qui ne définit aucun sujet, par un appel
    à Gemma à l'import, sinon son design change d'un plan à l'autre ; la chaîne attend cet appel
    (lancée entre-temps, le rendu H3 arrêtait Gemma en plein appel et la prise partait sans
    accessoires). Écrit une fois, l'œuf a gardé un seul design sur la prise, mais un accessoire
    défini pour toute la prise apparaissait aussi là où son texte ne l'avait pas encore : il ne va
    plus qu'aux segments qui le nomment (lignes `[noms]`). La troisième main
    est restée sur deux rendus avec la ligne d'anatomie envoyée et a disparu au troisième : la
    ligne aide, elle ne garantit pas. Et un segment dont le texte commence ailleurs que là où finit
    le clip précédent donne un saut ou une coupe au raccord, quoi que disent les gardes : un tel
    segment devient une coupe prévue. (2026-11-26)
61. **Un segment envoie les planches des personnages qu'il nomme, pas toutes celles du
    plan-séquence.** Un défilé de 40 s (2026-11-27, quatre planches de mannequins, deux
    mannequins par segment qui se croisent sur l'estrade) envoyait les quatre planches à chaque
    segment : H3 faisait sortir les mannequins que le texte laissait en coulisses, jusqu'à trois
    sur l'estrade en même temps, et une fois une inconnue. H3 met dans le plan toute planche de
    personnage qu'il reçoit. Un segment qui nomme des personnages par `<Subject N>` n'envoie
    plus que leurs planches, renumérotées (`segmentRefs`, puis `refTokens`) ; objets et lieu
    partent toujours, car un découpage les laisse souvent sans numéro (la raquette de « elle
    joue au tennis ») ; un segment qui ne nomme aucun personnage les envoie toutes. Le même
    plan-séquence a appris deux choses sur le texte : un changement d'identité demandé à une
    jonction latente (la mannequin suivante qui arrive dans la première seconde d'un segment
    continu) se résout en transformant la personne à l'image en celle demandée, donc une
    jonction doit tomber là où la même personne reste à l'image, le croisement au milieu d'un
    segment ; et un plan large en pied donne des visages de quelques pixels dans le premier
    passage Ref2VA à 0,3 MP, que H3 invente : plans moyens pour les visages.
62. **Dans un plan-séquence à plusieurs personnages, les champs communs ne disent rien de qui est
    à l'image, et chaque segment dit qui et à quelle distance.** La sixième version du défilé
    (2026-11-27) est la première à suivre son scénario de bout en bout, après cinq qui ne le
    suivaient pas. Chaque champ commun aux segments (cadrage, lumière, fidélité) entre dans le
    prompt de chaque segment : « while two models cross » dans le cadrage et « never more than
    two models » dans la fidélité ont fait dessiner à H3 deux clones de la seule mannequin dont
    un segment avait la planche. Les champs communs ne donnent plus que la place de la caméra,
    la lumière et la fidélité ; chaque segment écrit qui est à l'image (« la seule femme sur
    l'estrade ») et son cadrage moment par moment (de la tête à la taille pendant la pose, de la
    tête aux genoux en marche, la caméra reculant devant elle, toute l'estrade seulement pendant
    un croisement), ce qui a aussi donné des visages grands et nets. Les jonctions tombent là où
    une seule personne reste à l'image sans changer ; entrées et croisements se font dans un
    segment. Une planche contact toutes les 2 s cachait transformations et clones : une prise se
    juge sur des images toutes les 0,25 s autour de chaque jonction.
63. **La première passe Ref2VA tourne à 0,6 Mpx, pas aux 0,3 Mpx du workflow.** Le cadrage seul
    ne sauvait pas les visages : en plan en pied ils ne faisaient que quelques dizaines de pixels
    dans la première passe en 736×416, et les 3 étapes d'affinage à denoise 0,4 ne peuvent pas
    redessiner ce que la passe 1 a inventé. Banc sur la même seed et les mêmes planches (segment 1
    du défilé, promaxgb10-95c7, 2026-11-27) : 0,3 Mpx 294 s, visages déformés ; 0,45 Mpx 380 s,
    encore déformés ; 0,6 Mpx (1056×608) 390 s, visages entiers et reconnaissables ; 0,9 Mpx
    523 s, pas mieux que 0,6 et un clone dessiné. La taille finale reste 1280×736 ;
    `pass1_megapixels` (par l'API seulement) garde le banc possible. Deux prises de contrôle du
    défilé entier (4 × 10 s, deux seeds) ont confirmé des visages cohérents dès 50 px, en marche
    comprise, pour +45 à 57 % de temps (un segment qui continue, avec sa traîne de 22 images,
    coûte environ +90 % en passe 1) ; des visages de 30 à 40 px en plan très large restent
    déformés, donc le scénario garde les visages grands. Une prise a eu trois fondus dans un
    segment, l'autre aucun : la seed, pas la taille de la première passe.
64. **Mettre FastVideo à jour sur un banc de vrais rendus passés, version contre version.** Rejouer
    les jobs `h3-r2v` du propriétaire sur la version du 2026-10-27 et sur celle du 2026-12-22 a donné
    les mêmes octets en 20 % de temps en moins, ce qu'aucune lecture du journal des changements ne
    pouvait promettre. Trois pièges en route : FastVideo passe maintenant `short_edge=` au calcul de
    taille des références que nous remplaçons, donc chaque r2v aurait échoué ; la pré-version 2.10 du
    torch de NVIDIA n'a pas un module que le 2.10.0 public possède, donc la vérification des imports
    sur la roue PyPI passait et le premier banc non (vérifier dans l'image, avant d'arrêter le
    studio) ; et le cache AdaLN lit les poids en contournant une LoRA posée dessus, il est donc coupé
    avec une pile. L'attention FP4 sur les références gagne encore 6 à 16 % mais change l'image, et un
    pêcheur sur deux a gagné une capuche : une option, désactivée par défaut. (promaxgb10-95c7,
    2026-12-23)
65. **Lire jusqu'où un décodeur regarde en arrière avant de décoder de nouveau.** Le n°52 attribuait le
    raccord des clips décodés séparément à un VAE causal sans historique ; la prise était donc
    décodée en entier une seconde fois, environ 10 % de son temps de rendu. Le décodeur de FastVideo
    lit des blocs de 7 latents, chacun fondu sur 5 images avec le précédent, et rien plus loin : les
    7 derniers latents du clip précédent, mis à la place de ceux qui les refont, sont tout
    l'historique dont un clip continu a besoin. Il fallait ensuite que les MP4 des clips soient assez
    bons pour y couper la prise : FastVideo les écrit pour la vitesse (ultrafast, crf 23).
    docs/fr/LONG-VIDEO.md § Plus de second décodage. (2026-12-23)

## 8. Front end (pour le portage de l'étape 4)

39. Le texte de l'interface est traduit (FR/EN/ES/DE, tutoiement) ; toute chaîne posée par le code
    passe par la fonction de traduction à l'écriture et de nouveau au changement de langue.
40. Une garde sur un état possiblement nul se choisit pour le résultat qu'elle donne quand l'état
    est absent, pas pour sa symétrie apparente. [#18]
41. Une capture headless avec budget de temps virtuel peut figer une image antérieure au DOM
    final : confirmer par un dump du DOM. [#15]
