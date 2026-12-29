// SPDX-License-Identifier: MIT
#include "native.h"
#include <commctrl.h>
#include <mmsystem.h>
#include <shellapi.h>
#include <shlobj.h>
#include <shlwapi.h>
#include <dbt.h>
#include <dlgs.h>

HWND studio_window;
// Blood UI owns this handle and can wake a blocked poll from any thread.
extern uint64_t ui_win_post_wake(uint64_t host);
static volatile LONG64 host;
static uint32_t stride;
uint64_t window_host(void) { return (uint64_t)InterlockedCompareExchange64(&host, 0, 0); }
void studio_ink_surface(uint64_t window, uint32_t slots_per_sheet) {
    stride = slots_per_sheet;
    InterlockedExchange64(&host, (LONG64)window);
}
uint64_t studio_ink_target(uint32_t sheet, uint32_t slot) { return sheet * stride + slot; }

static HMENU bar, recent;
static WCHAR *recent_paths[128];
static unsigned recent_count;
enum { RECENT_ID = 50000 };
static int typing;
struct message { struct message *next; size_t len; uint8_t data[]; };
static struct message *first, *last;
static SRWLOCK queue = SRWLOCK_INIT;

void studio_post(uint8_t kind, const void *bytes, size_t len) {
    struct message *m = malloc(sizeof *m + 1 + len);
    if (!m) return;
    m->next = NULL;
    m->len = 1 + len;
    m->data[0] = kind;
    if (len) memcpy(m->data + 1, bytes, len);
    AcquireSRWLockExclusive(&queue);
    int wake = first == NULL;
    if (last) last->next = m; else first = m;
    last = m;
    ReleaseSRWLockExclusive(&queue);
    if (wake) ui_win_post_wake(window_host());
}

uint64_t studio_host_waiting(void) {
    AcquireSRWLockShared(&queue);
    int waiting = first != NULL;
    ReleaseSRWLockShared(&queue);
    return waiting;
}

uint64_t studio_host_next(uint8_t *out, uint64_t cap) {
    AcquireSRWLockExclusive(&queue);
    struct message *m = first;
    if (m) {
        first = m->next;
        if (!first) last = NULL;
    }
    ReleaseSRWLockExclusive(&queue);
    if (!m) return 0;
    size_t n = m->len;
    if (n <= cap) memcpy(out, m->data, n);
    free(m);
    return n <= cap ? n : 0;
}

// Wake the same poll for a background export as for menu and MIDI messages.
void studio_host_wake(void) { studio_post(MSG_NOTHING, NULL, 0); }
void studio_host_text_focus(uint64_t on) { typing = on != 0; }
void studio_take_files(void) { /* Explorer passes the file in argv. */ }

static float density(void) {
    UINT dpi = GetDpiForWindow(studio_window);
    return dpi ? dpi / 96.f : 1.f;
}

void post_path(uint8_t kind, WCHAR *path, const void *prefix, size_t head) {
    int n = 0;
    if (path) {
        separators(path, L'\\', L'/');
        n = utf8(path, NULL, 0);
    }
    uint8_t *p = malloc(head + n + 1);
    if (!p) return;
    if (head) memcpy(p, prefix, head);
    if (n) utf8(path, p + head, n);
    if (head || n) studio_post(kind, p, head + n);
    free(p);
}

static void dropped(HDROP drop) {
    POINT pt = {0};
    DragQueryPoint(drop, &pt);
    float at[] = { pt.x / density(), pt.y / density() };
    UINT count = DragQueryFileW(drop, 0xffffffff, NULL, 0);
    for (UINT i = 0; i < count; ++i) {
        UINT n = DragQueryFileW(drop, i, NULL, 0) + 1;
        WCHAR *path = calloc(n, sizeof *path);
        if (path && DragQueryFileW(drop, i, path, n)) post_path(MSG_DROP, path, at, sizeof at);
        free(path);
    }
    DragFinish(drop);
}

static void changed_theme(void) {
    DWORD light = 1, n = sizeof light;
    RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize",
                 L"AppsUseLightTheme", RRF_RT_REG_DWORD, NULL, &light, &n);
    uint8_t night = !light;
    studio_post(MSG_NIGHT, &night, 1);
}

