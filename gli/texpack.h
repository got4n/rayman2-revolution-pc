#ifndef GLI_TEXPACK_H
#define GLI_TEXPACK_H

#include "texkey.h"

typedef struct PackEntry PackEntry;

typedef struct PackImage {
    u8 *chain;
    size_t bytes;
    int width, height;
    bool cut_out;
} PackImage;

void texpack_scan(void);
PackEntry *texpack_find(const TexKey *key);
bool texpack_on(void);
bool texpack_any(void);
bool texpack_dumps(void);

void texpack_prefetch(PackEntry *e);
bool texpack_take(PackEntry *e, PackImage *out);
u32 *texpack_texels(PackEntry *e, int *width, int *height);

void texpack_dump(const TexKey *key, const u32 *texels, int width, int height);

#define TEXPACK_MAX_SIZE 4096
bool texpack_image_name(const char *file);
u32 *texpack_image_read(const char *path, int *width, int *height);
bool texpack_image_write(const char *path, const u32 *texels, int width, int height);

#endif
