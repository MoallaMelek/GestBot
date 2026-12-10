# Diagnostic

| Symptôme | Cause probable | Vérification / correction |
|---|---|---|
| Aucune LED ne s'allume jamais | LED à l'envers, mauvaise broche, pas de GND | patte longue côté résistance ; D9/D10/D11 ; tester `!v1` puis `!t2` `!t2` dans le moniteur série (115200, fin de ligne LF) |
| Le Pi affiche « pas de réponse STATUS » | firmware absent, mauvais port, mauvais débit | `arduino-cli board list` ; re-téléverser ; débit 115200 |
| « incompatibilité : firmware modèle 0x… » | firmware d'un ancien modèle | `gestbot firmware upload --port …` |
| LED qui s'éteignent quand le Pi redémarre | auto-reset de l'Uno | condensateur 10 µF RESET–GND (`docs/materiel.md`) |
| GAUCHE et DROITE inversés | sens miroir mal calibré | `gestbot calibrate` ; vérifier `camera.mirrored` |
| Beaucoup de « confiance < seuil » | éclairage/distance hors données d'entraînement | Studio → onglet Live : scores ; collecter cette condition ; ajuster le seuil (curseur) pour tester |
| Fausses commandes pendant les transitions | AUTRE trop pauvre | collecter des transitions en AUTRE ; ré-entraîner |
| Événements BAD_CRC fréquents | câble USB, parasite | changer de câble/port USB ; Diagnostics → rx_bad |
| LINK_TIMEOUT | flux interrompu (Pi saturé, réseau) | `journalctl -u gestbot-pi` ; FPS dans le journal |
| `gestbot pc` ne se connecte pas | IP, pare-feu, Pi arrêté | `ping gestbot.local` ; port 5600 ouvert |
| « modèle MediaPipe absent » | modèle non téléchargé | `gestbot download-model` |
| Simulateur : « compilateur C introuvable » | pas de gcc | voir `docs/installation.md` |

Outils :
- **Studio → Diagnostics** : composants, version du protocole, modèle attendu vs carte, trames OK/rejetées, événements.
- **Journaux** : `logs/*.jsonl` ; résumé : `gestbot monitor logs/<fichier>.jsonl`
  (images/s, classes, commandes appliquées par 10 min, latences p50/p95, inférence max).
- **Moniteur série** (sans Pi) : `!v1`, `!s` état, `!d` démonstration complète.

## Webcam introuvable, noire ou mauvaise caméra

1. Studio → *Détails techniques et réglages* → *Réglages* : choisir la webcam dans la liste (noms
   Windows réels), *Actualiser* après un branchement.
2. Message « déjà utilisée par une autre application » : fermer Teams, Zoom, l'application Caméra
   Windows ou un autre Studio, puis la reconnexion se fait seule (toutes les 2 s).
3. Contrôle hors Studio : `python -c "from gestbot.vision.cameras import list_cameras, probe; [print(probe(c)) for c in list_cameras()]"`
   — `ok: True`, `fps` ≥ 15, `landscape: True` et `live: True` attendus.
4. Pour oublier le choix mémorisé : supprimer `data/local/studio_settings.json`.
