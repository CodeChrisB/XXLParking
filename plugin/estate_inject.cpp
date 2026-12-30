// estate_inject.asi: adds one estate ("Roundabout Garage") to the game's estate catalog, so every estate lookup
// (0x14D9D20, 30 callers), GET_REAL_ESTATE_HASHES (0x20F35B0), the per-estate walkers (0x2B23AC0, 0x1EC5750) see it natively.
//
// Catalog object at image+0x7BD5BE0: +8 entry array, +0x10 u16 count, +0x12 u16 capacity, entries 0x90 B sorted by u32 hash at +0.
// It is filled by the data-file load callback 0x2B21330 (RBF parse into the object, ctx 0x7BD5B50, ctx+0x88 = loaded flag) and
// destroyed by 0x2B214B0 / 0x2ABFE80: they run the record destructor 0x2ACFCB0 over CAPACITY entries, then free the array.
// So: we hook the load callback, and right after the game filled the catalog (same thread, nobody has looked anything up yet)
// we swap in a game-allocated copy with our entry in sorted position. Our record's sub-arrays point at our own storage with
// capacity 0: the destructor only frees an array whose capacity is non-zero, so the game never frees memory it does not own.
#include "phone_ui.h"  // copy of gta6-mods/shared/phone_ui.h
#include <stdio.h>
#include <stdlib.h>

//////////////////////////////////////////////////////////// settings
static const bool DRY_RUN = false;                  // true: only log what would be inserted, never write game memory
static const uint32_t NEW_HASH = 0x64822E52;        // joaat("roundabout_garage"), sorts between 0x614FD9E8 and 0x667C948F
static const uint32_t TEMPLATE_HASH = 0x0F5C8469;   // for-sale estate whose record we clone (record+0x38 = 0x6D3A7D5A)
static const int LOT_TEMPLATE = 1;                  // Mitchel lot[1] = its parking spot (lot+0x24 == 0x4A9327BF, counted by 08D17348:55DA91)
// Photos (record+0x10, u64 each) = texture keys in data\ttdb\ui\ttdb_ui.ttpf; ours are added by vise-textures from
// mods\textures\parking_garage\pg_photo_N.dgtex (build/photos, template = Mitchel's 0x1729F5032C433B00, 512x512 BC7).
// Stock listings have at most 4. Label (record+0x30/+0x34): 0 = keep the template's.
static const uint64_t PHOTO_KEYS[] = {
    0xFFFE4E19E25C3A72,  // pg_photo_1: aerial, empty lot, noon
    0xFFFE2DAB052F5398,  // pg_photo_2: aerial, 40 % full, golden hour
    0xFFFE20979A5A5D00,  // pg_photo_6: aerial, full, night
    0xFFFEF50346DE6697,  // pg_photo_3: centre ring, 70 % full, sunset
};
static const uint64_t* PHOTOS = PHOTO_KEYS; static const uint16_t PHOTO_COUNT = 4;
static const uint32_t LABEL = 0;

static const size_t ENTRY = 0x90, REC = 8, LOT = 0x40, MAX_SPOTS = 64;
struct Spot { float x, y, z, heading; };

//////////////////////////////////////////////////////////// pure part (no game memory writes, tested offline)

// sorted position for hash, or -1 when it is already there
static int insert_pos(const uint8_t* arr, int n, uint32_t hash) {
    int i = 0;
    while (i < n && *(const uint32_t*)(arr + i * ENTRY) < hash) i++;
    return i < n && *(const uint32_t*)(arr + i * ENTRY) == hash ? -1 : i;
}
static const uint8_t* find_entry(const uint8_t* arr, int n, uint32_t hash) {
    for (int i = 0; i < n; i++) if (*(const uint32_t*)(arr + i * ENTRY) == hash) return arr + i * ENTRY;
    return nullptr;
}
static void not_owned(uint8_t* rec, int off) { *(uint16_t*)(rec + off + 0xA) = 0; }  // atArray {ptr, u16 count, u16 capacity}

// Our entry = template entry, new hash, one lot per spot, every sub-array marked "not owned" (capacity 0).
static void build_entry(const uint8_t* tmpl, uint8_t* out, const Spot* spots, int n, uint8_t* lots) {
    memcpy(out, tmpl, ENTRY);
    *(uint32_t*)out = NEW_HASH;
    uint8_t* rec = out + REC;
    const uint8_t* tlots = *(uint8_t* const*)(rec + 0x50);
    if (n && tlots && LOT_TEMPLATE < *(const uint16_t*)(rec + 0x58)) {
        for (int i = 0; i < n; i++) {
            uint8_t* l = lots + i * LOT;
            memcpy(l, tlots + LOT_TEMPLATE * LOT, LOT);
            // lot +0x10 x, y, z, +0x1C x again (all stock lots repeat it), +0x20 heading in radians (guessed from stock values)
            memcpy(l + 0x10, &spots[i], 12);
            memcpy(l + 0x1C, &spots[i].x, 4);
            memcpy(l + 0x20, &spots[i].heading, 4);
        }
        *(uint8_t**)(rec + 0x50) = lots; *(uint16_t*)(rec + 0x58) = (uint16_t)n;
    }
    if (PHOTOS) *(const uint64_t**)(rec + 0x10) = PHOTOS, *(uint16_t*)(rec + 0x18) = PHOTO_COUNT;
    if (LABEL) *(uint32_t*)(rec + 0x30) = LABEL, *(uint32_t*)(rec + 0x34) = LABEL;
    for (int off : {0x10, 0x20, 0x40, 0x50, 0x60, 0x78}) not_owned(rec, off);  // the arrays 0x2ACFCB0 frees
}

