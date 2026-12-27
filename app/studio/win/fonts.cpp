// SPDX-License-Identifier: MIT
// The Windows SDK describes the DirectWrite and Direct2D interfaces in C++.
// Only the C ABI at the bottom crosses into Blood.
#include "native.h"
#include <d2d1.h>
#include <dwrite_3.h>

static IDWriteFactory3 *factory;
static IDWriteFontSetBuilder1 *builder;
static IDWriteFontCollection1 *bundled;
static uint64_t missing;
static IDWriteFontFace *faces[2048];
static unsigned count;

extern "C" uint64_t studio_boxes(void) { return missing; }

extern "C" uint64_t studio_ink_fonts(const uint8_t *dir, uint64_t len) {
    if (!factory && FAILED(DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory3),
                                                (IUnknown **)&factory))) return 0;
    if (!builder) {
        IDWriteFontSetBuilder *base;
        if (FAILED(factory->CreateFontSetBuilder(&base))) return 0;
        base->QueryInterface(IID_PPV_ARGS(&builder));
        base->Release();
        if (!builder) return 0;
    }
    WCHAR *folder = wide(dir, len);
    if (!folder) return 0;
    separators(folder, '/', '\\');
    WCHAR path[32768];
    DWORD used = GetFullPathNameW(folder, ARRAYSIZE(path), path, NULL);
    free(folder);
    if (!used || used + MAX_PATH + 2 >= ARRAYSIZE(path)) return 0;
    path[used++] = '\\';
    path[used] = '*';
    path[used+1] = 0;
    WIN32_FIND_DATAW item;
    HANDLE found = FindFirstFileW(path, &item);
    if (found == INVALID_HANDLE_VALUE) return 0;
    uint64_t added = 0;
    do {
        const WCHAR *ext = wcsrchr(item.cFileName, '.');
        if (!ext || (_wcsicmp(ext, L".otf") && _wcsicmp(ext, L".ttf") && _wcsicmp(ext, L".ttc"))) continue;
        wcscpy(path + used, item.cFileName);
        IDWriteFontFile *file;
        if (SUCCEEDED(factory->CreateFontFileReference(path, NULL, &file))) {
            if (SUCCEEDED(builder->AddFontFile(file))) ++added;
            file->Release();
        }
    } while (FindNextFileW(found, &item));
    FindClose(found);
    IDWriteFontSet *set;
    if (added && SUCCEEDED(builder->CreateFontSet(&set))) {
        IDWriteFontCollection1 *collection;
        if (SUCCEEDED(factory->CreateFontCollectionFromFontSet(set, &collection))) {
            if (bundled) bundled->Release();
            bundled = collection;
        }
        set->Release();
    }
    return added;
}

struct Font {
    WCHAR *name;
    DWRITE_FONT_WEIGHT weight;
    DWRITE_FONT_STYLE style;
    IDWriteFontCollection *collection;
};
static Font fonts[1024];
static unsigned names;

extern "C" uint32_t studio_ink_font(const uint8_t *family, uint64_t len, uint64_t bold, uint64_t italic) {
    WCHAR *name = wide(family, len);
    if (!name || names >= ARRAYSIZE(fonts)) { free(name); return UINT32_MAX; }
    UINT32 index;
    BOOL found = FALSE;
    if (bundled) bundled->FindFamilyName(name, &index, &found);
    if (found) bundled->AddRef();
    fonts[names] = { name, bold ? DWRITE_FONT_WEIGHT_BOLD : DWRITE_FONT_WEIGHT_NORMAL,
        italic ? DWRITE_FONT_STYLE_ITALIC : DWRITE_FONT_STYLE_NORMAL, found ? bundled : nullptr };
    return names++;
}

