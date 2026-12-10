# Contribuer à GestBot

## Mise en place

```bash
python -m venv .venv && .venv\Scripts\activate         # Linux/macOS : source .venv/bin/activate
pip install -e ".[studio,dev]" matplotlib scikit-learn pandas
pytest -q                                              # suite complète (≈ 1 min)
ruff check src tests scripts
```

Sous Windows sans gcc, le cœur C est compilé par `zig cc`, installé avec les dépendances de développement.

Les tests AVR (simavr) et TensorFlow sont ignorés localement si les outils manquent. Ils tournent dans l'image Docker de développement :

```bash
docker build -t gestbot-dev -f docker/Dockerfile.dev docker
docker run --rm -v "$PWD:/work" -w /work gestbot-dev bash -c "pip install -q --no-deps -e . && pytest -q"
```

## Règles du dépôt

1. **Aucune donnée inventée.** Toute valeur du rapport vient d'un fichier généré dans `reports/`.
   - Une donnée synthétique est toujours étiquetée `SYNTHETIC`.
   - Une mesure non faite est notée « à effectuer ».
2. **Pas de fuite entre personnes.** Validation et test ne contiennent que des participants jamais vus à l'entraînement (`preprocessing/split.py`, `assert_no_leakage`).
3. **Le firmware et le miroir Python restent identiques.**
   - Toute modification de `firmware/inference/*.c` doit être reproduite dans `simulation/py_core.py`.
   - Les tests de parité (`tests/test_parity*.py`, `tests/test_avr_firmware.py`) doivent rester verts.
4. **Budgets embarqués.** Flash < 32 Ko, RAM < 2 Ko et inférence dans le budget temps. Le contrôle passe par `gestbot firmware budget`.
5. **Ne jamais committer** :
   - des secrets (`WOKWI_CLI_TOKEN`, etc.) ;
   - des captures webcam ou des données brutes de participants (`data/raw/REAL/**`) ;
   - des données HaGRID dérivées (`data/external/`, licence share-alike) ;
   - des modèles personnels (`models/personal/`).
6. **Un test ne se désactive pas pour masquer un échec** : on corrige la cause.
7. **CI verte obligatoire** avant fusion. Les jobs requis sont `tests` (Linux), `tests-windows`, `pipeline-quick` et `arduino-compile`. Le job `wokwi` est optionnel (jeton requis).

## Messages de commit

Une ligne de résumé en français, à l'impératif ou nominale (« Firmware : … », « Tests : … »), puis le détail.

## Organisation du groupe

Voir `docs/organisation_groupe.md`. Les rôles y sont à confirmer par les membres eux-mêmes.
