#include "gb_decision.h"

#include "gb_platform.h"
#include "labels.h"
#include "model_config.h"

void gb_decision_init(gb_decision_t* d, uint8_t threshold) {
  d->leds = 0; /* LED éteintes au démarrage */
  d->threshold = threshold;
  gb_decision_reset_confirmation(d);
}

void gb_decision_reset_confirmation(gb_decision_t* d) {
  d->last_cls = GB_NO_CLASS;
  d->streak = 0;
}

uint8_t gb_decision_on_prediction(gb_decision_t* d, uint8_t cls, uint8_t conf) {
  uint8_t flags = 0;
  if (cls >= GB_N_CLASSES || conf < d->threshold) {
    gb_decision_reset_confirmation(d);
    return GB_FLAG_LOW_CONF;
  }
  if (cls == d->last_cls) {
    if (d->streak < 255) d->streak++;
  } else {
    d->last_cls = cls;
    d->streak = 1;
  }
  if (cls == GB_CLASS_OTHER) return GB_FLAG_OTHER; /* état des LED inchangé */
  if (d->streak >= GB_CONFIRMATIONS) {
    const uint8_t mask = gb_read_u8(&GB_LED_MASKS[cls]);
    if (mask != GB_LED_UNCHANGED && mask != d->leds) {
      d->leds = mask;
      flags |= GB_FLAG_APPLIED;
    }
  }
  return flags;
}
