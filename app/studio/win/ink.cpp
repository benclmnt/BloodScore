// SPDX-License-Identifier: MIT
// Direct2D draws the same display lists as Metal into WIC surfaces. Blood UI
// owns the D3D12 device and copies each changed surface into its external slot.
#include "native.h"
#include <d2d1.h>
#include <wincodec.h>
#include <math.h>

extern "C" uint64_t blood_ui_upload_external_pixels(uint64_t, uint64_t, const uint8_t *,
                                                     uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);
struct Mark { float x, y, u, v, b; uint32_t kind, shape, color; };
static_assert(sizeof(Mark) == 32, "Mark ABI");
enum { FLAT, SQUARE, ROUND_CAP, GLYPH, SHAPE, ODD, PICTURE };
static ID2D1Factory *factory;
static IWICImagingFactory *wic;
static ID2D1StrokeStyle *caps[3];
static uint64_t revision;

struct Shapes {
    uint32_t *words;
    uint64_t size;
    ID2D1PathGeometry **paths;
    void clear() {
        if (paths) for (size_t i = 0; i < size; i += 7) if (paths[i/7]) paths[i/7]->Release();
        free(paths);
        free(words);
        *this = {};
    }
    void set(const uint32_t *p, uint64_t n) {
        clear();
        if (!n) return;
        words = (uint32_t *)malloc(n * sizeof(*words));
        // Each outline has at least seven words, hence unique cache slots.
        paths = (ID2D1PathGeometry **)calloc((n+6)/7, sizeof(*paths));
        if (!words || !paths) { clear(); return; }
        memcpy(words, p, n * sizeof(*words));
        size = n;
    }
    ID2D1PathGeometry *get(uint64_t at, bool odd);
};

// The packed list omits horizontal segments. Close each directed edge to the
// same left boundary. Adjacent trapezoids cancel there under either fill rule.
// Clip repeated edges to their bands so each contributes exactly once.
ID2D1PathGeometry *Shapes::get(uint64_t at, bool odd) {
    if (at + 7 > size) return nullptr;
    auto &path = paths[at/7];
    if (path) return path;
    uint32_t bands = words[at+4];
    if (!bands || bands > 32 || at + 6 + bands > size) return nullptr;
    const uint32_t *table = words + at + 5;
    const uint32_t *edges = table + bands + 1;
    if (uint64_t(table[bands]) * 4 > size - at - 6 - bands) return nullptr;
    ID2D1GeometrySink *sink;
    if (FAILED(factory->CreatePathGeometry(&path))) return nullptr;
    if (FAILED(path->Open(&sink))) { path->Release(); path = nullptr; return nullptr; }
    sink->SetFillMode(odd ? D2D1_FILL_MODE_ALTERNATE : D2D1_FILL_MODE_WINDING);
    float bounds[4];
    memcpy(bounds, words + at, sizeof bounds);
    float step = (bounds[3] - bounds[1]) / bands;
    for (uint32_t k = 0; k < bands; ++k) {
        float lo = bounds[1] + step*k, hi = bounds[1] + step*(k+1);
        for (uint32_t i = table[k]; i < table[k+1]; ++i) {
            float e[4];
            memcpy(e, edges + 4*i, sizeof e);
            float a = fmaxf(lo, fminf(hi, e[1])), b = fmaxf(lo, fminf(hi, e[3]));
            if (a == b) continue;
            float slope = (e[2] - e[0]) / (e[3] - e[1]);
            sink->BeginFigure({bounds[0], a}, D2D1_FIGURE_BEGIN_FILLED);
            sink->AddLine({e[0] + (a - e[1])*slope, a});
            sink->AddLine({e[0] + (b - e[1])*slope, b});
            sink->AddLine({bounds[0], b});
            sink->EndFigure(D2D1_FIGURE_END_CLOSED);
        }
    }
    HRESULT hr = sink->Close();
    sink->Release();
    if (FAILED(hr)) { path->Release(); path = nullptr; }
    return path;
}

static Shapes glyphs;
struct Page {
    Page *next;
    uint64_t id, count;
    Mark *marks;
    Shapes shapes;
    uint32_t width, height;
    uint8_t *pixels;
};
static Page *pages;

static Page *find(uint64_t id) {
    for (Page *p = pages; p; p = p->next) if (p->id == id) return p;
    return nullptr;
}

extern "C" void studio_ink_drop(uint64_t id) {
    for (Page **link = &pages; *link; link = &(*link)->next) {
        Page *p = *link;
        if (p->id != id) continue;
        *link = p->next;
        p->shapes.clear();
        free(p->marks);
        free(p->pixels);
        free(p);
        ++revision;
        return;
    }
}

static Page *replace(uint64_t id) {
    studio_ink_drop(id);
    Page *p = (Page *)calloc(1, sizeof(Page));
    if (p) { p->id = id; p->next = pages; pages = p; ++revision; }
    return p;
}

