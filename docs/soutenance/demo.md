# Scénario de démonstration (7 minutes) et cas limites à montrer

## Préparation, la veille (checklist)

- [ ] `git pull`, puis `pip install -e ".[studio,dev]"` et `pytest -q`, qui doit être vert.
- [ ] Uno câblé selon `docs/cablage_et_mise_en_service.md` §5, firmware téléversé (`gestbot firmware upload --port COMx`).
- [ ] `gestbot ports` reconnaît l'Uno ; `gestbot measure inference --device serial` a été lancé une fois (résultat conservé dans `reports/physique/`).
- [ ] Webcam testée sous l'éclairage de la salle : `gestbot studio --source webcam`, onglet Diagnostic.
- [ ] **Plan B sans matériel** :
  - `gestbot studio` (landmarks synthétiques + cœur C) ;
  - vidéo de secours `docs/images/studio_demo.gif` ;
  - trace simavr `reports/simulations/simavr_trace.png`.
- [ ] Ordinateur sur secteur, notifications coupées, zoom de l'écran à 125 %.

## Déroulé (7 min)

| Temps | Action | Ce que le jury doit voir | Phrase clé |
|---|---|---|---|
| 0:00–0:45 | Montrer le montage : Uno, 3 LED, câble USB. Lancer `gestbot studio --source webcam --device serial`. | Studio « En direct », statut « Arduino connecté », `model_id` affiché | « La décision va être prise par cette carte à 2 €, pas par le PC. » |
| 0:45–2:30 | Faire les **6 gestes** l'un après l'autre (main ouverte, poing, gauche, droite, V, pouce). | Les LED changent ; le Studio affiche la classe, la confiance et le temps d'inférence **renvoyés par l'Uno** | « Chaque commande attend 2 images identiques au-dessus du seuil. » |
| 2:30–3:30 | **Cas limite 1 : AUTRE.** Index levé, OK, rock, quatre doigts. | Classe AUTRE, LED **inchangées** | « Un geste inconnu ne déclenche rien. » |
| 3:30–4:15 | **Cas limite 2 : transitions rapides.** Passer vite de GAUCHE à DROITE et revenir. | Pas de clignotement parasite | « Une image isolée ne suffit pas. » |
| 4:15–4:45 | **Cas limite 3 : retirer la main.** | « Pas de main », LED conservées | « Absence de main ≠ commande. » |
| 4:45–5:30 | **Cas limite 4 : débrancher l'USB**, attendre 2 s, rebrancher. | Événement `LINK_TIMEOUT`, LED conservées, reconnexion automatique dans le Studio | « Le firmware est sûr en cas de panne de liaison. » |
| 5:30–6:15 | **Cas limite 5 : main gauche**, puis à 1,5 m de la caméra. | Mêmes commandes | « Repère centré sur l'utilisateur, invariant à la distance. » |
| 6:15–7:00 | Onglet Diagnostic : temps d'inférence de la carte, trames invalides = 0. Montrer `reports/simulations/simavr_trace.png`. | Chiffres de la carte réelle | « Ce que vous voyez est identique, bit à bit, à ce qu'on a validé en simulation. » |

## Si quelque chose échoue

| Panne | Réaction (≤ 20 s) |
|---|---|
| Webcam non détectée | `gestbot studio` (source synthétique). Le même cœur C décide. |
| Uno non détecté | `gestbot ports`, puis changer de port USB. Sinon `--device virtual` et le dire honnêtement. |
| Mauvaise reconnaissance en salle | Se rapprocher (0,5–1 m), main à plat face caméra, fond uni. Expliquer que le modèle n'a pas encore été entraîné sur nos participants réels. |

## Ce qu'il ne faut pas dire

- « 95 % de précision » sans préciser *synthétique*.
- « Testé sur Wokwi » tant que la procédure `docs/wokwi_procedure_manuelle.md` n'a pas été faite.
- « Latence mesurée » tant que `gestbot measure session` n'a pas été lancé sur la carte.
