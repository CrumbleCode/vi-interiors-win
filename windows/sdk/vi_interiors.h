// VI Interiors for other mods: which interiors there are, which one the player is in, and who is there.
//
// The mod does this in addon-packs.asi. Ask for the functions when you need them, not while your own mod is loaded: the order in which mods load
// is not certain. Any thread may call them. Without VI Interiors, or with a version before 0.7.1-win.9, ViInteriorsFind gives false.
//
//     ViInteriors vi;
//     if (ViInteriorsFind(&vi)) {
//         int now = vi.PlayerInterior();                  // -1: outside, or in one of the game's own
//         char name[64];
//         if (now >= 0 && vi.Name(now, name, sizeof name) >= 0) { /* "int_church" */ }
//     }
//
// This file may be used in any mod, whatever its licence. The mod itself is under the GPL.
#pragma once
#include <stdbool.h>
#include <windows.h>

typedef struct { unsigned long long a, b; } ViPed;       // the game's own 16-byte handle, as ViceHook's Ped

typedef struct {
    int (WINAPI *Api)(void);                             // 1
    int (WINAPI *Count)(void);                           // interiors are numbered from 0; a number holds until the game stops
    int (WINAPI *Name)(int index, char *out, int size);  // the length; -1: no such interior. The name stays the same between versions
    int (WINAPI *Place)(int index, float out[3]);        // a place on its floor, a step inside; 0: no such interior
    int (WINAPI *PlayerInterior)(void);
    int (WINAPI *People)(int index, ViPed *out, int most); // how many are there now; they are only there while the player is near
} ViInteriors;

static inline bool ViInteriorsFind(ViInteriors *vi) {
    HMODULE mod = GetModuleHandleW(L"addon-packs.asi");
    if (!mod) return false;
    *(FARPROC *)&vi->Api = GetProcAddress(mod, "ViInteriorsApi");
    *(FARPROC *)&vi->Count = GetProcAddress(mod, "ViInteriorCount");
    *(FARPROC *)&vi->Name = GetProcAddress(mod, "ViInteriorName");
    *(FARPROC *)&vi->Place = GetProcAddress(mod, "ViInteriorPlace");
    *(FARPROC *)&vi->PlayerInterior = GetProcAddress(mod, "ViPlayerInterior");
    *(FARPROC *)&vi->People = GetProcAddress(mod, "ViInteriorPeople");
    return vi->Api && vi->Count && vi->Name && vi->Place && vi->PlayerInterior && vi->People;
}
