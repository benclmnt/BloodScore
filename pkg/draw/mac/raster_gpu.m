// Coverage and blending of a page of `raster_gpu.blood` on the GPU: the arithmetic of `raster.blood` and `line_raster.blood`
// in whole numbers, so the pixels are the same. A thread does one row of a tile, with everything on it in order.
#import <Metal/Metal.h>
#include <mach/mach.h>
#include <stdatomic.h>

static const char *SRC = R"METAL(
#include <metal_stdlib>
using namespace metal;
constant int TILE = 64;
struct Page { uint width, height, across, paper; ulong stride, start; };
struct Op { uint kind, color, first, count; int x0, x1, y0, y1; };
struct Ring { uint first, count; int x0, x1, y0, y1; };

static inline uint div255(uint n) { return (n + (n >> 8) + 128) >> 8; }

static inline uint blend(uint dst, uint color, uint coverage) {
    uint a = div255((color >> 24) * coverage);
    if (a == 0) return dst;
    if (a == 255) return ((color & 0xffffff) << 8) | 255;
    uint inv = 255 - a;
    uint r = div255(((color >> 16) & 255) * a) + div255((dst >> 24) * inv);
    uint g = div255(((color >> 8) & 255) * a) + div255(((dst >> 16) & 255) * inv);
    uint b = div255((color & 255) * a) + div255(((dst >> 8) & 255) * inv);
    return (r << 24) | (g << 16) | (b << 8) | (a + div255((dst & 255) * inv));
}

// Where an edge is at height `t` (64ths), in 256ths, rounded down.
static inline int cross_at(int4 e, int t) {
    int n = abs(t - e.y), h = abs(e.w - e.y), dx = (e.z - e.x) * 4;
    if (n < 4096 && abs(dx) < 262144) {
        int v = n * dx;
        return e.x * 4 + (v >= 0 ? v / h : -((h - 1 - v) / h));
    }
    long v = long(n) * long(dx);
    return e.x * 4 + int(v >= 0 ? v / h : -((h - 1 - v) / h));
}

// The signed area right of an edge, in 2^-17ths of a pixel: as differences from pixel to pixel, and `base` from further left.
static inline void add_edge(int4 e, int row, int from, int n, constant Page &p, thread int *d, thread int &base) {
    int t0 = max(max(min(e.y, e.w), 0), row * 64), t1 = min(min(max(e.y, e.w), int(p.height) * 64), row * 64 + 64);
    if (t0 >= t1) return;
    int x0 = cross_at(e, t0), x1 = cross_at(e, t1);
    int dy = e.y < e.w ? t1 - t0 : t0 - t1;
    int left = min(x0, x1), right = max(x0, x1), w = int(p.width) * 256;
    if (left >= w || left >= (from + n) * 256) return;
    if (right <= 0) { base += dy * 2048; return; }
    int lo = max(left, 0), hi = min(w, right);
    int p0 = lo >> 8, p1 = min(int(p.width), (hi >> 8) + 1);
    if (p1 <= from) { base += dy * 2048; return; }
    if (p1 == p0 + 1 && left >= 0 && right <= w) {
        int part = dy * 4 * (lo + hi - 512 * p0);
        d[p0 - from] += dy * 2048 - part;
        d[p0 - from + 1] += part;
        return;
    }
    int sign = dy < 0 ? -1 : 1, rise = abs(dy) * 4, run = abs(x1 - x0);
    // How much of the height is passed by `c`, counted from `x0`.
    #define PASSED(c) int(uint(abs((c) - x0)) * uint(rise) / uint(run))
    int x = max(p0, from), end = min(p1, from + n);
    int y = PASSED(max(x * 256, lo));
    base += sign * abs(y - (x1 > x0 ? 0 : rise)) * 512;
    for (; x < end; x++) {
        int a = max(x * 256, lo), b = min(x * 256 + 256, hi);
        int next = PASSED(b), h = sign * abs(next - y);
        y = next;
        int part = h * (a + b - 512 * x);
        d[x - from] += h * 512 - part;
        d[x - from + 1] += part;
    }
}

struct Slice { long height, left, right, slope, inverse; };