// Open uses ComboBoxEx. Save As can put a plain ComboBox under FloatNotifySink.
// Both default to MAX_PATH - 1, silently changing pasted destinations.
static BOOL CALLBACK allow_long_name(HWND control, LPARAM unused) {
    (void)unused;
    WCHAR name[32];
    if (!GetClassNameW(control, name, ARRAYSIZE(name))) return TRUE;
    HWND edit = NULL;
    if (GetDlgCtrlID(control) == cmb13 && !wcscmp(name, WC_COMBOBOXEXW)) {
        edit = (HWND)SendMessageW(control, CBEM_GETEDITCONTROL, 0, 0);
    } else if (GetDlgCtrlID(control) == 0 && !wcscmp(name, WC_COMBOBOXW)
               && GetClassNameW(GetParent(control), name, ARRAYSIZE(name)) && !wcscmp(name, L"FloatNotifySink")) {
        COMBOBOXINFO info = { sizeof info };
        if (GetComboBoxInfo(control, &info)) edit = info.hwndItem;
    }
    if (edit && SendMessageW(edit, EM_GETLIMITTEXT, 0, 0) == MAX_PATH - 1)
        SendMessageW(edit, EM_SETLIMITTEXT, 32767, 0);
    return TRUE;
}

static LRESULT CALLBACK events(HWND w, UINT msg, WPARAM wp, LPARAM lp, UINT_PTR id, DWORD_PTR data) {
    (void)data;
    switch (msg) {
    case WM_ENTERIDLE:
        if (wp == MSGF_DIALOGBOX && GetWindow((HWND)lp, GW_OWNER) == w)
            EnumChildWindows((HWND)lp, allow_long_name, 0);
        break;
    case WM_COMMAND:
        if (HIWORD(wp) || lp) break;
        {
            uint16_t cmd = LOWORD(wp);
            if (cmd >= RECENT_ID && cmd < RECENT_ID + recent_count)
                post_path(MSG_RECENT, recent_paths[cmd - RECENT_ID], NULL, 0);
            else { --cmd; studio_post(MSG_ACTION, &cmd, sizeof cmd); }
        }
        return 0;
    case WM_SETTINGCHANGE: changed_theme(); break;
    case WM_DROPFILES: dropped((HDROP)wp); return 0;
    case MM_MIM_DATA: case MM_MIM_LONGDATA: case MM_MIM_LONGERROR:
        midi_received(msg, wp, lp);
        return 0;
    case WM_DEVICECHANGE: if (wp == DBT_DEVNODES_CHANGED) midi_changed(); break;
    case WM_KEYDOWN: case WM_KEYUP: case WM_SYSKEYDOWN: case WM_SYSKEYUP:
        if (wp == VK_SHIFT || wp == VK_MENU || wp == VK_CONTROL || wp == VK_LWIN || wp == VK_RWIN) {
            uint8_t mods = (GetKeyState(VK_CONTROL) < 0) | ((GetKeyState(VK_SHIFT) < 0) << 1)
                | ((GetKeyState(VK_MENU) < 0) << 2) | (((GetKeyState(VK_LWIN) | GetKeyState(VK_RWIN)) < 0) << 3);
            studio_post(MSG_MODS, &mods, 1);
        }
        break;
    case WM_POINTERDOWN: case WM_POINTERUPDATE: case WM_POINTERUP: {
        POINTER_PEN_INFO pen;
        if (!GetPointerPenInfo(GET_POINTERID_WPARAM(wp), &pen)
                || !(pen.pointerInfo.pointerFlags & POINTER_FLAG_PRIMARY)) break;
        POINT pt = pen.pointerInfo.ptPixelLocation;
        ScreenToClient(w, &pt);
        UINT action = msg == WM_POINTERDOWN ? WM_LBUTTONDOWN : msg == WM_POINTERUP ? WM_LBUTTONUP : WM_MOUSEMOVE;
        // Consume the pointer event after forwarding it so Windows doesn't synthesize a second click.
        return DefSubclassProc(w, action, pen.pointerInfo.dwKeyStates, MAKELPARAM(pt.x, pt.y));
    }
    case WM_GESTURE: {
        static double previous;
        GESTUREINFO g = { .cbSize = sizeof g };
        if (!typing && GetGestureInfo((HGESTUREINFO)lp, &g) && g.dwID == GID_ZOOM) {
            POINT at = { g.ptsLocation.x, g.ptsLocation.y };
            ScreenToClient(w, &at);
            if (!(g.dwFlags & GF_BEGIN) && previous > 0 && g.ullArguments) {
                float zoom[] = { (float)(g.ullArguments / previous - 1), at.x / density(), at.y / density() };
                studio_post(MSG_ZOOM, zoom, sizeof zoom);
            }
            previous = (double)g.ullArguments;
            CloseGestureInfoHandle((HGESTUREINFO)lp);
            return 0;
        }
        break;
    }
    case WM_NCDESTROY:
        if (bar) DestroyMenu(bar);
        bar = recent = NULL;
        midi_close();
        RemoveWindowSubclass(w, events, id);
        InterlockedExchange64(&host, 0);
        studio_window = NULL;
        break;
    }
    return DefSubclassProc(w, msg, wp, lp);
}

