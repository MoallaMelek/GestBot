# Script oral chronométré (25 min = 10 présentation + 7 démonstration + 8 questions)

La grille S6 exige que **chaque membre prenne la parole** et réponde à au moins une question. Les attributions ci-dessous (M1 à M4) sont à confirmer par le groupe. Les numéros de diapositive renvoient à `docs/soutenance/slides.pptx`.

## Présentation (10 min)

| Temps | Diapo | Orateur | Ce qu'il faut dire (idées, pas à lire) |
|---|---|---|---|
| 0:00–0:40 | 1 | M1 | Titre. « Commander un robot par gestes, avec une IA qui tourne **sur un Arduino Uno**. » Présenter le groupe. |
| 0:40–1:40 | 2 | M1 | Le besoin : commande sans contact, matériel bon marché. La problématique : *une carte de 2 Ko de RAM peut-elle décider seule, de façon fiable ?* |
| 1:40–2:30 | 3 | M1 | Les 5 objectifs chiffrés (O1–O5) et les deux règles de sûreté : seuil et 2 confirmations. |
| 2:30–3:30 | 4 | M2 | Architecture A/B : perception sur le PC ou le Pi, 42 octets en USB, **décision sur l'Uno**. Pourquoi ce partage : MediaPipe ne tient pas dans 2 Ko. |
| 3:30–4:30 | 5 | M2 | Données : trois natures séparées, découpage par personne. Le biais corrigé (conditions confondues) et HaGRID, 929 personnes réelles, avec la résolution vérifiée par un test d'invariance. |
| 4:30–5:30 | 6 | M3 | Modèles A/B/C. Règle de choix fixée à l'avance, d'où B (407 paramètres). Montrer la comparaison. |
| 5:30–6:30 | 7 | M3 | Quantification int8 en C pur, softmax par table, parité bit à bit Python ⇄ C ⇄ AVR (0 écart). |
| 6:30–7:15 | 8 | M3 | Budgets : 23 % de Flash (compilation réelle), 2,08 ms par inférence (simulée), pile de 110 o. |
| 7:15–8:15 | 9 | M4 | Résultats : synthétique contre réel public, **avec leur nature**. Ne jamais présenter le synthétique comme du réel. |
| 8:15–9:00 | 10 | M4 | O5 : d'où viennent les fausses commandes, ce qui a été réglé (graines de réglage ≠ de test) et le compromis avec le taux de réussite. |
| 9:00–9:40 | 11 | M4 | Vérification : 4 niveaux de simulation, CI verte sur Linux et Windows, cas limites testés. |
| 9:40–10:00 | 12 | M1 | Limites assumées (pas encore de données de nos participants, GAUCHE/DROITE sans validation réelle) et prochaines étapes. |

## Démonstration (7 min)

Suivre `docs/soutenance/demo.md`. Un membre manipule, un autre commente ; on échange à 3:30.

## Questions (8 min)

- Banque de questions : `docs/soutenance/questions_reponses.md` (35 questions).
- Règle : répondre en 3 temps (fait, preuve, limite). Par exemple : « 2,08 ms ; mesuré dans simavr, cycle par cycle ; pas encore mesuré sur la carte. »
- Si l'on ne sait pas : « Je ne sais pas, mais voici où c'est documenté : … ».

## Répétitions (à faire par le groupe)

| Date | Durée présentation | Durée démo | Remarques | Fait |
|---|---|---|---|---|
| à planifier | | | | ☐ |
| à planifier | | | | ☐ |
