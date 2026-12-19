/* COUNTERPOINT CPT1 stream interpreter. No native struct serialization. */
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef CP_BENCH
#include <time.h>
#endif

#ifndef CP_CAPACITY
#define CP_CAPACITY 39
#endif
#if CHAR_BIT != 8 || CP_CAPACITY < 1 || CP_CAPACITY > 39
#error "CPT1 needs 8-bit bytes and 1..39 states"
#endif

enum { EVENTS = 13, RAW = 52, HEADER = 8, ROW = 2 * EVENTS, SAVE_SIZE = 13 };
static uint8_t machine[HEADER + ROW * CP_CAPACITY], lookup[RAW];

/* The returned cell contains next state followed by emitted action. */
static const uint8_t *step(uint8_t state, uint8_t event)
{
    return machine + HEADER + ROW * state + 2 * event;
}

static size_t read_blob(const char *path, uint8_t *dst, size_t capacity)
{
    FILE *f = fopen(path, "rb");
    size_t n;
    if (!f) return 0;
    n = fread(dst, 1, capacity, f);
    if (fgetc(f) != EOF || ferror(f)) n = 0;
    if (fclose(f)) n = 0;
    return n;
}

static int valid_table(size_t size)
{
    size_t i;
    if (size < HEADER || memcmp(machine, "CPT1", 4) || !machine[4] ||
        machine[4] > CP_CAPACITY || machine[5] != EVENTS ||
        machine[6] || machine[7] || size != HEADER + ROW * (size_t)machine[4])
        return 0;
    for (i = HEADER; i < size; i += 2) {
        if (machine[i] >= machine[4] || machine[i + 1] >= 4) return 0;
        if ((i - HEADER) % ROW == ROW - 2 && (machine[i] || machine[i + 1]))
            return 0;
    }
    return 1;
}

/* FNV-1a binds the save to these exact inputs. Accidental corruption only. */
static uint32_t checksum(uint32_t h, const uint8_t *p, size_t n)
{
    while (n--) h = (h ^ *p++) * UINT32_C(16777619);
    return h;
}

static void store32(uint8_t *p, uint32_t v)
{
    unsigned i;
    for (i = 0; i < 4; ++i) p[i] = (uint8_t)(v >> (8 * i));
}

static uint32_t load32(const uint8_t *p)
{
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int fail(const char *why)
{
    fprintf(stderr, "counterpoint: %s\n", why);
    return EXIT_FAILURE;
}

#ifdef CP_BENCH
/* Built separately. The sample buffer is absent from the deployed interpreter. */
static int benchmark(FILE *input, int raw)
{
    uint8_t sample[256], state = 0;
    uint32_t digest = 0;
    size_t i, n = fread(sample, 1, sizeof sample, input);
    unsigned trial;
    if (n != sizeof sample) return fail("need 256 events for timing");
    for (trial = 0; trial < 32; ++trial) {
        unsigned blocks = 0;
        clock_t start = clock(), end;
        if (start == (clock_t)-1) return fail("clock unavailable");
        do {
            unsigned j;
            for (j = 0; j < 256; ++j) {
                for (i = 0; i < n; ++i) {
                    uint8_t x = sample[i];
                    const uint8_t *cell = step(state, raw ? lookup[x] : x);
                    state = cell[0];
                    digest += cell[1];
                }
            }
            ++blocks;
            end = clock();
            if (end == (clock_t)-1) return fail("clock unavailable");
        } while (end - start < CLOCKS_PER_SEC / 100 + 1);
        /* Trial zero warms the machine. Observe the actions to prevent elision. */
        if (trial) printf("%.9f %lu\n", (double)(end - start) * 1e9 /
                          (CLOCKS_PER_SEC * 65536.0 * blocks), (unsigned long)digest);
    }
    return EXIT_SUCCESS;
}
#endif

int main(int argc, char **argv)
{
    uint8_t saved[SAVE_SIZE] = {'C','P','S','1'}, state = 0;
    uint32_t cursor = 0, length = 0, tag;
    FILE *input, *trace;
    size_t table_size, i;
    int x, raw, save, resume;
    save = argc == 8 && !strcmp(argv[5], "--save");
    resume = argc == 7 && !strcmp(argv[5], "--resume");
    if (argc != 5 && !save && !resume)
        return fail("TABLE EVENTS TRACE LOOKUP|- [--save COUNT FILE | --resume FILE]");
    table_size = read_blob(argv[1], machine, sizeof machine);
    if (!valid_table(table_size)) return fail("invalid table");
    raw = strcmp(argv[4], "-") != 0;
    if (raw) {
        if (read_blob(argv[4], lookup, RAW) != RAW) return fail("invalid lookup size");
        for (i = 0; i < RAW; ++i)
            if (lookup[i] >= EVENTS) return fail("invalid lookup entry");
    }
    /* The immutable input file is validated before producing any output.
       Its contents are never supplied to step() except one current event. */
    input = fopen(argv[2], "rb");
    if (!input) return fail("opening events");
    tag = checksum(UINT32_C(2166136261), machine, table_size);
    tag = (tag ^ (unsigned)raw) * UINT32_C(16777619);
    if (raw) tag = checksum(tag, lookup, RAW);
    while ((x = fgetc(input)) != EOF) {
        if (x >= (raw ? RAW : EVENTS) || length == INT32_MAX)
            return fail("invalid or oversized events");
        tag = (tag ^ (unsigned)x) * UINT32_C(16777619);
        ++length;
    }
    if (ferror(input)) return fail("reading events");
    if (resume) {
        if (read_blob(argv[6], saved, SAVE_SIZE) != SAVE_SIZE ||
            memcmp(saved, "CPS1", 4) || saved[4] >= machine[4] ||
            load32(saved + 5) > length ||
            load32(saved + 9) != checksum(tag, saved, 9))
            return fail("invalid checkpoint or changed input");
        state = saved[4];
        cursor = load32(saved + 5);
    }
    if (save) {
        unsigned long count;
        if (!argv[6][0] || strspn(argv[6], "0123456789") != strlen(argv[6]))
            return fail("invalid count");
        errno = 0;
        count = strtoul(argv[6], NULL, 10);
        if (errno || count > length) return fail("count out of range");
        length = (uint32_t)count;
    }
    if (fseek(input, (long)cursor, SEEK_SET)) return fail("seeking events");
#ifdef CP_BENCH
    if (argc == 5) return benchmark(input, raw);
#endif
    trace = fopen(argv[3], "wb");
    if (!trace) return fail("opening trace");
    for (; cursor < length; ++cursor) {
        const uint8_t *cell;
        x = fgetc(input);
        if (x == EOF || x >= (raw ? RAW : EVENTS)) return fail("input changed");
        cell = step(state, raw ? lookup[x] : (uint8_t)x);
        state = cell[0];
        if (fwrite(cell, 1, 2, trace) != 2) return fail("writing trace");
    }
    if (fclose(input) || fclose(trace)) return fail("closing stream");
    if (save) {
        FILE *f;
        saved[4] = state;
        store32(saved + 5, cursor);
        store32(saved + 9, checksum(tag, saved, 9));
        f = fopen(argv[7], "wb");
        if (!f || fwrite(saved, 1, SAVE_SIZE, f) != SAVE_SIZE || fclose(f))
            return fail("writing checkpoint");
    }
    return EXIT_SUCCESS;
}
