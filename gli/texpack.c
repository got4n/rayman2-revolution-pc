#include <dirent.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#endif

#include "render_vk.h"
#include "mods.h"
#include "texpack.h"

#define BUCKETS 8192
#define WORKERS 4
#define FOLDERS_DEEP 8
#define WAITING_MAX ((size_t)512 << 20)

enum { ENTRY_IDLE, ENTRY_QUEUED, ENTRY_READING, ENTRY_READY, ENTRY_FAILED };

struct PackEntry {
    TexKey key;
    char *path;
    bool own;
    int state;
    bool drawn;
    PackImage image;
    PackEntry *same_bucket;
    PackEntry *next;
};

static PackEntry *g_buckets[BUCKETS];
static PackEntry *g_queue;
static size_t g_waiting;
static u32 g_files;
static bool g_scanned, g_workers;
static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_work = PTHREAD_COND_INITIALIZER;

bool texpack_on(void) { return revo_set(REVO_SET_TEXTURE_PACK) != 0; }

bool texpack_dumps(void) { return revo_set(REVO_SET_DUMP_TEXTURES) != 0; }

bool texpack_any(void) {
    if (!g_scanned) texpack_scan();
    return g_files != 0;
}

static void make_folder(const char *path) {
#ifdef _WIN32
    _mkdir(path);
#else
    mkdir(path, 0755);
#endif
}

void revo_textures_dir(char *out, size_t size) {
    const char *chosen = getenv("REVO_TEXTURES");
    if (chosen && *chosen) {
        snprintf(out, size, "%s", chosen);
        return;
    }
    char user[1024];
    revo_user_dir(user, sizeof user);
    snprintf(out, size, "%s/textures", user);
}

void revo_textures_make(char *out, size_t size, const char *what) {
    char dir[1100];
    revo_textures_dir(dir, sizeof dir);
    make_folder(dir);
    snprintf(out, size, "%s/%s", dir, revo_game()->code);
    make_folder(out);
    snprintf(out, size, "%s/%s/%s", dir, revo_game()->code, what);
    make_folder(out);
}

static PackEntry **bucket(const TexKey *key) {
    return &g_buckets[(key->texels ^ key->palette >> 7 ^ key->bits) % BUCKETS];
}

static PackEntry *entry(const TexKey *key) {
    for (PackEntry *e = *bucket(key); e; e = e->same_bucket)
        if (e->key.texels == key->texels && e->key.palette == key->palette && e->key.bits == key->bits) return e;
    return NULL;
}

static void drop_image(PackEntry *e) {
    if (e->state == ENTRY_READY) {
        g_waiting -= e->image.bytes;
        free(e->image.chain);
        e->image = (PackImage){0};
        e->state = ENTRY_IDLE;
    }
}

static void add_file(const char *folder, const char *file, bool own) {
    TexKey key;
    if (!texkey_parse(file, &key)) return;
    PackEntry *e = entry(&key);
    if (!e) {
        e = calloc(1, sizeof *e);
        if (!e) return;
        e->key = key;
        e->same_bucket = *bucket(&key);
        *bucket(&key) = e;
    }
    const size_t size = strlen(folder) + strlen(file) + 2;
    char *path = malloc(size);
    if (!path) return;
    snprintf(path, size, "%s/%s", folder, file);
    if (e->path && (e->own != own ? e->own : strcmp(e->path, path) <= 0)) {
        free(path);
        return;
    }
    if (!e->path) g_files++;
    free(e->path);
    e->path = path;
    e->own = own;
}

static bool same_word(const char *a, const char *b) {
    for (; *a && *b; a++, b++)
        if ((*a >= 'A' && *a <= 'Z' ? *a + 32 : *a) != (*b >= 'A' && *b <= 'Z' ? *b + 32 : *b)) return false;
    return *a == *b;
}

static void scan(const char *folder, bool own, int deep) {
    DIR *d = opendir(folder);
    if (!d) return;
    for (struct dirent *e; (e = readdir(d));) {
        const char *name = e->d_name;
        if (name[0] == '.') continue;
        if (texpack_image_name(name)) {
            add_file(folder, name, own);
            continue;
        }
        if (deep <= 0 || same_word(name, "dumps")) continue;
        char path[1400];
        struct stat st;
        if ((size_t)snprintf(path, sizeof path, "%s/%s", folder, name) >= sizeof path) continue;
        if (stat(path, &st) == 0 && (st.st_mode & S_IFMT) == S_IFDIR)
            scan(path, own || same_word(name, revo_game()->code), deep - 1);
    }
    closedir(d);
}

