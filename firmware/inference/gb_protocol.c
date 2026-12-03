#include "gb_protocol.h"

uint8_t gb_crc8(const uint8_t* data, uint8_t len, uint8_t crc) {
  uint8_t i, b;
  for (i = 0; i < len; i++) {
    crc ^= data[i];
    for (b = 0; b < 8; b++) crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1);
  }
  return crc;
}

void gb_parser_reset(gb_parser_t* p) {
  p->state = 0;
  p->idx = 0;
  p->need = 0;
}

uint8_t gb_parser_idle(const gb_parser_t* p) { return p->state == 0; }

uint8_t gb_parser_feed(gb_parser_t* p, uint8_t byte) {
  switch (p->state) {
    case 0: /* attente SOF */
      if (byte == GB_SOF) {
        p->idx = 0;
        p->state = 1;
      }
      return GB_P_NONE;
    case 1: /* en-tête */
      if (p->idx == 0 && byte == GB_SOF) return GB_P_NONE; /* SOF répété : resynchronisation */
      p->buf[p->idx++] = byte;
      if (p->idx == 4) {
        if (p->buf[0] != GB_PROTO_VERSION) {
          gb_parser_reset(p);
          return GB_P_ERR_VERSION;
        }
        if (p->buf[3] > GB_MAX_PAYLOAD) {
          gb_parser_reset(p);
          return GB_P_ERR_LEN;
        }
        p->need = p->buf[3];
        p->state = p->need ? 2 : 3;
      }
      return GB_P_NONE;
    case 2: /* charge utile */
      p->buf[p->idx++] = byte;
      if (--p->need == 0) p->state = 3;
      return GB_P_NONE;
    default: { /* CRC */
      const uint8_t ok = gb_crc8(p->buf, p->idx, 0) == byte;
      p->state = 0;
      return ok ? GB_P_FRAME : GB_P_ERR_CRC;
    }
  }
}
