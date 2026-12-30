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
    int (WINAPI *Api)(void);                             // 6; 5 in 0.7.1-win.17 and before, 3 in win.11, 2 in win.10, 1 in win.9
    int (WINAPI *Count)(void);                           // interiors are numbered from 0; a number holds until the game stops
    int (WINAPI *Name)(int index, char *out, int size);  // the length; -1: no such interior. The name stays the same between versions
    int (WINAPI *Place)(int index, float out[3]);        // a place on its floor, a step inside; 0: no such interior
    int (WINAPI *PlayerInterior)(void);
    int (WINAPI *People)(int index, ViPed *out, int most); // how many are there now; they are only there while the player is near
    // Null before Api 2.
    int (WINAPI *Locked)(int index);                     // 1: locked, until the player breaks in or a mod unlocks it
    int (WINAPI *Lock)(int index);                       // locks any building, a shop too; 0: the mod knows no door of it
    int (WINAPI *Unlock)(int index);                     // for as long as the game runs; 0: it was not locked
    // Null before Api 3.
    int (WINAPI *LockAs)(int index, int kind);           // 1: as Lock; 2: cannot be broken open, takes a snap gun
    // Null before Api 4.
    int (WINAPI *PeopleAway)(int index, int away);       // 1: nobody is at home, from the next time the player comes near; 0: they are again
    // Null before Api 5.
    int (WINAPI *PeopleYours)(int index, int yours);     // 1: this mod gives its people nothing to do any more, that is for yours; 0: it does again
    // Null before Api 6.
    int (WINAPI *Markers)(int show, int reserved);       // 0: the mod's icons are off the map until the game stops; 1: they come back. reserved: 0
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
    *(FARPROC *)&vi->Locked = GetProcAddress(mod, "ViInteriorLocked");
    *(FARPROC *)&vi->Lock = GetProcAddress(mod, "ViInteriorLock");
    *(FARPROC *)&vi->Unlock = GetProcAddress(mod, "ViInteriorUnlock");
    *(FARPROC *)&vi->LockAs = GetProcAddress(mod, "ViInteriorLockAs");
    *(FARPROC *)&vi->PeopleAway = GetProcAddress(mod, "ViInteriorPeopleAway");
    *(FARPROC *)&vi->PeopleYours = GetProcAddress(mod, "ViInteriorPeopleYours");
    *(FARPROC *)&vi->Markers = GetProcAddress(mod, "ViInteriorMarkers");
    return vi->Api && vi->Count && vi->Name && vi->Place && vi->PlayerInterior && vi->People;
}