void texpack_scan(void) {
    char dir[1100];
    revo_textures_dir(dir, sizeof dir);
    pthread_mutex_lock(&g_lock);
    const u32 before = g_files;
    g_files = 0;
    for (PackEntry *e = g_queue, *next; e; e = next) {
        next = e->next;
        e->next = NULL;
        e->state = ENTRY_IDLE;
    }
    g_queue = NULL;
    for (u32 b = 0; b < BUCKETS; b++)
        for (PackEntry *e = g_buckets[b]; e; e = e->same_bucket) {
            drop_image(e);
            if (e->state == ENTRY_FAILED) e->state = ENTRY_IDLE;
            free(e->path);
            e->path = NULL;
        }
    scan(dir, false, FOLDERS_DEEP);
    if (!g_scanned || g_files != before) revo_log("[textures] %u replacement textures in %s", g_files, dir);
    g_scanned = true;
    pthread_mutex_unlock(&g_lock);
}

PackEntry *texpack_find(const TexKey *key) {
    if (!g_scanned) texpack_scan();
    pthread_mutex_lock(&g_lock);
    PackEntry *e = entry(key);
    if (e && !e->path) e = NULL;
    pthread_mutex_unlock(&g_lock);
    return e;
}

static u32 *read_texels(const char *path, int *width, int *height) {
    u32 *texels = texpack_image_read(path, width, height);
    if (!texels) {
        revo_log("[textures] cannot read %s", path);
        return NULL;
    }
    while (*width > TEXPACK_MAX_SIZE || *height > TEXPACK_MAX_SIZE) {
        const int w = *width > 1 ? *width / 2 : 1, h = *height > 1 ? *height / 2 : 1;
        u32 *half = malloc((size_t)w * (size_t)h * 4);
        if (!half) break;
        vk_downsample(texels, *width, *height, half, w, h);
        free(texels);
        texels = half;
        *width = w;
        *height = h;
    }
    if (*width > TEXPACK_MAX_SIZE || *height > TEXPACK_MAX_SIZE) {
        free(texels);
        return NULL;
    }
    return texels;
}

static void *worker(void *unused) {
    (void)unused;
    pthread_mutex_lock(&g_lock);
    for (;;) {
        while (!g_queue) pthread_cond_wait(&g_work, &g_lock);
        PackEntry *e = g_queue;
        g_queue = e->next;
        e->next = NULL;
        if (!e->drawn && g_waiting >= WAITING_MAX) {
            e->state = ENTRY_IDLE;
            continue;
        }
        char *path = e->path ? strdup(e->path) : NULL;
        e->state = ENTRY_READING;
        pthread_mutex_unlock(&g_lock);
        PackImage image = {0};
        if (path) {
            u32 *texels = read_texels(path, &image.width, &image.height);
            if (texels) image.chain = vk_mip_chain(texels, image.width, image.height, &image.bytes, &image.cut_out);
            free(texels);
            free(path);
        }
        pthread_mutex_lock(&g_lock);
        e->image = image;
        e->state = image.chain ? ENTRY_READY : ENTRY_FAILED;
        g_waiting += image.bytes;
    }
    return NULL;
}

static void ask(PackEntry *e, bool drawn) {
    if (!g_workers) {
        g_workers = true;
        for (int i = 0; i < WORKERS; i++) {
            pthread_t t;
            if (pthread_create(&t, NULL, worker, NULL) == 0) pthread_detach(t);
        }
    }
    PackEntry **at = &g_queue;
    if (!drawn)
        while (*at) at = &(*at)->next;
    e->next = *at;
    *at = e;
    e->drawn = drawn;
    e->state = ENTRY_QUEUED;
    pthread_cond_signal(&g_work);
}

void texpack_prefetch(PackEntry *e) {
    pthread_mutex_lock(&g_lock);
    if (e->state == ENTRY_IDLE && e->path) ask(e, false);
    pthread_mutex_unlock(&g_lock);
}

bool texpack_take(PackEntry *e, PackImage *out) {
    pthread_mutex_lock(&g_lock);
    const bool ready = e->state == ENTRY_READY;
    if (ready) {
        *out = e->image;
        g_waiting -= e->image.bytes;
        e->image = (PackImage){0};
        e->state = ENTRY_IDLE;
    } else if (e->state == ENTRY_IDLE && e->path) {
        ask(e, true);
    } else if (e->state == ENTRY_QUEUED) {
        e->drawn = true;
    }
    pthread_mutex_unlock(&g_lock);
    return ready;
}

u32 *texpack_texels(PackEntry *e, int *width, int *height) {
    pthread_mutex_lock(&g_lock);
    char *path = e->path ? strdup(e->path) : NULL;
    pthread_mutex_unlock(&g_lock);
    u32 *texels = path ? read_texels(path, width, height) : NULL;
    free(path);
    return texels;
}

void texpack_dump(const TexKey *key, const u32 *texels, int width, int height) {
    static char folder[1300];
    if (!texpack_dumps()) return;
    if (!folder[0]) {
        revo_textures_make(folder, sizeof folder, "dumps");
        revo_log("[textures] the game's textures are written in %s", folder);
    }
    char name[TEXKEY_NAME_SIZE], path[1400];
    texkey_name(key, name);
    snprintf(path, sizeof path, "%s/%s.png", folder, name);
    FILE *f = revo_fopen(path, "rb");
    if (f) fclose(f);
    else if (!texpack_image_write(path, texels, width, height)) revo_log("[textures] cannot write %s", path);
}
