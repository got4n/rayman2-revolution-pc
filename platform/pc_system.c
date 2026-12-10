#include <SDL.h>
#include <stdlib.h>
#include <string.h>

#include "PC.h"
#include "revo_version.h"
#include "mods.h"

unsigned long long revo_frame_count(void);
void revo_log(const char *fmt, ...);

/* The game's text languages, in the order of its own Language Choice menu: REVO_LANG_*. */
static const struct {
    const char *code;
    int32_t language;
} languages[REVO_LANG_COUNT] = {
    {"en", PC_LANGUAGE_ENGLISH}, {"fr", PC_LANGUAGE_FRENCH}, {"de", PC_LANGUAGE_GERMAN},
    {"it", PC_LANGUAGE_ITALIAN}, {"es", PC_LANGUAGE_SPANISH},
};

static int language_of(const char *code)
{
    for (int k = 0; code != NULL && k < REVO_LANG_COUNT; k++) {
        if (SDL_strncasecmp(code, languages[k].code, 2) == 0) {
            return k;
        }
    }
    return -1;
}

int revo_language(void)
{
    SDL_Locale *preferred = SDL_GetPreferredLocales();
    int found = -1;

    for (const SDL_Locale *l = preferred; l != NULL && l->language != NULL && found < 0; l++) {
        found = language_of(l->language);
    }
    SDL_free(preferred);
    return found < 0 ? REVO_LANG_ENGLISH : found;
}

int32_t pc_language(void)
{
#ifdef REVO_GAME_JPN
    /* The Japanese version, as on a Japanese console: its text is Japanese whatever the system's language. */
    return PC_LANGUAGE_JAPANESE;
#else
    return languages[revo_language()].language;
#endif
}

int32_t pc_saved_language(int32_t kind)
{
    return revo_set(kind == PC_LANGUAGE_VOICE ? REVO_SET_VOICE_LANGUAGE : REVO_SET_TEXT_LANGUAGE);
}

static const unsigned long long never = ~0ull;
static unsigned long long text_frame = ~0ull, voice_frame = ~0ull;
static int32_t text_set = -1, voice_set = -1, voice_before = -1;

static int32_t voice_of_text(int32_t text)
{
    return text >= 0 && text < 3 ? text : 3;
}

static int together(unsigned long long frame, unsigned long long other)
{
    return other != never && frame - other <= 1;
}

int32_t pc_text_language_set(int32_t language)
{
    const unsigned long long frame = revo_frame_count();
    const int keep = together(frame, voice_frame) && voice_set == voice_of_text(language) && voice_before >= 0 &&
                     voice_before != voice_set;

    revo_log("[language] text %d (frame %llu)%s", (int) language, frame, keep ? ": the voices stay as picked" : "");
    text_frame = frame;
    text_set = language;
    revo_remember_language(REVO_SET_TEXT_LANGUAGE, language);
    if (!keep) {
        return -1;
    }
    voice_frame = never;
    revo_remember_language(REVO_SET_VOICE_LANGUAGE, voice_before);
    return voice_before;
}

int32_t pc_voice_language_set(int32_t language)
{
    const unsigned long long frame = revo_frame_count();
    const int32_t saved = revo_set(REVO_SET_VOICE_LANGUAGE);
    const int keep = together(frame, text_frame) && language == voice_of_text(text_set) && saved >= 0;

    revo_log("[language] voice %d (frame %llu)%s", (int) language, frame, keep ? ": the voices stay as picked" : "");
    if (keep) {
        return saved;
    }
    voice_frame = frame;
    voice_set = language;
    voice_before = saved;
    revo_remember_language(REVO_SET_VOICE_LANGUAGE, language);
    return language;
}

int32_t pc_draw_distance(void)
{
    return (int32_t) (revo_draw_distance() * 100.0f + 0.5f);
}
