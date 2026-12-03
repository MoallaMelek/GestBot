#define GB_DEFAULT_TEXT 1 /* projet wokwi.com : sorties lisibles */
#include "gb_core.h"

#include "gb_decision.h"
#include "gb_model.h"
#include "gb_platform.h"
#include "gb_protocol.h"
#include "labels.h"
#include "model_config.h"
#include "test_vectors.h"

#ifndef GB_DEFAULT_TEXT
#define GB_DEFAULT_TEXT 0 /* 1 pour la démo Wokwi : sorties lisibles dans le moniteur série */
#endif

static const gb_hal_t* s_hal;
static gb_parser_t s_parser;
static gb_decision_t s_dec;
static gb_state_t s_st;
static uint32_t s_last_rx_ms, s_last_byte_ms, s_demo_next_ms;
static uint8_t s_tx_seq;
static uint8_t s_demo_step; /* 0 = inactif */
static char s_line[8];
static uint8_t s_line_len;

/* ------------------------------------------------------------------ sorties */
static void tx(const uint8_t* d, uint8_t n) { s_hal->write(d, n); }

static void send_frame(uint8_t type, const uint8_t* payload, uint8_t len) {
  uint8_t h[5];
  uint8_t crc;
  h[0] = GB_SOF;
  h[1] = GB_PROTO_VERSION;
  h[2] = type;
  h[3] = s_tx_seq++;
  h[4] = len;
  crc = gb_crc8(&h[1], 4, 0);
  crc = gb_crc8(payload, len, crc);
  tx(h, 5);
  if (len) tx(payload, len);
  tx(&crc, 1);
}

static void print_str(const char* s) { tx((const uint8_t*)s, (uint8_t)strlen(s)); }

static void print_P(const char* p) {
  uint8_t c;
  while ((c = gb_read_u8(p++)) != 0) tx(&c, 1);
}

static void print_u32(uint32_t v) {
  char b[11];
  uint8_t i = 10;
  b[10] = 0;
  do {
    b[--i] = (char)('0' + v % 10);
    v /= 10;
  } while (v);
  print_str(&b[i]);
}

static void print_leds(uint8_t m) {
  char b[4];
  b[0] = (m & 1) ? 'R' : '.';
  b[1] = (m & 2) ? 'Y' : '.';
  b[2] = (m & 4) ? 'G' : '.';
  b[3] = 0;
  print_str(b);
}

static void send_event(uint8_t code, uint8_t detail) {
  if (s_st.text_mode) {
    print_P(GB_PSTR("E "));
    print_u32(code);
    print_P(GB_PSTR("\r\n"));
    return;
  }
  {
    uint8_t p[2];
    p[0] = code;
    p[1] = detail;
    send_frame(GB_MSG_EVENT, p, 2);
  }
}

static void send_status(void) {
  const uint32_t id = GB_MODEL_ID;
  if (s_st.text_mode) {
    print_P(GB_PSTR("S model="));
    print_P(GB_PSTR(GB_MODEL_ARCH));
    print_P(GB_PSTR(" thr="));
    print_u32(s_dec.threshold);
    print_P(GB_PSTR(" leds="));
    print_leds(s_dec.leds);
    print_P(GB_PSTR(" ok="));
    print_u32(s_st.rx_ok);
    print_P(GB_PSTR(" bad="));
    print_u32(s_st.rx_bad);
    print_P(GB_PSTR("\r\n"));
    return;
  }
  {
    uint8_t p[13];
    p[0] = GB_PROTO_VERSION;
    p[1] = GB_FW_VERSION_MAJOR;
    p[2] = GB_FW_VERSION_MINOR;
    p[3] = (uint8_t)id;
    p[4] = (uint8_t)(id >> 8);
    p[5] = (uint8_t)(id >> 16);
    p[6] = (uint8_t)(id >> 24);
    p[7] = s_dec.threshold;
    p[8] = s_dec.leds;
    p[9] = (uint8_t)s_st.rx_ok;
    p[10] = (uint8_t)(s_st.rx_ok >> 8);
    p[11] = (uint8_t)s_st.rx_bad;
    p[12] = (uint8_t)(s_st.rx_bad >> 8);
    send_frame(GB_MSG_STATUS, p, 13);
  }
}

static void sync_state(void) {
  s_st.leds = s_dec.leds;
  s_st.threshold = s_dec.threshold;
  s_st.streak = s_dec.streak;
  s_st.last_cls = s_dec.last_cls;
}

