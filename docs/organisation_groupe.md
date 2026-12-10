# Organisation du groupe — répartition proposée (à confirmer)

> **Statut : proposition.** Aucun rôle n'est attribué ici à une personne nommée.
>
> Les noms, les rôles réels et la part de travail de chaque membre doivent être remplis **par les membres eux-mêmes**. Ce document ne décrit aucune contribution passée qui n'aurait pas été déclarée.

## Membres

| Membre | Rôle principal confirmé | Rôle secondaire | Contributions réelles (commits, documents, mesures) |
|---|---|---|---|
| Melek Moalla | à confirmer | à confirmer | à compléter |
| Membre 2 | à confirmer | à confirmer | à compléter |
| Membre 3 | à confirmer | à confirmer | à compléter |
| Membre 4 | à confirmer | à confirmer | à compléter |

## Lots de travail restants (tous exigent une présence physique ou humaine)

| Lot | Contenu | Durée estimée | Livrable / preuve |
|---|---|---|---|
| L1 Câblage A | Montage Uno + 3 LED + résistances, vérifications électriques | 1 h | photo du montage, tableau §6 de `docs/cablage_et_mise_en_service.md` |
| L2 Téléversement et mesures carte | `gestbot firmware upload`, `gestbot measure inference --device serial` | 1 h | `reports/physique/inference_*.json` |
| L3 Collecte réelle | 10 participants consentants, 7 classes, protocole `docs/collecte.md` | 2 × 2 h | `data/raw/REAL/…` (non versionné) + manifeste |
| L4 Évaluation réelle O1 | `gestbot pipeline` sur données REAL, test sur 2 personnes jamais vues | 1 h | `reports/resultats.md` régénéré |
| L5 Essai 10 min O5 | `gestbot measure session --device serial --source webcam` | 3 × 15 min | `reports/physique/session_*.json` |
| L6 Configuration B | Raspberry Pi 4 (si disponible) : `docs/deploiement.md` | 2 h | journal `logs/` + latence mesurée |
| L7 Wokwi | `docs/wokwi_procedure_manuelle.md` | 15 min | capture + journal série |
| L8 Soutenance | Répétition minutée 10 + 7 + 8 min, questions | 2 × 1 h | grille de répétition remplie |

## Règle de traçabilité

Chaque lot terminé est noté dans `IMPLEMENTATION_TRACKER.md` avec la preuve (fichier, commit, photo) et le nom de la personne qui l'a réalisé.
