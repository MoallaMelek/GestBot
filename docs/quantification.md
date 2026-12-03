# Quantification INT8 et inférence embarquée

Référence Python : `src/gestbot/quantization/int8.py` — implémentation C : `firmware/inference/gb_model.c`.
Les deux sont **identiques bit à bit** (testé sur ≥ 200 exemples réels du jeu de validation/test +
300 entrées aléatoires extrêmes).

## Schéma retenu

| Tenseur | Type | Échelle / zero-point |
|---|---|---|
| Entrées (42) | int8 symétrique | `s_in = clip / 127 = 2,5/127`, `zp = 0`, saturation ±127 |
| Poids | int8 symétrique **par neurone de sortie** | `s_w[c] = max|W[:,c]| / 127`, `zp = 0` |
| Biais | int32 | `s_b[c] = s_x · s_w[c]`, `zp = 0` |
| Activations cachées (après ReLU) | int8 asymétrique | calibrées sur [0, max] (centile 99,99), `zp = −128` |
| Logits | int8 asymétrique | calibrés sur [min, max] du jeu d'entraînement |

Calibration : 2 000 exemples **d'entraînement** (jamais validation/test).

## Calcul d'une couche

```text
acc[c] = b[c] + Σ_i (x[i] − zp_x) · w[c][i]            (int32 ; (x−zp)·w tient sur 16 bits)
M[c]   = s_x · s_w[c] / s_y = M0[c] · 2^−(31 + shift[c])   M0 ∈ [2^30, 2^31)
y      = clamp( ((acc · M0 + 2^(n−1)) >> n) + zp_y , −128, 127 ),  n = 31 + shift
ReLU   : y = max(y, zp_y)   (fusionné avec la saturation)
```

- Produit en int64, arrondi « demi vers +∞ », décalage arithmétique (gcc, identique sur AVR et PC).
- Pas de virgule flottante sur l'Arduino.

## Confiance dans le domaine quantifié

Softmax entier via une table de 256 valeurs `uint16` en Flash :

```text
d_i  = q_max − q_i                    (0..255)
e_i  = LUT[d_i] = round(65535 · exp(−d_i · s_out))
p_i  = (e_i · 255 + S/2) / S,  S = Σ e_i     →  probabilité quantifiée 0..255
```

- La classe prédite = argmax des logits int8 (premier indice en cas d'égalité).
- La confiance = `p_classe` (0..255 ≈ 0..1). Elle est comparée à un **seuil entier**
  (`GB_DEFAULT_THRESHOLD_U8`) réglé sur la validation, modifiable à chaud (message SET_THRESHOLD).

## Réglage du seuil (validation uniquement)

On balaie le seuil de 0 à 255 et on maximise
`taux de commandes correctes (gestes valides) − 5 × taux de commandes erronées` sur la validation.
Le facteur 5 traduit qu'une fausse commande (O5) coûte plus cher qu'un geste ignoré, que la
confirmation sur deux images rattrape. Figure : `reports/figures/threshold_val.png`.

## Stockage en Flash (AVR)

Tous les poids, biais, multiplicateurs, décalages, la table softmax, les noms de classes, les motifs
LED, les vecteurs de test et les chaînes de caractères sont déclarés `PROGMEM` et lus avec
`pgm_read_*`. Sur PC, les mêmes macros deviennent des accès directs (`gb_platform.h`).

## TensorFlow Lite Micro : évalué, non retenu

TFLM nécessite un interpréteur, un résolveur d'opérateurs et une « arena » de tenseurs. Sur un
ATmega328P (2 Ko de SRAM), l'arena et les structures internes ne tiennent pas dans le budget de
1 536 octets, et le noyau (plusieurs dizaines de Ko) dépasse le budget Flash de 25 Ko. TFLM est
d'ailleurs prévu pour des cœurs 32 bits. Pour 3 couches denses, une implémentation C dédiée
(~2 Ko de code, ~70 octets de tampons) est plus petite, plus rapide et vérifiable bit à bit contre
Python. Le modèle Keras reste la source ; l'export C est automatique.

## Fichiers générés (`gestbot select`)

`firmware/generated/` : `model_data.h`, `model_config.h`, `quantization_config.h`, `labels.h`,
`test_vectors.h`, `model_manifest.json`. Ne jamais les modifier à la main.