static BOOL CALLBACK find_window(HWND w, LPARAM unused) {
    (void)unused;
    WCHAR name[64];
    if (GetClassNameW(w, name, ARRAYSIZE(name)) && !wcscmp(name, L"BloodUiWindowClass")) {
        studio_window = w;
        return FALSE;
    }
    return TRUE;
}

int32_t studio_host_start(void) {
    EnumThreadWindows(GetCurrentThreadId(), find_window, 0);
    if (!studio_window || !SetWindowSubclass(studio_window, events, 1, 0)) return -1;
    changed_theme();
    return 0;
}

void studio_take_drops(void) { DragAcceptFiles(studio_window, TRUE); }
void studio_title_bar(void) {
    // The first-launch welcome can show the window before the editor starts.
    if (!studio_window) EnumThreadWindows(GetCurrentThreadId(), find_window, 0);
    if (!studio_window) return;
    HINSTANCE app = GetModuleHandleW(NULL);
    HICON icon = LoadIconW(app, MAKEINTRESOURCEW(1));
    if (icon) SendMessageW(studio_window, WM_SETICON, ICON_BIG, (LPARAM)icon);
    HICON small_icon = LoadImageW(app, MAKEINTRESOURCEW(1), IMAGE_ICON,
                                  GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_SHARED);
    if (small_icon) SendMessageW(studio_window, WM_SETICON, ICON_SMALL, (LPARAM)small_icon);
}

void studio_title_file(const uint8_t *path, uint64_t n, uint64_t changed) {
    // The runner sets the visible document title and dirty indicator.
    (void)changed;
    WCHAR *s = wide(path, n);
    if (s && *s) { separators(s, '/', '\\'); SHAddToRecentDocs(SHARD_PATHW, s); }
    free(s);
}

uint8_t studio_reduce_motion(void) {
    BOOL enabled = TRUE;
    SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &enabled, 0);
    return !enabled;
}

void studio_full_screen(void) {
    static WINDOWPLACEMENT before = { .length = sizeof before };
    static LONG style;
    HWND w = studio_window;
    if (!style) {
        MONITORINFO m = { .cbSize = sizeof m };
        if (!GetWindowPlacement(w, &before) || !GetMonitorInfoW(MonitorFromWindow(w, MONITOR_DEFAULTTONEAREST), &m)) return;
        style = GetWindowLongW(w, GWL_STYLE);
        SetWindowLongW(w, GWL_STYLE, style & ~WS_OVERLAPPEDWINDOW);
        RECT r = m.rcMonitor;
        SetWindowPos(w, HWND_TOP, r.left, r.top, r.right - r.left, r.bottom - r.top, SWP_FRAMECHANGED);
    } else {
        SetWindowLongW(w, GWL_STYLE, style);
        style = 0;
        SetWindowPlacement(w, &before);
        SetWindowPos(w, NULL, 0, 0, 0, 0, SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER);
    }
}

uint64_t studio_resources(uint8_t *out, uint64_t cap) {
    WCHAR path[32768];
    DWORD len = GetModuleFileNameW(NULL, path, ARRAYSIZE(path));
    if (!len || len >= ARRAYSIZE(path)) return 0;
    WCHAR *end = wcsrchr(path, L'\\');
    if (!end) return 0;
    *end = 0;
    separators(path, '\\', '/');
    int n = utf8(path, NULL, 0);
    return (uint64_t)n <= cap ? utf8(path, out, n) : 0;
}

void studio_open_url(const uint8_t *url, uint64_t len) {
    WCHAR *s = wide(url, len);
    if (s && (!_wcsnicmp(s, L"https://", 8) || !_wcsnicmp(s, L"http://", 7)))
        ShellExecuteW(studio_window, L"open", s, NULL, NULL, SW_SHOWNORMAL);
    free(s);
}

