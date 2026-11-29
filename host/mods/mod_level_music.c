/* Music in finished levels. Revolution plays ambiances instead of the levels' music when Rayman goes back to a
   level: a replay loads "<level>#DS1_Son", the same level whose sound events point to a copy of its sound bank
   with ambiances in place of the music, and the nine story revisits load "<level>$Revisite1#DS1_Son", whose bank
   has no music at all. With the mod on, a replay loads the level's own files (the only difference is the sound),
   and a revisit also loads the first visit's sound bank and plays its music where the revisit has an ambiance:
   when the level starts, and when Rayman enters a sector that changes the music. The game keeps the level's name
   (its scripts, saves and level index see the replay or the revisit as before). */
#include <stdint.h>
#include <string.h>
#include <strings.h>

#include "game_vars.h"
#include "../mods.h"
#include "../runtime.h"
#include "PC.h"

/* Rayman enters sector `sector` from sector `from` (their places among the level's sectors). */
typedef struct {
    uint8_t sector, from;
    uint32_t ambiance, music;
} Site;

/* A revisit: the first visit's sound bank, the level's start music (ambiance event -> first visit's event) and
   the sectors whose music changes. The events are the sound banks' (bank << 16 | index), read from the levels. */
typedef struct {
    const char *level;
    int32_t bank;
    uint32_t ambiance, music;
    Site sites[8];
} Revisit;

static const Revisit k_revisits[] = {
    {"Bast_20", 9, 0x00570002, 0x0009000C,
     {{0, 14, 0x00570004, 0x00090008}, {9, 8, 0x00570002, 0x0009000C}, {11, 10, 0x00570003, 0x00090007},
      {18, 0, 0x00570004, 0x00090009}, {21, 19, 0x00570004, 0x00090009}, {28, 8, 0x00570001, 0x00090006}}},
    {"Earth_10", 46, 0x006E0003, 0x002E000A,
     {{4, 6, 0x006E0002, 0x002E0024}, {8, 1, 0x006E0003, 0x002E000B}, {8, 12, 0x006E0003, 0x002E000B},
      {10, 3, 0x006E0003, 0x002E0006}, {12, 19, 0x006E0003, 0x002E000B}}},
    {"Earth_30", 49, 0x006F0002, 0x00310016, {{2, 0, 0x006F0001, 0x00310018}, {3, 17, 0x006F0001, 0x00310017}}},
    {"Glob_10", 28, 0x00700000, 0x001C003D, {{7, 8, 0x00700000, 0x001C003D}}},
    {"Glob_20", 29, 0x00710004, 0x001D0048, {{8, 5, 0x00710004, 0x001D004A}}},
    {"Learn_30", 6, 0x00720002, 0x00060038,
     {{0, 24, 0x00720002, 0x0006003A}, {1, 4, 0x00720002, 0x00060039}, {4, 26, 0x00720002, 0x0006003B},
      {22, 23, 0x00720002, 0x0006003B}, {26, 4, 0x00720004, 0x00060007}}},
    {"Learn_31", 8, 0x005F0002, 0x00080038,
     {{8, 20, 0x005F0004, 0x00080005}, {8, 1, 0x005F0001, 0x00080005}, {9, 12, 0x005F0004, 0x00080006},
      {9, 22, 0x005F0004, 0x00080005}, {10, 17, 0x005F0004, 0x00080005}, {13, 9, 0x005F0003, 0x00080005},
      {18, 2, 0x005F0001, 0x00080039}}},
    {"Learn_40", 59, 0x00730006, 0x003B0039,
     {{8, 7, 0x00730003, 0x003B003C}, {9, 8, 0x00730003, 0x003B003C}, {10, 9, 0x00730003, 0x003B003C},
      {30, 7, 0x00730003, 0x003B003B}}},
    {"Learn_60", 11, 0x00600003, 0x000B000B, {{5, 4, 0x00600002, 0x000B0037}}},
};

/* The revisit being played with its first visit's bank loaded, else NULL; the bank loaded for it, else -1. */
static const Revisit *g_revisit;
static int32_t g_loaded_bank = -1;

static void guest_string(PcAddress a, char *out, size_t size) {
    size_t n = 0;
    if (a)
        for (; n + 1 < size && rd8(a + (u32)n); n++) out[n] = (char)rd8(a + (u32)n);
    out[n] = 0;
}

int32_t pc_mod_level_music_files(PcAddress variant, PcAddress data_set) {
    char v[32], d[32];
    guest_string(variant, v, sizeof v);
    guest_string(data_set, d, sizeof d);
    if (!revo_mod(REVO_MOD_LEVEL_MUSIC) || strcasecmp(v, "default") || strcasecmp(d, "DS1_Son")) return 0;
    revo_log("[mods] music in finished levels: this replay loads the level's own files");
    return 1;
}

int32_t pc_mod_level_music_bank(PcAddress level, PcAddress variant) {
    char l[32], v[32];
    guest_string(level, l, sizeof l);
    guest_string(variant, v, sizeof v);
    g_revisit = NULL;
    if (!revo_mod(REVO_MOD_LEVEL_MUSIC) || strcasecmp(v, "Revisite1")) return -1;
    for (size_t i = 0; i < sizeof k_revisits / sizeof *k_revisits; i++)
        if (!strcasecmp(l, k_revisits[i].level)) {
            g_revisit = &k_revisits[i];
            revo_log("[mods] music in finished levels: this revisit also loads sound bank %d", g_revisit->bank);
            return g_revisit->bank;
        }
    return -1;
}

void pc_mod_level_music_bank_loaded(int32_t loaded) {
    if (!g_revisit) return;
    g_loaded_bank = g_revisit->bank;
    if (!loaded) {
        revo_log("[mods] music in finished levels: sound bank %d could not be loaded", g_revisit->bank);
        g_revisit = NULL;
    }
}

int32_t pc_mod_level_music_leave(void) {
    const int32_t bank = g_loaded_bank;
    g_revisit = NULL;
    g_loaded_bank = -1;
    return bank;
}

int32_t pc_mod_level_music_active(void) { return g_revisit != NULL; }

uint32_t pc_mod_level_music_event(uint32_t event, int32_t sector, int32_t from) {
    if (!g_revisit) return 0;
    if (sector < 0) return event == g_revisit->ambiance ? g_revisit->music : 0;
    for (int i = 0; i < 8 && g_revisit->sites[i].ambiance; i++) {
        const Site *s = &g_revisit->sites[i];
        if (s->sector == sector && s->from == from && s->ambiance == event) return s->music;
    }
    return 0;
}
