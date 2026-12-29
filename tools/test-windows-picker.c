// SPDX-License-Identifier: MIT
// Run from the repository root in an x64 developer shell:
// clang tools/test-windows-picker.c -o out/picker.exe -luser32 -lcomctl32 -lshell32 -lshlwapi -ladvapi32
#include "../app/studio/win/host.c"
#include <assert.h>
#include <wchar.h>

uint64_t ui_win_post_wake(uint64_t host) { return 0; }
void midi_changed(void) {}
void midi_received(UINT msg, WPARAM source, LPARAM data) {}
void midi_close(void) {}

static void check_path(HWND owner, HWND dialog, HWND edit) {
    assert(edit);
    SendMessageW(edit, EM_SETLIMITTEXT, MAX_PATH - 1, 0);
    SendMessageW(owner, WM_ENTERIDLE, MSGF_DIALOGBOX, (LPARAM)dialog);
    WCHAR path[320];
    swprintf(path, ARRAYSIZE(path), L"C:/%090d/%090d/%090d/Full copy.mscz", 1, 2, 3);
    SendMessageW(edit, EM_REPLACESEL, TRUE, (LPARAM)path);
    WCHAR actual[320];
    GetWindowTextW(edit, actual, ARRAYSIZE(actual));
    assert(!wcscmp(actual, path));
}

int main(void) {
    INITCOMMONCONTROLSEX init = { sizeof init, ICC_USEREX_CLASSES };
    assert(InitCommonControlsEx(&init));
    HWND owner = CreateWindowW(L"STATIC", L"", WS_OVERLAPPED, 0, 0, 1, 1, NULL, NULL, NULL, NULL);
    assert(owner && SetWindowSubclass(owner, events, 1, 0));
    HWND dialog = CreateWindowW(L"STATIC", L"", WS_POPUP, 0, 0, 1, 1, owner, NULL, NULL, NULL);
    HWND combo = CreateWindowW(WC_COMBOBOXEXW, L"", WS_CHILD | CBS_DROPDOWN | CBS_AUTOHSCROLL, 0, 0, 400, 100,
                               dialog, (HMENU)cmb13, NULL, NULL);
    HWND edit = (HWND)SendMessageW(combo, CBEM_GETEDITCONTROL, 0, 0);
    check_path(owner, dialog, edit);

    WNDCLASSW sink = { .lpfnWndProc = DefWindowProcW, .hInstance = GetModuleHandleW(NULL),
                       .lpszClassName = L"FloatNotifySink" };
    assert(RegisterClassW(&sink));
    HWND parent = CreateWindowW(sink.lpszClassName, L"", WS_CHILD, 0, 0, 400, 100, dialog, NULL, sink.hInstance, NULL);
    HWND plain = CreateWindowW(WC_COMBOBOXW, L"", WS_CHILD | CBS_DROPDOWN | CBS_AUTOHSCROLL,
                               0, 0, 400, 100, parent, NULL, NULL, NULL);
    COMBOBOXINFO info = { sizeof info };
    assert(GetComboBoxInfo(plain, &info));
    check_path(owner, dialog, info.hwndItem);
    DestroyWindow(owner);
    return 0;
}