uint64_t studio_opens_elsewhere(const uint8_t *exts, uint64_t len) {
    WCHAR *list = wide(exts, len), own[32768], other[32768], ext[64] = L".";
    DWORD cap = ARRAYSIZE(other);
    if (!list) return 0;
    list[wcscspn(list, L" ")] = 0;
    wcsncat(ext, list, ARRAYSIZE(ext) - 2);
    free(list);
    return GetModuleFileNameW(NULL, own, ARRAYSIZE(own)) &&
        SUCCEEDED(AssocQueryStringW(ASSOCF_NONE, ASSOCSTR_EXECUTABLE, ext, L"open", other, &cap)) && _wcsicmp(own, other);
}

void studio_open_here(const uint8_t *exts, uint64_t len) {
    (void)exts; (void)len;
    ShellExecuteW(studio_window, L"open", L"ms-settings:defaultapps", NULL, NULL, SW_SHOWNORMAL);
}

void studio_reveal(const uint8_t *path, uint64_t len) {
    WCHAR *s = wide(path, len);
    if (!s) return;
    separators(s, '/', '\\');
    PIDLIST_ABSOLUTE item = ILCreateFromPathW(s);
    if (item) { SHOpenFolderAndSelectItems(item, 0, NULL, 0); ILFree(item); }
    else if (PathRemoveFileSpecW(s)) ShellExecuteW(studio_window, L"open", s, NULL, NULL, SW_SHOWNORMAL);
    free(s);
}

void studio_copy_text(const uint8_t *text, uint64_t len) {
    WCHAR *s = wide(text, len);
    if (!s) return;
    HGLOBAL h = GlobalAlloc(GMEM_MOVEABLE, (wcslen(s) * 2 + 1) * sizeof *s);
    WCHAR *dst = h ? GlobalLock(h) : NULL;
    if (dst) {
        for (size_t i = 0; s[i]; ++i) {
            if (s[i] == '\n' && (!i || s[i - 1] != '\r')) *dst++ = '\r';
            *dst++ = s[i];
        }
        *dst = 0;
        GlobalUnlock(h);
        if (OpenClipboard(studio_window)) {
            if (EmptyClipboard() && SetClipboardData(CF_UNICODETEXT, h)) h = NULL;
            CloseClipboard();
        }
    }
    if (h) GlobalFree(h);
    free(s);
}

// Music is only exchanged with MuseScore on the Mac so far.
void studio_copy_music(uint64_t kind, const uint8_t *music, uint64_t len) { (void)kind; (void)music; (void)len; }
uint64_t studio_paste_music(uint8_t *out, uint64_t cap) { (void)out; (void)cap; return 0; }

uint64_t studio_paste_text(uint8_t *out, uint64_t cap) {
    if (!OpenClipboard(studio_window)) return 0;
    HANDLE h = GetClipboardData(CF_UNICODETEXT);
    const WCHAR *s = h ? GlobalLock(h) : NULL;
    int n = 0;
    if (s) {
        size_t max = GlobalSize(h) / sizeof *s;
        WCHAR *copy = calloc(max + 1, sizeof *copy);
        if (copy) {
            size_t j = 0;
            for (size_t i = 0; i < max && s[i]; ++i)
                if (s[i] != '\r' || i + 1 >= max || s[i + 1] != '\n') copy[j++] = s[i];
            n = utf8(copy, NULL, 0);
            if (n && (uint64_t)n <= cap) utf8(copy, out, n);
            free(copy);
        }
        GlobalUnlock(h);
    }
    CloseClipboard();
    return n;
}

// Win32 treats a single ampersand as a mnemonic, including in filenames.
static WCHAR *menu_label(const WCHAR *title, const WCHAR *shortcut) {
    size_t length = wcslen(title) + wcslen(shortcut);
    WCHAR *label = calloc(2 * length + 2, sizeof(WCHAR));
    if (!label) return NULL;
    WCHAR *to = label;
    const WCHAR *parts[] = { title, shortcut };
    for (int i = 0; i < 2; ++i) {
        if (i && *shortcut) *to++ = L'\t';
        for (const WCHAR *c = parts[i]; *c; ++c) {
            if (*c == L'&') *to++ = L'&';
            *to++ = *c;
        }
    }
    return label;
}

