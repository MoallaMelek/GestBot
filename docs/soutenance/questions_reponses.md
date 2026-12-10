# Soutenance : questions probables et réponses

Toutes les valeurs citées proviennent de fichiers du dépôt, indiqués entre parenthèses.

- Les chiffres du banc d'essai v2 sont dans `reports/benchmark_v2/resultats_v2.md`.
- Les budgets embarqués sont dans `reports/firmware_budget.json`.

## A. Besoin, objectifs, choix

**1. Quel problème résolvez-vous ?**
Commander un robot (ici, trois LED qui figurent ses états) par sept gestes de la main, sans contact, avec une électronique très bon marché. La décision « quel geste ? » est prise **sur l'Arduino Uno**, par un réseau de neurones int8.

**2. Pourquoi mettre l'IA sur un Uno (2 Ko de RAM) plutôt que sur le PC ?**
- C'est l'objectif pédagogique du TinyML : montrer qu'un microcontrôleur à 2 € peut décider seul.
- Le PC ou le Pi ne fait que la perception (MediaPipe) et envoie 42 octets.
- L'Uno reste autonome pour la décision et la sécurité : il ignore les trames invalides et garde son état en cas de perte de liaison.

**3. Pourquoi ne pas faire MediaPipe sur l'Uno ?**
MediaPipe demande des centaines de Mo de mémoire et un CPU de l'ordre du GHz. L'Uno a 32 Ko de Flash et 2 Ko de RAM. Le partage est donc imposé par le matériel : perception lourde sur le PC ou le Pi, classification légère sur l'Uno.

**4. Quels sont vos objectifs mesurables ?**
- O1 : exactitude ≥ 90 % sur des personnes jamais vues.
- O2 : délai geste → LED ≤ 400 ms.
- O3 : Flash ≤ 80 % et RAM ≤ 75 %.
- O4 : six commandes correctes sur six.
- O5 : au plus deux fausses commandes en dix minutes.

Voir `docs/cahier_des_charges.md` §5.

**5. Lesquels sont atteints, et sur quelles données ?**
- O3 et O4 sont vérifiés (compilation réelle `arduino-cli` en CI, ATmega328P simulé, cœur C).
- O1, O2 et O5 sont vérifiés **en simulation et sur données synthétiques ou publiques**. Sur nos propres participants, ils restent à mesurer après la collecte.
- Nous ne présentons aucune exactitude synthétique comme une mesure sur des personnes réelles.

## B. Données

**6. D'où viennent vos données ?**
De trois sources, séparées par une colonne `source` :
- `SYNTHETIC` : générateur de squelettes 3D projetés ;
- `PUBLIC` : HaGRIDv2, des landmarks de personnes réelles ;
- `REAL` : la collecte du groupe, outillée mais pas encore réalisée.

**7. Pourquoi des données synthétiques ?**
Pour développer et tester toute la chaîne (entraînement, quantification, firmware, protocole) avant la collecte. Elles sont étiquetées partout et leurs scores sont présentés comme optimistes.

**8. Comment évitez-vous la fuite de données ?**
- Le découpage se fait **par personne** (7/1/2), vérifié par `assert_no_leakage`.
- Pour HaGRID, nous gardons le découpage officiel par `user_id`, avec un chevauchement contrôlé de 0 personne (`data/external/hagrid/summary.json`).

**9. Vous aviez un biais dans les conditions synthétiques. Lequel, et qu'avez-vous fait ?**
- Le biais : les conditions étaient tirées **par séance**. Avec deux séances par participant, « éclairage faible » se retrouvait confondu avec « fond uni ».
- La correction : le générateur v2 tire les conditions **par exemple**, selon un plan factoriel 2×2 éclairage × fond équilibré.
- Nous avons aussi élargi les morphologies et la proportion de gauchers (30 à 50 %).

**10. Comment avez-vous utilisé HaGRID ?**
- Mapping : palm/stop → MAIN_OUVERTE, fist → POING_FERME, peace → SIGNE_V, like → POUCE_LEVE ; 18 autres gestes → AUTRE, échantillonnés à parts égales.
- `point` est exclu : sa direction est inconnue, donc il n'est pas forcé vers GAUCHE ou DROITE.
- Au plus 3 exemples par personne et par classe.

