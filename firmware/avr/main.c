/*
 * GestBot — firmware « bare-metal » ATmega328P (Arduino Uno), compilé avec avr-gcc.
 *
 * Même cœur que le sketch Arduino (firmware/inference) ; seule la couche matérielle
 * change (registres au lieu de l'API Arduino). Il sert à :
 *   - mesurer Flash / RAM / pile / temps d'inférence sans arduino-cli ;
 *   - tester le firmware compilé dans un ATmega328P simulé (simavr) ;
 *   - fournir un .hex prêt pour Wokwi et avrdude.
 * Le firmware de référence pour le téléversement reste firmware/arduino/gestbot/gestbot.ino.
 *
 * Broches : D9 = PB1 = LED rouge (gauche), D10 = PB2 = jaune (centre), D11 = PB3 = verte (droite).
 * UART : 115200 bauds 8N1 (U2X, UBRR = 16).
 */
#include <avr/interrupt.h>
#include <avr/io.h>
#include <stdint.h>

#include "gb_core.h"

#ifndef F_CPU
#define F_CPU 16000000UL
#endif

#define LED_MASK_PORTB ((1 << PB1) | (1 << PB2) | (1 << PB3))
#define RX_SIZE 64

static volatile uint8_t rx_buf[RX_SIZE];
static volatile uint8_t rx_head, rx_tail;
static volatile uint32_t t0_ovf;

/* --- peinture de la pile : permet de mesurer la pile maximale réellement utilisée --- */
extern uint8_t _end;
extern uint8_t __stack;
void gb_paint_stack(void) __attribute__((naked, used, section(".init3")));
void gb_paint_stack(void) {
  uint8_t* p = &_end;
  while (p <= &__stack) *p++ = 0xC5;
}

ISR(USART_RX_vect) {
  const uint8_t b = UDR0;
  const uint8_t next = (uint8_t)((rx_head + 1) & (RX_SIZE - 1));
  if (next != rx_tail) {
    rx_buf[rx_head] = b;
    rx_head = next;
  }
}

ISR(TIMER0_OVF_vect) { t0_ovf++; }

static uint32_t micros_now(void) {
  uint32_t ovf;
  uint8_t t, sreg = SREG;
  cli();
  ovf = t0_ovf;
  t = TCNT0;
  if ((TIFR0 & (1 << TOV0)) && t < 255) ovf++;
  SREG = sreg;
  return ((ovf << 8) + t) * 4UL; /* prescaler 64 @16 MHz → 4 µs par tick */
}

static uint32_t millis_now(void) { return micros_now() / 1000UL; }

static void hal_write(const uint8_t* d, uint8_t n) {
  while (n--) {
    while (!(UCSR0A & (1 << UDRE0))) {
    }
    UDR0 = *d++;
  }
}

static void hal_leds(uint8_t m) {
  uint8_t v = PORTB & (uint8_t)~LED_MASK_PORTB;
  if (m & 1) v |= (1 << PB1);
  if (m & 2) v |= (1 << PB2);
  if (m & 4) v |= (1 << PB3);
  PORTB = v;
}

static const gb_hal_t HAL = {hal_write, hal_leds, micros_now};

int main(void) {
  DDRB |= LED_MASK_PORTB;
  PORTB &= (uint8_t)~LED_MASK_PORTB; /* LED éteintes */
  TCCR0A = 0;
  TCCR0B = (1 << CS01) | (1 << CS00); /* prescaler 64 */
  TIMSK0 = (1 << TOIE0);
  UCSR0A = (1 << U2X0);
  UBRR0 = 16; /* 115200 bauds @16 MHz (U2X) */
  UCSR0B = (1 << RXEN0) | (1 << TXEN0) | (1 << RXCIE0);
  UCSR0C = (1 << UCSZ01) | (1 << UCSZ00);
  sei();
  gb_core_init(&HAL, millis_now());
  for (;;) {
    while (rx_tail != rx_head) {
      const uint8_t b = rx_buf[rx_tail];
      rx_tail = (uint8_t)((rx_tail + 1) & (RX_SIZE - 1));
      gb_core_feed(b, millis_now());
    }
    gb_core_tick(millis_now());
  }
}