// "spots": [[x,y,z,heading],...] from parking_garage.json
static int parse_spots(const char* json, Spot* out, int max) {
    const char* p = json ? strstr(json, "\"spots\"") : nullptr;
    if (!p || !(p = strchr(p, '['))) return 0;
    float v[4]; int depth = 0, k = 0, n = 0;
    for (; *p; p++) {
        if (*p == '[') { depth++; k = 0; continue; }
        if (*p == ']') { if (depth == 2 && k == 4 && n < max) out[n++] = {v[0], v[1], v[2], v[3]}; if (--depth == 0) break; continue; }
        if (depth == 2 && (*p == '-' || (*p >= '0' && *p <= '9'))) { char* e; float f = strtof(p, &e); if (k < 4) v[k] = f; k++; p = e - 1; }
    }
    return n;
}

#ifdef TEST  //////////////////////////////////////////////// estate_inject_test.exe [parking_garage.json]
#include <assert.h>
int main(int c, char** v) {
    static uint8_t arr[3 * ENTRY], out[ENTRY], lots[MAX_SPOTS * LOT], tlots[2 * LOT];
    uint32_t hs[3] = {0x0F5C8469, 0x614FD9E8, 0x667C948F};
    for (int i = 0; i < 3; i++) {
        uint8_t* r = arr + i * ENTRY + REC; *(uint32_t*)(arr + i * ENTRY) = hs[i];
        *(uint8_t**)(r + 0x50) = tlots; *(uint16_t*)(r + 0x58) = 2; *(uint16_t*)(r + 0x5A) = 2; *(uint16_t*)(r + 0x6A) = 1;
    }
    assert(insert_pos(arr, 3, NEW_HASH) == 2 && insert_pos(arr, 3, 0x614FD9E8) == -1 && insert_pos(arr, 3, 1) == 0 && insert_pos(arr, 3, ~0u) == 3);
    Spot s[MAX_SPOTS]; int n = parse_spots("{\"cars\":[false],\"spots\":[[-1.5,2,3,0.5],[4,-5.25,6,7]],\"x\":[[9,9,9,9]]}", s, MAX_SPOTS);
    assert(n == 2 && s[1].y == -5.25f && s[0].heading == 0.5f);
    build_entry(find_entry(arr, 3, TEMPLATE_HASH), out, s, n, lots);
    uint8_t* r = out + REC;
    assert(*(uint32_t*)out == NEW_HASH && *(uint8_t**)(r + 0x50) == lots && *(uint16_t*)(r + 0x58) == 2 && *(float*)(lots + LOT + 0x14) == -5.25f);
    for (int off : {0x10, 0x20, 0x40, 0x50, 0x60, 0x78}) assert(*(uint16_t*)(r + off + 0xA) == 0);
    if (c > 1) {
        FILE* f = fopen(v[1], "rb"); static char buf[1 << 16]; buf[fread(buf, 1, sizeof buf - 1, f)] = 0; fclose(f);
        n = parse_spots(buf, s, MAX_SPOTS); printf("json: %d spots, first %.2f %.2f %.2f %.4f\n", n, s[0].x, s[0].y, s[0].z, s[0].heading);
    }
    return puts("ok"), 0;
}
#else  //////////////////////////////////////////////////// game

static const uint64_t CAT = 0x7BD5BE0, CTX = 0x7BD5B50, LOAD_CB = 0x2B21330, ALLOC = 0x4D9C140, FREE = 0x4D9C130;
static const uint8_t LOAD_BYTES[] = {0x41,0x57,0x41,0x56,0x41,0x55,0x41,0x54,0x56,0x57,0x53,0x48,0x81,0xEC,0x50,0x01};
typedef void (*load_fn)(void**, void*, void*, void*);
static load_fn g_load; static uint8_t* g_base;
static Spot g_spots[MAX_SPOTS]; static int g_nspots;
static uint8_t g_lots[MAX_SPOTS * LOT];  // our record's lots: lives as long as the plugin, never freed by the game (capacity 0)

static void sayf(const char* fmt, ...) { char b[512]; va_list a; va_start(a, fmt); vsnprintf(b, sizeof b, fmt, a); va_end(a); say(b); }
static void dump(const char* what, const uint8_t* p, size_t n) {
    for (size_t o = 0; o < n; o += 0x30) {
        char b[160]; int k = snprintf(b, sizeof b, "estate_inject: %s +%02zX", what, o);
        for (size_t i = o; i < o + 0x30 && i < n; i++) k += snprintf(b + k, sizeof b - k, i % 8 ? "%02X" : " %02X", p[i]);
        say(b);
    }
}

