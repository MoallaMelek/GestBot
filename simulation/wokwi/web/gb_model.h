/* GestBot — inférence int8 (accumulation int32, requantification Q31). */
#ifndef GB_MODEL_H
#define GB_MODEL_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* x : 42 entrées int8 (zp = 0) ; logits : 7 sorties int8. Aucune allocation dynamique. */
void gb_model_infer(const int8_t* x, int8_t* logits);

/* Softmax entier : probabilités quantifiées 0..255 via la table exp en Flash. */
void gb_model_probs(const int8_t* logits, uint8_t* probs);

/* Argmax (premier indice en cas d'égalité). */
uint8_t gb_model_argmax(const int8_t* logits);

/* Requantification exposée pour les tests unitaires. */
int8_t gb_requant(int32_t acc, int32_t m0, int8_t shift, int8_t zp_out);

uint32_t gb_model_id(void);

#ifdef __cplusplus
}
#endif

#endif
