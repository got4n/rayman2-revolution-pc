#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <sys/stat.h>
#include <zlib.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>
#endif
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif

#include "revo_version.h"
#include "runtime.h"

extern char **environ;

// The versions of the game (tools/game.py). Each one is a program of its own, built from the same C with its
// VERSION_* macro: the game's data is not at the same addresses from one to the other. The US one is
// revolution(.exe) and holds the others (build.py's gen/embedded.c, none of the game in them): it writes the one a
// disc needs next to itself, revolution-<game>(.exe), the first time. A disc is told by its executable's name, and
// the program of another version than the disc's starts that version's (revo_game_start).

static const RevoGame g_games[] = {
    {"usa", "SLUS_201.38", "SLUS-20138", "NTSC-U", "33618569b7a1aa23300e9d1139510220189b3abe", "revolution"},
    {"pal", "SLES_500.44", "SLES-50044", "PAL", "425c777247a56b4d6d7120088c70d970c45cc41b", "revolution-pal"},
    {"jpn", "SLPS_250.29", "SLPS-25029", "NTSC-J", "876cd05c18b3daf52581c372ee53ae31eb128235", "revolution-jpn"},
    {"kor", "SLPM_675.19", "SLPM-67519", "NTSC-K", "e31d25ed16863a6f0d213a0677b6299242373b3d", "revolution-kor"},
};
enum { GAME_COUNT = sizeof g_games / sizeof *g_games };

const RevoGame *revo_game(void) {
    for (int i = 0; i < GAME_COUNT; i++)
        if (!strcmp(g_games[i].name, REVO_GAME)) return &g_games[i];
    return &g_games[0];
}

const RevoGame *revo_game_at(int i) { return i >= 0 && i < GAME_COUNT ? &g_games[i] : NULL; }

// The version whose executable is on the disc opened last (revo_disc_open), or NULL.
const RevoGame *revo_game_on_disc(void) {
    for (int i = 0; i < GAME_COUNT; i++)
        if (revo_disc_has(g_games[i].elf)) return &g_games[i];
    return NULL;
}

// The version of a file name a player picked: one of the executables, or NULL.
const RevoGame *revo_game_of_file(const char *base) {
    for (int i = 0; i < GAME_COUNT; i++) {
        const size_t n = strlen(g_games[i].elf);
#ifdef _WIN32
        if (!_strnicmp(base, g_games[i].elf, n) && (!base[n] || base[n] == ';')) return &g_games[i];
#else
        if (!strncasecmp(base, g_games[i].elf, n) && (!base[n] || base[n] == ';')) return &g_games[i];
#endif
    }
    return NULL;
}

static int own_path(char *out, size_t size) {
#ifdef _WIN32
    const DWORD n = GetModuleFileNameA(NULL, out, (DWORD)size);
    return n && n < size;
#elif defined(__APPLE__)
    uint32_t n = (uint32_t)size;
    return _NSGetExecutablePath(out, &n) == 0;
#else
    const ssize_t n = readlink("/proc/self/exe", out, size - 1);
    if (n <= 0) return 0;
    out[n] = 0;
    return 1;
#endif
}

// The program of a version, next to this one.
int revo_game_program(const RevoGame *g, char *out, size_t size) {
    char self[4096];
    if (!own_path(self, sizeof self)) return 0;
    char *slash = strrchr(self, '/'), *back = strrchr(self, '\\');
    if (back > slash) slash = back;
    const int dir = slash ? (int)(slash - self + 1) : 0;
#ifdef _WIN32
    const char *ext = ".exe";
#else
    const char *ext = "";
#endif
    return snprintf(out, size, "%.*s%s%s", dir, self, g->program, ext) < (int)size;
}

// Writes the embedded program of a version at path (inflated), as a program of its own.
static int write_embedded(const RevoGame *g, const char *path) {
    const RevoEmbedded *e = NULL;
    for (int i = 0; i < revo_embedded_count; i++)
        if (!strcmp(revo_embedded[i].name, g->name)) e = &revo_embedded[i];
    if (!e) return 0;
    unsigned char *raw = malloc(e->raw);
    uLongf n = e->raw;
    if (!raw || uncompress(raw, &n, e->data, e->size) != Z_OK || n != e->raw) {
        free(raw);
        revo_log("[game] the %s program held in this one cannot be read", g->name);
        return 0;
    }
    char part[4300];
    snprintf(part, sizeof part, "%s.part", path);
    FILE *f = fopen(part, "wb");
    int ok = f && fwrite(raw, 1, n, f) == n;
    if (f) ok = !fclose(f) && ok;
    free(raw);
#ifndef _WIN32
    ok = ok && !chmod(part, 0755);
#endif
#ifdef __APPLE__
    // Another program: macOS runs it only signed (complete.c does the same for revolution-full).
    if (ok) {
        pid_t pid;
        int status = 0;
        char *args[] = {"codesign", "--force", "--sign", "-", part, NULL};
        ok = !posix_spawn(&pid, "/usr/bin/codesign", NULL, NULL, args, environ) && waitpid(pid, &status, 0) == pid &&
             WIFEXITED(status) && !WEXITSTATUS(status);
    }
#endif
    remove(path);
    if (ok && !rename(part, path)) {
        revo_log("[game] %s written from this program", path);
        return 1;
    }
    remove(part);
    revo_log("[game] %s could not be written", path);
    return 0;
}

// The program of a version next to this one, this release's: written from the one held in this program when it
// isn't there, or is another release's.
int revo_game_program_exists(const RevoGame *g) {
    char path[4200];
    if (!revo_game_program(g, path, sizeof path)) return 0;
    FILE *f = fopen(path, "rb");
    if (f) fclose(f);
    if (f && revo_program_same_version(path)) return 1;
    return write_embedded(g, path) || f != NULL;
}

// Starts the program of another version and ends this one with its code; source is the game's path when it was
// given on the command line, NULL when the other program finds it in game.txt as this one did. Returns only when
// that program cannot be started.
int revo_game_start(const RevoGame *g, const char *source) {
    char path[4200];
    if (!revo_game_program(g, path, sizeof path)) return 0;
    revo_log("[game] the disc is the %s version (%s): %s starts", g->region, g->code, path);
    fflush(NULL);
#ifdef _WIN32
    char line[8400];
    if (snprintf(line, sizeof line, source ? "\"%s\" \"%s\"" : "\"%s\"", path, source) >= (int)sizeof line) return 0;
    STARTUPINFOA si = {sizeof si};
    PROCESS_INFORMATION pi;
    if (!CreateProcessA(path, line, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) return 0;
    CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0;
    GetExitCodeProcess(pi.hProcess, &code);
    exit((int)code);
#else
    char *args[] = {path, (char *)source, NULL};
    unsetenv("REVO_NATIVE_NO_ASLR");
    execv(path, args);
    return 0;
#endif
}