static inline Slice slice(device const long *e, long y) {
    long top = max(e[0] - y * 65536, 0L), bottom = min(65536L, e[1] - y * 65536);
    if (bottom <= top) return Slice{0, 0, 0, 0, 0};
    long at = e[3] + (y - e[2]) * e[4], a = at + ((e[4] * top) >> 16), b = at + ((e[4] * bottom) >> 16);
    return Slice{bottom - top, min(a, b), max(a, b), e[4], e[5]};
}

static inline long left_area(Slice s, long x) {
    if (s.height == 0 || s.right <= x) return 0;
    long end = x + 65536;
    if (s.left >= end) return s.height;
    if (s.left >= x && s.right <= end) return (s.height * (s.left - x + ((s.right - s.left) >> 1))) >> 16;
    bool up = s.slope > 0;
    long y = ((x - (up ? s.left : s.right)) * s.inverse) >> 16, z = y + s.inverse;
    if (s.left >= x) return s.height - ((((end - s.left) >> 1) * (up ? z : s.height - z)) >> 16);
    if (s.right <= end) return (((s.right - x) >> 1) * (up ? s.height - y : y)) >> 16;
    return up ? s.height - z + ((z - y) >> 1) : z + ((y - z) >> 1);
}

kernel void cover(uint2 at [[thread_position_in_grid]], constant Page &p [[buffer(0)]], device uchar *pixels [[buffer(1)]],
                  device const Op *ops [[buffer(2)]], device const Ring *rings [[buffer(3)]], device const int4 *edges [[buffer(4)]],
                  device const long *words [[buffer(5)]], device const uint *starts [[buffer(6)]], device const uint *lists [[buffer(7)]]) {
    int from = int(at.x) * TILE, n = min(TILE, int(p.width) - from), row = int(at.y);
    uint c[TILE];
    for (int i = 0; i < n; i++) c[i] = p.paper;
    uint bin = (at.y / 16) * p.across + at.x;
    for (uint k = starts[bin]; k < starts[bin + 1]; k++) {
        Op o = ops[lists[k]];
        if (row < o.y0 || row >= o.y1) continue;
        if (o.kind < 2) {
            int d[TILE + 1], base = 0;
            bool any = false;
            for (uint r = o.first; r < o.first + o.count; r++) {
                Ring g = rings[r];
                if (row < g.y0 || row >= g.y1 || g.x0 >= from + n || g.x1 <= from) continue;
                if (!any) { for (int i = 0; i <= TILE; i++) d[i] = 0; any = true; }
                for (uint e = g.first; e < g.first + g.count; e++) add_edge(edges[e], row, from, n, p, d, base);
            }
            if (!any) continue;
            for (int i = 0; i < n; i++) {
                base += d[i];
                uint a = uint(abs(base >> 9));
                if (o.kind == 1) { a &= 511; if (a > 256) a = 512 - a; }
                if (a != 0) c[i] = blend(c[i], o.color, min(a, 255u));
            }
        } else if (o.kind == 2) {
            device const long *b = words + o.first;
            long h = min(long(row + 1) << 16, b[3]) - max(long(row) << 16, b[1]);
            for (int x = max(from, o.x0); x < min(from + n, o.x1); x++) {
                long w = min(long(x + 1) << 16, b[2]) - max(long(x) << 16, b[0]);
                uint a = uint((h * w * 255) >> 32);
                if (a != 0) c[x - from] = blend(c[x - from], o.color, a);
            }
        } else {
            device const long *b = words + o.first;
            Slice l1 = slice(b, row), l2 = slice(b + 6, row), r1 = slice(b + 12, row), r2 = slice(b + 18, row);
            long lo = l1.height == 0 ? l2.left : l2.height == 0 ? l1.left : min(l1.left, l2.left);
            long hi = r1.height == 0 ? r2.right : r2.height == 0 ? r1.right : max(r1.right, r2.right);
            int first = int(max(lo >> 16, long(from))), end = int(min(long(from + n), (hi + 65535) >> 16));
            for (int i = first; i < end; i++) {
                long x = long(i) * 65536;
                long area = left_area(r1, x) + left_area(r2, x) - left_area(l1, x) - left_area(l2, x);
                uint a = uint((255 * clamp(area, 0L, 65536L)) >> 16);
                if (a != 0) c[i - from] = blend(c[i - from], o.color, a);
            }
        }
    }
    device uchar *line = pixels + p.start + ulong(row) * p.stride;
    if (from == 0) line[0] = 0;
    device packed_uchar4 *out = (device packed_uchar4 *)(line + 1) + from;
    for (int i = 0; i < n; i++) out[i] = packed_uchar4(uchar(c[i] >> 24), uchar(c[i] >> 16), uchar(c[i] >> 8), uchar(c[i]));
}
)METAL";

