# Checklist de validation physique (à la réception du matériel)

Reporter chaque mesure dans le tableau « Budgets TinyML » du cahier des charges (colonne « Mesuré »).
Tant qu'une ligne n'est pas cochée, la valeur correspondante reste une **hypothèse**.

## Montage
- [ ] LED rouge D9, jaune D10, verte D11, chacune avec 220 Ω, cathodes au GND
- [ ] `gestbot firmware compile` : noter Flash ______ o (≤ 25 600) et RAM globale ______ o
- [ ] `gestbot firmware upload --port …` réussi
- [ ] Au démarrage, les trois LED sont éteintes

## Firmware seul (moniteur série 115200, fin de ligne LF)
- [ ] `!v1` puis `!d` : les six états s'affichent dans l'ordre attendu (O4 : 6/6)
- [ ] `!t6` `!t6` (AUTRE) : LED inchangées
- [ ] `!n` (pas de main) : LED inchangées
- [ ] Temps d'inférence affiché `us=` : ______ µs (≤ 20 000) — **mesure micros() sur la carte**

## Chaîne complète PC → Pi → Arduino
- [ ] `gestbot calibrate` fait sur le PC de démo (`camera.mirrored` = ____ )
- [ ] Le Pi se connecte à l'Uno (STATUS reçu, modèle compatible)
- [ ] Les six gestes allument les bonnes LED, deux mains, deux personnes
- [ ] Latence geste → LED (aperçu PC, p50/p95) : ______ / ______ ms (≤ 400)
- [ ] Débrancher/rebrancher l'USB : reconnexion automatique, LED conservées (avec condensateur)
- [ ] Couper le Wi-Fi 5 s : LINK_TIMEOUT, LED conservées, reprise ensuite

## Performance (après collecte réelle et ré-entraînement)
- [ ] `gestbot pipeline` sur données REAL : exactitude test ______ % (≥ 90 %, O1)
- [ ] Par condition (main, distance, éclairage, fond) : toutes ≥ 85 % ?
- [ ] Écart float32 → int8 : ______ pts (≤ 2)
- [ ] Parité C/Python sur ≥ 200 exemples : OK
- [ ] Essai continu de 10 minutes (script de gestes, transitions, AUTRE, sans main) :
      fausses actions ______ (≤ 2, O5) — journal `logs/…jsonl` conservé
- [ ] Vidéo de secours enregistrée
