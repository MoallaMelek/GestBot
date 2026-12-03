/* GestBot — descripteur d'une couche dense quantifiée (stocké en Flash). */
#ifndef GB_LAYER_H
#define GB_LAYER_H

#include <stdint.h>

typedef struct {
  uint8_t n_in;
  uint8_t n_out;
  int8_t zp_in;
  int8_t zp_out;
  uint8_t relu;
  const int8_t* w;   /* [n_out][n_in] int8, symétrique par neurone */
  const int32_t* b;  /* [n_out] int32, échelle s_in * s_w */
  const int32_t* m0; /* [n_out] multiplicateur Q31 */
  const int8_t* sh;  /* [n_out] décalage : n = 31 + sh */
} gb_layer_t;

#endif
