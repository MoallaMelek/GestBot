/*
 * GestBot — moteur d'inférence int8.
 * Bit à bit identique à src/gestbot/quantization/int8.py (testé sur ≥ 200 exemples).
 */
#include "gb_model.h"

#include "gb_platform.h"
#include "model_data.h"

#define GB_N_OUT 7

static int8_t s_act[2][GB_MAX_HIDDEN];

int8_t gb_requant(int32_t acc, int32_t m0, int8_t shift, int8_t zp_out) {
  const uint8_t n = (uint8_t)(31 + shift);
  const int64_t prod = (int64_t)acc * (int64_t)m0;
  /* arrondi « demi vers +inf » puis décalage arithmétique (gcc : >> signé = arithmétique) */
  int64_t r = (prod + ((int64_t)1 << (n - 1))) >> n;
  r += zp_out;
  if (r < -128) r = -128;
  if (r > 127) r = 127;
  return (int8_t)r;
}

void gb_model_infer(const int8_t* x, int8_t* logits) {
  const int8_t* in = x;
  uint8_t l;
  for (l = 0; l < GB_N_LAYERS; l++) {
    gb_layer_t L;
    uint8_t o, i;
    int8_t* out = (l == GB_N_LAYERS - 1) ? logits : s_act[l & 1];
    gb_memcpy_P(&L, &GB_LAYERS[l], sizeof(L));
    for (o = 0; o < L.n_out; o++) {
      int32_t acc = gb_read_i32(&L.b[o]);
      const int8_t* w = L.w + (uint16_t)o * L.n_in;
      for (i = 0; i < L.n_in; i++) {
        /* (x - zp) ∈ [-255, 255], w ∈ [-127, 127] → produit tient sur 16 bits signés */
        const int16_t xv = (int16_t)in[i] - (int16_t)L.zp_in;
        acc += (int32_t)(int16_t)(xv * (int16_t)gb_read_i8(&w[i]));
      }
      {
        int8_t y = gb_requant(acc, gb_read_i32(&L.m0[o]), gb_read_i8(&L.sh[o]), L.zp_out);
        if (L.relu && y < L.zp_out) y = L.zp_out;
        out[o] = y;
      }
    }
    in = out;
  }
}

uint8_t gb_model_argmax(const int8_t* logits) {
  uint8_t i, best = 0;
  for (i = 1; i < GB_N_OUT; i++)
    if (logits[i] > logits[best]) best = i;
  return best;
}

void gb_model_probs(const int8_t* logits, uint8_t* probs) {
  uint16_t e[GB_N_OUT];
  uint32_t sum = 0;
  uint8_t i;
  const int8_t mx = logits[gb_model_argmax(logits)];
  for (i = 0; i < GB_N_OUT; i++) {
    const uint8_t d = (uint8_t)((int16_t)mx - (int16_t)logits[i]);
    e[i] = gb_read_u16(&GB_SOFTMAX_LUT[d]);
    sum += e[i];
  }
  for (i = 0; i < GB_N_OUT; i++) probs[i] = (uint8_t)(((uint32_t)e[i] * 255UL + sum / 2) / sum);
}

uint32_t gb_model_id(void) { return GB_MODEL_ID; }