static void load_spots() {
    char path[MAX_PATH]; HMODULE core = GetModuleHandleW(L"vise_core.dll");
    if (!core || !GetModuleFileNameA(core, path, MAX_PATH)) return;
    char* slash = strrchr(path, '\\'); if (!slash) return;
    strcpy_s(slash + 1, path + MAX_PATH - slash - 1, "scripts\\.data\\parking_garage.json");
    FILE* f; if (fopen_s(&f, path, "rb")) return sayf("estate_inject: no %s", path);
    static char buf[1 << 16]; buf[fread(buf, 1, sizeof buf - 1, f)] = 0; fclose(f);
    g_nspots = parse_spots(buf, g_spots, MAX_SPOTS);
}

// write = false: read-only plan (safe from any thread). write = true: only from the game's load thread (allocator uses its TLS).
static void inject(bool write) {
    uint8_t* cat = g_base + CAT;
    uint8_t* arr = *(uint8_t**)(cat + 8); int n = *(uint16_t*)(cat + 0x10), cap = *(uint16_t*)(cat + 0x12);
    if (!g_base[CTX + 0x88] || !arr || !n) return say("estate_inject: catalog not loaded");
    int at = insert_pos(arr, n, NEW_HASH);
    if (at < 0) return sayf("estate_inject: %08X already in the catalog", NEW_HASH);
    const uint8_t* tmpl = find_entry(arr, n, TEMPLATE_HASH);
    if (!tmpl) return sayf("estate_inject: template %08X not found, nothing done", TEMPLATE_HASH);
    uint8_t entry[ENTRY]; build_entry(tmpl, entry, g_spots, g_nspots, g_lots);
    sayf("estate_inject: catalog %p count %d cap %d, %08X goes to index %d (after %08X, before %08X), %d spots%s", arr, n, cap, NEW_HASH, at,
         at ? *(uint32_t*)(arr + (at - 1) * ENTRY) : 0, at < n ? *(uint32_t*)(arr + at * ENTRY) : 0, g_nspots, write ? "" : " [dry run]");
    dump("entry", entry, ENTRY);
    if (!write) return;
    uint8_t* neu = ((uint8_t* (*)(size_t, size_t))(g_base + ALLOC))(16, (n + 1) * ENTRY);  // (align, size), the game's heap
    if (!neu) return say("estate_inject: out of memory, nothing done");
    memcpy(neu, arr, at * ENTRY); memcpy(neu + at * ENTRY, entry, ENTRY); memcpy(neu + (at + 1) * ENTRY, arr + at * ENTRY, (n - at) * ENTRY);
    *(uint8_t**)(cat + 8) = neu; *(uint16_t*)(cat + 0x10) = (uint16_t)(n + 1); *(uint16_t*)(cat + 0x12) = (uint16_t)(n + 1);
    // old entries were moved, not copied: free only the block, not the records
    ((void (*)(void*))(g_base + FREE))(arr);
    say("estate_inject: estate added");
}
static void guarded(bool write) {
    __try { inject(write); } __except (EXCEPTION_EXECUTE_HANDLER) { sayf("estate_inject: fault %08X, catalog left alone", GetExceptionCode()); }
}

static void on_load(void** closure, void* a, void* b, void* c) {
    g_load(closure, a, b, c);
    if (closure && *closure == g_base + CTX) guarded(!DRY_RUN);  // the estate catalog's load: it is filled now
}

extern "C" __declspec(dllexport) int vise_plugin_init(const host_api* h, plugin_info* info) {
    if (!h || !info) return 1;
    if (h->major != 1 || h->minor < 6 || h->size < offsetof(host_api, register_hook) + sizeof(void*)) return 2;
    *info = {sizeof *info, 1, 6, {"estate_inject", 13}, {"0.1.0", 5}, {"codechrisb", 10}};
    g_host = h; image_info img{sizeof img};
    if (int st = h->target_image(h->ctx, &img)) return st;
    if (img.stamp != 0x6AF783D4) { say("estate_inject: other game build, switched off"); return 3; }
    g_base = (uint8_t*)img.base;
    load_spots();
    sayf("estate_inject: %d parking spots, %s", g_nspots, DRY_RUN ? "DRY RUN (logs only)" : "LIVE");
    if (g_base[CTX + 0x88]) {  // loaded before us (late start / hot reload): plan only, the allocator is not ours to call here
        guarded(false);
        if (!DRY_RUN) say("estate_inject: catalog was loaded before the plugin, restart the game to add the estate");
    }
    hook_desc d{sizeof d, 0, LOAD_CB, (void*)on_load, (void**)&g_load, LOAD_BYTES, sizeof LOAD_BYTES, 0};
    uint64_t handle = 0;
    if (int st = h->register_hook(h->ctx, &d, &handle)) { say("estate_inject: could not hook the catalog load"); return st; }
    return 0;
}
extern "C" __declspec(dllexport) void vise_plugin_shutdown(const host_api*) {}
#endif
