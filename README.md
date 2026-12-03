# GestBot — commande de trois LED par gestes de la main (TinyML int8 sur Arduino Uno)

Projet TinyMLOps — module Robotique et IA, 4e année ingénierie IA, ESPRIT.

La webcam du PC filme la main ; le Raspberry Pi 4 extrait 21 points de repère (MediaPipe) et les
transforme en 42 valeurs normalisées ; l'**Arduino Uno classe le geste en int8** et pilote trois LED.

| Geste | Rouge (gauche) | Jaune (centre) | Verte (droite) |
|---|:-:|:-:|:-:|
| MAIN_OUVERTE | ● | ● | ● |
| POING_FERME | ○ | ○ | ○ |
| GAUCHE (index vers la gauche de l'utilisateur) | ● | ○ | ○ |
| DROITE | ○ | ○ | ● |
| SIGNE_V | ○ | ● | ○ |
| POUCE_LEVE | ● | ○ | ● |
| AUTRE / pas de main | inchangé | inchangé | inchangé |

<p align="center"><img src="docs/images/studio_demo.gif" alt="GestBot Studio en action : main suivie, carte Arduino et lampes qui s'allument" width="900"></p>

Une commande n'est appliquée qu'après **deux prédictions consécutives identiques** au-dessus d'un
seuil de confiance réglé sur la validation. Les LED démarrent éteintes.

## État du projet

> ⚠️ **Aucune donnée réelle n'a encore été collectée.** Les modèles et rapports actuels sont
> produits sur des données **synthétiques** clairement marquées : ils valident la chaîne complète,
> pas la performance sur de vraies personnes. Voir [`IMPLEMENTATION_TRACKER.md`](IMPLEMENTATION_TRACKER.md)
> pour le statut exact de chaque exigence et [`reports/resultats.md`](reports/resultats.md) pour les
> résultats générés.

## Démarrage rapide

```bash
pip install -e ".[vision,train,studio,dev]"
gestbot download-model            # modèle MediaPipe
pytest -q                         # tests
python -m gestbot studio --source webcam   # démo : ta webcam + modèle int8 dans l'Arduino virtuel + LED virtuelles
# onglet « Apprendre ma main » : 7 gestes × 5 s, entraînement en quelques secondes (sans TensorFlow)
# sans compilateur C (Windows), l'Arduino virtuel bascule sur une copie Python bit-exacte du firmware
```

## GestBot Studio

Interface locale (`python -m gestbot studio --source webcam`, puis http://127.0.0.1:8050) qui montre
toute la chaîne en direct : la main suivie, la décision prise par le firmware, les trois lampes,
et une phrase qui dit pourquoi les lampes changent… ou pas.

| En direct | Apprendre ma main |
|---|---|
| ![En direct](docs/images/studio_live.png) | ![Apprendre ma main](docs/images/studio_apprendre.png) |
| Squelette de la main, carte Arduino animée, la page prend la couleur des lampes, défi des six combinaisons. | 7 gestes × 5 s devant la caméra, entraînement en quelques secondes, modèle chargé à chaud dans l'Arduino virtuel. |

| Modèles | Diagnostic |
|---|---|
| ![Modèles](docs/images/studio_modeles.png) | ![Diagnostic](docs/images/studio_diagnostic.png) |
| Les trois modèles imposés, budgets mémoire et temps de l'Uno, figures d'évaluation. | État de la caméra, de l'Arduino (réel ou virtuel), compatibilité du modèle, journal. |

> Les captures utilisent la **main de démonstration générée par ordinateur** (source synthétique) ;
> les chiffres affichés valident la chaîne logicielle, pas une performance sur de vraies mains.

## Commandes principales

| Étape | Commande |
|---|---|
| Pipeline complet (données → … → simulation → rapport) | `gestbot pipeline` (`--quick` pour la CI) |
| Collecte | `gestbot collect --participant P01 --session s1` · `gestbot data status` |
| Calibration miroir | `gestbot calibrate` |
| Validation / version des données | `gestbot data validate` · `gestbot data version --sources REAL` |
| Entraînement / sélection + int8 + export C | `gestbot train` · `gestbot select` |
| Parité C ⇄ Python | `gestbot parity` |
| Budgets embarqués (avr-gcc + simavr) | `gestbot firmware budget` |
| Essai continu 10 min (simulation) | `gestbot sim scenario` |
| Compilation / téléversement (carte requise) | `gestbot firmware compile` · `gestbot firmware upload --port COM3` |
| Raspberry Pi | `gestbot pi --port /dev/ttyACM0` (ou `--virtual`) |
| PC | `gestbot pc --host <ip_du_pi>` |
| Interface | `gestbot studio [--source webcam] [--device serial --port COM3]` |
| Journaux | `gestbot monitor logs/<fichier>.jsonl` |

## Documentation

[Exigences](docs/exigences.md) · [Architecture](docs/architecture.md) · [Installation](docs/installation.md) ·
[Collecte et protocole](docs/collecte.md) · [Modèles](docs/modeles.md) ·
[Quantification](docs/quantification.md) · [Protocole série](docs/protocole_serie.md) ·
[Simulation](docs/simulation.md) · [Matériel et câblage](docs/materiel.md) ·
[Déploiement](docs/deploiement.md) · [Diagnostic](docs/diagnostic.md) ·
[Checklist de validation physique](docs/checklist_validation_physique.md) ·
[Données externes](docs/donnees_externes.md) · [Rapport et soutenance](docs/rapport_et_soutenance.md)

## Auteur

Melek Moalla — [github.com/MoallaMelek](https://github.com/MoallaMelek)