static void send_result(uint8_t seq) {
  sync_state();
  if (s_st.text_mode) {
    print_P(GB_PSTR("R#"));
    print_u32(seq);
    print_P(GB_PSTR(" "));
    if (s_st.res_cls < GB_N_CLASSES)
      print_P((const char*)gb_read_ptr(&GB_CLASS_NAMES[s_st.res_cls]));
    else
      print_P(GB_PSTR("PAS_DE_MAIN"));
    print_P(GB_PSTR(" p="));
    print_u32(s_st.res_conf);
    print_P(GB_PSTR(" leds="));
    print_leds(s_dec.leds);
    if (s_st.res_flags & GB_FLAG_APPLIED) print_P(GB_PSTR(" APPLIQUE"));
    if (s_st.res_flags & GB_FLAG_LOW_CONF) print_P(GB_PSTR(" (confiance<seuil)"));
    print_P(GB_PSTR(" us="));
    print_u32(s_st.res_us);
    print_P(GB_PSTR("\r\n"));
    return;
  }
  {
    uint8_t p[15];
    p[0] = seq;
    p[1] = s_st.res_cls;
    p[2] = s_st.res_conf;
    memcpy(&p[3], s_st.probs, 7);
    p[10] = s_dec.leds;
    p[11] = s_st.res_flags;
    p[12] = (uint8_t)s_st.res_us;
    p[13] = (uint8_t)(s_st.res_us >> 8);
    p[14] = s_dec.streak;
    send_frame(GB_MSG_RESULT, p, 15);
  }
}

static void apply_leds(uint8_t before) {
  if (s_dec.leds != before) s_hal->set_leds(s_dec.leds);
}

/* ------------------------------------------------------------------ traitements */
static void handle_features(uint8_t seq, const int8_t* x) {
  const uint8_t before = s_dec.leds;
  uint32_t t0 = s_hal->micros(), dt;
  gb_model_infer(x, s_st.logits);
  s_st.res_cls = gb_model_argmax(s_st.logits);
  gb_model_probs(s_st.logits, s_st.probs);
  dt = s_hal->micros() - t0;
  s_st.res_us = dt > 65535UL ? 65535U : (uint16_t)dt;
  s_st.res_conf = s_st.probs[s_st.res_cls];
  s_st.res_flags = gb_decision_on_prediction(&s_dec, s_st.res_cls, s_st.res_conf);
  apply_leds(before);
  send_result(seq);
}

static void handle_no_hand(uint8_t seq) {
  gb_decision_reset_confirmation(&s_dec); /* LED inchangées */
  s_st.res_cls = GB_NO_CLASS;
  s_st.res_conf = 0;
  s_st.res_flags = 0;
  s_st.res_us = 0;
  memset(s_st.probs, 0, 7);
  send_result(seq);
}

static void handle_reset(void) {
  const uint8_t before = s_dec.leds;
  gb_decision_init(&s_dec, s_dec.threshold);
  apply_leds(before);
  if (before == 0) s_hal->set_leds(0);
  sync_state();
  send_event(GB_EV_RESET, 0);
  send_status();
}

static void invalid_input(uint8_t ev) {
  s_st.rx_bad++;
  gb_decision_reset_confirmation(&s_dec); /* trame invalide → confirmation réinitialisée */
  sync_state();
  send_event(ev, 0);
}

static void handle_frame(uint32_t now_ms) {
  const uint8_t type = GB_FRAME_TYPE(&s_parser);
  const uint8_t len = GB_FRAME_LEN(&s_parser);
  const uint8_t seq = GB_FRAME_SEQ(&s_parser);
  const uint8_t* pl = GB_FRAME_PAYLOAD(&s_parser);
  s_st.rx_ok++;
  s_last_rx_ms = now_ms;
  s_st.link_ok = 1;
  switch (type) {
    case GB_MSG_FEATURES:
      if (len != GB_N_INPUTS) {
        invalid_input(GB_EV_BAD_PAYLOAD);
        return;
      }
      handle_features(seq, (const int8_t*)pl);
      break;
    case GB_MSG_NO_HAND:
      handle_no_hand(seq);
      break;
    case GB_MSG_PING:
      send_status();
      break;
    case GB_MSG_RESET:
      handle_reset();
      break;
    case GB_MSG_SET_THRESHOLD:
      if (len != 1) {
        invalid_input(GB_EV_BAD_PAYLOAD);
        return;
      }
      s_dec.threshold = pl[0];
      gb_decision_reset_confirmation(&s_dec);
      sync_state();
      send_status();
      break;
    default:
      invalid_input(GB_EV_UNKNOWN_TYPE);
      break;
  }
}

/* ------------------------------------------------------------------ commandes texte (Wokwi / debug)
 * Préfixe '!' obligatoire, fin de ligne '\n' :
 *   !h aide   !v1/!v0 texte on/off   !tK vecteur de test K   !n pas de main
 *   !s état   !r reset   !d démo des six commandes          */
