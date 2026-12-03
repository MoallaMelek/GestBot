# Matériel, câblage et dimensionnement

## Liste du matériel

| Élément | Qté | Remarque |
|---|---:|---|
| PC avec webcam intégrée | 1 | capture + envoi du flux (Windows, Linux ou macOS) |
| Raspberry Pi 4 (≥ 2 Go) + alimentation officielle 5 V / 3 A USB-C | 1 | extraction des landmarks |
| Carte microSD ≥ 16 Go (Raspberry Pi OS 64 bits « Bookworm ») | 1 | |
| Arduino Uno R3 (ATmega328P, 16 MHz, 32 Ko Flash, 2 Ko SRAM) | 1 | classification int8 + LED |
| Câble USB A ↔ B | 1 | Pi ↔ Arduino (alimentation + série) |
| LED 5 mm rouge, jaune, verte | 1 + 1 + 1 | |
| Résistances 220 Ω ¼ W | 3 | une en série par LED |
| Plaque d'essai + 4 fils mâle-mâle | 1 | |
| Condensateur 10 µF (optionnel) | 1 | désactive l'auto-reset, voir plus bas |
| Réseau local (Wi-Fi ou Ethernet) commun au PC et au Pi | — | |

## Broches

| Signal | Broche Uno | Port AVR | Couleur | Position |
|---|---|---|---|---|
| LED rouge | **D9** | PB1 | rouge | gauche |
| LED jaune | **D10** | PB2 | jaune | centre |
| LED verte | **D11** | PB3 | verte | droite |
| Masse commune | GND | — | — | — |
| Série (USB) | D0/D1 | UART0 | — | réservées, ne rien y brancher |

Les mêmes broches sont utilisées par le sketch Arduino, le firmware avr-gcc, la simulation simavr
et le circuit Wokwi (`simulation/wokwi/diagram.json`).

## Schéma

```text
 Arduino Uno                                   (vue de face, de gauche à droite)
   D9  ──[ 220 Ω ]──►|── LED ROUGE (anode → cathode) ──┐
   D10 ──[ 220 Ω ]──►|── LED JAUNE                    ─┤
   D11 ──[ 220 Ω ]──►|── LED VERTE                    ─┤
   GND ────────────────────────────────────────────────┘
 Patte longue de la LED = anode (côté résistance) ; patte courte / méplat = cathode (côté GND).
```

## Dimensionnement des résistances

Une sortie de l'Uno délivre 5 V. Courant dans la LED : `I = (5 V − Vf) / R`.

| LED | Vf typique | R | Courant |
|---|---:|---:|---:|
| rouge | 2,0 V | 220 Ω | ≈ 13,6 mA |
| jaune | 2,1 V | 220 Ω | ≈ 13,2 mA |
| verte (classique) | 2,2 V | 220 Ω | ≈ 12,7 mA |
| verte haute luminosité (InGaN) | 3,0 V | 220 Ω | ≈ 9,1 mA |

- Limite recommandée par broche de l'ATmega328P : 20 mA (40 mA en valeur absolue maximale) ;
  total ici ≈ 40 mA, très en dessous de la limite du boîtier (200 mA).
- 220 Ω donne un bon éclairage avec de la marge. 330 Ω reste valable (≈ 9 mA, LED un peu moins vives).
- Ne jamais brancher une LED sans résistance.

## Auto-reset de l'Uno à l'ouverture du port série

L'ouverture du port USB par le Pi fait basculer DTR et **redémarre l'Uno** (LED éteintes, ~1,5 s
de bootloader). Conséquences et parades :

1. Le service Pi garde le port ouvert en permanence et n'ouvre qu'une fois ; la poignée de main
   attend le message STATUS du firmware (jusqu'à 3 s).
2. Le service systemd exécute `stty -F /dev/ttyACM0 -hupcl` pour éviter le reset à la fermeture.
3. Pour que les LED gardent leur état même si le Pi redémarre : condensateur **10 µF entre RESET et
   GND** *après* le téléversement (à retirer pour téléverser à nouveau).
