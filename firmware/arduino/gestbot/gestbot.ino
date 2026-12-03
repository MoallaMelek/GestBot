/*
 * GestBot — firmware Arduino Uno (référence pour le téléversement).
 *
 * Reçoit 42 caractéristiques int8 du Raspberry Pi (USB série, protocole v1),
 * exécute le classificateur int8 LOCALEMENT, confirme sur deux prédictions,
 * commande trois LED et renvoie la télémétrie.
 *
 * Le dossier src/gestbot_core/ est une COPIE générée de firmware/inference +
 * firmware/generated (commande : `gestbot firmware sync`). Ne pas l'éditer.
 *
 * Câblage (docs/materiel.md) :
 *   D9  → 220 Ω → LED rouge  (gauche) → GND
 *   D10 → 220 Ω → LED jaune  (centre) → GND
 *   D11 → 220 Ω → LED verte  (droite) → GND
 */
#include "src/gestbot_core/gb_core.h"

static const uint8_t PIN_RED = 9;
static const uint8_t PIN_YELLOW = 10;
static const uint8_t PIN_GREEN = 11;
static const uint32_t BAUD = 115200;

static void hal_write(const uint8_t* data, uint8_t len) { Serial.write(data, len); }

static void hal_leds(uint8_t mask) {
  digitalWrite(PIN_RED, (mask & 0x01) ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, (mask & 0x02) ? HIGH : LOW);
  digitalWrite(PIN_GREEN, (mask & 0x04) ? HIGH : LOW);
}

static uint32_t hal_micros(void) { return micros(); }

static const gb_hal_t HAL = {hal_write, hal_leds, hal_micros};

void setup() {
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_GREEN, OUTPUT);
  hal_leds(0); /* LED éteintes au démarrage */
  Serial.begin(BAUD);
  gb_core_init(&HAL, millis());
}

void loop() {
  while (Serial.available() > 0) {
    gb_core_feed((uint8_t)Serial.read(), millis());
  }
  gb_core_tick(millis());
}
