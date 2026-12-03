#ifndef GLI_TEXKEY_H
#define GLI_TEXKEY_H

#include "texels.h"

typedef struct TexKey {
    u64 texels, palette;
    u32 bits;
} TexKey;

#define TEXKEY_UNUSED_BITS 0x4000u

bool texkey_of(const Ps2Raster *r, TexKey *key);
bool texkey_old(const Ps2Raster *r, TexKey *key);
bool texkey_of_image(const u32 *texels, int stride, int width, int height, TexKey *key);

#define TEXKEY_NAME_SIZE 64
void texkey_name(const TexKey *key, char out[TEXKEY_NAME_SIZE]);
bool texkey_parse(const char *file, TexKey *key);

#endif
