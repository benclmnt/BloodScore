// SPDX-License-Identifier: MIT
#include <wchar.h>
#include "native.h"
#include <commctrl.h>
#include <shobjidl.h>
#include <shlobj.h>
#include <shellapi.h>

void post_path(uint8_t kind, WCHAR *path, const void *prefix, size_t head);

static void panel(uint8_t kind, const uint8_t *exts, uint64_t len, const uint8_t *dir, uint64_t n, uint8_t tag) {
    int save = kind == MSG_SAVE;
    HRESULT started = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    IFileDialog *dlg = NULL;
    WCHAR *spec = wide(exts, len), *path = wide(dir, n);
    WCHAR *pattern = calloc(3 * len + 1, sizeof(WCHAR));
    int answered = 0;
    if (!path || !spec || !pattern || FAILED(CoCreateInstance(save ? &CLSID_FileSaveDialog : &CLSID_FileOpenDialog,
            NULL, CLSCTX_INPROC_SERVER, &IID_IFileDialog, (void **)&dlg))) goto done;
    FILEOPENDIALOGOPTIONS flags;
    if (FAILED(IFileDialog_GetOptions(dlg, &flags))) goto done;
    flags |= FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR;
    flags |= save ? FOS_OVERWRITEPROMPT : kind == MSG_FOLDER ? FOS_PICKFOLDERS : FOS_FILEMUSTEXIST | FOS_ALLOWMULTISELECT;
    if (FAILED(IFileDialog_SetOptions(dlg, flags))) goto done;
    if (*spec) {
        for (WCHAR *p = spec, *next; p && *p; p = next) {
            next = wcschr(p, ' ');
            if (next) *next++ = 0;
            wcscat(pattern, *pattern ? L";*." : L"*.");
            wcscat(pattern, p);
        }
        COMDLG_FILTERSPEC filter = { pattern, pattern };
        IFileDialog_SetFileTypes(dlg, 1, &filter);
        IFileDialog_SetDefaultExtension(dlg, spec);
    }
    separators(path, '/', '\\');
    if (save) {
        WCHAR *leaf = wcsrchr(path, '\\');
        IFileDialog_SetFileName(dlg, leaf ? leaf + 1 : path);
        if (leaf) leaf[1] = 0; else *path = 0;
    }
    IShellItem *folder;
    if (*path && SUCCEEDED(SHCreateItemFromParsingName(path, NULL, &IID_IShellItem, (void **)&folder))) {
        IFileDialog_SetFolder(dlg, folder);
        IShellItem_Release(folder);
    }
    if (FAILED(IFileDialog_Show(dlg, studio_window))) goto done;
    if (kind == MSG_CHOSEN) {
        IFileOpenDialog *open;
        if (SUCCEEDED(IFileDialog_QueryInterface(dlg, &IID_IFileOpenDialog, (void **)&open))) {
            IShellItemArray *items;
            if (SUCCEEDED(IFileOpenDialog_GetResults(open, &items))) {
                DWORD count = 0;
                IShellItemArray_GetCount(items, &count);
                for (DWORD i = 0; i < count; i++) {
                    IShellItem *item;
                    if (FAILED(IShellItemArray_GetItemAt(items, i, &item))) continue;
                    WCHAR *s;
                    if (SUCCEEDED(IShellItem_GetDisplayName(item, SIGDN_FILESYSPATH, &s))) {
                        post_path(kind, s, NULL, 0);
                        CoTaskMemFree(s);
                    }
                    IShellItem_Release(item);
                }
                IShellItemArray_Release(items);
            }
            IFileOpenDialog_Release(open);
        }
    } else {
        IShellItem *item;
        if (SUCCEEDED(IFileDialog_GetResult(dlg, &item))) {
            WCHAR *s;
            if (SUCCEEDED(IShellItem_GetDisplayName(item, SIGDN_FILESYSPATH, &s))) {
                post_path(kind, s, &tag, save);
                CoTaskMemFree(s);
                answered = 1;
            }
            IShellItem_Release(item);
        }
    }
done:
    if (save && !answered) studio_post(kind, &tag, 1);
    if (dlg) IFileDialog_Release(dlg);
    free(path);
    free(spec);
    free(pattern);
    if (SUCCEEDED(started)) CoUninitialize();
}

void studio_open_panel(const uint8_t *exts, uint64_t len, const uint8_t *dir, uint64_t n) {
    panel(MSG_CHOSEN, exts, len, dir, n, 0);
}
void studio_folder_panel(const uint8_t *dir, uint64_t n) { panel(MSG_FOLDER, NULL, 0, dir, n, 0); }
void studio_save_panel(const uint8_t *path, uint64_t n, const uint8_t *exts, uint64_t len, uint64_t tag) {
    panel(MSG_SAVE, exts, len, path, n, (uint8_t)tag);
}