static void run_test_vector(uint8_t k) {
  int8_t* x = (int8_t*)GB_FRAME_PAYLOAD(&s_parser); /* tampon du parseur, libre hors trame */
  if (k >= GB_N_TEST_VECTORS) return;
  gb_memcpy_P(x, GB_TV_X[k], GB_N_INPUTS);
  handle_features(0, x);
}

static void exec_line(uint32_t now_ms) {
  if (s_line_len < 2 || s_line[0] != '!') return;
  switch (s_line[1]) {
    case 'h':
      print_P(GB_PSTR("GestBot: !v1 !v0 !t0-6 !n !s !r !d\r\n"));
      break;
    case 'v':
      s_st.text_mode = (s_line_len > 2 && s_line[2] == '1');
      break;
    case 't':
      if (s_line_len > 2) run_test_vector((uint8_t)(s_line[2] - '0'));
      break;
    case 'n':
      handle_no_hand(0);
      break;
    case 's':
      send_status();
      break;
    case 'r':
      handle_reset();
      break;
    case 'd':
      s_demo_step = 1;
      s_demo_next_ms = now_ms;
      break;
    default:
      break;
  }
}

/* ------------------------------------------------------------------ API */
void gb_core_init(const gb_hal_t* hal, uint32_t now_ms) {
  s_hal = hal;
  memset(&s_st, 0, sizeof(s_st));
  gb_parser_reset(&s_parser);
  gb_decision_init(&s_dec, GB_DEFAULT_THRESHOLD_U8);
  s_st.text_mode = GB_DEFAULT_TEXT;
  s_st.res_cls = GB_NO_CLASS;
  s_last_rx_ms = s_last_byte_ms = now_ms;
  s_demo_step = 0;
  s_line_len = 0;
  s_tx_seq = 0;
  s_hal->set_leds(0); /* LED éteintes au démarrage */
  sync_state();
  send_event(GB_EV_BOOT, 0);
  send_status();
}

void gb_core_feed(uint8_t byte, uint32_t now_ms) {
  uint8_t r;
  if (gb_parser_idle(&s_parser) && byte != GB_SOF) { /* hors trame : ligne de commande texte */
    if (byte == '\n' || byte == '\r') {
      exec_line(now_ms);
      s_line_len = 0;
    } else if (byte >= 0x20 && byte < 0x7F && s_line_len < sizeof(s_line)) {
      s_line[s_line_len++] = (char)byte;
    }
    return;
  }
  s_last_byte_ms = now_ms;
  r = gb_parser_feed(&s_parser, byte);
  if (r == GB_P_FRAME)
    handle_frame(now_ms);
  else if (r == GB_P_ERR_CRC)
    invalid_input(GB_EV_BAD_CRC);
  else if (r == GB_P_ERR_LEN)
    invalid_input(GB_EV_BAD_LEN);
  else if (r == GB_P_ERR_VERSION)
    invalid_input(GB_EV_BAD_VERSION);
}

void gb_core_tick(uint32_t now_ms) {
  if (!gb_parser_idle(&s_parser) && (uint32_t)(now_ms - s_last_byte_ms) > GB_INTERBYTE_TIMEOUT_MS) {
    gb_parser_reset(&s_parser);
    invalid_input(GB_EV_FRAME_TIMEOUT);
  }
  if (s_st.link_ok && (uint32_t)(now_ms - s_last_rx_ms) > GB_LINK_TIMEOUT_MS) {
    s_st.link_ok = 0; /* perte de liaison : LED conservées, confirmation remise à zéro */
    gb_decision_reset_confirmation(&s_dec);
    sync_state();
    send_event(GB_EV_LINK_TIMEOUT, 0);
  }
  if (s_demo_step && (int32_t)(now_ms - s_demo_next_ms) >= 0) {
    /* démo : pour chaque vecteur, deux prédictions puis "pas de main" */
    const uint8_t s = (uint8_t)(s_demo_step - 1);
    const uint8_t k = s / 3, phase = s % 3;
    if (k >= GB_N_TEST_VECTORS) {
      s_demo_step = 0;
      print_P(GB_PSTR("FIN DEMO\r\n"));
      return;
    }
    if (phase < 2)
      run_test_vector(k);
    else
      handle_no_hand(0);
    s_demo_step++;
    s_demo_next_ms = now_ms + GB_DEMO_STEP_MS;
  }
}

const gb_state_t* gb_core_state(void) {
  sync_state();
  return &s_st;
}

uint32_t gb_core_model_id(void) { return GB_MODEL_ID; }

void gb_core_set_text_mode(uint8_t on) { s_st.text_mode = on; }
