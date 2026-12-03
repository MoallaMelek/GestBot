# Déploiement : Raspberry Pi, téléversement, démarrage

## Configuration du Raspberry Pi 4

1. Flasher **Raspberry Pi OS 64 bits (Bookworm)** avec Raspberry Pi Imager : activer SSH, définir le
   nom d'hôte `gestbot`, l'utilisateur `pi` et le Wi-Fi (même réseau que le PC).
2. `ssh pi@gestbot.local`, puis :
   ```bash
   git clone <dépôt> ~/GestBot && cd ~/GestBot
   bash raspberry_pi/install.sh        # venv, dépendances, modèle MediaPipe, test de l'Arduino virtuel
   sudo reboot                          # pour que l'appartenance au groupe dialout soit prise en compte
   ```
3. Vérifier le port de l'Uno : `ls /dev/ttyACM*` (habituellement `/dev/ttyACM0`).
4. Démarrage automatique (facultatif) :
   ```bash
   sudo cp raspberry_pi/gestbot-pi.service /etc/systemd/system/
   sudo systemctl enable --now gestbot-pi
   journalctl -u gestbot-pi -f          # suivi en direct
   ```
5. Réseau : le Pi écoute sur le port TCP **5600** (`network.port`). Avec un pare-feu :
   `sudo ufw allow 5600/tcp`.

Hypothèse à vérifier à la réception : MediaPipe sur Pi 4 à ~10–20 images/s en 640×480. Si c'est
plus lent, baisser `camera.width/height` à 480×360 ou `network.max_fps`.

## Téléversement du firmware (étape explicite, carte requise)

Depuis le PC (ou le Pi) avec arduino-cli :
```bash
gestbot firmware compile            # affiche Flash/RAM mesurées par le compilateur Arduino
gestbot firmware upload --port COM3 # ou /dev/ttyACM0
```
Après un nouvel entraînement : `gestbot pipeline` régénère les en-têtes et synchronise le sketch ;
il faut **re-téléverser**. Le Pi refuse un firmware dont l'identifiant de modèle ne correspond pas
(`model_manifest.json`) et l'indique dans le journal et le Studio.

## Procédure de démarrage (jour de la démo)

1. Câbler les LED (`docs/materiel.md`), brancher l'Uno au Pi en USB : les 3 LED restent **éteintes**.
2. Allumer le Pi ; le service démarre (ou `bash raspberry_pi/run.sh`).
   Journal attendu : `En écoute sur 0.0.0.0:5600`, puis la connexion Arduino.
3. Sur le PC : `pc_client\run_pc.bat <IP_du_Pi>` (ou `gestbot pc --host gestbot.local`).
   L'aperçu affiche les LED renvoyées par le Pi et la latence p50.
4. Faire les six gestes, un geste AUTRE et retirer la main : vérifier les états attendus.
5. Plan B sans réseau : `gestbot studio --source webcam --device serial --port COM3`
   (Arduino branché sur le PC) ; plan C : `gestbot studio --source webcam` (Arduino virtuel) ;
   plan D : vidéo de secours.
