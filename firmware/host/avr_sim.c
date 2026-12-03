/*
 * GestBot — banc de test « firmware compilé dans un ATmega328P simulé » (libsimavr).
 *
 * Exécute l'ELF AVR réel, injecte des octets sur l'UART à des instants donnés,
 * enregistre les octets émis et chaque changement des broches LED (PB1..PB3),
 * puis mesure la pile maximale (motif 0xC5 peint au démarrage par le firmware).
 *
 * Usage : avr_sim <firmware.elf> <entrees.bin> <prefixe_sortie> <adresse__end> [duree_ms]
 *   entrees.bin : suite de [u32 t_ms LE][u8 n][n octets]
 *   sorties     : <prefixe>.tx (octets bruts), <prefixe>.leds (cycle masque), <prefixe>.json
 * Il s'agit d'une SIMULATION (cycle-accurate pour le cœur AVR), pas d'une mesure sur carte.
 */
#include <simavr/avr_ioport.h>
#include <simavr/avr_uart.h>
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <simavr/sim_irq.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FREQ 16000000ULL
#define CYCLES_PER_BYTE 1400ULL /* ~87 µs @115200 bauds + marge */

static FILE *f_tx, *f_leds;
static avr_t* avr;
static uint8_t last_leds = 0xFF;
static unsigned long tx_count;

static void on_uart_out(struct avr_irq_t* irq, uint32_t value, void* param) {
  (void)irq;
  (void)param;
  uint8_t b = (uint8_t)value;
  fwrite(&b, 1, 1, f_tx);
  tx_count++;
}

static void on_portb(struct avr_irq_t* irq, uint32_t value, void* param) {
  (void)irq;
  (void)param;
  uint8_t m = 0;
  if (value & (1 << 1)) m |= 1;
  if (value & (1 << 2)) m |= 2;
  if (value & (1 << 3)) m |= 4;
  if (m != last_leds) {
    fprintf(f_leds, "%llu %u\n", (unsigned long long)avr->cycle, m);
    last_leds = m;
  }
}

typedef struct {
  uint64_t cycle;
  uint8_t byte;
} ev_t;

int main(int argc, char** argv) {
  if (argc < 5) {
    fprintf(stderr, "usage: %s fw.elf in.bin out_prefix end_addr [duration_ms]\n", argv[0]);
    return 2;
  }
  const char *elf = argv[1], *in = argv[2], *pre = argv[3];
  unsigned end_addr = (unsigned)strtoul(argv[4], NULL, 0);
  unsigned long extra_ms = argc > 5 ? strtoul(argv[5], NULL, 0) : 200;

  /* lecture des entrées */
  FILE* fi = fopen(in, "rb");
  if (!fi) return perror("in"), 2;
  size_t cap = 1 << 16, n = 0;
  ev_t* ev = malloc(cap * sizeof(ev_t));
  uint64_t next_free = 0, last_cycle = 0;
  for (;;) {
    uint32_t t;
    uint8_t k;
    if (fread(&t, 4, 1, fi) != 1 || fread(&k, 1, 1, fi) != 1) break;
    uint64_t c = (uint64_t)t * (FREQ / 1000);
    if (c < next_free) c = next_free;
    for (uint8_t i = 0; i < k; i++) {
      int ch = fgetc(fi);
      if (ch < 0) break;
      if (n == cap) ev = realloc(ev, (cap *= 2) * sizeof(ev_t));
      ev[n].cycle = c;
      ev[n].byte = (uint8_t)ch;
      n++;
      c += CYCLES_PER_BYTE;
    }
    next_free = c;
    last_cycle = c;
  }
  fclose(fi);

  char path[1024];
  snprintf(path, sizeof path, "%s.tx", pre);
  f_tx = fopen(path, "wb");
  snprintf(path, sizeof path, "%s.leds", pre);
  f_leds = fopen(path, "w");

  elf_firmware_t fw;
  memset(&fw, 0, sizeof fw);
  if (elf_read_firmware(elf, &fw) != 0) return fprintf(stderr, "ELF illisible\n"), 2;
  avr = avr_make_mcu_by_name("atmega328p");
  if (!avr) return fprintf(stderr, "MCU inconnu\n"), 2;
  avr_init(avr);
  avr->frequency = FREQ;
  avr->log = 0;
  avr_load_firmware(avr, &fw);

  uint32_t flags = 0;
  avr_ioctl(avr, AVR_IOCTL_UART_GET_FLAGS('0'), &flags);
  flags &= ~AVR_UART_FLAG_STDIO;
  avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &flags);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT), on_uart_out, NULL);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), IOPORT_IRQ_PIN_ALL), on_portb, NULL);
  avr_irq_t* uart_in = avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_INPUT);

  uint64_t stop = last_cycle + extra_ms * (FREQ / 1000);
  size_t i = 0;
  int state = cpu_Running;
  while (avr->cycle < stop && state != cpu_Done && state != cpu_Crashed) {
    while (i < n && ev[i].cycle <= avr->cycle) avr_raise_irq(uart_in, ev[i++].byte);
    state = avr_run(avr);
  }

  /* pile : premier octet modifié au-dessus de _end */
  unsigned ramend = 0x8FF, lowest = ramend + 1;
  for (unsigned a = end_addr; a <= ramend; a++)
    if (avr->data[a] != 0xC5) {
      lowest = a;
      break;
    }
  snprintf(path, sizeof path, "%s.json", pre);
  FILE* fj = fopen(path, "w");
  fprintf(fj,
          "{\"cycles\": %llu, \"sim_ms\": %.3f, \"tx_bytes\": %lu, \"inputs_sent\": %zu, "
          "\"inputs_total\": %zu, \"stack_lowest_addr\": %u, \"stack_max_bytes\": %u, \"state\": %d}\n",
          (unsigned long long)avr->cycle, avr->cycle / 16000.0, tx_count, i, n, lowest,
          lowest <= ramend ? ramend - lowest + 1 : 0, state);
  fclose(fj);
  fclose(f_tx);
  fclose(f_leds);
  return state == cpu_Crashed ? 1 : 0;
}