static HMENU menu(const uint8_t *rows, uint64_t len, int popup) {
    WCHAR *text = wide(rows, len);
    if (!text) return NULL;
    HMENU stack[32] = { popup ? CreatePopupMenu() : CreateMenu() };
    for (WCHAR *p = text, *next; p && *p; p = next) {
        next = wcschr(p, '\n');
        if (next) *next++ = 0;
        WCHAR *field[6] = { p };
        int i = 1;
        for (; i < 6; ++i) {
            WCHAR *tab = wcschr(field[i-1], '\t');
            if (!tab) break;
            *tab = 0;
            field[i] = tab + 1;
        }
        if (i != 6) continue;
        unsigned depth = wcstoul(p, NULL, 10);
        if (depth >= ARRAYSIZE(stack) - 1 || !stack[depth]) continue;
        HMENU parent = stack[depth];
        WCHAR kind = *field[1];
        if (kind == 'r') { if (!popup) recent = parent; continue; }
        if (kind == 's') { AppendMenuW(parent, MF_SEPARATOR, 0, NULL); continue; }
        UINT flags = MF_STRING;
        UINT_PTR command = wcstoul(field[2], NULL, 10) + 1;
        if (kind == 'm') {
            flags |= MF_POPUP;
            stack[depth + 1] = CreatePopupMenu();
            command = (UINT_PTR)stack[depth + 1];
        }
        if (kind == 'g') flags |= MF_GRAYED;
        if (kind == 't') flags |= MF_CHECKED;
        WCHAR *label = menu_label(field[5], field[3]);
        if (!label) continue;
        AppendMenuW(parent, flags, command, label);
        free(label);
    }
    free(text);
    return stack[0];
}

void studio_menu_build(const uint8_t *rows, uint64_t len) {
    recent = NULL;
    HMENU made = menu(rows, len, 0);
    if (!made) return;
    if (bar) DestroyMenu(bar);
    bar = made;
}

// DirectComposition windows lack the redirection bitmap for a native menu
// bar. Studio draws the labels and Windows tracks each submenu as usual.
void studio_menu_open(uint64_t index, double x, double y) {
    HMENU sub = GetSubMenu(bar, (int)index);
    if (!sub) return;
    POINT at = { (LONG)(x * density()), (LONG)(y * density()) };
    ClientToScreen(studio_window, &at);
    TrackPopupMenu(sub, TPM_LEFTALIGN, at.x, at.y, 0, studio_window, NULL);
}

void studio_menu_pop(const uint8_t *rows, uint64_t len, double x, double y) {
    HMENU m = menu(rows, len, 1);
    if (!m) return;
    POINT at = { (LONG)(x * density()), (LONG)(y * density()) };
    ClientToScreen(studio_window, &at);
    UINT cmd = TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, at.x, at.y, 0, studio_window, NULL);
    DestroyMenu(m);
    // Numbered in 32 bits, little-endian: TPM_RETURNCMD returns the whole id, unlike WM_COMMAND.
    if (cmd) {
        uint32_t n = (uint32_t)(cmd - 1);
        uint8_t b[4] = { (uint8_t)n, (uint8_t)(n >> 8), (uint8_t)(n >> 16), (uint8_t)(n >> 24) };
        studio_post(MSG_PICK, b, 4);
    }
}

void studio_menu_state(uint64_t action, uint64_t enabled, uint64_t checked) {
    if (!bar) return;
    EnableMenuItem(bar, (UINT)action + 1, enabled ? MF_ENABLED : MF_GRAYED);
    CheckMenuItem(bar, (UINT)action + 1, checked ? MF_CHECKED : MF_UNCHECKED);
}

void studio_menu_recent(const uint8_t *paths, uint64_t len) {
    while (recent_count) {
        free(recent_paths[--recent_count]);
        if (recent) DeleteMenu(recent, RECENT_ID + recent_count, MF_BYCOMMAND);
    }
    if (!recent) return;
    WCHAR *text = wide(paths, len);
    for (WCHAR *p = text, *next; p && *p && recent_count < ARRAYSIZE(recent_paths); p = next) {
        next = wcschr(p, '\n');
        if (next) *next++ = 0;
        WCHAR *path = _wcsdup(p);
        if (!path) break;
        WCHAR *label = menu_label(PathFindFileNameW(path), L"");
        if (label && InsertMenuW(recent, recent_count, MF_BYPOSITION | MF_STRING, RECENT_ID + recent_count, label))
            recent_paths[recent_count++] = path;
        else free(path);
        free(label);
    }
    free(text);
}