extern "C" void studio_ink_glyphs(const uint32_t *words, uint64_t n) {
    glyphs.set(words, n);
    ++revision;
}
extern "C" void studio_ink_page(uint64_t id, const Mark *marks, uint64_t n, const uint32_t *words, uint64_t len) {
    Page *p = replace(id);
    if (!p || !n) return;
    p->marks = (Mark *)malloc(n * sizeof(Mark));
    if (!p->marks) return;
    memcpy(p->marks, marks, n * sizeof(Mark));
    p->count = n;
    p->shapes.set(words, len);
}
extern "C" void studio_ink_picture(uint64_t id, uint32_t w, uint32_t h, const uint8_t *rgba, uint64_t len) {
    if (!w || !h || w > 16384 || h > 16384 || len < uint64_t(w)*h*4) return;
    Page *p = replace(id);
    if (!p) return;
    p->width = w;
    p->height = h;
    p->pixels = (uint8_t *)malloc(w*h*4);
    if (!p->pixels) return;
    for (size_t i = 0; i < w*h*4; i += 4) {
        unsigned alpha = rgba[i+3];
        for (int c = 0; c < 3; ++c) p->pixels[i+c] = (rgba[i+2-c]*alpha + 127)/255;
        p->pixels[i+3] = alpha;
    }
}
extern "C" void studio_ink_tint(uint64_t id, uint64_t first, uint64_t count, uint32_t color) {
    Page *p = find(id);
    if (!p || first >= p->count || count > p->count - first) return;
    for (size_t i = first; i < first + count; ++i) p->marks[i].color = color;
    ++revision;
}

struct Sheet {
    IWICBitmap *bitmap;
    ID2D1RenderTarget *target;
    ID2D1SolidColorBrush *brush;
    uint32_t w, h;
    uint64_t seen;
    uint8_t *last;
    size_t bytes;
    void draw(const Mark *m, size_t n, Page *page, float scale, float x, float y);
    void picture(uint64_t id, const D2D1_RECT_F *area, float x, float y, float scale);
};
static Sheet sheets[2];
static auto format = D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED);

extern "C" uint32_t studio_ink_ready(void) {
    if (wic) return 1;
    if (!factory && FAILED(D2D1CreateFactory(D2D1_FACTORY_TYPE_SINGLE_THREADED, &factory))) return 0;
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    if (FAILED(CoCreateInstance(CLSID_WICImagingFactory, NULL, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&wic)))) return 0;
    for (unsigned i = 0; i < 3; ++i) {
        auto cap = (D2D1_CAP_STYLE)i;
        factory->CreateStrokeStyle(D2D1::StrokeStyleProperties(cap, cap), NULL, 0, &caps[i]);
    }
    return 1;
}

extern "C" uint32_t studio_ink_resize(uint32_t sheet, uint32_t w, uint32_t h) {
    if (sheet >= 2 || w > 16384 || h > 16384 || !studio_ink_ready()) return 0;
    auto &s = sheets[sheet];
    if (s.brush) s.brush->Release();
    if (s.target) s.target->Release();
    if (s.bitmap) s.bitmap->Release();
    free(s.last);
    s = {};
    if (!w || !h) return 1;
    auto props = D2D1::RenderTargetProperties(D2D1_RENDER_TARGET_TYPE_SOFTWARE, format, 96, 96);
    if (FAILED(wic->CreateBitmap(w, h, GUID_WICPixelFormat32bppPBGRA, WICBitmapCacheOnLoad, &s.bitmap))
        || FAILED(factory->CreateWicBitmapRenderTarget(s.bitmap, props, &s.target))
        || FAILED(s.target->CreateSolidColorBrush(D2D1::ColorF(0u), &s.brush))) return 0;
    s.w = w;
    s.h = h;
    return 1;
}

extern "C" uint64_t studio_ink_target(uint32_t sheet, uint32_t slot);

static D2D1_COLOR_F color(uint32_t c) {
    return { (c & 255)/255.f, ((c>>8)&255)/255.f, ((c>>16)&255)/255.f, (c>>24)/255.f };
}

void Sheet::picture(uint64_t id, const D2D1_RECT_F *area, float x, float y, float scale) {
    Page *p = id ? find(id) : nullptr;
    if (!p || !p->pixels) return;
    ID2D1Bitmap *image;
    if (FAILED(target->CreateBitmap({p->width, p->height}, p->pixels, p->width*4,
                                     D2D1::BitmapProperties(format), &image))) return;
    if (!area) target->DrawBitmap(image, D2D1::RectF(0, 0, 1, 1));
    else {
        ID2D1BitmapBrush *tile;
        auto repeat = D2D1::BitmapBrushProperties(D2D1_EXTEND_MODE_WRAP, D2D1_EXTEND_MODE_WRAP);
        if (SUCCEEDED(target->CreateBitmapBrush(image, repeat, &tile))) {
            tile->SetTransform(D2D1::Matrix3x2F(scale,0,0,scale,x,y));
            target->FillRectangle(area, tile);
            tile->Release();
        }
    }
    image->Release();
}