// A layout can pick several fallback faces. Retain the face of each run for the
// later outline request, separately from the family/style requested by Studio.
struct Runs final : IDWriteTextRenderer {
    uint32_t *out;
    uint64_t cap, used = 0;
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void **obj) override {
        *obj = nullptr;
        if (id != __uuidof(IUnknown) && id != __uuidof(IDWritePixelSnapping) && id != __uuidof(IDWriteTextRenderer))
            return E_NOINTERFACE;
        *obj = this;
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return 1; }
    ULONG STDMETHODCALLTYPE Release() override { return 1; }
    HRESULT STDMETHODCALLTYPE IsPixelSnappingDisabled(void *, BOOL *off) override { *off = TRUE; return S_OK; }
    HRESULT STDMETHODCALLTYPE GetPixelsPerDip(void *, FLOAT *n) override { *n = 1; return S_OK; }
    HRESULT STDMETHODCALLTYPE GetCurrentTransform(void *, DWRITE_MATRIX *m) override { *m = {1,0,0,1,0,0}; return S_OK; }
    HRESULT STDMETHODCALLTYPE DrawUnderline(void *, FLOAT, FLOAT, const DWRITE_UNDERLINE *, IUnknown *) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE DrawStrikethrough(void *, FLOAT, FLOAT, const DWRITE_STRIKETHROUGH *, IUnknown *) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE DrawInlineObject(void *, FLOAT, FLOAT, IDWriteInlineObject *, BOOL, BOOL, IUnknown *) override { return E_NOTIMPL; }
    HRESULT STDMETHODCALLTYPE DrawGlyphRun(void *, FLOAT x, FLOAT y, DWRITE_MEASURING_MODE,
            const DWRITE_GLYPH_RUN *run, const DWRITE_GLYPH_RUN_DESCRIPTION *, IUnknown *) override {
        unsigned id = 0;
        while (id < count && faces[id] != run->fontFace) ++id;
        if (id == count) {
            if (count >= ARRAYSIZE(faces)) return E_OUTOFMEMORY;
            run->fontFace->AddRef();
            faces[count++] = run->fontFace;
        }
        bool rtl = run->bidiLevel & 1;
        for (UINT32 i = 0; i < run->glyphCount; ++i, ++used) {
            if (rtl) x -= run->glyphAdvances[i];
            if (!run->glyphIndices[i]) ++missing;
            if (used * 4 + 4 <= cap) {
                uint32_t *p = out + used * 4;
                p[0] = id;
                p[1] = run->glyphIndices[i];
                DWRITE_GLYPH_OFFSET d = run->glyphOffsets ? run->glyphOffsets[i] : DWRITE_GLYPH_OFFSET{};
                float at[] = { (x + (rtl ? -1 : 1) * d.advanceOffset) / 1000, (y - d.ascenderOffset) / 1000 };
                memcpy(p + 2, at, sizeof at);
            }
            if (!rtl) x += run->glyphAdvances[i];
        }
        return S_OK;
    }
};

extern "C" uint64_t studio_ink_shape(uint32_t font, const uint8_t *text, uint64_t len, uint32_t *out, uint64_t cap) {
    if (!factory || font >= names || !len) return 0;
    WCHAR *s = wide(text, len);
    if (!s) return 0;
    auto &f = fonts[font];
    IDWriteTextFormat *format;
    Runs runs;
    runs.out = out;
    runs.cap = cap;
    if (SUCCEEDED(factory->CreateTextFormat(f.name, f.collection, f.weight, f.style, DWRITE_FONT_STRETCH_NORMAL,
                                            1000, L"en-us", &format))) {
        format->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP);
        IDWriteTextLayout *layout;
        if (SUCCEEDED(factory->CreateTextLayout(s, (UINT32)wcslen(s), format, 10000000, 10000, &layout))) {
            DWRITE_LINE_METRICS metrics{};
            UINT32 lines;
            layout->GetLineMetrics(&metrics, 1, &lines);
            layout->Draw(NULL, &runs, 0, -metrics.baseline);
            layout->Release();
        }
        format->Release();
    }
    free(s);
    return runs.used;
}

struct Outline final : ID2D1SimplifiedGeometrySink {
    float *out;
    uint64_t cap, used = 0;
    void emit(float x) { if (used < cap) out[used] = x; ++used; }
    void point(D2D1_POINT_2F p) { emit(p.x); emit(p.y); }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void **obj) override {
        *obj = nullptr;
        if (id != __uuidof(IUnknown) && id != __uuidof(ID2D1SimplifiedGeometrySink)) return E_NOINTERFACE;
        *obj = this;
        return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return 1; }
    ULONG STDMETHODCALLTYPE Release() override { return 1; }
    void STDMETHODCALLTYPE SetFillMode(D2D1_FILL_MODE) override {}
    void STDMETHODCALLTYPE SetSegmentFlags(D2D1_PATH_SEGMENT) override {}
    void STDMETHODCALLTYPE BeginFigure(D2D1_POINT_2F start, D2D1_FIGURE_BEGIN) override { emit(0); point(start); }
    void STDMETHODCALLTYPE AddLines(const D2D1_POINT_2F *p, UINT32 n) override {
        for (UINT32 i = 0; i < n; ++i) { emit(1); point(p[i]); }
    }
    void STDMETHODCALLTYPE AddBeziers(const D2D1_BEZIER_SEGMENT *b, UINT32 n) override {
        for (UINT32 i = 0; i < n; ++i) { emit(3); point(b[i].point1); point(b[i].point2); point(b[i].point3); }
    }
    void STDMETHODCALLTYPE EndFigure(D2D1_FIGURE_END) override { emit(4); }
    HRESULT STDMETHODCALLTYPE Close() override { return S_OK; }
};

extern "C" uint64_t studio_ink_outline(uint32_t font, uint32_t glyph, float *out, uint64_t cap) {
    if (font >= count || glyph > UINT16_MAX) return 0;
    Outline sink;
    sink.out = out;
    sink.cap = cap;
    UINT16 index = (UINT16)glyph;
    return SUCCEEDED(faces[font]->GetGlyphRunOutline(1, &index, NULL, NULL, 1, FALSE, FALSE, &sink)) ? sink.used : 0;
}
