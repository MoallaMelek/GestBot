/*
 * GestBot — abstraction de plateforme (AVR / hôte PC).
 * Sur AVR, les constantes du modèle vivent en Flash (PROGMEM) et sont lues
 * octet par octet ; sur PC (simulateur logiciel), accès mémoire direct.
 */
#ifndef GB_PLATFORM_H
#define GB_PLATFORM_H

#include <stdint.h>
#include <string.h>

#if defined(__AVR__)
#include <avr/pgmspace.h>
#define GB_PROGMEM PROGMEM
#define gb_read_i8(p) ((int8_t)pgm_read_byte(p))
#define gb_read_u8(p) ((uint8_t)pgm_read_byte(p))
#define gb_read_u16(p) ((uint16_t)pgm_read_word(p))
#define gb_read_i32(p) ((int32_t)pgm_read_dword(p))
#define gb_read_ptr(p) ((const void*)pgm_read_word(p))
#define gb_memcpy_P(d, s, n) memcpy_P((d), (s), (n))
#define GB_PSTR(s) PSTR(s)
#else
#define GB_PROGMEM
#define gb_read_i8(p) (*(const int8_t*)(p))
#define gb_read_u8(p) (*(const uint8_t*)(p))
#define gb_read_u16(p) (*(const uint16_t*)(p))
#define gb_read_i32(p) (*(const int32_t*)(p))
#define gb_read_ptr(p) (*(const void* const*)(p))
#define gb_memcpy_P(d, s, n) memcpy((d), (s), (n))
#define GB_PSTR(s) (s)
#endif

#endif
