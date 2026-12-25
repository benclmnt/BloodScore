// SPDX-License-Identifier: MIT
R"MSL(
// Draws a score's marks (ink.blood) with exact area coverage: no glyph atlas, sharp at every zoom.
#include <metal_stdlib>
using namespace metal;

struct Mark { float x, y, u, v, b; uint kind, shape, color; };
struct Place { float2 at; float2 size; float scale; };   // the page's corner in pixels; the texture's size
enum : uint { LINE_FLAT, LINE_SQUARE, LINE_ROUND, GLYPH, SHAPE, SHAPE_ODD, PICTURE, TILES };

struct Frag {
    float4 pos [[position]];
    float2 at;                          // line: pixels along and across from the middle; shape: its own units
    float2 half_ [[flat]];              // line: half length and width in pixels; shape: a pixel in its units
    float4 color [[flat]];
    uint kind [[flat]];
    uint shape [[flat]];
};

vertex Frag ink_vertex(uint vid [[vertex_id]], uint iid [[instance_id]],
                       constant Mark *marks [[buffer(0)]], constant Place &place [[buffer(1)]],
                       device const uint *page [[buffer(2)]], device const uint *glyphs [[buffer(3)]]) {
    constant Mark &m = marks[iid];
    float2 corner = float2(vid & 1, vid >> 1) * 2 - 1;
    float2 at = float2(m.x, m.y) * place.scale + place.at;
    Frag f;
    f.kind = m.kind;
    f.shape = m.shape;
    f.color = unpack_unorm4x8_to_float(m.color);
    f.color.rgb *= f.color.a;
    float2 px;
    if (m.kind == TILES) {
        // From (x, y) to (u, v), in pixels of the picture from its corner on.
        f.at = float2(vid & 1 ? m.u : m.x, vid >> 1 ? m.v : m.y);
        f.half_ = 0;
        px = f.at * place.scale + place.at;
    } else if (m.kind <= LINE_ROUND) {
        float2 to = float2(m.u, m.v) * place.scale + place.at;
        float2 d = to - at;
        float len = length(d);
        float2 dir = len > 0 ? d / len : float2(1, 0);
        // A pen of width 0 is one pixel wide at any zoom, as in Qt.
        float hw = m.b > 0 ? m.b * place.scale / 2 : 0.5;
        f.half_ = float2(len / 2 + (m.kind == LINE_SQUARE ? hw : 0), hw);
        f.at = corner * (f.half_ + (m.kind == LINE_ROUND ? hw : 0) + 1);
        px = (at + to) / 2 + dir * f.at.x + float2(-dir.y, dir.x) * f.at.y;
    } else {
        float2 lo = 0, hi = 1;
        if (m.kind != PICTURE) {
            device const uint *s = (m.kind == GLYPH ? glyphs : page) + m.shape;
            lo = as_type<float2>(uint2(s[0], s[1]));
            hi = as_type<float2>(uint2(s[2], s[3]));
        }
        float2 x = float2(m.u, m.v) * place.scale, y = float2(-m.v, m.u) * m.b * place.scale;
        f.half_ = 1 / float2(length(x), length(y));
        f.at = mix(lo - f.half_, hi + f.half_, float2(vid & 1, vid >> 1));
        px = at + x * f.at.x + y * f.at.y;
    }
    f.pos = float4(px / place.size * float2(2, -2) + float2(-1, 1), 0, 1);
    return f;
}

// How much of a one-pixel box at distance `x` from the middle of a slab `h` half-wide lies in it.
static float slab(float x, float h) { return saturate(min(x + 0.5, h) - max(x - 0.5, -h)); }

static float ramp(float t) { return t <= 0 ? 0 : t < 1 ? t * t / 2 : t - 0.5; }

// Same sum as `coverage` in outline.blood, which its tests check.
static float coverage(device const uint *s, float2 at, float2 px, bool odd) {
    uint bands = s[4];
    float top = as_type<float>(s[1]);
    float step = max(as_type<float>(s[3]) - top, 1e-12) / bands;
    device const uint *table = s + 5;
    device const packed_float4 *edges = (device const packed_float4 *)(table + bands + 1);
    float y0 = at.y - px.y / 2, y1 = at.y + px.y / 2, right = at.x + px.x / 2;
    int first = clamp(int(floor((y0 - top) / step)), 0, int(bands) - 1);
    int last = clamp(int(floor((y1 - top) / step)), 0, int(bands) - 1);
    float sum = 0;
    for (int band = first; band <= last; band++) {
        float lo = max(y0, top + step * band), hi = min(y1, top + step * (band + 1));
        if (hi <= lo) continue;
        for (uint i = table[band]; i < table[band + 1]; i++) {
            float4 e = edges[i];
            float a = max(min(e.y, e.w), lo), b = min(max(e.y, e.w), hi);
            if (b <= a) continue;
            float slope = (e.z - e.x) / (e.w - e.y);
            float t0 = (right - e.x - (a - e.y) * slope) / px.x, t1 = (right - e.x - (b - e.y) * slope) / px.x;
            float share = abs(t1 - t0) < 1e-3 ? saturate((t0 + t1) / 2) : (ramp(t1) - ramp(t0)) / (t1 - t0);
            sum += e.w > e.y ? share * (b - a) : -share * (b - a);
        }
    }
    sum = abs(sum) / px.y;
    return odd ? 1 - abs(fmod(sum, 2) - 1) : min(sum, 1.0);
}

fragment float4 ink_fragment(Frag f [[stage_in]], device const uint *page [[buffer(2)]], device const uint *glyphs [[buffer(3)]],
                             texture2d<float> picture [[texture(0)]]) {
    float c;
    if (f.kind == PICTURE) {
        constexpr sampler smooth(filter::linear, mip_filter::linear, address::clamp_to_edge);
        float2 half_ = 0.5 / f.half_, at = (f.at - 0.5) / f.half_;
        return picture.sample(smooth, f.at) * (slab(at.x, half_.x) * slab(at.y, half_.y) * f.color.a);
    }
    if (f.kind == TILES) {
        constexpr sampler again(filter::linear, mip_filter::linear, address::repeat);
        return picture.sample(again, f.at / float2(picture.get_width(), picture.get_height()));
    }
    if (f.kind == LINE_ROUND) {
        float past = max(abs(f.at.x) - f.half_.x, 0.0);
        c = saturate(f.half_.y - length(float2(past, f.at.y)) + 0.5) * min(1.0, 2 * f.half_.y);
    } else if (f.kind < GLYPH) {
        c = slab(f.at.x, f.half_.x) * slab(f.at.y, f.half_.y);
    } else {
        c = coverage((f.kind == GLYPH ? glyphs : page) + f.shape, f.at, f.half_, f.kind == SHAPE_ODD);
    }
    return f.color * c;
}
)MSL"
