# Protocole série GestBot v1 (Raspberry Pi ⇄ Arduino)

Implémentations : C `firmware/inference/gb_protocol.c` + `gb_core.c`, Python
`src/gestbot/communication/protocol.py`. Testées l'une contre l'autre (CRC, trames, erreurs).

## Liaison

- USB série, **115 200 bauds, 8N1**. Débit utile ≈ 11,5 Ko/s.
- Une trame de caractéristiques = 48 octets → **4,2 ms** de transmission. À 20 images/s, la liaison est
  occupée à ~8 % : le débit n'est pas un goulot d'étranglement et le délai reste négligeable
  devant le budget de 400 ms.
- Pourquoi pas plus vite ? 115 200 bauds est le réglage standard de l'Uno (erreur d'horloge 2,1 %
  avec U2X, tolérée) ; 250 000 ou 1 000 000 bauds marchent aussi mais n'apportent rien ici.
- Pourquoi binaire et pas texte/JSON ? 42 valeurs en texte ≈ 170 octets et un analyseur de nombres
  coûteux en Flash/RAM. En binaire, l'Arduino reçoit directement les int8 utilisés par le modèle :
  tampon fixe de 52 octets, aucune conversion, aucune allocation.

## Format d'une trame

| Champ | Taille | Valeur |
|---|---:|---|
| SOF | 1 | `0xA5` |
| VER | 1 | version du protocole (`1`) |
| TYPE | 1 | type de message |
| SEQ | 1 | numéro de séquence (0–255, recopié dans la réponse) |
| LEN | 1 | longueur de la charge utile (≤ 48) |
| PAYLOAD | LEN | données |
| CRC8 | 1 | CRC-8 polynôme `0x07`, init `0x00`, sur VER…PAYLOAD (`"123456789"` → `0xF4`) |

## Messages hôte → Arduino

| TYPE | Nom | Charge utile | Réponse |
|---|---|---|---|
| `0x01` | FEATURES | 42 × int8 (x0,y0,…,x20,y20 quantifiés, zp = 0, s = 2,5/127) | RESULT |
| `0x02` | NO_HAND | — | RESULT (classe `0xFF`) — LED inchangées, confirmation remise à zéro |
| `0x03` | PING | — | STATUS |
| `0x04` | RESET | — | EVENT RESET + STATUS — LED éteintes |
| `0x05` | SET_THRESHOLD | 1 octet (0–255) | STATUS |

## Messages Arduino → hôte

**RESULT `0x81`** (15 octets) : `seq_echo u8 | classe u8 | confiance u8 | scores[7] u8 | leds u8 |
flags u8 | inference_us u16 LE | streak u8`
- `leds` : bit0 rouge, bit1 jaune, bit2 verte.
- `flags` : `0x01` commande appliquée, `0x02` confiance < seuil, `0x04` classe AUTRE.

**STATUS `0x82`** (13 octets) : `version u8 | fw_major u8 | fw_minor u8 | model_id u32 LE | seuil u8 |
leds u8 | rx_ok u16 LE | rx_bad u16 LE`. Envoyé au démarrage, sur PING, RESET et SET_THRESHOLD.
Le Pi compare `model_id` (CRC32 des paramètres quantifiés) à `firmware/generated/model_manifest.json` :
une différence signale un firmware et un modèle incompatibles.

**EVENT `0x83`** (2 octets) : `code u8 | détail u8`

| Code | Signification |
|---:|---|
| 1 | CRC invalide |
| 2 | longueur > 48 |
| 3 | version inconnue |
| 4 | type inconnu |
| 5 | **perte de liaison** (aucune trame valide depuis 600 ms) |
| 7 | reset |
| 8 | démarrage |
| 9 | charge utile de mauvaise taille |
| 10 | trame interrompue (> 50 ms entre deux octets) |

## Robustesse

- Analyseur à états ; après toute erreur il se resynchronise sur le prochain `0xA5`.
- Toute trame invalide **remet la confirmation à zéro** (pas de commande sur une trame douteuse).
- Perte de liaison (600 ms sans trame valide) : LED conservées, confirmation remise à zéro, EVENT 5.
- Côté Pi : délai d'attente de 250 ms par réponse, reconnexion automatique avec temporisation
  croissante (0,5 s → 5 s), vérification de compatibilité à chaque connexion.

## Commandes texte (Wokwi / débogage)

Hors trame, une ligne commençant par `!` et terminée par `\n` est une commande :
`!h` aide · `!v1`/`!v0` sorties texte on/off · `!t0`…`!t6` injecter un vecteur de test int8 ·
`!n` pas de main · `!s` état · `!r` reset · `!d` démonstration automatique des six commandes.
Le préfixe `!` évite qu'un octet parasite ne déclenche une commande.
