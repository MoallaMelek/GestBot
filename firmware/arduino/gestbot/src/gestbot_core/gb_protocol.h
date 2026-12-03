/*
 * GestBot — protocole série v1. Trame :
 *   SOF(0xA5) | VER | TYPE | SEQ | LEN | PAYLOAD[LEN] | CRC8(VER..PAYLOAD, poly 0x07)
 * Voir docs/protocole_serie.md. Miroir Python : src/gestbot/communication/protocol.py
 */
#ifndef GB_PROTOCOL_H
#define GB_PROTOCOL_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define GB_SOF 0xA5
#define GB_PROTO_VERSION 1
#define GB_MAX_PAYLOAD 48

/* hôte → Arduino */
#define GB_MSG_FEATURES 0x01
#define GB_MSG_NO_HAND 0x02
#define GB_MSG_PING 0x03
#define GB_MSG_RESET 0x04
#define GB_MSG_SET_THRESHOLD 0x05
/* Arduino → hôte */
#define GB_MSG_RESULT 0x81
#define GB_MSG_STATUS 0x82
#define GB_MSG_EVENT 0x83

/* codes d'événement */
#define GB_EV_BAD_CRC 1
#define GB_EV_BAD_LEN 2
#define GB_EV_BAD_VERSION 3
#define GB_EV_UNKNOWN_TYPE 4
#define GB_EV_LINK_TIMEOUT 5
#define GB_EV_NO_HAND 6
#define GB_EV_RESET 7
#define GB_EV_BOOT 8
#define GB_EV_BAD_PAYLOAD 9

/* résultat de gb_parser_feed */
#define GB_P_NONE 0
#define GB_P_FRAME 1
#define GB_P_ERR_CRC 2
#define GB_P_ERR_LEN 3
#define GB_P_ERR_VERSION 4

typedef struct {
  uint8_t state;
  uint8_t idx;
  uint8_t need;
  uint8_t buf[4 + GB_MAX_PAYLOAD]; /* VER TYPE SEQ LEN PAYLOAD */
} gb_parser_t;

uint8_t gb_crc8(const uint8_t* data, uint8_t len, uint8_t crc);
void gb_parser_reset(gb_parser_t* p);
uint8_t gb_parser_feed(gb_parser_t* p, uint8_t byte);
uint8_t gb_parser_idle(const gb_parser_t* p);

#define GB_FRAME_TYPE(p) ((p)->buf[1])
#define GB_FRAME_SEQ(p) ((p)->buf[2])
#define GB_FRAME_LEN(p) ((p)->buf[3])
#define GB_FRAME_PAYLOAD(p) (&(p)->buf[4])

#ifdef __cplusplus
}
#endif

#endif