void studio_alert(const uint8_t *title, uint64_t n, const uint8_t *text, uint64_t len,
                  const uint8_t *buttons, uint64_t size, uint64_t tag) {
    WCHAR *caption = wide(title, n), *body = wide(text, len), *names = wide(buttons, size);
    TASKDIALOG_BUTTON choices[16];
    TASKDIALOGCONFIG d = { .cbSize = sizeof d, .hwndParent = studio_window, .pszWindowTitle = L"BloodScore",
        .pszMainInstruction = caption, .pszContent = body, .pButtons = choices };
    for (WCHAR *p = names, *next; p && *p && d.cButtons < ARRAYSIZE(choices); p = next) {
        next = wcschr(p, '\n');
        if (next) *next++ = 0;
        choices[d.cButtons] = (TASKDIALOG_BUTTON){ 100 + (int)d.cButtons, p };
        ++d.cButtons;
    }
    // Only the packaged app activates Common Controls v6. Importing its
    // TaskDialogIndirect ordinal at load time prevents test hosts from starting.
    typedef HRESULT (WINAPI *TaskDialogFn)(const TASKDIALOGCONFIG *, int *, int *, BOOL *);
    HMODULE controls = GetModuleHandleW(L"comctl32.dll");
    TaskDialogFn show = controls ? (TaskDialogFn)GetProcAddress(controls, "TaskDialogIndirect") : NULL;
    int selected;
    // No implicit answer on failure or dismissal. A recovery prompt can discard a file.
    if (caption && body && d.cButtons && show && SUCCEEDED(show(&d, &selected, NULL, NULL))
            && selected >= 100 && selected < 100 + (int)d.cButtons) {
        uint8_t reply[] = { (uint8_t)tag, (uint8_t)(selected - 100) };
        studio_post(MSG_ALERT, reply, 2);
    } else MessageBoxW(studio_window, L"Could not show a required dialog.", L"BloodScore", MB_ICONERROR);
    free(caption);
    free(body);
    free(names);
}

// Use the registered PDF print handler. Give it a unique file with a PDF extension,
// keeping it available until the handler exits.
struct spool { HANDLE process; WCHAR path[MAX_PATH]; };
static DWORD WINAPI finish_print(void *arg) {
    struct spool *job = arg;
    if (job->process) {
        WaitForSingleObject(job->process, INFINITE);
        CloseHandle(job->process);
    }
    DeleteFileW(job->path);
    free(job);
    return 0;
}

uint64_t studio_print(const uint8_t *pdf, uint64_t len, const uint8_t *title, uint64_t n) {
    if (!len || len > MAXDWORD) return 0;
    WCHAR *name = wide(title, n);
    int answer = MessageBoxW(studio_window, L"Send this score to the default printer using the PDF print handler?",
                            name, MB_OKCANCEL | MB_DEFBUTTON2);
    free(name);
    if (answer != IDOK) return 1;
    WCHAR temp[MAX_PATH], id[40];
    GUID guid;
    DWORD used = GetTempPathW(MAX_PATH, temp);
    if (!used || used + 46 >= MAX_PATH || FAILED(CoCreateGuid(&guid)) || !StringFromGUID2(&guid, id, 40)) return 0;
    struct spool *job = calloc(1, sizeof *job);
    if (!job) return 0;
    swprintf(job->path, MAX_PATH, L"%ls%ls.pdf", temp, id);
    HANDLE file = CreateFileW(job->path, GENERIC_WRITE, 0, NULL, CREATE_NEW, FILE_ATTRIBUTE_TEMPORARY, NULL);
    if (file == INVALID_HANDLE_VALUE) { free(job); return 0; }
    DWORD bytes = 0;
    BOOL ok = WriteFile(file, pdf, (DWORD)len, &bytes, NULL);
    CloseHandle(file);
    SHELLEXECUTEINFOW launch = { .cbSize = sizeof launch, .hwnd = studio_window, .lpVerb = L"print",
        .lpFile = job->path, .fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC | SEE_MASK_FLAG_NO_UI, .nShow = SW_HIDE };
    if (!ok || bytes != len) { finish_print(job); return 0; }
    if (!ShellExecuteExW(&launch)) { finish_print(job); return 2; }
    job->process = launch.hProcess;
    HANDLE thread = CreateThread(NULL, 0, finish_print, job, 0, NULL);
    if (thread) CloseHandle(thread); else finish_print(job);
    return 1;
}
