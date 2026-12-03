#include "texkey.h"

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

#define XXH_INLINE_ALL
#include "../third_party/xxhash/xxhash.h"

enum { FORMAT_32 = 0x00, FORMAT_16 = 0x02, FORMAT_16S = 0x0A, FORMAT_8 = 0x13 };
enum { BLOCK_BYTES = 256, MAX_LOG2 = 15 };

#define SIXTEEN_BIT_MARK 0x80000000u

#define X(n) (1u << (n))
#define Y(n) (1u << ((n) + 4))

typedef struct BlockOrder {
    int width, height, texel_bytes;
    u8 digits[8];
} BlockOrder;

static const BlockOrder order_32 = {8, 8, 4, {X(0), Y(0), X(1), X(2), Y(1), Y(2)}};
static const BlockOrder order_16 = {16, 8, 2, {X(3), X(0), Y(0), X(1), X(2), Y(1), Y(2)}};
static const BlockOrder order_8 = {16, 16, 1, {Y(1), X(3), X(0), Y(0), X(1), X(2) | Y(1) | Y(2), Y(2), Y(3)}};

static unsigned block_position(const BlockOrder *order, int x, int y) {
    unsigned coords = (unsigned)x | (unsigned)y << 4;
    unsigned position = 0;
    for (int d = 0; d < 8; d++) {
        unsigned odd = 0;
        for (unsigned rest = coords & order->digits[d]; rest; rest >>= 1) odd ^= rest & 1;
        position |= odd << d;
    }
    return position;
}

static void store_le(u8 *out, u32 value, int bytes) {
    for (int i = 0; i < bytes; i++) out[i] = (u8)(value >> (8 * i));
}

static u64 hash_blocks(const u32 *texels, int stride, int width, int height, const BlockOrder *order) {
    u8 offsets[BLOCK_BYTES];
    u8 block[BLOCK_BYTES];
    XXH3_state_t state;
    for (int y = 0; y < order->height; y++)
        for (int x = 0; x < order->width; x++)
            offsets[y * order->width + x] = (u8)(block_position(order, x, y) * (unsigned)order->texel_bytes);
    XXH3_INITSTATE(&state);
    XXH3_64bits_reset(&state);
    for (int top = 0; top < height; top += order->height) {
        for (int left = 0; left < width; left += order->width) {
            const u8 *offset = offsets;
            for (int y = 0; y < order->height; y++) {
                const u32 *row = texels + (ptrdiff_t)(top + y) * stride + left;
                for (int x = 0; x < order->width; x++) store_le(block + *offset++, row[x], order->texel_bytes);
            }
            XXH3_64bits_update(&state, block, sizeof block);
        }
    }
    return XXH3_64bits_digest(&state);
}

static u64 hash_rows(const u32 *texels, int stride, int width, int height, int texel_bytes) {
    u8 pending[BLOCK_BYTES];
    size_t used = 0;
    XXH3_state_t state;
    XXH3_INITSTATE(&state);
    XXH3_64bits_reset(&state);
    for (int y = 0; y < height; y++) {
        const u32 *row = texels + (ptrdiff_t)y * stride;
        for (int x = 0; x < width; x++) {
            store_le(pending + used, row[x], texel_bytes);
            used += (size_t)texel_bytes;
            if (used == sizeof pending) {
                XXH3_64bits_update(&state, pending, used);
                used = 0;
            }
        }
    }
    XXH3_64bits_update(&state, pending, used);
    return XXH3_64bits_digest(&state);
}

static u64 hash_image(const u32 *texels, int stride, int width, int height, const BlockOrder *order) {
    if (width < order->width || height < order->height)
        return hash_rows(texels, stride, width, height, order->texel_bytes);
    return hash_blocks(texels, stride, width, height, order);
}

static u32 raster_format(const Ps2Raster *r) {
    return (u32)(r->tex0 >> 20) & 0x3F;
}