**11. Que valide HaGRID, et que ne valide-t-il pas ?**
- Il valide la généralisation à **929 personnes réelles** pour 5 classes sur 7.
- Il **ne valide pas GAUCHE et DROITE**, absentes du jeu. Ce n'est donc pas une validation complète des sept classes.

**12. La résolution des images HaGRID n'est pas fournie : comment convertissez-vous les landmarks ?**
- Nous avons estimé le rapport hauteur/largeur **sans étiquette**, sur la seule validation. Un mauvais rapport étire les os selon leur orientation, donc nous cherchons celui qui rend la longueur des segments rigides indépendante de l'angle.
- L'hypothèse « portrait 1080×1920 » a été réfutée (corrélation 0,51), comme le paysage (0,39). Le rapport retenu est 0,9 (corrélation 0,10).

**13. Pourquoi la licence HaGRID compte-t-elle ?**
- Licence de type CC BY-SA : attribution et partage dans les mêmes conditions.
- Nous versionnons le script d'import et les résultats agrégés, pas les données dérivées (`data/external/` est ignoré par Git).

## C. Caractéristiques et modèles

**14. Quelles sont les entrées du modèle ?**
- 42 valeurs : les 21 points (x, y) dans un repère centré sur le poignet, orienté « droite de l'utilisateur ».
- Mise à l'échelle par la distance poignet → base du majeur, puis saturation à ±2,5.
- Quantification int8 avec une échelle de 2,5/127 ; le Pi envoie directement ces octets.

**15. Pourquoi ce repère ?**
Il rend la décision invariante à la position dans l'image, à la distance et à la caméra miroir. La calibration miroir garantit que GAUCHE est toujours la gauche de l'utilisateur.

**16. Quels modèles avez-vous comparés ?**
- A : régression logistique 42→7 (301 paramètres).
- B : MLP 42→8→7 (407 paramètres).
- C : MLP 42→16→8→7 (887 paramètres).

Ils ont été entraînés avec les mêmes augmentations et la même grille d'hyperparamètres, choisie sur la validation.

**17. Pourquoi avoir retenu B ?**
Règle fixée à l'avance : le modèle le plus simple à 1 point ou moins du meilleur macro-F1 int8 en validation, avec une perte de quantification ≤ 2 points. C est parfois légèrement meilleur, mais il double la Flash et le temps d'inférence pour un gain dans le bruit statistique.

**18. Comment gérez-vous les gestes qui ne sont aucun des six ?**
Par trois mécanismes :
- une classe AUTRE apprise (index levé, OK, rock, transitions…) ;
- un seuil de confiance ;
- deux confirmations consécutives.

AUTRE ne change jamais l'état des LED.

## D. Quantification et parité

**19. Comment quantifiez-vous ?**
- Quantification post-entraînement int8 symétrique par tenseur.
- Accumulateurs int32 et multiplicateurs entiers (mantisse + décalage).
- Softmax entier par table de correspondance.
- Aucun calcul flottant sur l'Uno.

**20. Combien perdez-vous à la quantification ?**
Quelques dixièmes de point au plus (voir « Δquant » dans `resultats_v2.md`). L'exigence ENF6 est ≤ 2 points.

**21. Comment prouvez-vous que l'Arduino calcule la même chose que Python ?**
Nous avons trois niveaux de parité :
- Python int8 ⇄ cœur C : 805 exemples, 0 écart de logits (`reports/parity.json`) ;
- Python ⇄ ATmega328P simulé (simavr, firmware complet) : 200 exemples, 0 écart de classe, 0 écart de score (`reports/firmware_budget.json`) ;
- vecteurs de test embarqués dans le firmware.

## E. Firmware, protocole, budgets

**22. Que contient le firmware ?**
- Un parseur de trames, la vérification CRC-8 et l'inférence int8.
- La décision : seuil + 2 confirmations.
- La commande des LED D9, D10 et D11, la télémétrie et les temporisations.
- Aucune allocation dynamique.

