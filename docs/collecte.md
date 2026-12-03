# Guide et protocole de collecte

## Objectif (cahier des charges §6)

10 participants × 7 classes × 40 exemples = **2 800 exemples réels**, sur **au moins 2 séances** par
participant et dans des conditions variées. État à tout moment : `gestbot data status`
(ou onglet « Data Collection » du Studio).

## Avant de commencer

1. Calibrer le sens horizontal une fois par poste : `gestbot calibrate` (pointer l'index vers **sa**
   droite 3 s). Le résultat est écrit dans `configs/gestbot.yaml` (`camera.mirrored`).
2. Attribuer un pseudonyme `P01`…`P10` (jamais de nom). Tenir la correspondance nom ↔ pseudonyme hors
   du dépôt. Recueillir l'accord oral/écrit du participant : seules des coordonnées de points sont
   enregistrées, aucune image.
3. Répartition par participant (prévue d'avance) : 7 participants entraînement, 1 validation, 2 test —
   le tirage est fait automatiquement et par personne (`configs/gestbot.yaml → split`).

## Déroulé d'une séance

```bash
gestbot collect --participant P03 --session s1
```

- Mode **guidé** (par défaut) : le geste demandé s'affiche ; l'application passe automatiquement à la
  classe la moins avancée, par blocs de 5 répétitions.
- **ESPACE** capture ; **A** active la capture automatique (main stable + pose différente).
- Entre deux captures : relâcher la main, la reposer, changer légèrement l'angle ou la distance.
  L'application refuse une capture trop rapprochée (< 0,35 s) ou trop semblable (distance < 0,08).
- **U** annule la dernière capture, **X** vide la classe courante, **Q** quitte (tout est déjà
  sauvegardé, la séance reprend là où elle s'est arrêtée).
- Conditions (à mettre à jour quand elles changent) : **D** distance, **L** éclairage, **B** fond,
  **H** main utilisée, **W** gants.
- **E** exporte un zip du participant et lance le contrôle qualité.

## Plan de variation recommandé (par participant)

| Séance | Distance | Éclairage | Fond | Mains |
|---|---|---|---|---|
| s1 | moyenne puis proche | bon | uni | main dominante |
| s2 (autre jour) | moyenne puis loin | faible | chargé | main non dominante sur ~30 % |
| option | variable | variable | variable | avec gants (cas d'usage atelier) |

## Classe AUTRE : à soigner particulièrement

Elle protège contre les fausses commandes (O5). Varier : index levé vers le haut, index vers la
caméra, trois/quatre doigts, OK, rock, téléphone, pouce baissé, main à moitié fermée, main de profil,
**transitions** entre deux gestes valides, gestes en mouvement, main partiellement visible.

## Après la séance

```bash
gestbot data validate --sources REAL     # schéma, labels, doublons, coordonnées, équilibre
gestbot data version --sources REAL      # version immuable + manifeste (data/manifests/)
```

## Protocole expérimental (rapport)

- Variable mesurée : exactitude sur 2 personnes jamais vues (O1), par condition (≥ 85 %).
- Contrôles : découpage par personne, aucune donnée de test utilisée pour choisir modèle/seuil,
  augmentation appliquée uniquement à l'entraînement, graine fixée, manifeste de dataset versionné.
- Essai continu de 10 minutes (O5) : script de gestes affiché à l'opérateur, journal JSONL
  (`logs/`), comptage des commandes appliquées hors consigne.