static bool is_16_bit(u32 format) {
    return format == FORMAT_16 || format == FORMAT_16S;
}

static int log2_exact(int size) {
    for (int n = 0; n <= MAX_LOG2; n++)
        if (size == 1 << n) return n;
    return -1;
}

static u32 key_bits(u32 format, int width, int height) {
    u32 bits = format | (u32)log2_exact(width) << 6 | (u32)log2_exact(height) << 10;
    return is_16_bit(format) ? bits | SIXTEEN_BIT_MARK : bits;
}

static u32 *alloc_texels(int width, int height) {
    size_t count = (size_t)width * (size_t)height;
    if (count > SIZE_MAX / sizeof(u32)) return NULL;
    return malloc(count * sizeof(u32));
}

bool texkey_of(const Ps2Raster *r, TexKey *key) {
    u32 format = raster_format(r);
    int width = tex0_width(r->tex0), height = tex0_height(r->tex0);
    if (format != FORMAT_32 && format != FORMAT_8 && !is_16_bit(format)) return false;
    u32 *texels = alloc_texels(width, height);
    if (!texels) return false;
    TexKey made = {0, 0, key_bits(format, width, height)};
    if (format == FORMAT_8) {
        u32 palette[256];
        texels_stored(r, texels);
        made.texels = hash_image(texels, width, width, height, &order_8);
        texels_palette(r, palette);
        made.palette = hash_rows(palette, 256, 256, 1, 4);
    } else {
        texels_decode(r, texels);
        made.texels = format == FORMAT_32 ? hash_image(texels, width, width, height, &order_32)
                                          : hash_rows(texels, width, width, height, 4);
    }
    free(texels);
    *key = made;
    return true;
}

bool texkey_old(const Ps2Raster *r, TexKey *key) {
    u32 format = raster_format(r);
    int width = tex0_width(r->tex0), height = tex0_height(r->tex0);
    if (!is_16_bit(format) || width < order_16.width || height < order_16.height) return false;
    u32 *texels = alloc_texels(width, height);
    if (!texels) return false;
    texels_stored(r, texels);
    *key = (TexKey){hash_blocks(texels, width, width, height, &order_16), 0, key_bits(format, width, height)};
    free(texels);
    return true;
}

bool texkey_of_image(const u32 *texels, int stride, int width, int height, TexKey *key) {
    if (log2_exact(width) < 0 || log2_exact(height) < 0) return false;
    *key = (TexKey){hash_image(texels, stride, width, height, &order_32), 0, key_bits(FORMAT_32, width, height)};
    return true;
}

void texkey_name(const TexKey *key, char out[TEXKEY_NAME_SIZE]) {
    if (key->palette)
        snprintf(out, TEXKEY_NAME_SIZE, "%" PRIx64 "-%" PRIx64 "-%08" PRIx32, key->texels, key->palette, key->bits);
    else
        snprintf(out, TEXKEY_NAME_SIZE, "%" PRIx64 "-%08" PRIx32, key->texels, key->bits);
}

static int hex_digit(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static const char *read_field(const char *text, u64 *value) {
    int count = 0;
    *value = 0;
    for (int digit; (digit = hex_digit(*text)) >= 0; text++) {
        if (++count > 16) return NULL;
        *value = *value << 4 | (u64)digit;
    }
    return count ? text : NULL;
}

bool texkey_parse(const char *file, TexKey *key) {
    u64 fields[3];
    int count = 0;
    for (;;) {
        file = read_field(file, &fields[count]);
        if (!file) return false;
        count++;
        if (*file == '.') break;
        if (*file != '-' || count == 3) return false;
        file++;
    }
    if (count < 2 || fields[count - 1] > UINT32_MAX) return false;
    *key = (TexKey){fields[0], count == 3 ? fields[1] : 0, (u32)fields[count - 1] & ~TEXKEY_UNUSED_BITS};
    return true;
}
