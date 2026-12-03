/*
 * GestBot — logique de décision (cahier des charges §4) :
 *  - commande appliquée après GB_CONFIRMATIONS prédictions consécutives identiques
 *    dont la confiance (probabilité quantifiée 0..255) est >= seuil ;
 *  - AUTRE, absence de main, trame invalide, perte de liaison : LED inchangées ;
 *  - absence de main, trame invalide, perte de liaison, confiance < seuil : confirmation remise à zéro ;
 *  - LED éteintes au démarrage.
 */
#ifndef GB_DECISION_H
#define GB_DECISION_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define GB_NO_CLASS 0xFF

#define GB_FLAG_APPLIED 0x01
#define GB_FLAG_LOW_CONF 0x02
#define GB_FLAG_OTHER 0x04

typedef struct {
  uint8_t leds;      /* bit0 rouge, bit1 jaune, bit2 verte */
  uint8_t threshold; /* seuil de confiance u8 */
  uint8_t last_cls;
  uint8_t streak;
} gb_decision_t;

void gb_decision_init(gb_decision_t* d, uint8_t threshold);
void gb_decision_reset_confirmation(gb_decision_t* d);
/* Retourne les drapeaux GB_FLAG_* ; met à jour d->leds si une commande est confirmée. */
uint8_t gb_decision_on_prediction(gb_decision_t* d, uint8_t cls, uint8_t conf);

#ifdef __cplusplus
}
#endif

#endif
