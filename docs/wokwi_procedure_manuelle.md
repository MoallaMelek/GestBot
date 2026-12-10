# Wokwi : procédure manuelle (environ 10 minutes, sans installation)

Cette procédure produit la **preuve Wokwi authentique** que l'automatisation n'a pas pu générer.

Deux raisons à cela :
- `wokwi-cli` exige un jeton personnel (`WOKWI_CLI_TOKEN`) ;
- le chargement d'un firmware sur wokwi.com passe par une boîte de dialogue de fichiers que l'agent ne peut pas piloter.

Tout le reste a déjà été vérifié sans Wokwi :
- le même firmware a été compilé avec `avr-gcc` et exécuté sur un ATmega328P simulé (simavr) ;
- le scénario Wokwi a été rejoué dans simavr (`tests/test_avr_firmware.py::test_wokwi_scenario_replayed_in_simavr`).

## Option 1 : wokwi.com, dans le navigateur (recommandée)

1. Ouvrir <https://wokwi.com/projects/new/arduino-uno> et se connecter. Le compte est gratuit et sert à enregistrer le projet et à obtenir un lien.
2. Onglet **sketch.ino** : remplacer tout le contenu par celui de `simulation/wokwi/web/sketch.ino`.
3. Ajouter les autres fichiers de `simulation/wokwi/web/`.
   - Menu ▾ à droite des onglets → **New file…**, saisir le nom exact, puis coller le contenu.
   - Fichiers concernés : `gb_core.c`, `gb_core.h`, `gb_decision.c`, `gb_decision.h`, `gb_layer.h`, `gb_model.c`, `gb_model.h`, `gb_platform.h`, `gb_protocol.c`, `gb_protocol.h`, `labels.h`, `model_config.h`, `model_data.h`, `quantization_config.h`, `test_vectors.h`.
4. Onglet **diagram.json** : remplacer le contenu par `simulation/wokwi/web/diagram.json`. Le circuit attendu est un Uno, trois LED et trois résistances de 220 Ω sur D9, D10 et D11.
5. Cliquer sur ▶ (Start). Wokwi compile le sketch avec le vrai compilateur AVR, puis le moniteur série s'ouvre sous le circuit.
6. Dans le champ de saisie du moniteur série, envoyer les commandes suivantes, une par ligne, et noter la réponse :

| Envoyer | Attendu (mode texte) | LED attendues |
|---|---|---|
| (au démarrage) | ligne `S model=…` (identifiant du modèle) | toutes éteintes |
| `!t2` | prédiction `GAUCHE` (1re confirmation) | aucun changement |
| `!t2` | `GAUCHE … APPLIQUE` | rouge allumée |
| `!t6` puis `!t6` | `AUTRE`, pas de commande | rouge reste allumée |
| `!n` | `PAS_DE_MAIN` | inchangées |
| `!t3` puis `!t3` | `DROITE … APPLIQUE` | verte seule |
| `!t0` puis `!t0` | `MAIN_OUVERTE … APPLIQUE` | les 3 allumées |
| `!t1` puis `!t1` | `POING_FERME … APPLIQUE` | toutes éteintes |

Les vecteurs `!t0` à `!t6` sont de vraies caractéristiques int8 tirées de `test_vectors.h`. L'inférence est donc réellement calculée par l'Uno simulé.

7. **Preuves à conserver dans `docs/images/preuves/`** :
   - une capture d'écran du circuit avec la LED rouge allumée après `!t2 !t2` ;
   - le texte du moniteur série (clic droit → copier), enregistré dans `reports/wokwi_moniteur_<date>.txt` ;
   - le lien du projet après **Save** (bouton en haut à gauche), à citer dans le rapport.
8. Indiquer la date et le résultat (conforme / non conforme) dans le tableau « Simulations » du rapport, section 11.

## Option 2 : VS Code, avec le firmware précompilé (identique au binaire testé dans simavr)

1. Installer l'extension **Wokwi Simulator** dans VS Code, puis demander la licence gratuite (commande `Wokwi: Request a New License`).
2. Ouvrir le dossier `simulation/wokwi/`. Le fichier `wokwi.toml` pointe déjà vers `gestbot_uno_wokwi.hex` et `gestbot_uno_wokwi.elf`.
3. `F1` → **Wokwi: Start Simulator**, puis suivre l'étape 6 ci-dessus.

## Option 3 : scénario automatique (si un jeton est disponible)

```
set WOKWI_CLI_TOKEN=<jeton personnel, ne jamais le committer>
wokwi-cli simulation/wokwi --scenario gestbot.test.yaml --timeout 20000
```

En CI, il suffit de définir le secret `WOKWI_CLI_TOKEN` et la variable `WOKWI_ENABLED=true` dans les réglages GitHub du dépôt. Le job `wokwi` cesse alors d'être ignoré.