static id<MTLDevice> g_dev;
static id<MTLCommandQueue> g_queue;
static id<MTLComputePipelineState> g_cover;

static id<MTLBuffer> bytes_of(const void *p, size_t size) {
    static const uint64_t none[8];
    return size ? [g_dev newBufferWithBytes:p length:size options:MTLResourceStorageModeShared] : [g_dev newBufferWithBytes:none length:64 options:MTLResourceStorageModeShared];
}

// Whether there is a GPU that can do it. Compiles the kernel the first time.
static bool ready(void) {
    static dispatch_once_t once;
    dispatch_once(&once, ^{ @autoreleasepool {
        g_dev = MTLCreateSystemDefaultDevice();
        if (!g_dev || !g_dev.hasUnifiedMemory) return;
        NSError *err = nil;
        id<MTLLibrary> lib = [g_dev newLibraryWithSource:@(SRC) options:nil error:&err];
        if (!lib) { NSLog(@"raster: %@", err); return; }
        g_queue = [g_dev newCommandQueue];
        g_cover = [g_dev newComputePipelineStateWithFunction:[lib newFunctionWithName:@"cover"] error:&err];
        if (!g_cover) NSLog(@"raster: %@", err);
    } });
    return g_cover != nil;
}

// Paints a page; 0 if that failed, or else the nanoseconds the GPU took.
uint64_t ms_raster_gpu_paint(uint8_t *pixels, size_t len, uint32_t width, uint32_t height, uint32_t paper, const void *ops, size_t op_count, const void *rings,
                             size_t ring_count, const void *edges, size_t edge_count, const int64_t *words, size_t word_count, const uint32_t *starts, size_t start_count,
                             const uint32_t *lists, size_t list_count) {
    if (!ready()) return 0;
    @autoreleasepool {
        // The GPU writes where the page is encoded from. Whole pages of memory are lent, and only the picture's part of them is written.
        uintptr_t page = vm_page_size, lo = (uintptr_t)pixels & ~(page - 1), hi = ((uintptr_t)pixels + len + page - 1) & ~(page - 1);
        id<MTLBuffer> out = [g_dev newBufferWithBytesNoCopy:(void *)lo length:hi - lo options:MTLResourceStorageModeShared deallocator:nil];
        if (!out) return 0;
        struct { uint32_t width, height, across, paper; uint64_t stride, start; } p = {width, height, (width + 63) / 64, paper, 4 * (uint64_t)width + 1, (uintptr_t)pixels - lo};
        id<MTLCommandBuffer> cmd = [g_queue commandBuffer];
        id<MTLComputeCommandEncoder> e = [cmd computeCommandEncoder];
        [e setComputePipelineState:g_cover];
        [e setBytes:&p length:sizeof p atIndex:0];
        [e setBuffer:out offset:0 atIndex:1];
        [e setBuffer:bytes_of(ops, op_count * 32) offset:0 atIndex:2];
        [e setBuffer:bytes_of(rings, ring_count * 24) offset:0 atIndex:3];
        [e setBuffer:bytes_of(edges, edge_count * 16) offset:0 atIndex:4];
        [e setBuffer:bytes_of(words, word_count * 8) offset:0 atIndex:5];
        [e setBuffer:bytes_of(starts, start_count * 4) offset:0 atIndex:6];
        [e setBuffer:bytes_of(lists, list_count * 4) offset:0 atIndex:7];
        [e dispatchThreads:MTLSizeMake(p.across, height, 1) threadsPerThreadgroup:MTLSizeMake(8, g_cover.maxTotalThreadsPerThreadgroup / 8, 1)];
        [e endEncoding];
        [cmd commit];
        [cmd waitUntilCompleted];
        if (cmd.status != MTLCommandBufferStatusCompleted) { NSLog(@"raster: %@", cmd.error); return 0; }
        uint64_t ns = (uint64_t)((cmd.GPUEndTime - cmd.GPUStartTime) * 1e9);
        return ns ? ns : 1;
    }
}