**23. Décrivez votre protocole série.**
- Trames binaires à 115 200 bauds : octet de début, version, type, numéro de séquence, longueur, charge utile, CRC-8.
- Les trames invalides et les délais dépassés (50 ms entre octets) sont rejetés et comptés.
- Voir `docs/protocole_serie.md`.

**24. Quelles sont vos marges mémoire ?**
- Compilation réelle `arduino-cli` (CI) : Flash 7 432 o (23 %) et variables globales 319 o (15 %).
- Pile mesurée dans simavr : 110 o.
- Les budgets sont : Flash ≤ 25 600 o et RAM ≤ 1 536 o.

**25. Combien de temps dure une inférence ?**
- 2,08 ms sur l'ATmega328P simulé cycle par cycle à 16 MHz, pour un budget de 20 ms.
- Sur la carte réelle : à mesurer avec `gestbot measure inference --device serial`.

**26. Que se passe-t-il si le câble USB est débranché ?**
- L'Uno détecte la perte de liaison, conserve l'état des LED, remet la confirmation à zéro et émet un événement.
- Côté PC, `ArduinoLink` se reconnecte (testé : `test_disconnect_and_reconnect`).

## F. Vérification

**27. Quels niveaux de simulation avez-vous ?**
- Python bit-exact (`PyArduino`).
- Software-in-the-Loop : le vrai cœur C, compilé en bibliothèque.
- simavr : le binaire AVR complet, cycle par cycle.
- Wokwi : le circuit et le moniteur série. Scénario prêt, exécution manuelle documentée.

**28. Quels cas limites avez-vous testés ?**
Gestes rapides, transitions ambiguës, AUTRE tenu, absence de main, trames corrompues, délais dépassés, redémarrage de l'Arduino, perte et reprise de liaison, main gauche, main trop petite ou partiellement hors image.

**29. Comment savez-vous que tout marche sur un autre PC ?**
La CI GitHub exécute la suite de tests sous Linux et Windows, le pipeline complet en mode rapide et la compilation `arduino-cli` pour l'Uno. Tous ces jobs sont verts.

## G. O5 et flux continu

**30. Comment mesurez-vous les fausses commandes ?**
- Un scénario continu de 10 minutes alterne gestes valides, gestes AUTRE, transitions et absences de main. Les trames passent par le vrai cœur C du firmware.
- Une fausse commande est un changement de LED qui ne correspond pas au geste tenu.
- La réalité reste à mesurer : `gestbot measure session --device serial --source webcam`.

**31. Comment avez-vous évité de « tricher » sur O5 ?**
- Les règles et seuils sont choisis sur des graines de réglage (101–105) ; les résultats sont rapportés sur des graines de test différentes (201–210).
- Une règle n'est admissible que si le taux de commandes atteintes reste à 2 points ou moins de la référence et si la latence p95 reste ≤ 400 ms. On ne réduit pas les fausses commandes en rendant le robot sourd.

**32. D'où viennent les fausses commandes restantes ?**
Surtout des transitions entre deux gestes et de gestes AUTRE proches d'une classe valide (quatre doigts ≈ main ouverte, index bas…). Ce sont des erreurs stables à haute confiance : un seuil seul ne suffit donc pas.

## H. Limites et suite

**33. Quelle est la principale limite ?**
L'absence de données de nos propres participants : O1 et O5 réels ne sont pas mesurés. Tout l'outillage est prêt (collecte, pipeline en une commande, mesures carte).

**34. Si vous aviez un mois de plus ?**
- Collecte réelle à 10 personnes et ré-entraînement.
- Ajout de gestes GAUCHE/DROITE réels.
- Mesure physique de la latence et des fausses commandes.
- Puis passage d'un robot réel (moteurs) à la place des LED, en gardant le même protocole.

**35. Qu'avez-vous appris ?**
- Qu'une exactitude élevée sur des données synthétiques ne prouve pas la généralisation.
- Qu'un découpage par personne, des seeds de test séparées et la parité bit à bit valent plus qu'un gros modèle.
- Que la contrainte matérielle (2 Ko de RAM) oriente toute l'architecture.
