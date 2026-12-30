// Shared by the phone mods: the layout of a phone screen (binary XML, "RBF0"), VISE's plugin table, and finding a screen's data.
#pragma once
#include <windows.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <string>
#include <vector>
#include <atomic>

//////////////////////////////////////////////////////////// layout

struct Tok { uint8_t op, type; std::string name, data; };  // op: 'o' open, 'c' close, 'b' text, 'v' value
typedef std::vector<Tok> Toks;

static bool parse(const uint8_t* p, size_t n, std::string& head, Toks& out, size_t& used) {
    size_t i = 0; std::vector<std::string> names; int depth = 1;
    auto str = [&](size_t len, std::string& s) { if (len > n - i) return false; s.assign((const char*)p + i, len); i += len; return true; };
    auto u16 = [&](size_t& v) { if (n - i < 2) return false; v = p[i] | p[i + 1] << 8; i += 2; return true; };
    size_t len; std::string s;
    if (n < 16 || memcmp(p, "RBF0\xfb\xff\x01\0\0\0", 10)) return false;
    i = 10; if (!u16(len) || !str(len, s)) return false;
    names.push_back(s); if (!str(6, s)) return false;
    head.assign((const char*)p, i);
    while (n - i >= 2) {
        uint8_t k = p[i], t = p[i + 1]; i += 2; Tok x{};
        if (k == 0xFF) { if (t != 0xFF) return false; out.push_back({'c'}); if (!--depth) { used = i; return true; } continue; }
        if (k == 0xFD) {
            if (t != 0xFF || n - i < 4) return false;
            uint32_t l; memcpy(&l, p + i, 4); i += 4; x.op = 'b'; if (!str(l, x.data)) return false;
            out.push_back(x); continue;
        }
        if (k > names.size()) return false;
        if (k == names.size()) { if (!u16(len) || !str(len, s)) return false; names.push_back(s); }
        x.name = names[k]; x.type = t; x.op = t ? 'v' : 'o';
        switch (t) {
            case 0x00: len = 6; depth++; break;
            case 0x10: case 0x40: len = 8; break;
            case 0x20: case 0x30: len = 0; break;
            case 0x50: len = 24; break;
            case 0x60: if (n - i < 2) return false; len = 2 + (p[i] | p[i + 1] << 8); break;
            default: return false;
        }
        if (!str(len, x.data)) return false;
        out.push_back(x);
    }
    return false;
}
static bool write(const std::string& head, const Toks& toks, std::string& out) {
    out = head; std::vector<std::string> names{head.substr(12, head.size() - 18)};
    for (auto& x : toks) {
        if (x.op == 'c') { out += "\xff\xff"; continue; }
        if (x.op == 'b') { uint32_t l = (uint32_t)x.data.size(); out += "\xfd\xff"; out.append((char*)&l, 4); out += x.data; continue; }
        size_t k = 0; while (k < names.size() && names[k] != x.name) k++;
        if (k >= 0xFD) return false;
        out += (char)k; out += (char)x.type;
        if (k == names.size()) { names.push_back(x.name); out += (char)(x.name.size() & 255); out += (char)(x.name.size() >> 8); out += x.name; }
        out += x.data;
    }
    return true;
}
static std::string z(const char* s) { return std::string(s, strlen(s) + 1); }
static size_t find(const Toks& t, const char* text) { std::string s = z(text); for (size_t i = 0; i < t.size(); i++) if (t[i].op == 'b' && t[i].data == s) return i; return SIZE_MAX; }
static bool item(const Toks& t, size_t at, size_t& a, size_t& b) {  // the nearest <Item> around at: [a, b)
    int d = 0; if (at >= t.size()) return false;
    for (a = at;;) { if (!a--) return false; if (t[a].op == 'c') d++; else if (t[a].op == 'o') { if (d) d--; else if (t[a].name == "Item") break; } }
    d = 0; for (b = a; b < t.size(); b++) { if (t[b].op == 'o') d++; else if (t[b].op == 'c' && !--d) { b++; return true; } }
    return false;
}
static bool swap(Toks& t, size_t a, size_t b, const char* from, const char* to) { bool hit = false; for (; a < b; a++) if (t[a].op == 'b' && t[a].data == z(from)) t[a].data = z(to), hit = true; return hit; }

#ifndef TEST
struct sv { const char* p; size_t n; };
struct hook_desc { uint32_t size, flags; uint64_t rva; void* detour; void** original; const uint8_t* expected; uint32_t expected_len, reserved; };
struct image_info { uint32_t size, stamp; uint64_t base, image_size; sv build; };
struct host_api { uint32_t size; uint16_t major, minor; void* ctx; int (*log)(void*, int, const sv*); void* skip[9];
                  int (*target_image)(void*, image_info*); void* skip2[14]; int (*register_hook)(void*, const hook_desc*, uint64_t*); };
struct plugin_info { uint32_t size; uint16_t major, minor; sv name, version, author; };
static_assert(offsetof(host_api, target_image) == 0x60 && offsetof(host_api, register_hook) == 0xD8);
static const host_api* g_host;
static void say(const char* m) { sv s{m, strlen(m)}; g_host->log(g_host->ctx, 2, &s); }

// Where a screen's data is now (first field), or null while it is not open. Script thread only. The script heap moves new objects,
// so never keep the address: ask the game's name table (groups of 16: control bytes, then {name, binding}) for its handle.
static uint8_t* g_table; static uint8_t* (*g_resolve)(uint32_t);
static bool init_find(uint64_t base) {
    static const uint8_t RESOLVE[] = {0x56,0x48,0x83,0xec,0x30,0x85,0xc9,0x0f,0x84,0x8d,0x00,0x00,0x00,0x89,0xce,0x48};
    g_table = (uint8_t*)base + 0x9E24948; g_resolve = (uint8_t* (*)(uint32_t))(base + 0x1540FD0);
    return !memcmp((void*)g_resolve, RESOLVE, sizeof RESOLVE);
}
static uint8_t* find_screen(uint32_t name, uint32_t type) {
    __try {
        uint32_t groups = *(uint32_t*)g_table, x = name; uint8_t* store = *(uint8_t**)(g_table + 8);
        if (!store || !groups || groups > 4096 || groups & (groups - 1)) return nullptr;
        x = (x ^ x >> 16) * 0x85EBCA6B; x = (x ^ x >> 13) * 0xC2B2AE35; x ^= x >> 16;
        for (uint32_t i = 0; i < groups; i++) {
            uint8_t* g = store + (((x >> 7) + i) & (groups - 1)) * 0x190; bool last = false;
            for (int k = 0; k < 16; k++) {
                if (g[k] == 0x80) last = true;
                uint8_t* e = g + 16 + k * 24;
                if (g[k] != (x & 0x7F) || *(uint32_t*)e != name) continue;
                uint8_t* b = *(uint8_t**)(e + 8); if (!b) return nullptr;
                uint32_t handle = *(uint32_t*)(b + 0x4C0);
                if ((handle & 0x8000000F) != 0x80000002 || *(uint32_t*)(b + 0x4C8) != type) return nullptr;
                uint8_t* o = g_resolve(handle);
                return o && *(uint32_t*)(*(uint8_t**)o + 0x18) == type ? o + 8 : nullptr;
            }
            if (last) break;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return nullptr;
}
#endif
