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

> ⚠️ **Aucune donnée réelle n'a encore été collectée auprès des participants du projet.**
> Les essais synthétiques valident la chaîne complète ; le banc externe HaGRIDv2 évalue aussi
> cinq classes sur des données publiques réelles. Ces résultats ne remplacent pas la validation
> physique ni la collecte auprès des participants du projet. Voir [`IMPLEMENTATION_TRACKER.md`](IMPLEMENTATION_TRACKER.md)
> pour le statut exact de chaque exigence et [`reports/resultats.md`](reports/resultats.md) pour les
> résultats générés.

### Résultats clés (avec leur nature)

| Indicateur | Valeur | Nature | Source |
|---|---|---|---|
| Exactitude int8, 20 participants jamais vus | 94,2 % [93,4 ; 95,0] | SYNTHÉTIQUE | `reports/benchmark_v2/resultats_v2.md` |
| Exactitude int8, 929 personnes réelles (5 classes sur 7) | 83,2 % [81,7 ; 84,8] (modèle déployé) ; 98,1 % (candidat synthétique + HaGRID, non déployé) | PUBLIC RÉEL (HaGRIDv2) | idem |
| Flash / variables globales (Uno) | 7 432 o (23 %) / 319 o (15 %) | compilation `arduino-cli` réelle (CI) | job `arduino-compile` |
| Inférence | 2,08 ms | ATmega328P simulé (simavr) | `reports/firmware_budget.json` |
| Parité Python ⇄ C ⇄ AVR | 0 écart (805 + 200 exemples) | simulation | `reports/parity.json` |
| Fausses commandes / 10 min (O5 ≤ 2) | 9,8 (seuil 168) → 7,7 (seuil 210) : **non atteint** | simulation (cœur C, graines de test) | `reports/benchmark_v2/o5_tradeoff.json` |

Mesures sur la carte et sur les participants du projet : **à effectuer** (voir [checklist](docs/checklist_validation_physique.md)).

**Livrables** : [rapport (PDF)](docs/rapport/rapport_gestbot.pdf) · [rapport (DOCX éditable)](docs/rapport/rapport_gestbot.docx) ·
[support de soutenance (PPTX)](docs/soutenance/slides.pptx) · [cahier des charges](docs/cahier_des_charges.md) ·
[câblage et mise en service](docs/cablage_et_mise_en_service.md) · [Wokwi pas à pas](docs/wokwi_procedure_manuelle.md)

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

### Choisir la webcam

Le Studio liste les webcams branchées avec **leur vrai nom Windows** (menu *Détails techniques et
réglages → Réglages*, bouton *Actualiser* pour rechercher à nouveau). Au démarrage, il reprend la
caméra choisie la dernière fois ; à défaut, il prend une **webcam externe** branchée plutôt que la
caméra intégrée, puis l'index de `configs/gestbot.yaml`.

- Changer de caméra ne redémarre rien : l'ancienne est libérée, la nouvelle ouverte, le choix est
  mémorisé dans `data/local/studio_settings.json` (fichier local, non versionné).
- Une caméra est reconnue par son identifiant USB, pas par son index : débranchée puis rebranchée
  (même sur un autre port), elle est rouverte automatiquement. Pendant la coupure, l'image affiche
  un message clair (« introuvable », « débranchée ? », « déjà utilisée par une autre application ? »).
- Sous Windows, les noms viennent de DirectShow et la caméra est ouverte avec `cv2.CAP_DSHOW` : l'index
  affiché est donc exactement celui d'OpenCV. Vérifier une caméra en ligne de commande :
  `python -c "from gestbot.vision.cameras import list_cameras, probe; [print(probe(c)) for c in list_cameras()]"`
  (résolution, images par seconde, luminosité, image vivante).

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
[Données externes](docs/donnees_externes.md) · [Rapport et soutenance](docs/rapport_et_soutenance.md) ·
[Cahier des charges](docs/cahier_des_charges.md) · [Câblage A/B](docs/cablage_et_mise_en_service.md) ·
[Soutenance](docs/soutenance/) · [Organisation du groupe](docs/organisation_groupe.md) · [Contribuer](CONTRIBUTING.md) ·
[Audit final](docs/audit_final.md)

Reproduire le banc d'essai (Docker : `docker build -t gestbot-dev -f docker/Dockerfile.dev docker`) :
`python scripts/import_hagrid.py --ann-dir <annotations HaGRIDv2>` puis `python scripts/experiment_benchmark.py`,
`python scripts/o5_tradeoff.py`, `python scripts/report_benchmark.py`, `python scripts/build_docs.py`.

## Auteur

Melek Moalla — [github.com/MoallaMelek](https://github.com/MoallaMelek)
