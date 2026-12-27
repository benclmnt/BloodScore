// SPDX-License-Identifier: MIT
#pragma once
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define UNICODE
#define _UNICODE
#define COBJMACROS
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#ifdef __cplusplus
extern "C" {
#endif
#include "../mac/post.h"
#include "../mac/wire.h"
extern HWND studio_window;
uint64_t window_host(void);
void midi_changed(void);
void midi_received(UINT msg, WPARAM source, LPARAM data);
void midi_close(void);

// Blood slices aren't terminated. Refuse embedded NUL rather than opening a prefix.
static inline WCHAR *wide(const uint8_t *p, uint64_t n) {
    if (n > INT_MAX || (n && memchr(p, 0, n))) return NULL;
    int len = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (const char *)p, (int)n, NULL, 0);
    if (n && !len) return NULL;
    WCHAR *s = (WCHAR *)calloc((size_t)len + 1, sizeof(WCHAR));
    if (s && len) MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (const char *)p, (int)n, s, len);
    return s;
}
static inline int utf8(const WCHAR *s, uint8_t *out, int cap) {
    return WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, s, (int)wcslen(s), (char *)out, cap, NULL, NULL);
}
static inline void separators(WCHAR *s, WCHAR old, WCHAR to) {
    for (; *s; ++s) if (*s == old) *s = to;
}
#ifdef __cplusplus
}
#endif