void Sheet::draw(const Mark *marks, size_t n, Page *page, float scale, float x, float y) {
    for (size_t i = 0; i < n; ++i) {
        const Mark &m = marks[i];
        brush->SetColor(color(m.color));
        float a = x + m.x*scale, b = y + m.y*scale;
        if (m.kind <= ROUND_CAP) {
            target->SetTransform(D2D1::Matrix3x2F::Identity());
            target->DrawLine({a,b}, {x+m.u*scale,y+m.v*scale}, brush, m.b > 0 ? m.b*scale : 1.f, caps[m.kind]);
        } else {
            target->SetTransform(D2D1::Matrix3x2F(m.u*scale,m.v*scale,-m.v*m.b*scale,m.u*m.b*scale,a,b));
            if (m.kind == PICTURE && page) picture((page->id & 0xffffffff00000000ull) | m.shape, nullptr, 0, 0, 0);
            else if (m.kind == GLYPH || page) {
                auto &shapes = m.kind == GLYPH ? glyphs : page->shapes;
                auto path = shapes.get(m.shape, m.kind == ODD);
                if (path) target->FillGeometry(path, brush);
            }
        }
    }
    target->SetTransform(D2D1::Matrix3x2F::Identity());
}

extern "C" uint32_t studio_ink_render(uint32_t sheet, float scale, float density, const float *corner, uint64_t nc,
    const uint32_t *colors, uint64_t ncolors, const uint64_t *tiles, uint64_t nt, const uint64_t *ids, uint64_t n,
    const float *places, uint64_t np, const Mark *over, uint64_t no) {
    if (sheet >= 2 || nc < 2 || ncolors < 2 || nt < 2 || n > np/7) return 0;
    auto &s = sheets[sheet];
    if (!window_host() || !s.brush) return 0;
    size_t bytes = 40 + n*36 + no*sizeof(Mark);
    uint8_t *state = (uint8_t *)malloc(bytes);
    if (!state) return 0;
    memcpy(state, &scale, 4);
    memcpy(state+4, &density, 4);
    memcpy(state+8, corner, 8);
    memcpy(state+16, colors, 8);
    memcpy(state+24, tiles, 16);
    if (n) { memcpy(state+40, ids, n*8); memcpy(state+40+n*8, places, n*28); }
    if (no) memcpy(state+40+n*36, over, no*sizeof(Mark));
    if (s.seen == revision && s.bytes == bytes && !memcmp(state, s.last, bytes)) { free(state); return 1; }
    auto t = s.target;
    t->BeginDraw();
    t->Clear(color(colors[0] | 0xff000000));
    auto all = D2D1::RectF(0,0,(float)s.w,(float)s.h);
    s.picture(tiles[0], &all, corner[0], corner[1], density);
    for (size_t i = 0; i < n; ++i) {
        const float *p = places + i*7;
        auto paper = D2D1::RectF(p[2], p[3], p[2]+p[4], p[3]+p[5]);
        if (p[6]) t->PushAxisAlignedClip(paper, D2D1_ANTIALIAS_MODE_ALIASED);
        if (p[4] > 0 && p[5] > 0) {
            s.brush->SetColor(color(colors[1]));
            t->FillRectangle(paper, s.brush);
            const float *origin = p[6] ? corner : p+2;
            s.picture(tiles[1], &paper, origin[0], origin[1], scale);
        }
        if (Page *page = find(ids[i])) s.draw(page->marks, page->count, page, scale, p[0], p[1]);
        if (p[6]) t->PopAxisAlignedClip();
    }
    s.draw(over, no, nullptr, 1, 0, 0);
    IWICBitmapLock *lock;
    if (FAILED(t->EndDraw()) || FAILED(s.bitmap->Lock(NULL, WICBitmapLockRead, &lock))) { free(state); return 0; }
    BYTE *data;
    UINT size, stride;
    bool ok = SUCCEEDED(lock->GetDataPointer(&size, &data)) && SUCCEEDED(lock->GetStride(&stride))
        && blood_ui_upload_external_pixels(window_host(), studio_ink_target(sheet, 1), data, size, s.w, s.h, stride, 1);
    lock->Release();
    if (!ok) { free(state); return 0; }
    free(s.last);
    s.last = state;
    s.bytes = bytes;
    s.seen = revision;
    return 1;
}

// WIC and the external pixel upload both complete synchronously.
extern "C" void studio_ink_settle(void) {}
extern "C" uint32_t studio_ink_gpu_us(void) { return 0; }
