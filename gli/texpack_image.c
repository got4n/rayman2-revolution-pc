#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_STATIC
#define STBI_ONLY_PNG
#define STBI_ONLY_JPEG
#define STBI_ONLY_TGA
#define STBI_ONLY_BMP
#define STBI_NO_STDIO
#define STBI_MAX_DIMENSIONS 16384
#include "../third_party/stb/stb_image.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION
#define STB_IMAGE_WRITE_STATIC
#define STBI_WRITE_NO_STDIO
#include "../third_party/stb/stb_image_write.h"
#define BCDEC_STATIC
#define BCDEC_IMPLEMENTATION
#include "../third_party/bcdec/bcdec.h"

#include "texpack.h"

#define FILE_MAX (512 << 20)

static bool extension_is(const char *file, const char *extension) {
    const char *dot = strrchr(file, '.');
    if (!dot) return false;
    for (dot++; *dot && *extension; dot++, extension++)
        if ((*dot >= 'A' && *dot <= 'Z' ? *dot + 32 : *dot) != *extension) return false;
    return !*dot && !*extension;
}

bool texpack_image_name(const char *file) {
    static const char *const known[] = {"png", "dds", "jpg", "jpeg", "tga", "bmp"};
    for (size_t i = 0; i < sizeof known / sizeof *known; i++)
        if (extension_is(file, known[i])) return true;
    return false;
}

static u8 *read_file(const char *path, size_t *size) {
    FILE *f = revo_fopen(path, "rb");
    if (!f) return NULL;
    u8 *bytes = NULL;
    if (fseek(f, 0, SEEK_END) == 0) {
        const long n = ftell(f);
        if (n > 0 && n <= FILE_MAX && fseek(f, 0, SEEK_SET) == 0 && (bytes = malloc((size_t)n))) {
            *size = (size_t)n;
            if (fread(bytes, 1, *size, f) != *size) {
                free(bytes);
                bytes = NULL;
            }
        }
    }
    fclose(f);
    return bytes;
}

static u32 word(const u8 *p) { return (u32)p[0] | (u32)p[1] << 8 | (u32)p[2] << 16 | (u32)p[3] << 24; }

#define FOURCC(a, b, c, d) ((u32)(a) | (u32)(b) << 8 | (u32)(c) << 16 | (u32)(d) << 24)

static u32 *read_dds(const u8 *file, size_t size, int *width, int *height) {
    enum { BC1 = 1, BC2, BC3, BC7, RGBA, BGRA, BGRX } format = 0;
    if (size < 128 || word(file) != FOURCC('D', 'D', 'S', ' ')) return NULL;
    const u32 h = word(file + 12), w = word(file + 16), flags = word(file + 80), code = word(file + 84);
    size_t at = 128;
    if (w == 0 || h == 0 || w > 16384 || h > 16384) return NULL;
    if (flags & 4) {
        if (code == FOURCC('D', 'X', 'T', '1')) format = BC1;
        else if (code == FOURCC('D', 'X', 'T', '2') || code == FOURCC('D', 'X', 'T', '3')) format = BC2;
        else if (code == FOURCC('D', 'X', 'T', '4') || code == FOURCC('D', 'X', 'T', '5')) format = BC3;
        else if (code == FOURCC('D', 'X', '1', '0') && size >= 148) {
            at = 148;
            switch (word(file + 128)) {
            case 70: case 71: case 72: format = BC1; break;
            case 73: case 74: case 75: format = BC2; break;
            case 76: case 77: case 78: format = BC3; break;
            case 97: case 98: case 99: format = BC7; break;
            case 27: case 28: case 29: format = RGBA; break;
            case 87: case 90: case 91: format = BGRA; break;
            case 88: case 92: case 93: format = BGRX; break;
            default: break;
            }
        }
    } else if (word(file + 88) == 32) {
        const u32 red = word(file + 92), alpha = flags & 1 ? word(file + 104) : 0;
        if (red == 0xFF && alpha == 0xFF000000u) format = RGBA;
        else if (red == 0xFF0000) format = alpha == 0xFF000000u ? BGRA : BGRX;
    }
    if (!format) return NULL;
    const size_t blocks = (size_t)((w + 3) / 4) * ((h + 3) / 4);
    const size_t need = format >= RGBA ? (size_t)w * h * 4 : blocks * (format == BC1 ? 8 : 16);
    if (size - at < need) return NULL;
    u32 *out = malloc((size_t)w * h * 4);
    if (!out) return NULL;
    const u8 *in = file + at;
    if (format >= RGBA) {
        for (size_t i = 0; i < (size_t)w * h; i++) {
            const u32 c = word(in + i * 4);
            out[i] = format == RGBA ? c
                                    : (c & 0xFF00) | (c >> 16 & 0xFF) | (c & 0xFF) << 16 |
                                          (format == BGRA ? c & 0xFF000000u : 0x80000000u);
        }
    } else {
        for (u32 y = 0; y < h; y += 4)
            for (u32 x = 0; x < w; x += 4) {
                u32 block[16];
                if (format == BC1) bcdec_bc1(in, block, 16);
                else if (format == BC2) bcdec_bc2(in, block, 16);
                else if (format == BC3) bcdec_bc3(in, block, 16);
                else bcdec_bc7(in, block, 16);
                in += format == BC1 ? 8 : 16;
                for (u32 j = 0; j < 4 && y + j < h; j++)
                    for (u32 i = 0; i < 4 && x + i < w; i++) out[(size_t)(y + j) * w + x + i] = block[j * 4 + i];
            }
    }
    *width = (int)w;
    *height = (int)h;
    return out;
}

u32 *texpack_image_read(const char *path, int *width, int *height) {
    size_t size;
    u8 *file = read_file(path, &size);
    if (!file) return NULL;
    u32 *texels;
    int channels;
    if (extension_is(path, "dds")) texels = read_dds(file, size, width, height);
    else texels = (u32 *)stbi_load_from_memory(file, (int)size, width, height, &channels, 4);
    free(file);
    return texels;
}

static void write_bytes(void *to, void *data, int size) { fwrite(data, 1, (size_t)size, to); }

bool texpack_image_write(const char *path, const u32 *texels, int width, int height) {
    FILE *f = revo_fopen(path, "wb");
    if (!f) return false;
    const bool ok = stbi_write_png_to_func(write_bytes, f, width, height, 4, texels, width * 4) != 0;
    return (fclose(f) == 0) & ok;
}
