/*
 * GestBot — cœur embarqué : protocole + inférence int8 + décision + LED.
 * Le MÊME code est compilé pour :
 *   - l'Arduino Uno (firmware/arduino/gestbot/gestbot.ino) ;
 *   - le simulateur logiciel PC (bibliothèque partagée chargée par Python) ;
 *   - la simulation AVR cycle par cycle (simavr) pour mesurer Flash/RAM/temps.
 * Aucune allocation dynamique ; une seule instance globale.
 */
#ifndef GB_CORE_H
#define GB_CORE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  void (*write)(const uint8_t* data, uint8_t len); /* octets vers l'hôte (Serial.write) */
  void (*set_leds)(uint8_t mask);                  /* bit0 rouge, bit1 jaune, bit2 verte */
  uint32_t (*micros)(void);                         /* horloge µs (mesure d'inférence) */
} gb_hal_t;

typedef struct {
  uint8_t leds;
  uint8_t threshold;
  uint8_t streak;
  uint8_t last_cls;
  uint8_t link_ok;
  uint8_t text_mode;
  uint16_t rx_ok;
  uint16_t rx_bad;
  /* dernière inférence (télémétrie / simulateur) */
  uint8_t res_cls;
  uint8_t res_conf;
  uint8_t res_flags;
  uint16_t res_us;
  int8_t logits[7];
  uint8_t probs[7];
} gb_state_t;

#define GB_EV_FRAME_TIMEOUT 10
#define GB_INTERBYTE_TIMEOUT_MS 50UL
#define GB_DEMO_STEP_MS 700UL

void gb_core_init(const gb_hal_t* hal, uint32_t now_ms);
void gb_core_feed(uint8_t byte, uint32_t now_ms);
void gb_core_tick(uint32_t now_ms);
const gb_state_t* gb_core_state(void);
uint32_t gb_core_model_id(void);
void gb_core_set_text_mode(uint8_t on);

#ifdef __cplusplus
}
#endif

#endif
